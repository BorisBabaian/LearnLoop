## Supplied synthetic pilot v2 verified (2026-12-08)

Received source CSV/JSON, preserved byte-for-byte in reports/pilot_simulation_v2 with SHA-256. Added scripts/verify_pilot_v2.py checking unique IDs, modes, per-instructor allocation, positive finite time, score flag ranges and rating bounds. Aggregates confirm203/300 band,595/1186 criterion,6.18min difference,2575h conditional capacity,ratings22/6. Date period is assumption; source contains no label pairs or generator seed. No invented rows or real pilot claims. Historical v1 unchanged. Nine-slide script corrected for English buttons, local-ML failure, current-mode $5,100–10,300 and feedback authorship. PPTX/PDF correction prepared outside Git. No commits/push or test scoring.

## Final handoff verification, pilot inputs missing (2026-12-08)

Verified newly supplied v8 ZIP SHA-256 and size, copied to ignored root without publishing. README separates source/weights and local-ML/hybrid cost scope. Launcher explicitly rejects missing pack before setup and respects explicit paths. Preflight passed with a temporary DB. Live HTTP acceptance, score correction and unavailable-model manual finalization passed on synthetic inputs in temporary databases (reports/handoff_v8/final_workflow_check_20261208.json). Reproduce from repository root with `.venv/bin/python scripts/check_final_handoff.py`. This verifies workflow only, not model accuracy or second-machine installation.

Nine-slide speaking script updated as DRAFT, old script retained. Source CSV/JSON for 203/300, 19.08/12.90 and six ratings remain absent. No fabricated rows, no v2 results claimed, historical v1 preserved. Supplied PPTX/PDF unchanged pending evidence. See docs/handoff/FINAL_RECONCILIATION_20261208.md. No closed-test scoring, commit, push or Release publication. Existing latest UI working tree preserved.

## Accept-all easy review flow (2026-12-08)

Added primary Accept all scores & add feedback action, secondary Adjust scores and subdued manual review link. Acceptance requires a succeeded run with a complete unique set of integer scores 1–4 and an overall grade. It creates a native review linked to the run, copies suggestions, saves a draft and focuses feedback. Human feedback and explicit confirmation still required for finalization, no student delivery. Existing correction flow preserved.

29 frontend and 4 cabinet Python tests passed. Browser verified acceptance on Student b: 4/3/2/4 saved at revision1, feedback focused, confirmation unchecked and review left as draft for the user. No new model run, test-set access, commit or push.

## English UI and named demo reviewers (2026-12-08)

All application interface text is now English, including forms, history, Director analytics, availability notices and safe API error messages. Stored student responses, titles, rubric snapshots and human feedback remain unchanged. Browser-native date-picker language follows browser settings.

New reviews offer Alex Morgan, Jamie Parker and Sam Taylor, explicitly fictional demo identities, not authentication or evidence of independent human reviewers. The selected ID is persisted in the review. Historical technical IDs receive readable display aliases without rewriting audit records. This supersedes the earlier hidden local_teacher default.

Verification: 28 frontend tests and 4 cabinet Python tests passed. Browser verified English Instructor/Director pages, historical reviewer labels, selection of Jamie Parker on a synthetic QA work and persistence after reload. Isolated temporary database/server on8017 with absent model showed the English unavailable notice, disabled automatic grading and available manual review. Temporary server stopped, main8014 retained. No model scoring, test-set access, commit or push.

## UI simplification — no pseudonym, centered work picker (2026-12-08)

Removed reviewer input and synthetic-example button from teacher UI. New sessions use explicit local_teacher identity for the single-operator demo, not authentication or a claim of distinct human reviewers. Existing audit records unchanged. Teacher history hides technical reviewer identifiers, Director labels local_teacher as Преподаватель.

Status selection now opens a large centered dialog with category buttons, search, paginated results and direct work opening. Existing draft protection applies. Browser verified empty draft filter, pending work selection, manual session creation without pseudonym, new draft in dialog and 390px no-overflow. 27 JS tests pass, syntax/diff checks pass. No scoring/test-set access or push.

## Add-work correction — real assignment catalog (2026-12-08)

Replaced rubric-authoring form with three inputs: choose assignment, work title, student text. Eight AN assignments exported using shared safe ZIP loader with only_tables=(assignments,rubrics), no submissions, scores or test exports read. Catalog preserves prompts/descriptors and archive hash, distributable with UI without private dataset. Rubric/input hashes still generated through existing builder and validated by server. Draft persistence and frozen uncertain-write retry retained in new form storage.

Browser: created synthetic AN1 work without grades, then real local ML returned four applicable criteria using the dataset rubric. Four cabinet Python and three authoring JS tests passed (including all eight templates). Model quality not measured by this smoke test. No test-set scoring or push. Existing handoff archive refreshed with these files.

## Handoff and error rehearsal (2026-12-08)

Added current UI handoff/rehearsal instructions. Demo wrapper finds v8 pack in project root or dist, seed script accepts explicit --db. v8 runtime pack preflight passed. Live isolated server on8016 with deliberately absent ML: scoring disabled with readable notice → manual 2/2/2 → feedback → save → reload → finalize Pass. Separate temporary DB only, QA server stopped, main8014 retained. No test-set scoring or push. Fresh source-only handoff archive excludes data, artifacts, databases and secrets, model pack transferred separately. Second-machine installation and video remain unverified.

## Director UI and regression verification (2026-12-08)

Replaced technical Director screen with Russian review-focused dashboard. Added validated date range and reviewer filters through /api/analytics/reviews, inclusive UTC dates of last saved review version. Per-session denominators preserved, no source text or feedback returned. Existing technical summary endpoint retained. Fixed 390px navigation overflow.

104 targeted Python and 26 Node tests passed. Browser: ML on synthetic example → draft → reload → finalize → filtered Director 0/1 corrected → return to same review, manual-filter empty denominator and invalid dates checked. No test-set scoring/training or push. Detailed checks and remaining delivery gaps: docs/ui_release_check_20261208.md. Economics/script exist, presentation artifact and fallback video not found in current tree. Updated stale demo instructions for ML-only interface.

## UI step 9 — human review version differences (2026-12-08)

History now shows newest revisions first, compares each with the preceding persisted revision of the same review, and displays before/after scores, correction reasons, feedback and status. First revision has no invented previous score. Full snapshots remain expandable. Last analysis only still applies. Source values unchanged, rendered through safe text nodes.

26 Node tests passed including removed scores/reasons, cleared feedback, unchanged and finalization-only revisions. Browser verified revision1 score/reason/feedback additions and revision2 draft→finalized transition. No model run, test-set access, commit or push. Next UI step: Director analytics, translated and simplified with useful filters.

## UI step 8 — catalog status and filters (2026-12-08)

Added All/Pending/Draft/Finalized filter and per-work badges from latest native review. Server-side filters and Unicode casefold search run before pagination, filtered total displayed. Frontend debounces search and rejects stale overlapping responses. Filters do not replace the currently open review or unsaved input. 22 workflow Python and 24 Node tests pass. Browser verified finalized work, empty draft filter and uppercase Cyrillic search. Local server restarted with same DB on8014. No test-set scoring or push. Next: readable review change history.

## UI step 6 — single-model readiness (2026-12-08)

Teacher cabinet checks existing /health component fields before enabling analysis and before submitting it. Model availability and storage availability are distinct, legacy application_ready=false is not treated as failure. Missing model offers manual review, network/storage trouble warns to retain unsaved input, retry button rechecks availability. Requests time out after 5 seconds. Existing queued/running lifecycle remains visible, known timeout warnings receive readable guidance. No new model execution or backend routes.

24 Node tests pass including unavailable model, storage failure, malformed health response and network timeout. Browser confirmed ready message, enabled analysis and hidden retry on real local server. No test-set scoring or push. Next UI step: catalog status/filter improvements (empty evidence UI already handled).

## UI step 5 — Russian teacher labels (2026-12-08)

Teacher navigation, feedback labels, grade categories and review history statuses now use Russian display labels. Revision wording simplified to version. API values unchanged, source rubric/task text not translated. Shared navigation renamed in Director too, Director analytics translation remains for its own step. 22 Node tests passed after updating expected translated validation text. Browser verified navigation, feedback label and finalized grade. No scoring or push. Next: adapt provider-availability step to the single-ML UI (model readiness/errors), then catalog/history and Director improvements.

## Quote highlight interaction (2026-12-08)

Removed clear-highlight button. Evidence quote/criterion controls toggle exact-source highlighting, repeat click clears it, another quote replaces it. Active controls expose aria-pressed. Empty evidence renders a non-clickable criterion name, hidden highlight hint. Source offset validation remains unchanged. 22 Node tests pass, syntax/diff checks pass. Browser confirmed removed button and hidden empty hint on current ML work. Live quote toggle not exercised with current ML, which provides no evidence. No generated quotes, scoring or push.

## Display cleanup for existing works (2026-12-08)

User requested removal of emoji and semicolons also in historical work display. Teacher text nodes now apply presentation-only cleanup (emoji removed, semicolons displayed as commas). Stored text/hashes and evidence matching remain on exact originals, segmentation occurs before display cleanup. Browser verified historical synthetic-example-001. Added passing source-offset/display regression. Displayed quotes therefore have normalized typography rather than byte-identical source rendering. No scoring or push.

## Navigation fix — restore active teacher review (2026-12-08)

Root navigation now restores the last successfully opened submission/review/run from tab-scoped sessionStorage. Explicit deep links take priority. Missing saved records clear the stale pointer with a readable notice. Existing unsaved-draft recovery remains in place. Browser round-trip Instructor → Director → Instructor returned the exact same review ID and saved decision. 21 Node checks passed. No dataset scoring or push.

## UI simplification — single scoring action (2026-12-08)

Teacher cabinet now requests only local_ml through «Получить оценку». Removed mode picker, technical mode/run IDs, run counts and diagnostics from teacher display. History lists only the latest analysis, retaining human decision history and full backend audit. UI punctuation uses commas. A new synthetic-example-002 removes the emoji and semicolon with a recomputed text hash, existing immutable works are not rewritten.

Browser verified new ML request succeeds on a synthetic work and history shows just its latest analysis. 21 Node tests passed before fixture cleanup. No held-out scoring or push.

## UI step 4 — criterion suggestions beside teacher scores (2026-12-08)

Review cards now group each applicable criterion's model suggestions, comparison/partial components, verified quotes, rubric and human score/reason. Before starting a session, standalone suggestions remain available. Poll refresh updates only suggestion slots, preserving human input. Quote/criterion buttons explicitly use type=button and remain readable after finalization. Manual reviews retain empty-evidence messaging.

