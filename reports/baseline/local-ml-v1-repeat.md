# Local baseline development results

Run: local-ml-v1-repeat; selected ML: **word_1_2_c4**.

Selection uses dev; these are not test or live-pilot metrics. No test scoring was performed.

| Attempt | Matches / dev works | Band accuracy | Coverage | Train seconds |
|---|---:|---:|---:|---:|
| dummy_most_frequent | 36 / 114 | 31.58% | 100.00% | 0.024 |
| word_1_2_c1 | 49 / 114 | 42.98% | 100.00% | 0.479 |
| word_1_2_c4 | 61 / 114 | 53.51% | 100.00% | 0.611 |
| char_3_5_c1 | 55 / 114 | 48.25% | 100.00% | 2.357 |

## Per-criterion development scores

| Model | Criterion | Matches / opportunities | Accuracy | MAE on valid pairs |
|---|---|---:|---:|---:|
| dummy_most_frequent | evidence | 31 / 114 | 27.19% | 0.965 |
| dummy_most_frequent | independent_thinking | 7 / 21 | 33.33% | 1.048 |
| dummy_most_frequent | language | 8 / 31 | 25.81% | 0.871 |
| dummy_most_frequent | position | 44 / 98 | 44.90% | 0.878 |
| dummy_most_frequent | reasoning | 32 / 114 | 28.07% | 0.982 |
| dummy_most_frequent | structure | 19 / 50 | 38.00% | 1.000 |
| word_1_2_c4 | evidence | 45 / 114 | 39.47% | 0.746 |
| word_1_2_c4 | independent_thinking | 9 / 21 | 42.86% | 0.571 |
| word_1_2_c4 | language | 14 / 31 | 45.16% | 0.710 |
| word_1_2_c4 | position | 51 / 98 | 52.04% | 0.571 |
| word_1_2_c4 | reasoning | 61 / 114 | 53.51% | 0.535 |
| word_1_2_c4 | structure | 23 / 50 | 46.00% | 0.760 |

dummy: 1968 bytes; warm median 0.597 ms, p95 0.714 ms (114 works).

selected: 2622695 bytes; warm median 2.216 ms, p95 2.905 ms (114 works).

All modes require teacher review. local_ml has evidence=[] and evidence_status=unavailable_in_local_ml.
No calibrated confidence is claimed. Sparse/unsupported criterion behavior and all candidate warnings are in the JSON report.
The 66% pitch target is not a measured test result; poor development results are retained. No target lookup, downloads or pretrained model is used.
