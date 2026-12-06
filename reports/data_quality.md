# LearnLoop data quality

Audit: `data-audit-1`

Archive SHA-256: `0b08f019e3c3a24efafd788e363a4dd86eac0f6bdfecdac7cf481378eebb4129`

Matches supplied v1 reference: **True**.

Reference counts are advisory; different data are not forced to match them.

| Table | Raw | Exact duplicates | After dedup | Quarantine | Retained |
|---|---:|---:|---:|---:|---:|
| submissions | 3011 | 8 | 3003 | 15 | 2988 |
| assignments | 44 | 0 | 44 | 0 | 44 |
| rubrics | 644 | 0 | 644 | 0 | 644 |
| calibration | 302 | 2 | 300 | 0 | 300 |
| appeals | 606 | 6 | 600 | 0 | 600 |
| cohorts | 127 | 0 | 127 | 0 | 127 |
| instructors | 118 | 0 | 118 | 0 | 118 |
| platform_monthly | 24 | 0 | 24 | 0 | 24 |

Raw = exact duplicates + quarantine + retained. Quarantine is a subset of after-dedup, not an additional subtraction.

## Cohort views

| View | Records | Quarantined within view |
|---|---:|---:|
| main_candidates | 2366 | 0 |
| appeal_challenge | 509 | 1 |
| legacy_pilot | 104 | 0 |
| ungraded | 59 | 0 |
| calibration | 300 | 0 |

These are potentially overlapping views, not a partition. Only main_candidates are valid for future human-labelled modeling.

Main candidates by course: `{"AN": 539, "FN": 178, "MK": 429, "PL": 356, "PM": 484, "UX": 380}`.
AN advisory check: expected 539; observed 539; delta 0.
Ordinary archive records with appeal_flag=1 retained in main: 82.

## Reasons for exclusion from main

Denominator: 3003 submissions after exact dedup; included 2366; excluded union 637.

Reason counts overlap; summing them would double-count records. Full intersections/combinations and all-table errors are in data_quality.json.

| Reason | Count | Example IDs |
|---|---:|---|
| empty_text | 2 | S9937130, S8966293 |
| legacy_pilot | 104 | S7244337, S1631655, S3516347, S3605172, S2955127 |
| no_human_instructor | 59 | S5292543, S8351621, S5660661, S9380717, S9540915 |
| not_main_archive | 509 | S7628382, S5170703, S3452096, S1886388, S2120973 |
| rubric_scores:invalid_scores_json | 13 | S7204718, S7153334, S3267442, S3642747, S5584822 |
| ungraded | 59 | S5292543, S8351621, S5660661, S9380717, S9540915 |

## Reference differences

| Table | Raw delta | After-dedup delta |
|---|---:|---:|
| submissions | 0 | 0 |
| assignments | 0 | 0 |
| rubrics | 0 | 0 |
| calibration | 0 | 0 |
| appeals | 0 | 0 |
| cohorts | 0 | 0 |
| instructors | 0 | 0 |
| platform_monthly | 0 | 0 |

## Recomputed labels

| Table / label | After-dedup denominator | Recomputed | Matches | Mismatches or missing band |
|---|---:|---:|---:|---:|
| submissions / rubric_scores | 3003 | 2931 | 2931 | 0 |
| calibration / rubric_scores_a | 300 | 300 | 300 | 0 |
| calibration / rubric_scores_b | 300 | 300 | 300 | 0 |

## Preservation and limitations

Naive source times stay timezone-unspecified; no Moscow/UTC attachment. Explicit offsets preserved. Date-only active_to includes the whole calendar day. Mixed naive/aware timestamp comparisons are quarantined. Months are first-day anchors with precision retained; 'before' is a bound, not a joined-at date.

Every CSV data record, including duplicates and invalid records, remains in the local records.jsonl ledger with raw values, normalized values, row_ref, disposition and reasons. Source row is the 1-based data-record ordinal, not a physical CSV line number. quarantine.json and subsets.json reference that ledger.

Texts retain exact CSV-decoded characters and SHA-256 of their UTF-8 bytes. The ZIP is never extracted or changed. Source README and per-file hashes are retained locally. No labels are repaired or guessed.

Duplicate text groups are reported for the next split stage, not discarded now. No course is selected, no train/dev/test split is frozen, and no model is trained. Challenge/pilot/calibration views must not be used as representative main training data.
