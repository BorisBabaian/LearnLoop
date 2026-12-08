"""Submission catalogue and human reviews. No archive-target dependency here."""
from collections import Counter, defaultdict
from datetime import datetime
import json
import statistics
from uuid import uuid4

from learnloop.catalog_migration import canonical, identity, register_review, timestamp
from learnloop.domain.contracts import GradingInput, text_hash
from learnloop.domain.grading import grade_band_from_scores
from learnloop.domain.runs import RunRequest
from learnloop.run_store import RunStore

ERRORS = {
    'submission_not_found': (404, 'Работа не найдена.'),
    'run_not_found': (404, 'Запуск не найден.'),
    'review_not_found': (404, 'Сессия проверки не найдена.'),
    'run_submission_mismatch': (422, 'Запуск относится к другой работе.'),
    'stale_revision': (409, 'Черновик изменён в другой вкладке. Загрузите последнюю ревизию.'),
    'already_finalized': (409, 'Проверка уже завершена. Итоговая запись сохранена без изменений.'),
    'idempotency_conflict': (409, 'Этот ключ уже использован для другого запроса.'),
    'legacy_read_only': (409, 'Историческая запись доступна для чтения. Создайте новую сессию проверки.'),
    'invalid_criteria': (422, 'Баллы и причины должны относиться к критериям сохранённой рубрики.'),
    'incomplete_scores': (422, 'Для завершения нужны баллы 1–4 по всем применимым критериям.'),
    'human_feedback_required': (422, 'Напишите непустой собственный feedback и подтвердите его авторство.'),
    'correction_reason_required': (422, 'Укажите непустую причину для каждого исправленного балла основной подсказки.'),
    'reference_locked': (409, 'Архивная оценка недоступна до завершения этой проверки.'),
}


class WorkflowError(Exception):
    def __init__(self, code):
        self.code = code
        self.status, self.message = ERRORS[code]
        super().__init__(code)


def fail(code):
    raise WorkflowError(code)


def log_event(db, kind, submission_id, *, run_id=None, review_id=None, reviewer=None, payload=None):
    db.execute('INSERT INTO events VALUES (?,?,?,?,?,?,?,?)',
               (str(uuid4()), kind, timestamp(), submission_id, run_id, review_id, reviewer, canonical(payload or {})))


def receipt(db, scope, key, payload):
    digest = text_hash(canonical(payload))
    row = db.execute('SELECT * FROM idempotency_receipts WHERE scope=? AND key=?', (scope, key)).fetchone()
    if row and row['request_hash'] != digest: fail('idempotency_conflict')
    return row, digest


