# Economics and numbers registry (P10)

Added 2026-12-06. Figures live in generated files only; this note explains the method.

- Inputs: [`configs/economics_v1.json`](../configs/economics_v1.json): sourced facts, pitch estimates,
  dated official prices, explicit assumptions. Every parameter has a `provenance` and `source`.
- Measured inputs come from committed reports (tokens, attempts, latency, quality). They are
  not typed into the config.
- Recalculate: `python -m learnloop economics`. This writes `reports/economics/`:
  - `summary.md`: readable tables and the Results-slide line;
  - `scenarios.csv` and `economics.json`: every scenario with components;
  - `numbers_registry.md` / `.csv`: the shared numbers for slides and Q&A.
- To change an assumption, edit the config and rerun. Never edit the totals.

## What is counted

| Cost layer | Treatment |
|---|---|
| Instructor pay | Unchanged per essay (pitch). Excluded from incremental cost. Saved minutes are **capacity**, not payroll savings. |
| External model fee | Local Qwen: no provider bill → `null` (not applicable). Hosted API: measured tokens × attempts × official list price (retrieved 2026-12-06), × tokenizer factor 1.0–1.6 (assumption). |
| Local compute | Hardware amortisation (machine price / 36 months) + electricity for measured busy hours. Machine count = max(assumed 1–2, load at ≤50% utilisation). All prices are assumptions, not quotes. |
| App hosting | $100–300/month assumption. |
| Maintenance | 20–40 h × $120 (pitch estimate). |
| Quality checks | 200–400 × $13 per month (pitch estimate). This is a fixed sample, not proportional to volume (assumption). |
| Build | $45k POC approval cap (pitch). It is not actual spend. LMS production integration is excluded and unknown. |

The scenarios cover:
- **Modes:** manual only (no AI); human review + local ML; human review + local LLM + ML (base); and two hosted-API price scenarios.
- **Stress tests:** 1× and 3× volume; 1× and 2× external prices. External prices cover API, hardware, hosting and electricity, not labour.
- **Sensitivity:** 0, 2, 5 and 9 minutes actually saved per essay.

## Findings (see `reports/economics/summary.md` for the numbers)

1. **Labour dominates running cost, not the model.** Maintenance plus quality checks are almost all of
   the monthly cost in every AI mode. The model fee at measured tokens is far below the
   ≤$0.05/essay target even at Sonnet list prices. Local inference hardware and electricity are small.
2. **Volume and API prices move the total little.** For the base mode, tripling volume and/or doubling
   external prices changes the monthly cost by under 10%. The Sonnet price scenario moves more.
   This holds because quality checks are modelled as a fixed sample; if checks scale with volume,
   cost scales almost linearly.
3. **Cheaper model ≠ cheaper product.** A hosted price scenario is not a quality result. LearnLoop
   quality was measured only for local ML (test) and for the local Qwen LLM (seen dev).
4. **The effect is the weakest number.** 3,750 h/month assumes the unmeasured 19 → 10 minute target.
   At 0 minutes saved the product is pure cost. The sensitivity table shows cost per released hour.
5. **The pitch formula reproduces exactly** ($0.23–0.51/essay from the pitch inputs). Our estimate
   replaces the pitch's "model calls + hosting" guess with measured tokens and explicit hardware
   assumptions.

## Q&A answers (start with yes/no/number)

- **What does it cost?** About $0.21–0.42 per essay (registry `cost.run_base_per_essay`) to run the local-LLM hybrid at 25,000/month,
  mostly human maintenance and quality checks. The build is capped at $45k for the POC, plus
  integration (unknown).
- **Is the model fee ≤ $0.05?** For local Qwen there is no fee; compute is counted separately. At
  measured tokens a hosted Claude Haiku/Sonnet price scenario would be about $0.0003–0.01 (`cost.fee_hosted_*`). That
  quality is unmeasured.
- **Does it save money?** No, not on payroll: pay per essay is unchanged. It can release instructor
  capacity, up to 3,750 h/month if the 9-minute target holds. That is not measured yet.
- **What is the key assumption?** That review drops from 19 to 10 minutes. It needs a timed study
  against a manual baseline.

## Limits

- **Not measured:**
  - review time;
  - turnaround or completion impact;
  - hosted-model quality.
- **Assumptions, not quotes:**
  - hardware;
  - hosting;
  - electricity;
  - utilisation.
- **Token and latency figures:**
  - they come from a small dev sample (12–24 works) on one laptop;
  - the latency is not a production SLA;
  - the token counts use Qwen's tokenizer.
- **Pitch PDF version:** the local file's SHA-256 is `5f96093b…`. It differs from the version
  recorded in `docs/sources.md` (`1741e442…`). All figures used here match the pitch slides read on
  2026-12-06.
- **Simulated pilot:** done in P9 as a registered simulation
  (`python -m learnloop simulate-pilot` → `reports/pilot_simulation_v1/`). Its registry rows
  are `pilot.*` with provenance `simulated`. Usability ratings and user quotes are **not**
  simulated: they stay pending (`ux.rating`) until real people take part.