Verified: 21 Node checks passed; JS syntax and diff whitespace checks passed. Browser synthetic case: existing ML run → new QA review → copy suggestions → change position 1 to 2 with reason → save feedback → reload → finalize. Original model score remained 1 beside human 2; saved revision advanced to 2. No new inference, test-dataset access, commits or push. Next UI step: consistent Russian interface wording.

## UI step 3 — compact teacher header (2026-12-08)

Scoped teacher layout: 60px top bar, tighter heading/status spacing, inline analysis label and selector, wrapping toolbar on small screens. Removed redundant eyebrow above work title. Existing actions, warnings and identifiers retained. Shared Director CSS behavior unchanged. Browser verified at normal 1067px and mobile 390px: no horizontal overflow; analysis/history controls visible. Syntax and whitespace checks passed. No data scoring, commits or push. Next UI step: combine model suggestion and teacher score per criterion.

## UI step 2 — independent manual review (2026-12-08)

Added «Проверить вручную» without any ML/LLM call or fabricated run. Manual review has null run_id; reload preserves that identity even if the work has earlier analyses. Draft/finalization/history use existing server validation and idempotency. Manual decisions do not enter AI-correction denominators. Workflow schemas exported as 1.3.0; earlier exports retained. SQLite v7 safely rebuilds the sessions table, retaining rows/index/triggers, with pre-upgrade backup and transaction/FK checks.

Validation: 54 Python workflow/migration/contract tests and 21 Node tests passed. A v6 database with an existing run, draft and history survives migration. Independent manual draft survives application recreation; stale revisions and duplicate operations checked. Real browser on separate ui-audit-20261208 DB: synthetic example → manual 2/3/4 scores → own QA feedback → save → reload → finalize Merit → history. Run count unchanged. Local server port8014. No held-out dataset scoring, training, commits or push. Next UI step: compact workspace header.

# UI step 1 — author new submissions, 8 December 2026

Based on main2f6ec7d. Added accessible new-work dialog with task/text, rubric version and3–5 criteria with all four descriptors. Existing POST/api/submissions used; no model/grade changes. Preserves original text and canonical hashes; browser-tab draft and frozen payload on uncertain retry. Browser-created synthetic work persisted after reload. JS/server contract hashes matched. No test-dataset scoring, commits or push. Next UI step: independent manual-review entry.

---

# Demo Day implementation follow-up — 7 December 2026

Added criterion-level warning in the teacher cabinet when two available run
components supply different valid scores, plus the exact rubric descriptor
for the suggested score. No evidence quote is invented for local ML, no
automatic grade decision and no v9 production promotion. Existing v8/v9
frozen comparison: 19/98 scores differ in the selected AN calibration works.
Three synthetic fixed inputs were seeded; exact API run verified local ML
success for typical/hard and manual handoff on missing LLM for failure.

An anchor experiment using three nearest teacher-scored same-assignment AN
train works produced only 172/428 exact criteria and 50/114 bands on repeatedly
used dev, below v8 233/428 and 76/114. Rejected. Local LLM is unavailable;
no LLM anchor experiment was run. No split-v1 test opened.

Created an eight-slide English 16:9 PDF, timed English script and a local
review archive containing source, frozen test inputs/targets and trusted v8
pack. A clean extracted copy on the same Linux environment installed fresh
dependencies and passed `bash scripts/demo_day.sh --check`. 363 Python and
19 Node frontend tests passed. The review archive is not GitHub Download ZIP;
no commit or push. Browser-recorded fallback video failed because this
environment's Chromium wrapper points to a missing binary. No video is
claimed. No real pilot users, user ratings, quotes or measured savings.

---

# Criterion accuracy follow-up and fresh blind review — 7 December 2026

Experimental prompt/rubric-aware Ridge candidate failed on reused dev
(210/428 exact criteria versus v8 233/428); rejected. Refitted the previously
specified `selected_count_hgb` recipe as an unregistered criterion-focused
candidate on 318 AN train plus 1,827 screened auxiliary works. Predictions
were frozen before historical grades and independent Luna/Sol/Astra judgments
were opened on the previously unused 26 AN calibration works (98 criteria).
Against historical instructor A/B, v8 matched 50/98 and 54/98, candidate
v9 matched 55/98 and 54/98. Human A/B matched 64/98. Luna/Sol agreed 58/98;
Astra resolved 40 disputes, but the synthetic panel matched A/B on only
50/98 and 41/98. No 70% criterion result, no human gold, no production
promotion, no new split-v1 test reading or scoring. See
docs/quality_round2_blind_an26.md; the private round archive contains all
input/prediction/reviewer rows. 363 Python tests passed earlier in this stage.
No commit or push.

---

# Demo Day quality and release audit — 7 December 2026

On branch codex/demo-day-quality-audit, no commit or push. Checked the team
handoff against the mandatory Demo Day blocks and repository requirements.
Added docs/demo_day_quality_decision_20261207.md and clarified the README's
current-v8 status. Fixed a clean-checkout health test that assumed the model
registry always existed. Exact CPython 3.12.0 on Linux: 363 Python tests and
18 Node tests pass; local-ml-v8 package starts with /health model_ready=true.
No closed-test scoring, new model fitting, LLM generation or human audit occurred.
Created a local review candidate containing source, trusted v8 pack, 107 frozen
synthetic test inputs/targets and existing results. It is not the final required
GitHub Download ZIP. Demo PDF/video, real pilot users/feedback, external rerun
and human semantic adjudication remain open. Existing self-judge and cross-model
experiments did not justify promoting an LLM judge or training on silver labels.

---

# Team handoff packaging — 7 December 2026

User authorized current commit/push to main. New contextual DOCX delivered separately, not in Git. Built trusted LearnLoop-local-ml-v8.zip (5,660,364bytes); manifest updated, clean artifact-directory install/reinstall and synthetic inference passed. Default remainsv3; startup explicitly requires --model-id local-ml-v8. Source/aggregate reports are publishable; raw data/model weights/DBs/Word temporary locks excluded. See docs/handoff/START_HERE.md. Runtime reuse on this Mac is verified, a fresh teammate-machine install remains necessary. Both test registrations remain closed.

---

# Frozen v8 test follow-up complete — 75/107 = 70.1%

7 December 2026 (Moscow). User explicitly authorized one new registered test evaluation of the existing v8 artifact. configs/test_campaign_v8.json and docs/test_v8_protocol.md frozen before scoring; all107 predictions persisted before targets. Result75/107, full coverage107/107, criterion225/423=53.2%, median52.3ms/p9570.2ms. Threshold71/107 passed. All artifact/model-source hashes unchanged. Registration closed after completion; rerun under alternate directories refused before dataset access. No retraining, tuning, commits or push. Historical v3/v2 campaigns unchanged. Same previously evaluated test, not a fresh independent sample. Default/runtime pack unchanged; explicit v8 cabinet remains8013. See reports/evaluation/test-local-ml-v8/summary_ru.md. Earlier sections are historical.

---

# Quality follow-up complete — local-ml-v8 reaches 66.7% reused dev

7 December 2026 (Moscow). Full dev:76/114 bands,233/428 criterion scores,114/114 coverage. v6=69/114, v7=70/114; v8 chooses each criterion head using grouped AN-train CV only, fitted on AN318 plus screened auxiliary1827 where applicable. Protocol/choices frozen before v8 dev. Repeat-fit reproduces114 predictions;4 authored probes, trusted reload, live API/double-click/draft checks and browser passed.362 Python tests passed (3 warnings). No frontend changes.

Registered local candidate `local-ml-v8`; isolated demo at127.0.0.1:8013 with synthetic QA DB. Default and old runtime pack remain v3; use explicit --model-id local-ml-v8. LLM/hybrid-primary unchanged. Test historical v3=65/107(60.7%) remains unchanged: no test exports/scoring. Raw prepared ledger read solely for shared auxiliary integrity/group screening, not held-out model training/scoring. Reused dev is not independent quality proof; human gold remains unavailable. Conditional v9 not run. No commits/push. See docs/quality_counts_followup.md and reports/local_ml_v8/verification.json.

---

# Quality investigation complete — no model promotion

No test inputs/labels/scoring, commits or push. Round4 Qwen3.5 direct and cross-model judge each9/12 on reused screening; direct selected for latency. Separate24-work dev confirmation: old Qwen2.5 10/24, new Qwen3.5 6/24; both complete, zero nonverbatim quotes, candidate corrected0/spoiled4. Old train-calibration failed a synthetic control. Structural-v5 selected ordinal HGB by grouped train CV203/318; dev66/114=57.9%, below v2, not promoted.

A separately registered single follow-up (train-calibration-round5) passed3 controls and screening8/12. On14 additionally reserved dev groups: calibrated Qwen3.5 9/14=64.3%, old Qwen2.5 6/14=42.9%, paired4 gains/1 loss, full coverage, zero quote errors. Gate required10/14: not met. Exact criterion accuracy21/49 vs18/49; evidence criterion regressed. No automatic promotion or further search. This remains development, not new held-out test evidence. Product config unchanged.

Historical consensus audit:16/50 AN calibration pairs agree on every score, no student IDs,0 new human gold reviewers. No pseudo-label training.349 Python+18 Node tests passed; doctor/local-ML and live HTTP cabinet/Director/storage/static modules ready. All127 new LLM outputs and frozen sources verified by hash. Previous UI/restart audit remains applicable; frontend not changed in this cycle. See docs/quality_round4_status.md and reports/quality_round4/verification.json. Head19ca87b retained on codex/audit-judge-dev. Final HW6 presentation/video/package and human audits remain.

---

# Local update, full regression audit and dev self-judge — 2026-12-06

Updated checkout to main `19ca87b`; local branch `codex/audit-judge-dev`. No commits/push. Installed the existing trusted v3 runtime pack, refreshed VS Code. Current isolated QA demo: 127.0.0.1:8012 (synthetic records).

- 339 Python + 18 Node tests passed. Real browser: local ML, Qwen, quote highlighting, edit/draft/finalize/history/Director; 390/768 px checked. Separate real HTTP process-restart check preserved text/scores/feedback, rejected stale writes, deduplicated runs/finalization, and allowed manual completion after provider failure.
- Fixed completed test registration reuse via new report directories, and refused dev evaluation with the v3 train+dev refit. Regression tests and actual v3 metadata check passed. No test inputs/labels read or scoring run in this audit; existing test report remains v3 65/107 (60.7%).
- Gold/silver/self-judge trial on the same 12 already-seen dev works: direct 7/12; second pass context 12288 1/12 (7 context refusals); preregistered context 16384 extension 6/12. Extension corrected 0 categories and spoiled 1; full coverage 11/12; 0 nonverbatim quote errors. Not promoted. Two-stage median 72.5 seconds vs 37.0 direct. All failures and raw outputs retained privately; 29 generation requests in total.
- Blank blind R1/R2 grading package created (0 human reviewers). No pseudo-label training, new weights or production prompt/model replacement. Economics and simulation reproduced byte-for-byte; no actual users or measured savings.
- P11 slides/video/rehearsal and P12 final delivery remain, as do human semantic audit and real UX evidence. Updated stale README/handoff/requirements statuses; earlier DOCX handoff remains historical.