class WorkflowStore:
    def __init__(self, reviews):
        self.reviews, self.runs = reviews, RunStore(reviews)

    def create_submission(self, request):
        value = request.input
        submission_id = identity(value, request.data_version, request.source_hash)
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('SELECT 1 FROM submissions WHERE submission_id=?', (submission_id,)).fetchone():
                rid = str(uuid4())
                db.execute('INSERT INTO reviews(review_id,created_at,input_json,status,contract_input_json) VALUES (?,?,?,?,?)',
                           (rid, timestamp(), value.to_model_input().model_dump_json(), 'awaiting_review', value.model_dump_json()))
                register_review(db, rid, value, data_version=request.data_version, source_hash=request.source_hash)
                log_event(db, 'submission_created', submission_id)
        return self.submission(submission_id)

    def submission(self, submission_id):
        with self.reviews.connect() as db:
            row = db.execute('SELECT * FROM submissions WHERE submission_id=?', (submission_id,)).fetchone()
        if row is None: fail('submission_not_found')
        return {'schema_version': '1.2.0', 'submission_id': row['submission_id'],
                'source_submission_id': row['source_submission_id'], 'created_at': row['created_at'],
                'data_version': row['data_version'], 'source_hash': row['source_hash'],
                'input': json.loads(row['input_json'])}

    def submissions(self, limit=50, offset=0, status=None, search=''):
        # Latest native review determines current status, inference alone never finalizes work.
        catalog = """WITH catalog AS (SELECT s.submission_id,s.source_submission_id,s.created_at,s.text_hash,s.data_version,
            (SELECT COUNT(*) FROM inference_runs r WHERE r.catalog_submission_id=s.submission_id) AS run_count,
            (SELECT COUNT(*) FROM review_sessions x WHERE x.submission_id=s.submission_id AND x.origin='native') AS review_count,
            COALESCE((SELECT x.status FROM review_sessions x WHERE x.submission_id=s.submission_id AND x.origin='native'
                ORDER BY x.created_at DESC,x.review_id DESC LIMIT 1),'pending') AS review_status
            FROM submissions s) """
        where = " WHERE (? IS NULL OR review_status=?) AND instr(casefold(source_submission_id),casefold(?))>0"
        params = (status, status, search.strip())
        with self.reviews.connect() as db:
            db.create_function('casefold', 1, lambda value: value.casefold())
            total = db.execute(catalog+'SELECT COUNT(*) FROM catalog'+where, params).fetchone()[0]
            rows = db.execute(catalog+'SELECT * FROM catalog'+where+' ORDER BY created_at,submission_id LIMIT ? OFFSET ?',
                              (*params, limit, offset)).fetchall()
        return {'items': [dict(r) for r in rows], 'total': total, 'limit': limit, 'offset': offset}

    def analysis_request(self, submission_id, request):
        value = self.submission(submission_id)
        with self.reviews.connect() as db:
            anchor = db.execute('SELECT anchor_review_id FROM submissions WHERE submission_id=?', (submission_id,)).fetchone()[0]
        # A stable key for this operation. Different mode with same key conflicts in RunStore.
        request_id = 'api-run:' + text_hash(submission_id+':'+request.idempotency_key)
        payload = dict(value['input'], request_id=request_id)
        return RunRequest(input=GradingInput.model_validate_json(canonical(payload)),
                          requested_mode=request.requested_mode, review_id=anchor)

    def run(self, run_id):
        with self.reviews.connect() as db:
            row = db.execute('SELECT * FROM inference_runs WHERE run_id=?', (run_id,)).fetchone()
            if row is None: fail('run_not_found')
            attempts = db.execute('''SELECT v.run_id,v.run_context_json,v.issues_json,p.usage_json,p.metadata_json
                FROM validation_runs v LEFT JOIN provider_attempts p ON p.run_id=v.run_id
                WHERE v.parent_run_id=? ORDER BY v.rowid''', (run_id,)).fetchall()
        result = self.runs.get(run_id).model_dump(mode='json')
        result.pop('review_id')  # Legacy work ID is not a new review-session ID.
        result.update(schema_version='1.2.0', submission_id=row['catalog_submission_id'], text_hash=row['text_hash'],
                      data_version=row['data_version'], source_hash=row['source_hash'])
        safe_attempts = []
        for attempt in attempts:
            c = json.loads(attempt['run_context_json']) if attempt['run_context_json'] else {}
            metadata = json.loads(attempt['metadata_json']) if attempt['metadata_json'] else {}
            safe_attempts.append({'validation_run_id': attempt['run_id'], 'component': c.get('effective_mode'),
                'model_version': c.get('model_version'), 'prompt_version': c.get('prompt_version'),
                'started_at': c.get('started_at'), 'completed_at': c.get('completed_at'),
                'usage': json.loads(attempt['usage_json']) if attempt['usage_json'] else c.get('usage'),
                'issues': json.loads(attempt['issues_json']),
                'provider_version': {k:metadata[k] for k in ('server_version','model_digest','quantization','chat_template_sha256') if k in metadata}})
        result['attempts'] = safe_attempts
        # Raw/wire responses remain only in private audit tables, never this projection.
        return result

    def _session(self, db, review_id):
        row = db.execute('''SELECT s.*,r.saved_at,r.scores_json,r.feedback,r.correction_reasons_json,r.grade_band,
                    r.human_feedback_confirmed,r.comparison_json,r.provenance_note
                    FROM review_sessions s JOIN review_revisions r
                    ON r.review_id=s.review_id AND r.revision=s.revision WHERE s.review_id=?''', (review_id,)).fetchone()
        if row is None: fail('review_not_found')
        return row

    def review(self, review_id):
        with self.reviews.connect() as db: row = self._session(db, review_id)
        return {'schema_version':'1.2.0', 'review_id':row['review_id'], 'submission_id':row['submission_id'],
                'run_id':row['run_id'], 'reviewer_pseudonym':row['reviewer_pseudonym'], 'origin':row['origin'],
                'created_at':row['created_at'], 'updated_at':row['updated_at'], 'revision':row['revision'],
                'status':row['status'], 'scores':json.loads(row['scores_json']), 'feedback':row['feedback'],
                'correction_reasons':json.loads(row['correction_reasons_json']), 'grade_band':row['grade_band'],
                'human_feedback_confirmed':bool(row['human_feedback_confirmed']),
                'comparison_at_finalization':json.loads(row['comparison_json']) if row['comparison_json'] else None,
                'provenance_note':row['provenance_note']}

    def start_review(self, submission_id, request):
        self.submission(submission_id)
        scope = 'review-start:'+submission_id
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old, digest = receipt(db, scope, request.idempotency_key, request.model_dump(mode='json'))
            if old:
                review_id = old['resource_id']
            else:
                if request.run_id is not None:
                    run = db.execute('SELECT catalog_submission_id FROM inference_runs WHERE run_id=?', (request.run_id,)).fetchone()
                    if run is None: fail('run_not_found')
                    if run[0] != submission_id: fail('run_submission_mismatch')
                review_id, created = str(uuid4()), timestamp()
                db.execute('INSERT INTO review_sessions VALUES (?,?,?,?,?,?,?,?,?,?)',
                           (review_id, submission_id, request.run_id, request.reviewer_pseudonym, 'native', created, created, 0, 'draft', None))
                db.execute('INSERT INTO review_revisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                           (review_id, 0, 'draft', created, '{}', '', '{}', None, 0, None, None, None))
                db.execute('INSERT INTO idempotency_receipts VALUES (?,?,?,?,?)',
                           (scope, request.idempotency_key, digest, review_id, 0))
                log_event(db, 'review_started', submission_id, run_id=request.run_id, review_id=review_id,
                          reviewer=request.reviewer_pseudonym, payload={'revision':0})
        return self.review(review_id)

    def _editable(self, row, expected_revision):
        if row['origin'] != 'native': fail('legacy_read_only')
        if row['status'] == 'finalized': fail('already_finalized')
        if row['revision'] != expected_revision: fail('stale_revision')

    def _criteria(self, db, submission_id):
        value = json.loads(db.execute('SELECT input_json FROM submissions WHERE submission_id=?', (submission_id,)).fetchone()[0])
        return {c['criterion'] for c in value['criteria']}

    def save_draft(self, review_id, request):
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = self._session(db, review_id); self._editable(row, request.expected_revision)
            required = self._criteria(db, row['submission_id'])
            if not (set(request.scores) | set(request.correction_reasons)) <= required: fail('invalid_criteria')
            revision, saved = row['revision']+1, timestamp()
            db.execute('INSERT INTO review_revisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (review_id, revision, 'draft', saved, canonical(request.scores), request.feedback,
                        canonical(request.correction_reasons), None, 0, None, None, None))
            db.execute('UPDATE review_sessions SET revision=?,updated_at=? WHERE review_id=?', (revision, saved, review_id))
            log_event(db, 'draft_saved', row['submission_id'], run_id=row['run_id'], review_id=review_id,
                      reviewer=row['reviewer_pseudonym'], payload={'revision':revision})
        return self.review(review_id)

    def finalize(self, review_id, request):
        scope = 'review-finalize:'+review_id
        with self.reviews.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = self._session(db, review_id)
            old, digest = receipt(db, scope, request.idempotency_key, request.model_dump(mode='json'))
            if old: return self._finalized_receipt(db, row, old)
            self._editable(row, request.expected_revision)
            scores, reasons = json.loads(row['scores_json']), json.loads(row['correction_reasons_json'])
            if set(scores) != self._criteria(db, row['submission_id']): fail('incomplete_scores')
            if not row['feedback'].strip() or not request.human_feedback_confirmed: fail('human_feedback_required')
            # Read under the same write transaction: an in-flight model cannot change
            # the comparison halfway through committing the human decision.
            run = db.execute('SELECT * FROM grading_runs WHERE run_id=?', (row['run_id'],)).fetchone()
            result = json.loads(run['result_json']) if run is not None and run['result_json'] else {}
            primary = result.get('primary')
            baseline = {c['criterion']:c['score'] for c in primary['criteria']} if primary else {}
            changed = sorted(c for c in baseline if scores[c] != baseline[c])
            if any(not reasons.get(c, '').strip() for c in changed): fail('correction_reason_required')
            comparison = {'available':bool(primary), 'scores':baseline, 'changed_criteria':changed,
                          'component_run_id':primary['run_id'] if primary else None,
                          'requested_mode':run['requested_mode'] if run else None, 'effective_mode':run['effective_mode'] if run else None,
                          'run_state_at_finalization':run['state'] if run else None}
            revision, saved = row['revision']+1, timestamp()
            grade = grade_band_from_scores(scores)
            db.execute('INSERT INTO review_revisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (review_id, revision, 'finalized', saved, canonical(scores), row['feedback'], canonical(reasons),
                        grade, 1, canonical(comparison), row['revision'], 'human_confirmed_not_independently_verified'))
            db.execute("UPDATE review_sessions SET revision=?,status='finalized',updated_at=? WHERE review_id=?",
                       (revision, saved, review_id))
            db.execute('INSERT INTO idempotency_receipts VALUES (?,?,?,?,?)',
                       (scope, request.idempotency_key, digest, review_id, revision))
            log_event(db, 'review_finalized', row['submission_id'], run_id=row['run_id'], review_id=review_id,
                      reviewer=row['reviewer_pseudonym'], payload={'revision':revision, 'requested_mode':run['requested_mode'] if run else None,
                                                               'effective_mode':run['effective_mode'] if run else None})
        return self.review(review_id)

    def _finalized_receipt(self, db, session, receipt_row):
        # Native finalized sessions are immutable, so the current response equals the
        # committed response. Verify receipt metadata instead of executing twice.
        if session['status'] != 'finalized' or session['revision'] != receipt_row['result_revision']:
            raise ValueError('Finalization receipt inconsistent')
        return self.review(session['review_id'])

    def review_history(self, review_id):
        review = self.review(review_id)
        with self.reviews.connect() as db:
            rows = db.execute('SELECT * FROM review_revisions WHERE review_id=? ORDER BY revision', (review_id,)).fetchall()
        return {'review':review, 'revisions':[{'revision':r['revision'], 'status':r['status'], 'saved_at':r['saved_at'],
                    'scores':json.loads(r['scores_json']), 'feedback':r['feedback'],
                    'correction_reasons':json.loads(r['correction_reasons_json']), 'grade_band':r['grade_band'],
                    'human_feedback_confirmed':bool(r['human_feedback_confirmed'])} for r in rows]}

    def submission_history(self, submission_id):
        self.submission(submission_id)
        with self.reviews.connect() as db:
            runs = db.execute('''SELECT run_id,requested_mode,effective_mode,state,created_at,completed_at
                                  FROM inference_runs WHERE catalog_submission_id=? ORDER BY created_at,run_id''', (submission_id,)).fetchall()
            reviews = db.execute('''SELECT review_id,run_id,reviewer_pseudonym,origin,revision,status,created_at,updated_at
                                     FROM review_sessions WHERE submission_id=? ORDER BY created_at,review_id''', (submission_id,)).fetchall()
        return {'submission_id':submission_id, 'runs':[dict(r) for r in runs], 'reviews':[dict(r) for r in reviews]}

    def review_analytics(self, date_from=None, date_to=None, reviewer=None):
        """Human review metrics, one latest revision per native session, no student text."""
        with self.reviews.connect() as db:
            reviewers = [r[0] for r in db.execute("SELECT DISTINCT reviewer_pseudonym FROM review_sessions WHERE origin='native' ORDER BY reviewer_pseudonym")]
            rows = db.execute("""SELECT s.submission_id,s.reviewer_pseudonym,s.created_at,s.updated_at,s.status,r.comparison_json
                FROM review_sessions s JOIN review_revisions r ON r.review_id=s.review_id AND r.revision=s.revision
                WHERE s.origin='native'""").fetchall()
        selected = []
        for row in rows:
            day = datetime.fromisoformat(row['updated_at']).date()
            if date_from and day < date_from: continue
            if date_to and day > date_to: continue
            if reviewer and row['reviewer_pseudonym'] != reviewer: continue
            selected.append(row)
        finalized = [r for r in selected if r['status']=='finalized']
        comparable = corrected = 0
        criteria = defaultdict(lambda: {'comparisons':0, 'corrections':0})
        durations = []
        for row in finalized:
            durations.append(max(0,(datetime.fromisoformat(row['updated_at'])-datetime.fromisoformat(row['created_at'])).total_seconds()))
            comparison = json.loads(row['comparison_json'])
            if not comparison['available']: continue
            comparable += 1
            corrected += bool(comparison['changed_criteria'])
            for criterion in comparison['scores']:
                criteria[criterion]['comparisons'] += 1
                criteria[criterion]['corrections'] += criterion in comparison['changed_criteria']
        return {'generated_at':timestamp(), 'reviewers':reviewers,
                'filters':{'date_from':str(date_from) if date_from else None,'date_to':str(date_to) if date_to else None,'reviewer':reviewer},
                'works':len({r['submission_id'] for r in selected}), 'sessions':len(selected),
                'drafts':len(selected)-len(finalized),'finalized':len(finalized),
                'comparable':comparable,'corrected':corrected,'manual':len(finalized)-comparable,
                'review_elapsed_seconds':{'n':len(durations),'median':statistics.median(durations) if durations else None},
                'criteria':dict(criteria)}

    def summary(self):
        with self.reviews.connect() as db:
            total = db.execute('SELECT COUNT(*) FROM submissions').fetchone()[0]
            modes = [dict(r) for r in db.execute('''SELECT requested_mode,effective_mode,state,COUNT(*) AS count
                                                   FROM inference_runs GROUP BY requested_mode,effective_mode,state''')]
            states = {r[0]:r[1] for r in db.execute("SELECT status,COUNT(*) FROM review_sessions WHERE origin='native' GROUP BY status")}
            # Legacy sessions carrying human-entered scores/feedback are excluded from comparison.
            # Empty placeholders (auto-created before this fix, or by the v5 backfill) are not
            # human work; they are reported separately rather than inflating the exclusions.
            legacy_rows = db.execute('''SELECT EXISTS(SELECT 1 FROM review_revisions r WHERE r.review_id=s.review_id
                AND (r.scores_json!='{}' OR r.feedback!='')) AS has_content
                FROM review_sessions s WHERE s.origin!='native' ''').fetchall()
            legacy = sum(r[0] for r in legacy_rows)
            rows = db.execute('''SELECT s.created_at,r.saved_at,r.comparison_json FROM review_sessions s
                JOIN review_revisions r ON r.review_id=s.review_id AND r.revision=s.revision
                WHERE s.origin='native' AND s.status='finalized' ''').fetchall()
            timings = db.execute('SELECT started_at,completed_at FROM inference_runs WHERE completed_at IS NOT NULL AND started_at IS NOT NULL').fetchall()
            usages = db.execute('''SELECT p.usage_json,p.attempt_number,p.error_code,v.accepted_result_json IS NOT NULL AS accepted
                                    FROM provider_attempts p JOIN validation_runs v ON v.run_id=p.run_id
                                    WHERE v.parent_run_id IS NOT NULL''').fetchall()
        comparable = corrected = 0
        criteria = defaultdict(lambda: {'comparisons':0, 'corrections':0})
        review_elapsed = []
        for row in rows:
            elapsed = (datetime.fromisoformat(row['saved_at'])-datetime.fromisoformat(row['created_at'])).total_seconds()
            review_elapsed.append(max(0, elapsed))
            comparison = json.loads(row['comparison_json'])
            if comparison['available']:
                comparable += 1; corrected += bool(comparison['changed_criteria'])
                for c in comparison['scores']:
                    criteria[c]['comparisons'] += 1
                    criteria[c]['corrections'] += c in comparison['changed_criteria']
        inference_elapsed = [(datetime.fromisoformat(r['completed_at'])-datetime.fromisoformat(r['started_at'])).total_seconds() for r in timings]
        costs = [json.loads(u[0]).get('model_fee_usd') for u in usages]
        known_costs = [x for x in costs if x is not None]
        return {'generated_at':timestamp(), 'submissions':total, 'runs_by_mode_and_state':modes, 'review_sessions_by_status':states,
                'legacy_sessions_excluded_from_comparison':legacy,
                'legacy_empty_placeholders':len(legacy_rows)-legacy, 'finalized_reviews':len(rows),
                'comparable_reviews':comparable, 'finalized_without_primary':len(rows)-comparable,
                'corrected_reviews':corrected,
                'correction_rate':corrected/comparable if comparable else None,
                'criterion_corrections':dict(sorted(criteria.items())),
                'review_elapsed_seconds':{'n':len(review_elapsed), 'median':statistics.median(review_elapsed) if review_elapsed else None,
                                          'definition':'session open to finalization; includes pauses, not measured active grading time'},
                'inference_elapsed_seconds':{'n':len(inference_elapsed), 'median':statistics.median(inference_elapsed) if inference_elapsed else None},
                'provider_model_fee_usd':{'attempts':len(costs), 'known_attempts':len(known_costs), 'unknown_attempts':len(costs)-len(known_costs),
                                         'retry_attempts':sum(1 for u in usages if u['attempt_number'] > 1),
                                         'attempts_without_accepted_result':sum(1 for u in usages if not u['accepted']),
                                         'attempt_error_codes':dict(sorted(Counter(u['error_code'] for u in usages if u['error_code']).items())),
                                         'known_subtotal':sum(known_costs) if known_costs else None,
                                         'total':sum(known_costs) if costs and len(costs)==len(known_costs) else None},
                'definition':'Human edits to the displayed primary suggestion, not inter-instructor disagreement or archive accuracy.'}
