---
type: "strategy"
family: "market-making"
rank: 13
status: "tested"
as_form: "simplified + tape imbalance"
model: "[[Simplified inventory model]]"
extends_reference_repo: false
net_units: -0.425
net_units_strict: -0.288
net_units_generous: -0.283
fee_units: 0.265
cents_per_100: -245.385
fill_rate: 0.000
win_rate: 0.105
max_drawdown: 0.425
avg_inventory: 0.236
turnover: 260
sharpe: -1.988
games: 244
earlier_half_units: -0.164
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Lean with order flow

simplified + tape imbalance

## Settings

| setting | value |
|---|---|
| flow_beta | 0.5 |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.29 | 0.14 | -265.6 | 0.0% | 0.32 | 0.1 | 163 |
| queue model | -0.43 | 0.27 | -245.4 | 0.0% | 0.43 | 0.2 | 260 |
| generous | -0.28 | 0.54 | -36.3 | 0.1% | 0.29 | 0.5 | 1168 |

By sport (queue model): EPL -0.02, NBA -0.32, NCAAF -0.04, NCAAMB +0.00, NFL +0.00, NHL -0.05

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.04, -0.03, -0.03, -0.03, -0.06, -0.06, -0.06, -0.06, -0.05, -0.06, -0.10, -0.10, -0.21, -0.21, -0.21, -0.21, -0.22, -0.22, -0.22, -0.22, -0.24, -0.24, -0.24, -0.24, -0.24, -0.43]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