Details and limitations: [audit_20261206.md](audit_20261206.md); machine-readable checks: `reports/audit_20261206/verification.json`; experimental results: `reports/judge_dev_v1/results.json`, `reports/judge_context_v1/results.json`.

---

# P9: simulated pilot, UX protocol and semantic-audit protocol — 2026-12-06

The team chose simulation (no real instructors available). Registered before the first run:
docs/pilot_simulation_protocol.md + configs/pilot_simulation_v1.json (SHA-256 enforced in
`learnloop.simulation`). `python -m learnloop simulate-pilot` → reports/pilot_simulation_v1/
(simulated_results.json, SIMULATED_summary.md). Seed 1729, 2,000 replications.

- Design: 6 simulated instructors × 100 essays, within-instructor crossover vs manual baseline;
  model behaviour read from measured reports (local ML test criterion accuracy 50.4%, 0 failures;
  LLM seen-dev 50.0%, 1/24 needs review); review-time components are assumptions.
- SIMULATED result (local ML inputs): 6.0 min saved/essay [90%: 5.0–7.3] = 67% of the 9-min
  target; teacher corrects ~50% of criteria. Sensitivity: 9.0 min if the base is 6 min with
  1-min corrections; about −0.8 min if the base is 12 min with 3-min corrections → driven
  by assumptions; not evidence of time saved.
- Not simulated on purpose: ratings/testimonials, turnaround/completion, anchoring.
- Real UX protocol + empty forms: docs/ux/ (0 participants). Semantic audit protocol:
  docs/semantic_audit_protocol.md (0 reviewers; existing form/API reused).
- Registry now 35 rows: pilot.* = simulated, ux.rating = pending. Tests: 334 Python.

---

# P10: economics model and shared numbers registry — 2026-12-06

`python -m learnloop economics` recomputes everything from `configs/economics_v1.json`
(each input tagged source_fact / pitch_estimate / official_price / assumption / target) and
committed reports (measured tokens, attempts, latency, quality). Outputs: reports/economics/
(summary.md, scenarios.csv, economics.json, numbers_registry.md/.csv). No totals typed by hand.

- Base (human review + local Qwen LLM + ML, 25k/month): see `cost.run_base` in the registry;
  labour (maintenance + quality checks) dominates; model fee is negligible at measured tokens.
- Pitch formula reproduced exactly ($0.23–0.51/essay from pitch inputs).
- Scenarios: no AI, local ML, local LLM hybrid, hosted Claude Haiku/Sonnet 5.5 **price** scenarios
  (official list prices retrieved 2026-12-06; quality not measured), ×3 volume, ×2 external
  prices, minutes-saved sensitivity 0/2/5/9. Local Qwen fee stays null (not zero).
- Registry: 32 rows with numerator/denominator, provenance and limitations; test numbers come
  from the test campaign record; LLM 15/24 is marked seen-dev, not test; semantic audit, measured
  review time and the simulated pilot are explicitly pending.
- Not measured: review time, turnaround/completion, hosted-model quality. Hardware/hosting
  figures are assumptions. Local pitch PDF hash differs from sources.md (noted in docs/economics.md).
- Tests: 326 Python (+10 economics). Docs: docs/economics.md.

---

# P3: cabinet UI, recovery and live integration — 2026-12-06

Real-browser pass (Claude desktop browser pane, Chromium 152) on a separate synthetic
fixture DB and on the real app (`learnloop demo`, separate QA DB). Fourteen defects were
found and fixed in the frontend only; API paths, bodies and domain semantics are unchanged.

- Fixed: `<main>` centred thousands of px down with a long catalog; no request deadline
  (now 20 s, writes report an unknown outcome); lost save response looked like a conflict
  (accepted only for exact next revision + content); polling stopped after one error (now
  back-off, never blind); `?review=`/`?run=`-only links; silent unanswered start after
  reload; overlapping quotes split into pieces; unexplained interrupted runs; confirmation
  cleared before a finalize retry; misleading status when sessionStorage fails; off-screen
  errors; lost focus; mobile open below the catalog; minor 390/768 layout issues.
- Verified in the browser: catalog/search/pagination (65 works), triple-click → one run,
  quotes (emoji ZWJ, Cyrillic, newline, quote marks, repeated, overlapping), rejected
  fabricated quote with valid parts and no aggregate, typing during polling, reload during
  a run, two-tab stale conflict, storage full, lost save/finalize/start responses without
  duplicates, server stop and kill -9 mid-run with in-page recovery, manual path after a
  provider error, keyboard/focus, WCAG AA contrast (188 elements, 0 failures), actual
  viewports 390, 768 and desktop.
- Real app: local-ml-v3 succeeded with no rationale/evidence; LLM with the real config
  failed honestly (`connection_refused`, effective manual, fee unknown); hybrid fell back
  to local ML; a human decision with a correction reason persisted. Same-origin only.
- **Live LLM smoke NOT performed**: Ollama/Qwen is not installed here; no weights downloaded.
- Not verified: native `<select>` typeahead via automation; the confirm() dialog of
  "load server revision" (button shown; covered by the earlier cabinet QA).
- Tests: 316 Python + 18 Node. QA fixture server gained quotes/hard scenarios, bulk seeding
  and a one-shot lost-response switch (QA only, never imported by `create_app`).

Report: reports/teacher_cabinet/p3_verification.json. Docs: docs/teacher_cabinet.md.

---

# Final test campaign v1 done (local ML) — 2026-12-06

The user explicitly authorized one test run of v2 and v3 with v3 as primary. Registered
before any test read in configs/test_campaign_v1.json (model metadata/model hashes, N 107,
threshold 66% = 71); the registration hash is committed in code and is the only door to
test (`load_registration`; `split --restore-exports test --test-registration`).

- Test exports restored and hash-verified against freeze.json; dry-runs passed.
- **local-ml-v3 (primary): 65/107 = 60.7%** (Wilson 95% 51.3–69.5%); local-ml-v2
  (secondary): 67/107 = 62.6%; V/N 107/107; gate not achieved. Paired: 58 both, 7 only
  v3, 9 only v2, McNemar p = 0.80 — no difference. v3 stays primary as registered.
- Reruns refused. Test closed for tuning; LLM/hybrid not evaluated on test.
- Default model is now local-ml-v3. Team pack `dist/LearnLoop-local-ml-v3.zip` contains v3
  only (4.7 MB); manifest accepts it and the original v1 pack. v2 artifact kept locally.
- Embedding environment, encoder and text copies deleted (user request). 315 tests passed.

Summary: reports/evaluation/test-campaign-v1/summary.md (+ record.json).

---

# Embedding experiment (baseline-policy-4) — no gain, stopped — 2026-12-06

User approved downloading sentence-transformers + torch (isolated, git-ignored
`data/local/embeddings/venv`, 1.1 GB) and one encoder, BAAI/bge-small-en-v1.5 rev 5c38ec7,
weights SHA-256 3c9f3166…, 133 MB. Protocol docs/training_protocol_v4.md hashed before any
embedding. Encoded only AN train+dev + screened auxiliary texts (2,259; no truncation).

- Same grouped CV over 432 as policy-3; reference reproduced 261/432 exactly.
- Embeddings alone 236/432 (α=1) and 205/432 (α=10); TF-IDF‖embedding 262/432 (+1);
  means 246 and 234. Bar +10 not met → stopped; nothing promoted or integrated.
- Product `.venv`, requirements and models v1–v3 unchanged. 313 Python tests passed.
- Conclusion: local text-only models plateau near 60–61% CV here. Report: reports/local_ml_v4.

---

# Local ML refinement round: local-ml-v3 (baseline-policy-3) — 2026-12-06

User asked for a further attempt toward 70% with honest downsides. Pre-registered
docs/training_protocol_v3.md + configs/baseline-v3.toml (hashes enforced in code).
Because dev was already used twice, all 9 candidates were estimated by grouped 5-fold CV
over AN train+dev (432) with the same screened auxiliary works. No test/challenge reads.

- Results 255–264/432 (59.0–61.1%); best `r5_char25` +3 over the v2 recipe (bar 10) →
  v2 recipe kept. TF-IDF tuning, weighting and a Ridge/LogReg mean are within noise.
- `local-ml-v3` = v2 recipe refitted on AN train+dev + 1,827 auxiliary works; CV estimate
  261/432 = 60.4%; no dev score (dev is training data). v2 remains the default; v1–v3 kept.
- `dist/LearnLoop-local-ml-v3.zip` (v1+v2+v3, 10.3 MB, deterministic) added to the manifest;
  fresh install and upgrade over the v2 pack verified. 311 Python tests passed.
- 70% was not reached. Next real levers need sentence embeddings (downloads/heavy deps,
  not approved) or the LLM path on a machine with Ollama. Report: reports/local_ml_v3.

---

# Local ML improved and promoted: local-ml-v2 (bounded P6 experiment) — 2026-12-06

User asked to improve the model. One pre-registered experiment, baseline-policy-2
(docs/training_protocol_v2.md + configs/baseline-v2.toml, hashed before any fit).
No test/challenge reads, no seed search, no added candidates after results.

- Auxiliary training data: 1,827 validated main-candidate works of FN/MK/PL/PM/UX from
  the same archive (same six criteria), screened by the split-v1 connected components:
  none linked to AN dev/test/challenge; grouping reproduced frozen train group ids.
- 8 fixed candidates (word12 vs word12+char35 × LogReg C=4 vs Ridge α=1 rounded ×
  AN vs AN+aux) selected by grouped 5-fold CV on AN train only: v1 reference 176/318,
  winner `word12_char35-ridge-an_aux` 206/318 (64.8%); aux helped in all four pairs.
- One dev confirmation (pre-set bar 66/114): **67/114 = 58.8%** vs v1 61/114; MAE lower on
  all six criteria. Evaluator via GradingService reproduces 67/114
  (reports/evaluation/dev-local-ml-v2). 66% target still not reached; dev is not test.
- `local-ml-v2` artifact registered (selected.pkl 14 MB; ~15 ms/work) and is now the
  default (`DEFAULT_MODEL_ID`) for API, demo, doctor and evaluate; v1 stays loadable.
  Manifest now lists accepted packs; new deterministic `LearnLoop-local-ml-v2.zip`
  (v1+v2, 5.6 MB, in ignored dist/) installs cleanly over a v1 install.
