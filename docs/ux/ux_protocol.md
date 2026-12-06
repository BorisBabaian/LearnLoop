# UX protocol for the teacher cabinet (P9) — status: PENDING, 0 participants

Prepared 2026-12-06. No sessions have taken place. Do not report any rating, quote or
time from this protocol until real people have taken part. Do not send invitations without
an explicit team decision.

## Participants

- **Who:** 3–5 people who grade essays (instructors or teaching assistants). Teammates may
  run a pilot of the protocol, but report that as an **internal team test**, never as user
  feedback.
- **Identity:** use pseudonyms only (`P1`, `P2` …). Do not record names or emails.
- **Consent (before the session):**
  - permission to note observations;
  - separate permission to quote the person verbatim in slides.

## Material

- Synthetic or permitted dev works only. Never use test.
- Use the demo database: `python -m learnloop demo`.
- Prepare three scenarios in the same order for everyone:
  1. **Normal:** a work with a full suggestion.
  2. **Hard:** a work where the participant must check quotes and correct at least one
     score, giving a reason.
  3. **Error:** an LLM run that fails. The participant finishes manually.

## Tasks (identical for everyone)

1. Find the assigned work in the catalog.
2. Explain in one sentence what the suggestion and the highlighted evidence mean.
3. Change one score and give a reason.
4. Write your own feedback (two sentences).
5. Save a draft, reload the page and confirm nothing was lost.
6. Finalise.

## Measures

| Measure | How |
|---|---|
| Task success | success / success with help / fail, per task |
| Interface errors | wrong clicks, dead ends, misunderstood warnings (observer notes) |
| Warning comprehension | after the error scenario: "what happened and what can you do?" — correct / partly / wrong |
| Elapsed vs active time | elapsed = start→finish; active = elapsed minus pauses and think-aloud discussion. Report both and never subtract them from the 19-minute baseline: there is no comparable manual timing in this protocol |
| Ease per task | Single Ease Question, 1–7 |
| Overall usability | System Usability Scale (10 items, standard wording), scored 0–100 |
| Comments | short verbatim notes; keep every criticism |

## Reporting rules

- Report N participants, N tasks attempted and the session period.
- Report criticism with the same prominence as praise. Do not remove negative quotes.
- This is a UX probe, not model quality and not a pilot of time savings.
- The historical PILOT in the data pack is someone else's past pilot, not ours.
- Fill `docs/ux/ux_session_form.csv`, one row per participant and task. Keep the raw file
  out of Git if it contains anything identifying.

## Internal QA observations (team, not users)

These are real observations from the P3 browser QA on 2026-12-06. They are findings by the
team, not user feedback, and they were fixed in P3:

- "With 65 works in the catalog the work area appeared empty: it was centred about 2,500 px
  down the page."
- "On a phone, choosing a work changed nothing visible: it opened below the catalog."
- "After a lost save response, retrying looked like a conflict with another tab."
