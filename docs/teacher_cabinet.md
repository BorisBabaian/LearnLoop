# Teacher cabinet — local UI

Implemented 2026-12-06. Open the API root in a browser; no separate Node server,
Live Server, npm install or build step is required. The repository/editable setup
serves `web/templates/index.html` and `web/static/` from FastAPI. Model training,
provider configuration and archive labels are never loaded by frontend code.

```sh
python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1
```

Open `http://127.0.0.1:8000/`. Restart an already running API to install the new root
and static routes. The existing default database and its safe schema migration are
reused. The UI QA server used a separate synthetic database, not that default DB.

## Teacher workflow

1. Select a work from the paginated catalog (50 at a time; search filters loaded
   source IDs). Open the assignment and saved rubric. The original essay is immutable.
   An empty catalog offers an explicitly synthetic learning example, imported through
   the same existing submission API; no dataset is scanned or loaded automatically.
2. Select local ML, LLM or hybrid and start analysis. The UI polls the persisted run.
   Requested and effective modes, manual recovery, fallback and model disagreement
   are visible. A new analysis saves a dirty existing draft first and creates another
   run; the old session remains linked to its original run in history.
3. Enter a pseudonym and start a review session. A pending/failed model does not block
   manual scoring. Primary suggestions and independent comparison/valid partial parts
   are distinct. Partial criteria never receive an invented overall grade.
4. Click a criterion or quote to highlight all exact occurrences in the saved essay.
   JavaScript uses `Array.from` for Python-code-point offsets and verifies exact spans
   again before highlighting. Unverified/invalid quotes are not drawn. Local ML plainly
   says evidence is unavailable. The UI does not claim that verbatim means sufficient.
5. Choose your own scores, or explicitly copy the primary scores into the editable form.
   Write your own feedback. Each criterion has its rubric descriptors and a field for
   a correction reason. Feedback is never copied from model rationale. No frontend
   grade-band calculation exists; the server computes the final category.
6. Save a draft. The UI shows the server revision and saves with optimistic concurrency.
   Dirty fields also get a tab-local `sessionStorage` recovery copy, removed after a
   successful save. This copy lasts only for the browser tab/session, is not a durable
   database backup, and can fail if browser storage is disabled/full. The UI reports
   storage failure and warns before leaving with unsaved edits.
7. Confirm review/authorship and finalize. The server requires complete scores, nonblank
   feedback and reasons for changes from the available primary. The form becomes read-only
   after finalization. History provides separate original runs, human sessions and every
   saved revision/feedback/reason. Legacy records retain unknown attribution/read-only status.

`web/static/api.mjs` remains the single API client; paths/bodies are unchanged from
[storage_api.md](storage_api.md). Its consumer `cabinet.mjs` manages view state, polling,
review editing and operation keys. `cabinet-core.mjs` contains pure display transforms
and optional client-side form feedback; backend validation is authoritative.

## Recovery and privacy

Analysis/session/finalization keys and their original request bodies persist across
network retries in the tab. Controls lock while an action is pending; a deliberate
new completed analysis uses a new key. Polling updates only model panels and does not
rebuild the human editor. Switching works invalidates old poll responses.

Every request has a 20 s client deadline (headers and body). A read that times out or
loses the connection says so and keeps the input. A write whose outcome is unknown says so
explicitly; repeating the same action resends the same operation key (analysis, review
start, finalization) or the same expected revision (draft). A draft retry that meets
`stale_revision` re-reads the review and counts as saved only if the server holds exactly
the next revision with identical scores, feedback and reasons; otherwise it is a conflict.
An unanswered start-analysis key survives a reload and the cabinet says that pressing
Start resends it. Status polling continues with back-off (2/4/8/15 s) after failures and
announces recovery; runs stopped by a server shutdown or crash are labelled as interrupted
and the model is never re-called automatically.