- Train/dev exports restored with `split --restore-exports train dev` (hash-verified).
- 300 Python + 12 Node tests passed. Report: reports/local_ml_v2/report.md.
- Team action: distribute dist/LearnLoop-local-ml-v2.zip like the v1 pack. P7 decides
  on a train+dev refit before the single test campaign.

---

# Evaluator without test (P4) — 2026-12-06

Branch `codex/teammate-onboarding`. No test inputs/targets opened, no training, no
prompt/model change, no downloads, no push.

- `python -m learnloop evaluate --campaign --dataset dev|fixture --modes ... [--dry-run]
  [--resume] [--ids-file|--limit]`. `--dataset test` is refused before any read.
  Shared `GradingService`/validator/run store and shared `score_predictions`; dataset
  access only through `learnloop.data.evaluation_sets` (dev via the existing frozen
  readers). Spec frozen before generation; resume reuses original runs and refuses
  drift; targets read only after every outcome; reports never overwritten.
- Metrics per mode: C/N primary with failures in N, C/V, V/N, gate ceil(0.66·N),
  effective-mode breakdown, failure taxonomy, criterion accuracy/coverage/MAE,
  latency median/p95, attempts/retries/error codes, tokens, fee known/unknown,
  raw quote audit (zero-fabrication gate null when no quote exists).
- 282 Python tests (+9 evaluator, 1 replaced) passed. Synthetic fixture campaign
  `reports/evaluation/synthetic-v1-smoke`: real local ML; LLM/hybrid with Ollama
  absent → counted failures / explicit fallback. These are software checks only.
- Dev run done after the source archive arrived (SHA-256 matched the reference; `prepare`
  reproduced both committed data-quality reports byte-for-byte). New `split
  --restore-exports dev` rebuilt the split, matched every committed manifest and wrote
  only dev exports matching freeze.json; no test/challenge export was written or read.
- `reports/evaluation/dev-local-ml-v1`: local_ml on all 114 dev works via GradingService,
  C/N = 61/114 (53.5%), V/N 114/114, gate not achieved (76 needed); band and all six
  criterion counts identical to reports/baseline/local-ml-v1.json. Dev is not test.
  LLM/hybrid dev runs need Ollama + Qwen 7B (not on this machine). Next: P7 freeze.

Guide: docs/evaluation.md (Evaluator command).

---

# One-command local demo and runtime delivery (P2) — 2026-12-06

Branch `codex/teammate-onboarding`. No push, test access, training or model downloads.

- `python -m learnloop demo [--runtime-pack ZIP] [--port] [--db] [--open] [--check]`
  replaces the NOT IMPLEMENTED stub (`evaluate` still is). It installs the separately
  delivered pack only after the ZIP and every member match the committed manifest
  (now with per-file SHA-256), never overwrites a different file, merges a missing
  registry entry, loads the model via `load_trusted` and explains failures (missing,
  exact runtime mismatch with the uv 3.12.0 fix, integrity). Separate demo DB
  `data/local/demo/learnloop-demo.sqlite3`; the regular DB is refused; non-destructive
  migration; synthetic example added once. Port, storage, migration and Windows (fcntl)
  failures exit 2 with a clear message. 127.0.0.1, one worker.
- `doctor` reports `local_ml_model` status; stale "website not implemented" text removed.
  `/health` adds per-component `readiness`; `application_ready` stays false.
- Clean-copy run on this Mac following README: no pack → clear refusal; pack → 7 files,
  model verified; browser local_ml → draft → reload → server restart → finalize (Merit)
  → Director 1/1. Python 3.12.6 gives the exact-version message. Port-probe false
  positive after restart found and fixed (SO_REUSEADDR like uvicorn).
- 273 Python + 12 Node tests passed. Not verified: another person/computer, Linux,
  real LLM. Open for P12: how graders receive the model pack with the repo ZIP.

Docs: README Quick start, docs/demo.md, START_HERE. Report: reports/demo/verification.json.

---

# Director view and phantom legacy fix (P1) — 2026-12-06

Branch `codex/teammate-onboarding`. No commits/push, test access, training or downloads.

- `/director` page (English) renders `GET /api/analytics/summary`: counts, runs by
  requested vs effective mode/state, drafts/finalized, correction rate with numerator/
  denominator, finalized-without-primary, per-criterion corrections, review elapsed vs
  inference medians with n, known/unknown model fees. "No data" instead of 0 for empty
  denominators. No filters, labels, feedback or raw output. Instructor/Director nav on
  both pages is demo navigation. Same CSP as the cabinet; text-node rendering only.
- Fix: first run no longer mirrors its empty v5 draft into `review_sessions` as a
  phantom `legacy_drafts` session (`RunStore._draft`). Existing placeholder rows are kept
  and reported as `legacy_empty_placeholders`, not as legacy exclusions.
- Summary additions (additive, no schema change): `generated_at`,
  `finalized_without_primary`, `legacy_empty_placeholders`, fee `retry_attempts`,
  `attempts_without_accepted_result`, `attempt_error_codes`.
- 265 Python (+9) and 12 Node (+7) tests passed; 3 known warnings. Browser QA on a
  separate synthetic DB with the real local ML: empty DB, six mixed scenarios matched
  expected numbers, 390 px without horizontal overflow, keyboard order, server-down
  error. No real LLM run (Ollama absent here: real connection_refused → manual/fallback).
- Remaining: cabinet UI is still Russian while the Director view is English — team
  decision before Demo Day; 768 px and screen-reader checks not done.

Docs: docs/analytics.md. Report: reports/director/verification.json.

---

# Teammate onboarding (P0) — 2026-12-06

Branch `codex/teammate-onboarding` from main @ 7ff35e7. No commits/push, test access,
training, Ollama or LLM downloads. Synthetic QA data only.

- Second machine: macOS 15.7.4 arm64 (M2), 8 GiB RAM. System Python 3.12.6 fails the
  artifact's strict `runtime_versions` (python 3.12.0). Check was NOT weakened; an
  isolated CPython 3.12.0 (`uv python install 3.12.0 --no-bin`) backs `.venv`.
- Runtime pack SHA-256 matched the manifest; 7 safe relative files copied into the
  empty `artifacts/`. doctor ok, `load_trusted` selected+dummy verified.
- 256 Python + 5 Node tests passed (3 known warnings). Live cabinet on a separate QA
  DB: synthetic example → real local_ml suggestion → draft → reload → finalize →
  server restart; summary API confirmed persistence.
- Findings, unfixed: (1) every new run mirrors an empty v5 draft into
  `review_sessions` as `origin='legacy_drafts'`, so the summary reports phantom
  legacy exclusions on a fresh DB — fix before/with the Director UI (P1); (2) stale
  doctor text says the teacher website is not implemented; (3) `?review=` without
  `submission=` shows the landing page; (4) UI is Russian while Demo Day is English.
- Clean-machine gate is still open: the Python 3.12.0 step is not in START_HERE/README.

Report (Russian): docs/handoff/teammate_environment.md.

---

# Handoff publication prepared — 2026-12-06

Yana explicitly authorized publication of the current code and then specified `main`.
This supersedes earlier no-commit/push restrictions for this handoff only. Test scoring
remains unauthorized. Two detailed Russian DOCX documents and a teammate checklist
are in docs/handoff. A checksum-described ~1 MB trusted local model pack is delivered
separately, without datasets, DBs or large LLM weights. Full clean-machine release
is still pending; see START_HERE.md and runtime_model_manifest.json.

Approximate readiness: 80% technical MVP / 65% entire HW6 scope, a planning estimate
not an accuracy result or grade prediction. Teacher cabinet/backend implemented;
Director UI, portable release, final evaluation and business/demo materials remain.
Historical reports below describe earlier states and their then-current no-push scope.

---

# Project state — teacher cabinet implemented, 2026-12-06

- FastAPI root now serves the teacher cabinet and local static assets; same existing
  /api client/workflow, no new data loader or browser provider calls. No frontend build.
- Catalog/search/pagination, assignment/rubric, analysis/polling with honest modes,
  primary vs independent/partial suggestions, exact repeated-quote highlights using
  code-point offsets, own scores/feedback/reasons, draft save and confirmed finalization.
- Human form stays intact during polling. Stable operation keys prevent duplicate
  calls; stale-tab conflict keeps inputs and requires explicit server-version reload.
  Tab-local recovery copies complement durable SQLite drafts. Finalized form is read-only.
- History exposes original runs and immutable teacher revisions separately. Archive
  references are never fetched by this UI. Text-only DOM rendering and root/static CSP.
- 256 Python tests + 5 Node tests passed. Browser verified save/reload, quotes with emoji,
  HTML-like text remaining literal, two-tab conflict, finalization/history, failed LLM
  manual path and partial validated results. Real trusted ML worked on an authored
  synthetic example. LLM UI cases used controlled fixtures, not live model evaluation.
- Actual 1067px browser layout inspected; mobile override was ineffective, so 390px
  visual QA is unverified. Responsive CSS is present. Director visual dashboard pending.
- No held-out test data/labels, training, prompt/weights changes, commits or push.
  QA used a separate synthetic database; production default DB was not modified by QA.

Guide: docs/teacher_cabinet.md. Report: reports/teacher_cabinet/verification.json.
Restart the API and open http://127.0.0.1:8000/ (127.0.0.1, one worker).
Next scope: visual director analytics, then planned final demo/release work.

---

# Historical state — SQLite workflow implemented, 2026-12-06

- Schema 6 migration uses a private consistent backup, process lock and one SQLite
  transaction for DDL/backfill/version/integrity checks. Failed migration rolls back;
  legacy user records/raw audits remain, newer unknown schema versions are rejected.
- Catalog, assignment/rubric snapshots, inference_runs view over canonical run store,
  normalized criterion suggestions/exact spans, review sessions/revisions and events.
  Legacy attribution is explicitly unknown; native sessions require a concrete run.
- `/api` supports catalog/detail, analysis/status, draft, finalize, histories and summary.
  Strict scores, full applicable criteria, nonblank human-confirmed feedback, reasons
  for changed primary scores; manual completion works after LLM failure. Optimistic
  revision and transactional idempotency prevent stale overwrite/duplicate decisions.
- Separate optional archive-reference SQLite store; labels absent from model/runtime
  projections and blocked before native finalization, regardless of navigation role.
  No actual archive labels imported/read in this stage; synthetic reference fixtures only.
- Summary reports actual mode/state counts, correction denominators, elapsed review
  time including pauses, and known/unknown provider fees. No accuracy/savings claims.
- Immutable schemas 1.0.0/1.1.0 verified; 1.2.0 workflow write schemas added.
  Tested frontend API client provided; teacher/director visual pages remain pending.
- 255 Python tests + 2 Node client tests passed. Real HTTP process-restart smoke with
  authored synthetic input and DisabledProvider passed draft persistence, stale/unknown
  IDs, duplicate run/finalize and manual completion. This is not a user/quality study.
