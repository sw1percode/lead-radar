# LLM cost

Cost is tracked per call in Postgres (`runs` metrics) and shown on the dashboard.
This page explains the estimate. The numbers are filled in at stage 6 from measured token counts.

## Method

```
cost_per_run   = Σ_calls (input_tokens × input_price + output_tokens × output_price)
calls_per_run  = new_companies × (1 extraction + 1 scoring) + top_leads × 1 outreach draft
cost_per_month = cost_per_run × runs_per_month
```

Only new or changed companies hit the LLM. Rule-based filtering runs first and drops non-routine roles
for free.

## Estimate

| | Value |
|---|---|
| Model | stage 6 |
| Avg tokens per call (in / out) | stage 6 |
| New companies per run | stage 6 |
| Cost per run | stage 6 |
| Cost per month (1 run/day) | stage 6 |

`LLM_MONTHLY_BUDGET_USD` stops scoring when the month's spend reaches the cap.
