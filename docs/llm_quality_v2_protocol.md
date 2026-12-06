# Dev-only quality diagnosis and bounded improvement, 2026-12-06

The user authorizes diagnosis and improvement on dev; no test, commits or push.
Original G results remain immutable. Its 12 inspected works are now explicitly a
tuning set, not an unseen evaluation. Their labels may guide general improvements,
but no labels, feedback, IDs or ML outputs enter the LLM request.

Diagnosis: 2 accepted matches; 2 further matching raw grades lost to quote rejection;
4 score-only errors and 4 both-score/quote errors. Ignoring provenance hypothetically
would yield 4/12, not 66%; never serve those rejected scores. Raw quote errors include
23 comma prefixes, 2 case changes and 9 other nonverbatim excerpts. Inspect actual
rubric content/whole essays. Do not relabel inconvenient targets. Some rubric judgments
are subjective, so reference disagreement is not proof every archived score is ideal.

Freeze exactly two candidates before new generation, preserving installed 7B/digest,
seed 1729, temperature 0, timeout 90, output 1024, context 12288:

- Q: original v4/system assembly with source_quotes_v3 native grammar. Every nonblank
  original line and sentence-like fragment is a quote option; no semantic heuristic
  selects evidence. One or two strings chosen by the model are returned verbatim.
  No post-generation repairs, ID-to-grade lookup or weakened validator. Cap catalog
  size explicitly and reject rather than truncate. This changes the evidence task
  from free copying to selection and can also affect scores; not a pure causal proof.
- R: same Q grammar/settings, new v5 whole-essay, criterion-specific descriptor
  matching instructions. No artificial +1, changing grade thresholds, default high
  grade, target examples, fine-tuning, new model download or calibration on test.

Run both candidates on the SAME original 12 works and the three frozen synthetic
controls. All work/attempt results retained. Eligible candidate must pass all three
controls, improve all-work band agreement over G's 2/12, have at least 10/12 complete
grades, and not increase raw quote errors. Rank eligible by all-work band matches,
then criterion MAE on valid pairs (lower), then fewer attempts. Freeze selected config
before confirmation generation; if none qualifies, retain G and report failure.

Confirmation: before any generation/target inspection for new cases, reserve 12 more
dev works using seeded random selection of groups disjoint from the original 12's
groups. Exclude all members of any original diagnostic group. Do not balance by label,
search seeds or replace failed cases. Compare frozen G and the selected candidate on
the SAME 12 additional cases. Both predictions must finish before the evaluator
reads those labels for comparison. This is a dev confirmation, NOT an independent
test (whole dev was used earlier for ML selection). Promote only if controls pass,
candidate has more all-work matches and at least G's coverage on confirmation. Freeze
and retain failures even if this condition is not met; do not tune on confirmation.

Report matches/all works, coverage, valid-only accuracy, per-criterion bias/MAE,
confusion matrix, all-attempt quote errors, tokens/cost(null), latency and error causes.
Use the common evaluator/grade function. Constrained quotes cannot establish semantic
support; audit a small fixed selection of accepted explanations separately as an
assistant diagnostic, not a completed human SemanticAudit. Public schemas stay 1.0.0.

Structured format documentation (consulted for implementation, not quality claims):
https://docs.ollama.com/capabilities/structured-outputs
https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md