- No held-out test data access, training, prompt/model changes, downloads, commits or
  push. Default user DB not opened for migration by the isolated live probe. Existing
  API must restart to load this code/migration. Localhost/one worker only; no auth.

Details: docs/storage_api.md. Reports: reports/storage_v6/live_workflow.json and
verification.json. Next integration: teacher UI using web/static/api.mjs.

---

# Historical state — unified GradingService implemented, 2026-12-06

Implemented /v1/runs for local_ml, llm and hybrid. GradingService delegates persistent
orchestration to RunCoordinator/RunStore while reusing the existing local model,
ProviderRunner (two attempts maximum), public input contract and shared validator.
Active Qwen2.5-7B/v6 configuration, model weights, training and data splits unchanged.
No test access/scoring, commits, push, extra downloads or student delivery.

- Contracts 1.0.0 verified byte-identical. New 1.1.0 run envelope and draft schemas
  exported; strict mode/result consistency. Primary is always a full validated
  component; requested/effective run modes are separate from intrinsic component modes.
- local_ml never initializes/requires LLM configuration. llm failures become manual.
  Hybrid retains valid LLM as primary, ML as independent comparison; explicit
  local_ml_fallback with warning if LLM incomplete, manual/no primary if neither full.
- Disagreement policy v1 is an engineering assumption before test: any criterion
  delta >=2 or different complete bands. Partial comparisons use only independently
  valid shared criteria; never majority voting, confidence or proof of error.
- A rejected raw response stays rejected. Its good criteria can be displayed as
  separate valid_parts using the SAME per-criterion validator; no partial aggregate
  and no pruning a bad quote to accept that criterion. Raw attempts remain in SQLite.
- SQLite v5 migration adds immutable run snapshots, component results, state events,
  versioned drafts and parent links for validation attempts. Input/draft saved before
  provider execution. request_id is persistent idempotency; explicit rerun uses a
  new request_id and run_id on the same review. Human decisions remain separate.
- States queued/running/succeeded/needs_manual_review/failed; bounded single-process
  execution and overall timeout. Late results cannot rewrite a terminal run or human
  decisions. Restart recovers interrupted work without provider replay.
- API adds run polling/snapshot/events/history, draft GET/PUT, and evaluation export
  retaining failures and both modes. Synchronous /v1/grade and /v1/grade/llm use the
  same coordinator; /grade remains deprecated model-only compatibility.
- 233 fixture tests passed (3 known warnings), including all requested failure/race/
  persistence/mode scenarios. Real loopback hybrid on one old reserved dev demo passed:
  both methods produced full results, structure differed by 2, state needs_manual_review,
  effective_mode=hybrid, LLM primary. Duplicate POST returned one run, one LLM attempt;
  work/draft/events/export survived, no human decision created. Temporary API stopped.
- Teacher web UI and director dashboards remain pending. The service is localhost-only,
  one process/one operator; no production auth/distributed queue guarantees.

Documentation: docs/grading_service.md; example: examples/runs/local_ml.json.
Reports: reports/grading_service/live_integration.json and verification.json.
An existing Uvicorn process must restart to load these routes/migration. Default:
python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1

---

# Historical state — bounded dev round 3 completed without promotion, 2026-12-06

Active provider remains S: pinned Qwen2.5-7B Q4_K_M / v6 / system_instructions_v2 /
source_observation_first_v4. No changes to active config, labels, grading formula,
public contracts, local ML, dependencies or model weights. No test access/commits/push.

- Diagnosed all nine remaining category mismatches in the known 24 dev works.
  Main issues: missed figures/paragraph roles, cross-criterion impressions, excessive
  low scores, overgrading reasoning and an unjustified evidence abstention. Potential
  reference issues are assistant notes for human audit, not corrected labels.
- Frozen T/U candidates before generation. T adds source_layout_v3 and local-feature
  rubric order with context 16384; U adds longer v7. T passed 3/3 controls; U failed
  weak and missing-source controls and never advanced to dev evaluation.
- Same 24 known works: S 15/24 (62.5%), T 8/24 (33.3%); full grades 23/24 versus
  24/24; criterion matches 48/96 versus 33/96. T fixed two categories and regressed
  nine. No candidate meets >=16/24 gate. Active S retained; no 66% achievement.
- Reserved 24 fresh group-disjoint dev inputs before generation; no predictions or
  evaluation on them because selection failed. Previously used confirmation works
  are now explicitly tuning data; old reports/predictions remain unchanged.
- 30 real provider requests, no retries, 156 raw evidence strings audited, zero
  nonverbatim/empty quotes, no unparseable answers. Provenance is not semantic truth.
- 205 fixture tests passed (3 known warnings); fixed-denominator and incomplete-
  comparison target-read guards added. Common backend runner/validator/storage used
  live; HTTP API was not independently repeated this round (config unchanged).
- Historical incumbent sources/config preserved at artifacts/llm_quality_v3/
  pre_experiment_sources. Runtime code and experiment inputs/prompts/configs hashed.
  v7 and source_layout_v3 are experimental, not active. No requirement to restart API
  for a promoted model: no promotion occurred. Teacher review remains mandatory.

Reports: reports/llm_quality_v3/final_report.md, diagnosis.md/.json,
paired_error_analysis.json, tuning_metrics.json, quote_provenance_audit.json,
selection.json, verification.json. Protocol: docs/llm_quality_v3_protocol.md.
Next unperformed option: human-reviewed train-only rubric exemplars under a separate
protocol, then frozen fresh-dev comparison. No assumption that this will reach 66%.

---

# Historical state — dev quality improvement confirmed, 2026-12-06

Active optional LLM: Qwen2.5-7B Q4_K_M, prompt v6, system_instructions_v2,
source_observation_first_v4, condition S. Same weights/seed/temperature/context/output/
timeout; no test, target edits, retraining, downloads, commits or push.

- Root cause diagnosis: original 12 had 2 accepted matches, 2 further raw matches
  rejected for quotes, 4 score-only and 4 combined errors. 23/34 quote errors were
  comma prefixes; rubric inputs/levels match targets structurally. Semantic scoring
  errors and a suspected reference-label inconsistency are documented, not relabelled.
- Q quote selection alone: 4/12 matches, 12/12 full grades. R detailed v5: 4/12,
  but failed missing-source control. One declared extension S emits brief observation/
  evidence before score and prioritizes assessability: 8/12 matches, all controls pass.
- Selected S frozen before a preselected 12-work, group-disjoint dev confirmation:
  G 3/12 → S 7/12 matches (58.3%); full grades 7/12 → 11/12; quote errors 27 → 0.
  One S criterion abstained and its work stays in the all-work denominator. No tuning
  after confirmation. The 66% target is NOT met on this additional sample.
- All raw S quote strings on both dev sets are exact source choices; this constrains
  provenance, not semantic truth. Semantic errors remain. Four assistant diagnostic
  notes are not a completed human SemanticAudit. Rationale language remains unreliable.
- Common contracts/validator/grade function unchanged. Native catalog caps fail
  explicitly without truncation. Wire hash records generation field order for v4.
  Old provider sources preserved in artifacts/llm_quality_v2/pre_s_sources.
- 199 full fixture tests passed (3 known warnings); 54 relevant tests after promotion.
  Public schemas exported unchanged. Live HTTP API passed on the first reserved dev
  work with v6; stored input/result/manual-review flag verified. Own temporary API stopped.
- local_ml remains separate on /v1/grade; frontend/hybrid pending. Existing API
  processes must restart to load the new config. Prior config saved in
  configs/provider-before-quality-v2.toml. No fallback or automatic student feedback.

Reports: reports/llm_quality_v2/final_report.md, diagnosis.json, tuning_metrics.json,
confirmation_metrics.json, quote_provenance_audit.json, semantic_diagnostics.json,
promotion.json, verification.json, api_integration.json. Frozen protocols in docs/
llm_quality_v2_protocol.md and llm_quality_v2_extension.md. Earlier sections are historical.

---

# Historical state — Qwen2.5‑7B compared and connected, 2026-12-06

User explicitly authorized the single additional 7B download and adoption if better.
Qwen2.5‑7B‑Instruct Q4_K_M downloaded (~4.7 GB), weights hash verified, model/template/
server pinned. Old 1.5B retained; no other models, training, test access, commits/push.

- Active optional LLM config: condition G, v4 L1/L2, system_instructions_v2,
  scored_or_abstained_v2. Public schemas/common validators remain unchanged.
  Native grammar now mirrors the existing scored-with-evidence/abstain rules.
- Matched three-dev comparison G/H: 7B 2/3 archive band matches, 1.5B 0/3 with the
  same prompts/schema. Both produced two full grades; only 7B passed the weak control.
  All three synthetic controls passed for G; H was not advanced to additional works.
- Extended fixed sample: **6/12 full grades, 2/12 band matches (16.7%)**, six quote
  rejections, 34 raw quote errors/19 attempts; median accepted latency 25.9 s.
  Candidate/config and all 12 predictions frozen before separate dev-target reading.
  No post-label tuning. No 66%/zero-fabrication/production-readiness claim.
- Real HTTP API with selected active config returned 1/1/1/1/1 and Not yet for the
  first reserved dev work; GET confirmed persisted input/result and manual review.
  Repeated integration result is not added to accuracy denominators. Temporary API stopped.
- 187 fixture tests passed; after config promotion 42 relevant tests passed again.
  Public schema export unchanged. Model fees null; no peak-RAM or semantic audit claim.
- local_ml remains separate on /v1/grade, not retrained; /v1/grade/llm uses 7B.
  Existing API processes need restart to read the new config. Teacher UI/hybrid pending.

Current report: reports/llm_abstention_v1/final_findings.md, dev_metrics.json,
api_integration.json, resources_after.json and promotion.json. The interim files
and sections below are historical; their pending-approval status is superseded.

---

# Historical state — abstention investigation, model comparison awaiting approval

2026-12-06: user requested diagnosis and a fix without test/commits/push. Current
stage uses only verified dev inputs and synthetic controls, not train/test or dev
targets. Active provider remains 1.5B/v2 until a candidate passes quality controls.

- Frozen protocols and a label-blind 12-dev manifest are in docs/llm_abstention_protocol.md
  and reports/llm_abstention_v1. A/B/C on the original three demos all abstained on all
  12 criteria. v3 clarifies low quality versus missing information; moving its L2 to
  system did not fix the issue. Original prompts/manifests remain unchanged.
- Explicitly documented extension D uses shorter v4 instructions. Two of three dev
  works yielded full grades, but all eight accepted scores were 3. The weak synthetic
  control failed (2/3/3); strong (3/4/4) and unavailable-material controls passed.
  D is not adopted. Raw failures and quote errors remain in the private SQLite audit.