A stale save leaves the local inputs intact, disables conflicting writes and offers
an explicit load of the server revision. Loading it asks for confirmation because it
replaces the local editable fields; copy wanted changes first. There is no automatic
merge or blind retry with a newer revision. URLs keep only catalog/run/review IDs,
never essays, feedback or labels. Review links reopen saved drafts after page reload.

The cabinet never calls the archive-reference endpoint, even after finalization.
Essays, quotes, rationale, feedback, errors and history use text nodes/textContent.
Escaped rationale is decoded with a small explicit entity map and still assigned only
as text, never `innerHTML`. The root/static responses have a self-only content security
policy; API/storage paths are not exposed as static files. Localhost/one worker only;
pseudonyms are not authenticated identities. No student delivery exists.

The Director view (`/director`, added 2026-12-06) renders the same analytics summary;
see [analytics.md](analytics.md). Instructor/Director links are demo navigation, not
authorization. This is not a production multi-user application.

## Checks actually performed

- 256 Python software tests passed, including root/static/CSP/privacy routing and all
  existing storage/provider/inference regressions; 3 previously known warnings.
- 5 Node tests passed: client API mapping/idempotency bodies, safe text/error display,
  emoji/Cyrillic/newline/repeated-quote spans, manual/finalization guard and partial-result
  grouping. Browser QA caught an undefined-ID comparison that initially hid partial
  valid criteria; fixed and regression-covered before completion.
- Real browser on a separately seeded synthetic fixture server: list/open, analysis,
  review start, edit/copy scores, correction reason, own authored synthetic feedback,
  draft save/reload, two-tab stale conflict, finalization/read-only state and revision
  history. Error-only LLM fixture allowed complete manual finalization. A rejected quote
  fixture showed only validated parts with no aggregate. Script/image-looking text
  remained literal; browser DOM had zero injected script/image nodes in those panels.
- Real trusted local ML ran through the UI on the authored learning example and returned
  scores with explicit absence of evidence. LLM successes/errors here were **controlled
  fixtures**, not fresh Ollama generation, student assessments or model-quality evidence.
- Browser inspected at its actual 1067px viewport after the two-column breakpoint fix,
  with no horizontal overflow. A requested mobile viewport override did not take effect
  in the available browser; 390px visual QA is therefore **not claimed**. Responsive CSS
  includes stacked panels below 980px and a mobile sidebar below 650px.

## P3 browser pass (2026-12-06)

A second real-browser pass closed the items above that were not claimed before, including
actual 390 px and 768 px viewports, recovery after backend stop/crash, lost responses and
storage failure, quotes with emoji/ZWJ, line breaks, quote marks and overlaps, keyboard
focus and WCAG AA contrast. It also ran the real app with local-ml-v3. **No live LLM
generation was run** (Ollama is not installed on this machine); the real LLM configuration
was exercised only through its honest error/manual path. Details, defects and fixes:
`reports/teacher_cabinet/p3_verification.json`.

The QA-only `tests/browser_fixture_server.py` is not imported by the production factory.
Its scenarios: normal, partial, error, quotes and hard (slow); `LEARNLOOP_BROWSER_QA_BULK`
seeds extra works for pagination; a `<DB>.lose-next` file holds one matching response after
commit to simulate a lost response.
Its authored responses are deliberately marked synthetic and never replace the real
provider configuration. The owned QA server was stopped. No test-set records, labels,
training, commits or push were used. Verification: `reports/teacher_cabinet/verification.json`.
# Current demonstration note (7 December 2026)

The cabinet flags individual criteria when the primary suggestion disagrees
with another validated model component in a hybrid run. It shows the exact
rubric descriptor associated with each suggested score. A flag prioritizes
teacher attention and never judges which model is correct. Text excerpts
appear only when a provider supplies source-verified quotes; local ML still
shows no quotations. The v8/v9 offline comparison was not installed as a
live production pair because v9 did not pass an independent quality gate.
