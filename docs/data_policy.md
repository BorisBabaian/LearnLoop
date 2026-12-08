# Data preparation policy — data-audit-1

## Entry point and archive identity

`python -m learnloop prepare --data-archive <zip>` invokes the same
`learnloop.data.prepare_archive` / `audit_archive` API used by future consumers.
An exported `LEARNLOOP_DATA_ARCHIVE` is the fallback path; command-line wins.
No automatic `.env` loading, personal paths or alternative notebook loader.

SHA-256 is calculated over the exact ZIP bytes read. The supplied reference hash is
`0b08f019e3c3a24efafd788e363a4dd86eac0f6bdfecdac7cf481378eebb4129`.
It is a comparison fingerprint, not a signature/authenticity guarantee. Reports
include actual/reference hashes, README title, per-member hashes, extra columns and
members, expected/observed counts and deltas. Count/hash changes are advisory.
Missing required columns or unreadable files stop preparation with a nonzero exit;
no fabricated successful report replaces the previous report. Inspect that previous
report's archive hash if a new preparation fails. Versions with changed semantics
require review even when their column names still match v1.

The ZIP is read in memory, never extracted. Reject absolute/traversal/backslash/drive
paths, duplicate members, symlinks, encryption, oversized archives/members and gzip
expansion. Limits: 64 MiB archive, 64 MiB expanded member, 256 MiB expanded total and
100 ZIP entries. Unsupported larger versions fail explicitly rather than truncate.

## Preservation, normalization and duplicate policy

`records.jsonl` contains **every source data record from all eight tables**, including
exact duplicates and invalid/conflicting rows. `source_row` is a 1-based data-record
ordinal, not a physical CSV line number. `row_ref` is table plus ordinal, stable for
the exact archive version. `raw` preserves CSV field strings; `normalized` is separate.
Source README, member checksums and output checksums accompany the ledger.

The text field is not stripped, Unicode-normalized or newline-rewritten. Empty-text
checks use strip only as a predicate. `text_sha256` hashes exact UTF-8 bytes of the
CSV-decoded text; quote offsets later refer to this unchanged text. The untouched
ZIP/member hashes preserve provenance of the CSV serialization itself.

Normalize course with strip/upper and verify AN/MK/UX/PM/FN/PL. Map stripped,
casefolded grade strings using exactly Not yet, Pass, Merit, Distinction; unknown
names are errors, never guessed synonyms. Other descriptive text stays unchanged.

Dedup keys: submission_id, assignment_id, (assignment_id, criterion, band),
calibration_id, appeal_id, cohort_id, instructor_id, month, respectively. Rubric
assignment_id repetition is expected. Exact duplicate means identical **raw values
in all columns**, within the full key. Only then keep the first representative and
record duplicate_of. Differing raw rows under a common key are all quarantined,
even if normalization would make them similar. No first-row conflict resolution.
Missing keys do not identify records and are quarantined individually. Duplicate
texts under different IDs are reported for grouping later, not removed here.

## Time semantics

Accept ISO calendar dates/timestamps (space or T separator, optional seconds,
fractional seconds, Z or explicit offset) and DD.MM.YYYY HH:MM. Invalid/unsupported
formats are errors. Comparisons use datetime/date objects, never lexicographic text.
Timezone-unspecified timestamps stay naive; do not attach Moscow or UTC.
Explicit offsets remain intact. Comparing an aware and a naive timestamp produces
an error instead of an assumed timezone. Date-only active_to is inclusive through
the full source calendar day; date-only validity compares calendar dates.

Months use first-day datetime anchors for sorting, not invented event days.
Instructor joined/left precision is retained, including `before_month`; the source
`before 2024-07` is an upper bound, not a claimed employment start. No monthly date
is used to infer missing grading timestamps.

## Validation and eligibility

- Strict `json.loads`, with duplicate object keys and NaN/Infinity rejected. No eval,
  literal_eval, quote repair, guessed values or imputation. Scores are nonempty
  objects of strict int values 1–4 (bool and float rejected), with exactly the
  applicable assignment criteria. Invalid scores remain raw and normalized scores
  are null. Source v1 has 13 invalid JSON labels after dedup.