- Two separate diagnostics show the same model can copy the source exactly and emit
  score integers with the original nullable schema. Those are not accepted grading
  results (the minimal grading response omitted criteria), nor quality measurements.
- Prompt assembly now has a versioned choice (legacy JSON instructions / system L2),
  included in provider metadata and prompt identity. Public schemas and the shared
  validator are unchanged. Shared load_dev_inputs/dev_grading_input replaces duplicate
  smoke loading and reads no targets/train/test. Offline tests cover both assemblies,
  exact data preservation, historical prompt hashes and dev checksum enforcement.
- Full suite: 185 passed, same three known warnings; public schemas verified unchanged.
- One justified larger comparison is prepared (Qwen2.5-7B Q4_K_M, Apache-2.0, ~4.7GB).
  Rechecked 16 GiB RAM / ~10 GB free disk. Auto-review rejected download because the
  previous user constraint specified one small model. Explicit approval requested
  asynchronously; no new model weights downloaded, no E/F inference run.
- Pending work after approval: download only that model, pin it separately, freeze
  E/F config/protocol hashes, run the same demos and controls, then remaining nine
  preselected dev inputs only if controls pass. Evaluate dev labels separately only
  after choosing/freezing a passing configuration. No test access or model claims.

Current findings: reports/llm_abstention_v1/findings.md and interim_findings.json.
No model/config promoted, no validator weakened, no grade substitution, no commits/push.

---

# Historical state — L1/L2, local Ollama installation and real smoke

Current stage: 2026-12-06 (Europe/Moscow). User explicitly authorized authoring L1/L2,
installing Ollama, downloading the selected single model and performing real dev smoke.
No commits/push, training, labels/test access or test scoring. Notes below are historical.

## Completed in this stage

- Authored learnloop-rubric-v1 from adopted requirements and supplied project summary.
  Preserved its exact L1.txt/L2.txt and manifest. One announced revision, v2, separates
  rubric descriptions from observations and prohibits putting explanations in quotes.
  Active config points to prompts/llm/learnloop-rubric-v2/{L1,L2}.txt with exact hashes.
  No labelled examples, ML scores or archived feedback in either version.
- Checked memory/disk/model inventory before downloads. Downloaded the official
  Ollama 0.40.21 macOS runtime; verified GitHub-published archive SHA-256. Installed
  in ignored artifacts/ollama/runtime/0.40.21 with no global PATH/login-startup change.
  scripts/ollama_local.py provides CLI/serve, fixes localhost, model storage, one
  parallel inference and OLLAMA_NO_CLOUD=1. Metal detects Apple M1 Pro.
- Downloaded ONLY qwen2.5:1.5b-instruct-q4_K_M (986,061,892 bytes per local metadata),
  Apache-2.0. Full model manifest digest, file-verified weights hash, quantization,
  chat template/hash and server version are pinned and recorded in ollama_install.json.
- Enabled provider=ollama. Context budget 12,288 fixed before the first live run,
  because full instructions + five-criterion dev input exceeded the former conservative
  estimate. No truncation. Temperature 0, seed 1729, output 1024, timeout 90 unchanged.
- Real native Ollama calls and common validation/SQLite audit completed. Smoke keeps
  every run in reports/ollama_smoke_history, records attempts and supports only the
  three pre-reserved dev indexes. No successful-example search or silent replay.
- Real Uvicorn GET probe: health/provider/review routes work, needs_review and manual
  access preserved, raw response not exposed. Temporary probe backend stopped.
  Correct startup command uses learnloop.api:create_app --factory (there is no app
  attribute). Project-local Ollama daemon remains running; no loaded model kept alive.

## Observed results and limits — do not call this successful grading

Four requests / five generation attempts, all retained in private SQLite:

| Prompt | Fixed dev work(s) | Result |
|---|---|---|
| v1 | First reserved work | Both attempts rejected; respectively 4 and 6 quote_not_in_essay issues |
| v2 | Same first work | Valid abstention on all 5 criteria; no grade/quotes; 6.43 seconds |
| v2 | Remaining reserved work 2 | Valid abstention on all 4 criteria; no grade/quotes; 5.10 seconds |
| v2 | Remaining reserved work 3 | Valid abstention on all 3 criteria; no grade/quotes; 3.72 seconds |

Useful graded results for v2: **0/3**, with 12/12 criteria abstained. This is a working
transport/validation/manual path, not usable model grading or an accuracy estimate.
Zero accepted quotes is not evidence that citation quality is good. v1 fabricated
quotes remain visible in the report. Explanations were English despite requested
Russian; instruction following and excessive abstention remain unresolved. No human
semantic audit, >=66% result, measured model fee or peak-RAM claim. Cost stays null.

Tests: 182 passed (including prompt assembly/hash preservation); three known warnings.
Public JSON Schema 1.0.0 unchanged. Reports: ollama_install.json, ollama_live_session.json,
ollama_smoke.json/history, ollama_api_probe.json, live_setup_check.json.

## Next steps

Use the existing local_ml route for actual score suggestions. Before claiming useful
LLM grading, separately study abstention vs low-score handling and instruction following
on dev, then freeze prompts/config before any final test. No larger model or extra
prompt search was performed here. UI/hybrid and accuracy evaluation remain future work.
Start Ollama after reboot with python scripts/ollama_local.py serve. Commands and
the observed limitations are documented in docs/providers.md and README.md.

---

# Historical state — after optional provider integration

Current stage: 2026-12-06 (Europe/Moscow). No commits/push, training, test scoring
or test-data access. Previous contracts, split manifests and local model were not
regenerated. The sections below this provider update are historical stage records.

## Provider stage completed

- GradingProvider / ProviderResponse, DisabledProvider and native Ollama adapter.
  Server-owned TOML defaults to disabled; no installation, pull or API key. Model
  input is prompt/rubric/original text only; no IDs, labels, feedback or ML outputs.
- Native schema-constrained chat (stream=false), then shared Pydantic/contextual
  validation. Source-reviewed server version 0.40.21; unknown versions fail closed
  pending review, especially because no-truncation flags must actually be supported.
- Full model digest pin, optional weights hash, quantization, server version, chat
  template/hash and per-attempt prompt hashes/settings. Before/after tag checks.
- One retry coordinator, maximum two attempts across transport and validation.
  Every attempt saves raw, wire, issues, usage and metadata in private SQLite v4.
  Unknown usage/cost stays null; prior fabricated quotes remain in the audit even
  after a valid retry. Accepted latency/usage cover all attempts.
- POST /v1/grade/llm, GET /v1/provider-status; existing local_ml route unchanged.
  Failures preserve the review and enable teacher decisions; v1 review returns a
  sanitized explanation. No automatic fallback, frontend-to-Ollama call or hybrid.
- provider-doctor (read-only resources/list), provider-pin (immutable local metadata),
  scripts/smoke_ollama.py (explicit real-provider dev-only smoke), installation and
  operating instructions in docs/providers.md. llama.cpp deliberately deferred.

## Provider checks actually run

- Editable install --no-deps --no-build-isolation: passed in project Python 3.12.
  HTTPX 0.29.0 moved to runtime pins; installed dependencies satisfy pip check.
- Full pytest: **181 passed**, three existing warnings; includes **36 adapter/API
  fixture tests** without server/weights. These are not LLM quality measurements.
- export-schemas: verified 1.0.0 unchanged.
- provider-doctor: 16 GiB physical RAM; ~10.9 GiB disk free; pressure indicator 46%
  on the recorded check. CLI/app/default model folder absent; local server refused
  connection. Server model inventory therefore unknown, not a fabricated empty list.
- Real smoke command executed, result **skipped** (exit 2): provider disabled,
  connection refused, model not pinned, prompts missing. No generation/data loading
  or downloads occurred. reports/ollama_smoke.json distinguishes this from passed.
- Reports: reports/provider_check.json and reports/provider_environment.json.

## Outstanding before real LLM smoke

The requested L1/L2 sections were absent from the message and repository; exact text
has been requested. No production prompt was invented. Supply approved L1/L2 and
version, install a supported Ollama server, recheck resources, download only the
proposed Qwen2.5-1.5B-Instruct Q4_K_M, inspect/pin real metadata, enable Ollama and run
the separate smoke command. Live speed, memory, final local weights hash and quality
are still unknown. No promise of ≥66%. Candidate/license/source links and exact steps
are in docs/providers.md. Teacher UI, hybrid, independent quality campaign and
semantic audit remain future stages.

---

# Historical state — after contracts v1.0.0

Current notes supersede historical stages below. No commits/push; branch remains
`codex/setup-vscode`, base `c1c1fc7`. No training, held-out data scoring/access or
human semantic-quality study in this stage. Existing model/splits are unchanged.

## Completed

- Public immutable GradingInput in `domain/contracts.py`: request/submission IDs,
  original text/hash, assignment/prompt, rubric version/hash and applicable criteria
  with four descriptors each. Legacy model-only input remains compatible with frozen
  exports and weights; explicit adapter excludes IDs/hashes/grading metadata.
- Strict CriterionSuggestion/ModelResponse and server-created OverallResult plus
  validation envelopes, usage/timestamps and SemanticAudit. Unknown fields, invalid
  scores, bools and provider offsets/overall grades are rejected.
- One common contextual validator in `domain/validation.py`, used through shared
  `validation_service.py` by CLI, v1 HTTP and legacy HTTP. Exact criterion membership,
  exact quotes in saved text, all overlapping/duplicate occurrences, Python code-point
  offsets, escaped segments for JS. No fuzzy repair or silent evidence deletion.
- Fabricated evidence rejects the entire raw response. Explicit abstention with null
  score/empty evidence is allowed and leaves the aggregate null. local_ml still
  returns no rationale/quotes and unavailable_in_local_ml; no fake explanations.
- JSON Schema 1.0.0 in `schemas/1.0.0/`, combined schema and hashes. Re-export verifies
  identical files and refuses silent changes within a version. Context checks remain
  mandatory beyond JSON Schema. `export-schemas` and `validate-response` CLI work.
- SQLite migration 1→2→3 preserves old review/decision rows. New canonical request,
  raw response, issues, accepted result and run metadata are separated. Failed runs
  retain usage/timing too. Raw responses are private/local and never returned in API
  or CLI validation output. Unexpected runtime failures do not echo secrets/tracebacks.
- `/v1/grade`, `/v1/validate`, `/v1/reviews/{id}`, `/v1/semantic-audits`. `/grade` stays
  deprecated compatibility; new UI must use v1. External validation is explicitly
  validation_only with external_unverified versions, not a live LLM call.
- Separate human audit form/schema/endpoint. Exact provenance is not evidence
  sufficiency; global-absence judgments need whole-essay review. No automatic human
  audit or fabricated semantic metric is claimed.

## Verification

