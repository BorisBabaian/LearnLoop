"""Read all completed v3 raw attempts, including failed candidates; no labels."""
from collections import Counter
import json
from pathlib import Path
import sqlite3

from learnloop.data.model_exports import load_dev_inputs
from learnloop.domain.contracts import GradingInput
from learnloop.domain.validation import strict_json
from learnloop.providers.evidence_catalog import quote_candidates


def main():
    root = Path('reports/llm_quality_v3')
    output = root/'quote_provenance_audit.json'
    if output.exists(): raise ValueError('Audit already exists')
    inputs, _, _ = load_dev_inputs()
    texts = {sid: row.input.text for sid, row in inputs.items()}
    for path in Path('examples/llm_diagnostics').glob('*.input.json'):
        value = GradingInput.model_validate_json(path.read_bytes()); texts[value.submission_id] = value.text
    report = {'test_data_used': False, 'targets_read': False, 'human_semantic_audit': False,
              'note': 'Checks every raw evidence string, including rejected responses. Provenance is not relevance or semantic truth.', 'runs': {}}
    with sqlite3.connect('file:data/local/llm-quality-v3.sqlite3?mode=ro', uri=True) as db:
        for condition in ('S', 'T', 'U'):
            for scope in ('controls', 'tuning', 'confirmation'):
                path = root/f'{condition}-{scope}.json'
                if not path.exists(): continue
                data = json.loads(path.read_text())
                if data['status'] != 'complete': raise ValueError('Incomplete run')
                counts = Counter(); bad_ids = set()
                for row in data['results']:
                    text = texts[row['submission_id']]; choices = set(quote_candidates(text))
                    raw_rows = db.execute('SELECT raw_response FROM validation_runs WHERE review_id=? ORDER BY rowid', (row['review_id'],)).fetchall()
                    for (raw,) in raw_rows:
                        counts['attempts'] += 1
                        try:
                            parsed = strict_json(raw)
                            criteria = parsed['criteria']
                            if not isinstance(criteria, list): raise ValueError()
                            quotes = []
                            for c in criteria:
                                evidence = c['evidence']
                                if not isinstance(evidence, list) or not all(isinstance(q, str) for q in evidence): raise ValueError()
                                quotes.extend(evidence)
                        except (ValueError, TypeError, KeyError):
                            counts['unparseable_attempts'] += 1; continue
                        counts['quote_strings'] += len(quotes)
                        invalid = [q for q in quotes if not q.strip() or q not in text]
                        counts['nonverbatim_or_empty_quotes'] += len(invalid)
                        counts['quotes_outside_catalog'] += sum(q not in choices for q in quotes)
                        if invalid: bad_ids.add(row['submission_id'])
                report['runs'][f'{condition}-{scope}'] = {
                    **{k: counts[k] for k in ('attempts', 'unparseable_attempts', 'quote_strings', 'nonverbatim_or_empty_quotes', 'quotes_outside_catalog')},
                    'bad_ids': sorted(bad_ids)}
    with output.open('x') as out: json.dump(report, out, indent=2); out.write('\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__': main()
