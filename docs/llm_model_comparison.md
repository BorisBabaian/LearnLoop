# One justified model comparison after prompt controls failed

Recorded before downloading or running a second model, 2026-12-06. Condition D
restored full grades on 2/3 original dev works, but all eight accepted criterion scores
were 3; the weak synthetic text received 2/3/3 and failed the predeclared low-score
control. The strong and missing-material controls passed. D is NOT adopted as a fix.
No dev targets have been read. This is evidence against solving the problem simply
by demanding fewer abstentions from the 1.5B model.

Compare exactly one additional model: Qwen2.5-7B-Instruct Q4_K_M, same model family
and quantization, published size ~4.7GB, Apache-2.0. Recheck RAM/disk/list before pull,
pin full digest/weights/template/server, load at most one model, unload after calls.
Do not delete the previous model silently. No additional candidate weights are planned.
Sources: https://ollama.com/library/qwen2.5:7b-instruct-q4_K_M and
https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE

- E: 7B, exactly condition D's v4 prompts/layout/settings/validator. Run the same
  three demos and all three existing synthetic controls. If controls pass and at
  least 2/3 demos yield complete grades, freeze E provisionally, then run all nine
  remaining preselected dev works without prompt changes. Evaluate dev targets only
  afterward, with failures in denominators. Do not select/tune against those labels.
- F: 7B, exactly condition A's v2 prompts/layout/settings/validator on the three
  demos, for attribution (model-only change relative to A, prompt-only relative to E).
  F does not replace E merely because a post-hoc metric happens to be better.

If the second model fails the controls, report that rather than forcing scores or
weakening quote checks. A successful small comparison still does not establish test
accuracy, general semantic quality or a guaranteed >=66% result.

Conditions E/F are frozen in model_extension.json with the unchanged original
manifest/protocol and model pin hashes. Original A-D reports remain intact.