- Full suite: **145 passed**, 3 known warnings (two dependency deprecations, one
  deliberate duplicate ZIP entry fixture).
- Re-export verifies unchanged schema bytes/checksums. Unit tests cover all requested
  score/membership/evidence/Unicode/abstention/overall-label errors and migration.
- CLI/HTTP validator results match except run IDs and independently measured timing.
  Raw JSON CR/LF preserved; invalid quote retained in raw with accepted_result=null.
- Real loopback HTTP smoke used the actual local-ml-v1 and authored synthetic input,
  exercised v1 grade, v1 validation/CLI equivalence, OpenAPI, persisted raw, and prior
  manual review/restart recovery. Temporary servers stopped; temporary DB removed.
  No existing user server replaced. Binding localhost required sandbox permission.

Evidence: [contracts_check.json](../reports/contracts_check.json),
[api_check.json](../reports/api_check.json). Policy and examples:
[contracts.md](contracts.md), [semantic_audit.md](semantic_audit.md),
`examples/contracts-v1/`. New modules: `domain/contracts.py`, `domain/validation.py`,
`domain/schemas.py`, `validation_service.py`; API/store/service/CLI adapters updated.

## Next

Implement the teacher UI against `/v1/grade` and the exported contract. Use safe
segments instead of JS slicing with Python offsets. Manual decision endpoint remains
`/reviews/{id}/decision`; final approval is human. No LLM adapter, live pilot or final
test campaign exists. Keep the 53.51% selection-dev result honest; test stays untouched.

## Historical state — after local API integration (superseded where noted above)


No commits or push. Branch `codex/setup-vscode`, base `c1c1fc7`. Current state
supersedes historical stage notes below. Frozen data, trained artifacts and selection
results were not changed. No training or test scoring was performed in this stage.

## Completed

- POST /grade accepts strict GradingInput (work, assignment, rubric), saves the
  original input, invokes the trusted local-ml-v1 artifact and returns applicable
  criterion scores and the shared-domain aggregate band. No IDs/targets/features
  are added, no LLM/quotes/probabilities or automatic final approval.
- Model loaded once at startup. Missing/corrupt/incompatible artifact leaves API
  available for manual review. Prediction validation checks applicable criteria.
  One bounded inference slot; 5-second timeout; late results discarded. Busy,
  timeout, unsupported criteria and prediction failure do not invent grades.
- POST /reviews/manual starts without a model. GET /reviews/{id} reads saved work.
  POST /reviews/{id}/decision accepts strict criterion scores, teacher feedback and
  expected_revision. Aggregate computed centrally. Decisions append to history;
  original suggestions/errors and prior decisions remain unchanged. Revision
  conflicts return 409 rather than overwriting unseen changes.
- SQLite schema v1, local ignored database, transactionally saved decisions. Restart
  recovers interrupted processing for manual review. Single process/operator only;
  no authentication, student delivery or production deployment added.
- Stable error codes and manual-review URLs; validation errors do not echo private
  input. Storage failures are explicit, not fake successful saves. Health separates
  model/storage availability from full product readiness. Interactive /docs enabled.

## Implementation and checks

Files: `api.py`, `grading_service.py`, `reviews.py`, CLI status wording, `.env.example`,
`tests/test_api.py`, updated health test, synthetic `examples/*.json`,
`scripts/smoke_api.py`, [API guide](api.md) and status/architecture documentation.

- Full pytest suite: 115 passed, 3 known warnings. Covers model errors, invalid/missing
  output, unsupported criteria, invalid input/scores, stale revisions, persistence,
  timeout/busy behavior, late-result isolation, unavailable DB and restart recovery.
- Real Uvicorn/HTTP with real local-ml-v1 and newly authored synthetic work: /grade
  200 (position 4, reasoning 3, evidence 2, Merit); manual decision 200; original
  proposal preserved; after process restart history identical. Missing model:
  /grade 503 with saved work, successful manual decision; direct manual creation 201.
  /docs 200. This is functionality verification, not a quality evaluation.
- Socket binding needed a sandbox exception for loopback only. Smoke servers were
  stopped and temporary DB removed. No existing user server was stopped/replaced.
  Full HTTP result: [api_check.json](../reports/api_check.json).

## Run and next stage

Activate `.venv`, restart the existing Uvicorn if needed:
`python -m uvicorn learnloop.api:create_app --factory --host 127.0.0.1 --port 8000 --workers 1`.
Open `/docs`. Default DB: `data/local/reviews.sqlite3`; optional exported
LEARNLOOP_DATABASE_PATH and LEARNLOOP_MODEL_ID. No automatic .env loading.

Teacher website, incomplete-draft autosave, director/event analytics and final demo
remain pending. application_ready stays false. Model remains 53.51% on selection dev,
below the 66% target; test quality unknown. Do not tune or score test. Do not retrain
implicitly while adding UI/API features. `evaluate` and `demo` remain placeholders.

## Historical state — after Prompt 04 (superseded where noted above)


Updated: 2026-12-05. No commits or push. Branch `codex/setup-vscode`, base `c1c1fc7`.
Current status supersedes historical notes below; preserve all existing local work.

## Prompt 04 completed

- Prespecified `configs/baseline.toml` and `docs/training_protocol.md` before model
  results: Dummy plus exactly three ordered TF-IDF/LogisticRegression candidates.
  Seed 1729, text-only features, one native numeric thread, train-only fitting.
- Canonical verified export reader opens only train/dev manifests, inputs, targets
  and freeze metadata. No test/challenge data or raw ledger is used in training.
- Six criterion models; each fitted only where its valid target exists. No zero
  imputation. Single-class criteria use logged Dummy fallback; missing models or
  empty vocabulary return unsupported_criterion and no aggregate band. No fallback
  or fitting warnings occurred on this real train set.
- Strict local prediction: only applicable scores, shared exact-mean grade function,
  manual review required, evidence=[] and unavailable_in_local_ml. No heuristic
  quotes, probability/confidence claims or target lookup. No model downloads.
- Selected global ML config by dev overall-band agreement, then pooled criterion
  accuracy and prespecified order: word (1,2), C=4. Dummy remains separate.
- Trusted local registry checks metadata/model hashes and runtime versions before
  deserialization. Artifact ID only; no web upload or arbitrary request path.
  Local artifacts are ignored, not published or bundled into a team release yet.

## Observed development results

| Attempt | Dev band matches | Agreement | Coverage |
|---|---:|---:|---:|
| Dummy most_frequent | 36 / 114 | 31.58% | 100% |
| Word (1,2), C=1 | 49 / 114 | 42.98% | 100% |
| Word (1,2), C=4, selected | 61 / 114 | 53.51% | 100% |
| Character (3,5), C=1 | 55 / 114 | 48.25% | 100% |

Below 66% pitch target; no extra candidates or threshold changes were tried. Dev
was used for selection, so these are not unbiased test or live-pilot estimates.
Per-criterion denominators/accuracy/MAE and all attempts are in the
[report](../reports/baseline/local-ml-v1.md) and its JSON sibling.
Selected artifact 2,622,695 bytes; Dummy 1,968 bytes. Warm local selected latency:
median 2.041 ms, p95 2.568 ms across 114 works, excludes HTTP and model loading.
Timing is hardware/run dependent, not a production SLA or cost-saving result.

## Checks actually run

- `python -m learnloop train`: completed local-ml-v1. Repeat in a fresh process:
  local-ml-v1-repeat, identical fixed search. Both runs preserved with all attempts.
- `python scripts/verify_baseline.py`: exact learned vocabulary/IDF/coefficients,
  classes/priors, selected config, all dev metrics/predictions and three new-text
  predictions match. Serialized bytes differ; each artifact has its own integrity
  hash. Canonical learned-state hashes are in reproducibility.json.
- Interpreter file-open audit on complete repeat: only train/dev exports/manifests
  and freeze metadata; test/challenge never opened. Artifact loading and predictions
  on three newly authored texts work with ALL dataset access denied.
- `python -m pytest -q`: 98 passed, 3 known warnings (two dependency deprecations,
  one deliberate duplicate ZIP fixture). Tests include train-only vocabulary/IDF,
  missing targets, single-class fallback, unsupported/empty-vocabulary handling,
  unrounded 3/4/5-criterion grades, ID rejection and pre-unpickle tamper checks.
- Editable package reinstalled without dependencies or new downloads; existing
  installed numpy 2.5.5 and threadpoolctl 3.8.0 are now direct declared dependencies.

Implementation: `data/model_exports.py`, `models/{baseline,metrics,artifacts,training}.py`,
CLI train, `tests/test_baseline.py`, updated CLI test, `scripts/verify_baseline.py`.
Models/registry/dev predictions: ignored `artifacts/local_ml/`. Shareable numeric
reports/metadata: `reports/baseline/`. Inputs/targets and frozen split untouched.

## Next stage and remaining limits

Integrate `load_trusted("local-ml-v1").predict(GradingInput)` into grading API/manual
review storage. `evaluate` and `demo` still fail explicitly as not implemented;
health stays scaffold-only. No LLM, UI, student send, live pilot or final test campaign.
Test scoring remains prohibited at this stage. Future test campaign needs all modes,
attempt budgets and configurations registered first. No additional tuning under the
fixed baseline-policy-1 without a documented new development policy.

## Historical state — after Prompt 03 (superseded where noted above)


Updated: 2026-12-05. Current state supersedes historical notes below. No commit/push
has been performed; branch `codex/setup-vscode`, base `c1c1fc7`. All work stays local.

## Prompt 03 completed

- AN selected for 539 valid human archive examples before modeling; seed 1729 fixed
  in `configs/split.toml`. No seed search, training or test predictions.
- Connected components join student IDs and complete whitespace-normalized texts;
  excluded/other-course submissions can bridge components without entering training.
  AN has 288 components; largest selected size 6. Globally, five components join
  different students; none touches the selected AN course. Synthetic tests cover
  transitive cross-student overlap.
- Frozen `split-v1`: train 318 works / 172 groups; dev 114 / 58; test 107 / 58.
  Test SHA-256: `cebd9238cd62e284a65041cd5400712c0291db510542951a3b171e070cf3b725`.
  All six criteria and classes 1–4 have train support above predefined thresholds.
- Three label-blind dev demo IDs: S4896247, S8168094, S2511872. These are reservations,
  not yet rehearsed normal/hard/failure scenarios. All 98 AN appeal_extra candidates
  pass disjointness/eligibility checks and form a separate biased challenge set.
- No unused representative same-course archive remains for an independent pilot
  proxy. UX testing is interface testing, not independent quality measurement.
- `GradingInput` accepts only text, assignment and rubric; nested extra fields fail.
  Routing IDs are outside model input. Labels are exported separately. The boundary
  is procedural, not cryptographic secrecy from the repository owner.
