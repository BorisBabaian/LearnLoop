# Frozen LearnLoop split

Version: `split-v1`; course `AN`; seed `1729`.

AN has the largest valid human main-candidate count in the audited source (539); no model performance used.

No model was trained and no held-out predictions were made.

| Part | Works | Groups |
|---|---:|---:|
| train | 318 | 172 |
| dev | 114 | 58 |
| test | 107 | 58 |

Selected candidate components: 288; components joining multiple selected students: 0.
Largest selected component sizes: [6, 5, 5, 5, 5, 5, 5, 5, 4, 4].
Largest full-graph component sizes touching the course: [6, 5, 5, 5, 5, 5, 5, 5, 4, 4].

Test manifest SHA-256: `cebd9238cd62e284a65041cd5400712c0291db510542951a3b171e070cf3b725`.

## Training support (not held-out performance)

| Criterion | Train examples | Bands 1 / 2 / 3 / 4 | Limitations |
|---|---:|---|---|
| evidence | 318 | 75 / 88 / 100 / 55 | none at predefined counts |
| independent_thinking | 86 | 38 / 18 / 15 / 15 | none at predefined counts |
| language | 75 | 11 / 12 / 28 / 24 | none at predefined counts |
| position | 284 | 23 / 29 / 86 / 146 | none at predefined counts |
| reasoning | 318 | 57 / 76 / 102 / 83 | none at predefined counts |
| structure | 136 | 21 / 13 / 39 / 63 | none at predefined counts |

Reserved dev demo IDs: S4896247, S8168094, S2511872.

Appeal challenge screened: 98; independent eligible rows: 98; excluded: 0.
Detailed rejection reasons, including direct and transitive overlap, are in challenge_screening.json.

## Pilot proxy

All eligible same-course human archive records are allocated to train/dev/test; zero unused representative labelled archive records remain. Other available rows are appeal-enriched, legacy AI pilot, ungraded/invalid, other courses, or calibration without student identifiers. No independent representative pilot proxy is available from this pack.

No independent pilot-quality claim is authorized. A UI try-out is a UX check only. Challenge rows are appeal-enriched, not a representative live pilot.

Inference and targets are separate local files. This is a procedural boundary, not cryptographic secrecy from the repository owner. Test is immutable within this version; changed data/seed/protocol requires an explicit new version and recorded rationale.
