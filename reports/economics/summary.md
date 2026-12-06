# LearnLoop economics (generated — do not edit by hand)

Config `configs/economics_v1.json` sha256 `338bbe0b8797…`. Regenerate: `python -m learnloop economics`.
Instructor pay is unchanged in every scenario and is excluded from incremental cost. Saved time is capacity, not payroll saving.

## One line for the Results slide

25,000 essays × 9 min target ÷ 60 = up to **3,750 instructor-hours/month of capacity** for **$5,211–$10,508/month** running cost (≈ $0.21–0.42 per essay); key assumption: the 9-minute saving is a target, **not yet measured**.

## Monthly running cost by mode (25,000 essays, list prices)

| Mode | Monthly | Per essay | Yearly | POC cap + 24 months | API fee/essay |
|---|---:|---:|---:|---:|---:|
| Manual only (no AI) | $0–$0 | $0.000–0.000 | $0–$0 | $0–$0 | $0.00000–0.00000 |
| Human review + local ML suggestions | $5,100–$10,300 | $0.204–0.412 | $61,200–$123,600 | $167,400–$292,200 | $0.00000–0.00000 |
| Human review + local LLM (Qwen2.5-7B) + ML | $5,211–$10,508 | $0.208–0.420 | $62,526–$126,093 | $170,053–$297,186 | $0.00000–0.00000 |
| Human review + hosted API (Claude Haiku 5.5 price scenario) | $5,108–$10,313 | $0.204–0.413 | $61,297–$123,754 | $167,593–$292,509 | $0.00032–0.00051 |
| Human review + hosted API (Claude Sonnet 5.5 price scenario) | $5,261–$10,557 | $0.210–0.422 | $63,131–$126,690 | $171,262–$298,379 | $0.00644–0.01030 |

## Stress scenarios (monthly)

| Mode | ×1 volume, ×2 external prices | ×3 volume, ×1 prices | ×3 volume, ×2 prices |
|---|---:|---:|---:|
| Human review + local ML suggestions | $5,200–$10,600 | $5,100–$10,300 | $5,200–$10,600 |
| Human review + local LLM (Qwen2.5-7B) + ML | $5,421–$11,015 | $5,334–$10,534 | $5,669–$11,069 |
| Human review + hosted API (Claude Haiku 5.5 price scenario) | $5,216–$10,626 | $5,124–$10,339 | $5,248–$10,677 |
| Human review + hosted API (Claude Sonnet 5.5 price scenario) | $5,522–$11,115 | $5,583–$11,072 | $6,166–$12,145 |

## Sensitivity: minutes actually saved per essay (base mode)

| Minutes saved | Capacity h/month | Cost per released hour | Capacity value equivalent* |
|---:|---:|---:|---:|
| 0 | 0 | no capacity: pure cost | $0 |
| 2 | 833 | $6.25–12.61 | $17,105 |
| 5 | 2,083 | $2.50–5.04 | $42,763 |
| 9 | 3,750 | $1.39–2.80 | $76,974 |

*At the pay-equivalent rate $20.53/h (piece rate ÷ 19 min). It is a capacity value, **not cash saved**: pay per essay is unchanged.

## Links to measurement

- LLM tokens/attempt (mean, n=12 dev attempts): 1,368 in / 370 out; attempts/work 1.00; median latency 27.4 s (one laptop, not an SLA).
- Local ML median latency 15 ms/work (test campaign).
- Local Qwen external fee: null (no provider bill). Hardware, electricity and hosting are counted separately as assumptions.
- Pitch reproduction: $0.23–0.51/essay ($5,750–$12,750/month) — same formula, pitch inputs.

## Not included / unknown

- Production integration with the LMS (pitch: one-off, excluded). Policy/legal review. Instructor training time.
- Real review-time change, turnaround and completion effects: unmeasured; a live study is required.
- Hosted-API quality: never measured; price rows are scenarios only.
