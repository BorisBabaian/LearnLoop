# LLM abstention investigation — protocol 1

Fixed before new live calls on 2026-12-06. No test files/scoring, commits, pushes or
new weights. Qwen2.5-1.5B Q4_K_M and existing digest, seed 1729, temperature 0,
timeout 90, context 12288 and output 1024 remain identical across initial conditions.
All raw responses, retry issues and usage remain in a separate private SQLite audit.
The shared quote validator, strict schemas and two-attempt maximum remain unchanged.

Hypotheses: (1) v2 conflates missing student achievement with inability to assess;
(2) task instructions nested in the user JSON are followed poorly by this small model;
(3) model capability may still limit grade accuracy even after refusals are fixed.
Changing prompts with identical weights can establish a prompt contribution; it
cannot prove that model capacity never matters.

Predeclared conditions on the same three previously reserved dev works:

- A: unchanged rubric-v2, original JSON instructions layout (reproduce baseline).
- B: rubric-v3, same JSON instructions layout (isolate wording/abstention semantics).
- C: exactly rubric-v3, instructions in the trusted system message, user JSON contains
  only data and safe retry codes (isolate instruction placement). This is a separate
  assembly version in metadata; source data is still serialized, never interpolated.

Choose a provisional condition by complete validated grades, then fewer rejected
quote attempts, then fewer abstentions. Prefer B over C on a tie (smaller change).
Do not choose using archive labels. An all-constant result or failed control prevents
claiming a fix even if schema coverage improved. If neither candidate scores usefully,
record the failure and diagnose further explicitly, without silently expanding search.

Before calls, freeze a 12-work dev manifest: the three reserved demo IDs, then the
first nine remaining dev submission IDs in lexical order. This is a small development
sample, not a representative independent evaluation. Apply the provisional choice to
the additional nine without changing prompts. Also check independent synthetic weak,
strong and missing-required-material controls, using simple explicit rubrics; these
are diagnostic tests, not dataset accuracy or training examples. They are never fed
as few-shot examples.

Only after predictions/configuration are fixed, a separate evaluator may read dev
targets to report agreement/MAE with all selected works in denominators, including
rejections and abstentions. Labels never enter provider prompts or variant selection.
Report complete-grade coverage, per-criterion abstention, raw quote errors, accepted
quotes, retries, score distribution, timing and costs (unknown = null), alongside
accuracy. Higher coverage alone is not correctness. Preserve all unsuccessful attempts.

Human semantic audit remains separate. Neither an exact quotation nor a passing toy
control proves an academically correct grade. No claim of >=66% on test follows.
