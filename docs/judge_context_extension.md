# Technical context extension, registered before reading experiment labels

The first self-judge run encountered `context_budget_exceeded` before generation:
the additional candidate/rationale can exceed the conservative UTF-8 input bound
at 12,288 context. Preserve all those failures in the original v1 report.

One bounded technical extension is authorized by the current request to try the
approach: rerun only the second pass for all the same 12 works, including the ones
that succeeded, using context 16,384. Reuse the immutable direct-pass candidates;
do not rerun or choose direct answers, change prompt text, output budget, seed,
temperature, model, reference labels or membership. This is a new explicitly
versioned second-pass experiment, not a hidden retry or overwritten v1 result.

Freeze this protocol, source and config hashes before generation. No reference
labels from either run are read until both runs finish. One attempt per work,
max 12 additional generations. Count this extension's usage and the first run's
usage separately AND together. No new weights. Native pinned adapter still rejects
overflow rather than truncating; 16,384 is below the pin's 32,768 model capacity.

Compare direct (context 12,288), judge-v1 (12,288) and judge-context-extension (16,384)
with failures retained. The change is explicitly a context-budget change; it is not
a pure matched-context quality experiment. Use the same >=2 net matches/12 signal
gate, coverage and quote checks as v1; no automatic production promotion, no test.
Gold remains pending real independent human review. Second-pass answers are silver.