- Assignment has 3–5 unique recognized criteria; each requires all four rubric bands
  and nonempty descriptors. Invalid/conflicting/missing rubric rows invalidate the
  assignment reference. Work must match assignment course/module/validity period.
- Submissions must join an appropriate course cohort and human instructor. PILOT is
  an explicit sentinel, not a missing instructor record. Known human references
  must match course. Missing instructor on an ungraded record is preserved as an
  exclusion reason; no human identity is inferred.
- Recompute grade with the shared domain function and compare to normalized archive
  grade; disagreement is quarantined, not overwritten. Original grade and computed
  grade remain separate. Counts/denominators are in the report's label_checks.
- Missing scores or grade place a row in ungraded; partially missing labels also
  receive validation errors. Empty text is quarantined. Appeals reference an
  identifiable submission; a submission's bad score does not erase its appeal.
  Appeal-flag-without-record is a warning, not a label-based main exclusion.
- All source fields remain in the audit ledger. It is **not a model feature table**.
  Later feature construction must allow only original text, assignment and rubric;
  labels and student grouping identifiers must be separated explicitly.

## Views, dispositions and denominators

`subsets.json` stores row references into the one ledger, avoiding independent
copies/loaders. Exact duplicate copies are not in views. Conflicting records retain
individual row references and quarantine status.

| View | Rule |
|---|---|
| main_candidates | archive + known human instructor + complete valid labels/joins/rubric/text; no validation errors |
| appeal_challenge | appeal_extra, including invalid cases flagged with their disposition |
| legacy_pilot | instructor_id PILOT, never main |
| ungraded | blank rubric_scores or grade_band; preserved, not repaired |
| calibration | Separate calibration table after exact dedup, with per-row validation status |

Views can overlap, e.g. pilot + appeal_extra. Never sum them as a partition. Ordinary
archive records with appeal_flag=1 remain eligible: **82** survive in supplied v1.
Only main_candidates are validated human archive candidates, not a frozen training
set. Challenge/calibration views must be filtered for quarantine before any later
evaluation. Calibration is borderline-enriched, not a population sample.

Each source row has exactly one disposition: retained, exact_duplicate, quarantine.
Raw = duplicates + quarantine + retained. After exact dedup = quarantine + retained.
Main included + excluded union = submissions after exact dedup. Main exclusion
reason counts overlap; pairwise intersections and exact reason combinations are
reported. Example IDs accompany counts; the local ledger holds every affected ID.

Outputs are deterministic: no clock timestamps, randomness, source absolute paths
or output-path-dependent content. Default local output directory:
`data/local/prepared/<archive-sha256>/data-audit-1/`. Reports are
`reports/data_quality.json` and `reports/data_quality.md`. Writes replace individual
files atomically after the audit completes. The same input/policy yields identical
bytes; changing policy requires a new audit version before downstream manifests.

## Supplied v1 results

| Table | Raw | After exact dedup |
|---|---:|---:|
| submissions | 3011 | 3003 |
| calibration | 302 | 300 |
| appeals | 606 | 600 |

Submissions quarantine: 13 invalid JSON labels + 2 empty texts. Main: 2366;
AN 539, FN 178, MK 429, PL 356, PM 484, UX 380. Separate views: appeal_challenge
509 (one quarantined), legacy_pilot 104, ungraded 59, calibration 300. There are
5 repeated-text groups in nonempty submissions after exact dedup.
These are observed audit counts, not quality metrics or mandatory counts for other data.

Preparation does not select a course, split, train or grade. Prompt 03 adds the
separate `split` command on verified prepared artifacts: AN, seed 1729, immutable
student/text components and input/target exports. See the
[evaluation protocol](evaluation_protocol.md). No training or predictions have run.

Current distribution policy: see [distribution.md](distribution.md). Course prompts and rubrics require separate permission and are not in the public source archive.
