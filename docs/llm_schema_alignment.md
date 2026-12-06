# Schema alignment after real 7B diagnostics — condition G

Before G generation, 2026-12-06. E first attempts on weak readable work proposed low
scores with empty evidence. The unchanged server correctly rejected them. Retry
issues then led to abstention or another invalid response. E has 1/3 full dev grades
and fails the weak control. Strong and missing-material controls pass. Do not select E.

The public JSON Schema permits empty evidence even on scored suggestions; the common
contextual validator requires a nonempty exact quote. The public schema also encodes
score/status consistency with if/then/else. Engine grammar support is not identical to
complete JSON Schema; llama.cpp documents conditionals as unsupported. This alone
does not prove an engine bug or explain all refusals. The observed empty-evidence gap
is sufficient to test tighter native grammar, with no change to acceptance checks.
Sources: https://docs.ollama.com/capabilities/structured-outputs and
https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md

G uses precisely E's installed 7B model, v4 text/layout and decoding settings, changing
only wire_schema_version to scored_or_abstained_v2. The native format has two complete
alternatives: score 1-4/status scored/nonempty evidence, or null/abstain/empty evidence.
It also encodes the applicable criterion names and required count (no grades or
target fields), while the server still rejects duplicates, omissions and fake quotes.
Abstention remains allowed. The public 1.0.0 schemas and contextual validator are NOT
changed. This strengthens generation constraints; it does not prune bad quotes or
turn refusals into invented scores. Wire-schema version and exact hash are audited.

Apply G to the same three fixed demos and all three existing synthetic controls.
Only if all controls pass and >=2/3 demos yield complete grades, select G without
labels, freeze it, and run all nine additional preselected dev works. Read dev targets
only after these predictions. Preserve E/F and earlier failures; no new model download
or prompt tuning. Remaining quote/semantic failures must be reported honestly.