- Protocol fixes denominators, refusal/failure accounting, mode separation,
  development-only tuning and final-test gates. A frozen snapshot accompanies IDs,
  hashes and inclusion reasons. Existing versions cannot be silently overwritten.

## Prompt 03 files and checks

Implementation: `domain/inputs.py`, `data/prepared.py`, `data/grouping.py`,
`data/splitting.py`, CLI `split`, `configs/split.toml`, `tests/test_splitting.py`.
Policy: [evaluation_protocol.md](evaluation_protocol.md). Frozen outputs:
`data/manifests/split-v1/`; separate full input/target exports under ignored
`data/local/evaluation/split-v1/`. These are dataset artifacts, not predictions.

| Check actually run | Result |
|---|---|
| First `python -m learnloop split` | Created split-v1, no fitting/predictions |
| Repeated CLI invocation | Exit 0; all frozen bytes and modification times unchanged |
| Real split ID/student/text/component overlap | No overlap across train/dev/test/challenge |
| Every exported inference/target row | Strict contracts valid; matching IDs and counts |
| `python -m pytest -q` | 85 passed; 3 known warnings |
| Tampering, changed seed/protocol, missing new-version rationale | Rejected by tests; no silent repair |

Full evidence: [split verification](../reports/split_verification.json) and
[summary](../data/manifests/split-v1/summary.md). Warnings are two existing dependency
deprecations and one intentional duplicate ZIP-entry fixture warning.

## Next stage

Implement local ML training using train inputs/targets; fit TF-IDF only within train,
choose hyperparameters on dev. Reuse shared input and grade functions. Keep the
frozen test untouched until all mode configurations and evaluation rules are ready.
`train`, `evaluate`, `demo` still fail explicitly as not implemented. Health remains
scaffold-only. No grading quality, user benefit, model cost or pilot result is known.

## Historical state — after Prompt 02 (superseded where noted above)

Current state supersedes the historical Prompt 01 notes below. No commit/push has
been performed; the user prohibition remains in force. Branch `codex/setup-vscode`,
base `c1c1fc7`. Existing local work is preserved.

## Prompt 02 completed

- One deterministic, bounded ZIP/CSV reader in `learnloop.data.archive`; no extraction
  or changes to the archive. Reads README plus all eight tables, identifies schema
  differences, computes actual ZIP SHA-256 and member hashes.
- `prepare --data-archive` or exported `LEARNLOOP_DATA_ARCHIVE`, with CLI precedence.
  Optional output/report directories. No user paths embedded in code or team config.
- Normalization preserves raw values, text, line endings and UTF-8 text hashes.
  Courses/grade names use explicit rules; parsed dates retain original timezone
  semantics. Date comparisons use typed values and inclusive date-only validity.
- Exact duplicate-key rows collapse with references; conflicting variants are all
  quarantined. Strict JSON/int/criterion checks, grade recomputation, joins, rubric
  completeness and assignment validity. No repaired or guessed scores.
- Lossless ledger, quarantine references and five possibly overlapping cohort views;
  data-quality JSON/Markdown report with counts, denominators, overlap and example IDs.
- No split, course choice or training; candidate sets are not train/test sets.

## Prompt 02 files

`src/learnloop/data/{archive,parsing,audit,prepare}.py`, data namespace exports,
`src/learnloop/cli.py`, `.env.example`, `tests/test_data.py`, updated CLI placeholder
test, README, architecture/requirements/data documentation and this state file.
Reports: `reports/data_quality.json`, `reports/data_quality.md`,
`reports/data_verification.json`. Full raw/normalized ledger is under ignored
`data/local/prepared/<archive-sha256>/data-audit-1/`; source data are not added to Git.

## Prompt 02 checks actually run

| Check | Result |
|---|---|
| `python -m learnloop prepare --data-archive <local ZIP>` | Exit 0; all eight tables audited |
| Two calls to the same canonical prepare_archive used by CLI | All produced files byte-identical; JSON reports equal |
| ZIP hash before/after | Unchanged: `0b08f019e3c3a24efafd788e363a4dd86eac0f6bdfecdac7cf481378eebb4129` |
| Row conservation | All 4876 input records in ledger; per-table dispositions reconcile; main included/excluded reconcile |
| `python -m pytest -q` | 60 passed; 3 warnings (two pre-existing dependency deprecations, one deliberately duplicated ZIP entry fixture) |
| Real CLI with environment variable, CLI override and missing-path cases | Tested on synthetic pack; correct exit codes |
| Unsafe/duplicate/symlink ZIP paths and bounded gzip expansion | Rejected in tests |

Submissions 3011 → 3003, calibration 302 → 300, appeals 606 → 600 after exact dedup.
Main candidates: 2366 (AN 539, FN 178, MK 429, PL 356, PM 484, UX 380).
13 invalid JSON labels and 2 empty texts are quarantined. Ungraded 59; legacy pilot
104; appeal challenge 509 (one quarantined); calibration 300. Views overlap: 49
legacy pilot records are also appeal_extra. Ordinary appealed archive records are
not dropped: 82 remain in main. All 2931 recomputed submission bands match the
normalized archive; 59 missing labels and 13 invalid JSON labels are not imputed.
Five repeated-text groups are reported for later grouping. These are audit counts,
not evidence of model accuracy.

## Next stage

Choose one course with a recorded rationale; build grouped student/equal-text
train/dev/test manifests before modeling. Freeze data/audit version and checksums.
Keep the single loader and domain grade function. Build an explicit feature allowlist;
the audit ledger contains post-grading fields and must never be fed wholesale to a
model. No UI, model evaluation or split is claimed complete here.

Current limitations: schema-changing packs fail explicitly; larger-than-policy
archives need a deliberate limit change; timezone-unspecified source dates remain
unspecified; no original assignment case files. Full policy: [data_policy.md](data_policy.md).

## Historical state — after Prompt 01 (superseded where noted above)

Updated: 2026-12-05. Branch: `codex/setup-vscode`, base commit `c1c1fc7`.
All Prompt 00/01 changes remain uncommitted. **No commits or push for any subsequent
prompt until the user explicitly authorizes them.** Do not discard existing changes.

## Completed

- Prompt M and all six supplied source files inspected; source hashes and limitations
  recorded. No completed HW5 architecture was supplied, only assignment/template.
- Requirements separated into HW6, pitch/data constraints, selected extras and future
  ideas. Four owner slots A–D and integration sequence documented.
- Installable `src/learnloop` package, runtime/development/build version pins, `.env.example`.
- Working `doctor` and FastAPI factory with `/health`; false application readiness is explicit.
- `prepare`, `train`, `evaluate`, `demo` registered but fail with exit 2 and NOT IMPLEMENTED.
- One domain grade-band function implements source-pack boundaries without rounding.
- Requested folders exist: src/learnloop, web/templates, web/static, tests, configs,
  prompts, artifacts, reports, data/manifests, data/evaluation, scripts, docs.
- Existing VS Code configuration and environment checks preserved.
- No models downloaded, no API key requested, no source documents/data published.

## Files changed in Prompt 01

- `AGENTS.md`: persistent user no-commit instruction and canonical implementation rules.
- `README.md`, `.gitignore`, `.env.example`, `pyproject.toml`, `requirements.txt`,
  `requirements-dev.txt`, `requirements-build.txt`: status/setup/configuration/packaging.
- `src/learnloop/{__init__,__main__,cli,doctor,api}.py`: install, CLI and health-only API.
- `src/learnloop/domain/{__init__,grading}.py`: single aggregation function.
- `src/learnloop/data/__init__.py`: namespace reserved for next-stage shared loader.
- `tests/test_scaffold.py`: CLI/HTTP/aggregation tests; prior environment tests retained.
- `docs/{requirements,architecture,sources,project_state}.md`: requirements/design/provenance.
- `docs/vscode_setup.md`: package installation and next-step instructions.
- `configs/README.md`, `prompts/README.md`, requested empty-directory markers.
- `reports/scaffold_check.json`: observed runtime check results, versions and warnings.

## Checks actually run

| Check | Result |
|---|---|
| Editable install in the project Python 3.12 `.venv` | Passed; learnloop 0.1.0 |
| Import package, including CLI from outside repository in pytest | Passed |
| `python -m pip --no-cache-dir check` | No broken requirements |
| `python -m pip install --no-index -r requirements-dev.txt` | All exact pins already satisfied; not a clean-machine test |
| `python -m learnloop doctor --json` | status ok; application_ready false |
| `python -m pytest -q` | 23 passed, 2 dependency deprecation warnings |
| FastAPI TestClient GET /health | 200 with scaffold/false readiness |
| Real Uvicorn GET /health on 127.0.0.1:8765 | 200, expected JSON; server stopped afterward |
| Jinja2 rendering / Pydantic serialization / scikit-learn synthetic fit-predict | Passed; compatibility only, not a grading model |

Sandbox network/binding restrictions required approval for package download and the
loopback HTTP check. No public listener was started. Test warnings concern FastAPI's
OpenTelemetry _logs import and Starlette's deprecated httpx TestClient transport.
They were not suppressed. Tested platform: macOS arm64, CPython 3.12.0. No second-team
rerun or Linux/Windows validation has occurred. Full record: [check report](../reports/scaffold_check.json).

## Limits and decisions not yet made

No chosen course, shared loader, record-level audit, frozen train/dev/test manifests,
trained grading model, inference pipeline, evaluation results, persistent review
database or web pages. `.env.example` is a reserved interface, not active config.
The independent ML model is a new architecture component; its quality is unknown.
Pitch thresholds are targets only. Model, prompt and dataset-result versions do not
exist yet. Installed scikit-learn is not an implemented local_ml baseline.
Directory markers are not data/manifests or model stand-ins. Only synthetic unit
fixtures were used in checks. Role slots A–D still need names assigned by the team.

## Next stage — Prompt 02: shared data layer

1. Use the available local archive or ask a teammate only for a missing local path.
   Never hardcode Yana's path; implement central path/config handling once.
2. Audit keys, duplicate IDs/text, course/assignment/criteria joins, validity dates,
   missing labels and the source README's sampling limitations.
3. Choose one course without test-result selection; explicitly handle archive,
   appeal_extra, PILOT and ungraded rows with counts/reasons.
4. Define typed input/label/reference contracts and allowlist, then group students
   and duplicate text before splitting and freezing manifest checksums.
5. Reuse `domain.grading.grade_band_from_scores`; do not write another threshold
   implementation. Add meaningful loader/leakage checks before modeling or UI.

Do not implement decorative pages or claim HW6 completion at this stage.

Presentation delivery verification: corrected nine-slide PPTX passed package/layout/import validation with reference fonts. PDF exported through LibreOffice after native PDF export failed, all nine PDF pages visually checked. Deterministic pilot verification repeated with identical result bytes. Output files outside Git, original deck untouched.
