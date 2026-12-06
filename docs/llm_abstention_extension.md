# Explicit extension after A/B/C — before condition D

All three preregistered conditions produced complete abstention on all three reserved
works (C required two retries). No condition was selected and no target file was read.
Two diagnostic-only calls on the already selected strong Tunely dev work showed:
the installed model copied its first sentence exactly; with a much shorter instruction
and the same nullable JSON Schema it produced score 3 and exact excerpts, but only
one of four criteria. The raw controls are retained privately. These controls are not
accepted grade results and not additional accuracy samples.

This rules out a blanket inability to emit scores or copy the text, and does not
support blaming nullable JSON Schema alone. Official Ollama documentation recommends
grounding the expected structure in the prompt; the schema constrains syntax and does
not replace task instructions. https://docs.ollama.com/capabilities/structured-outputs

Add exactly one compact-prompt condition D: rubric-v4, same system_instructions_v2
assembly as C, same installed weights, unchanged decoding settings, schema and
validators. The positive grading task and exact field/count requirements are made
shorter; abstention, original-quote checks and teacher control remain mandatory.
Run D on the same three demo IDs, then the predeclared synthetic controls. If it
produces complete valid grades on at least 2/3 demos and distinguishes weak/strong/
unavailable controls, freeze D as provisional and apply it to the other nine frozen
dev IDs. Then evaluate dev labels separately. Otherwise record failure, without
claiming a fix merely because an instruction requests grades.

The original protocol and manifest remain unchanged; extension.json binds this
document, condition D and the original manifest by hash. All earlier failed trials
remain reportable. No model download, test access or target-based prompt selection.
