---
type: "strategy"
rank: 16
status: "tested"
as_form: "simplified + tape imbalance"
extends_reference_repo: false
net_units: -1.271
net_units_strict: -0.975
net_units_generous: -0.860
fee_units: 0.577
cents_per_100: -147.048
fill_rate: 0.001
win_rate: 0.130
max_drawdown: 1.289
avg_inventory: 0.277
turnover: 1296
sharpe: -1.418
games: 244
earlier_half_units: -0.543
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
| strict | -0.98 | 0.44 | -132.7 | 0.1% | 1.01 | 0.2 | 1102 |
| queue model | -1.27 | 0.58 | -147.0 | 0.1% | 1.29 | 0.3 | 1296 |
| generous | -0.86 | 0.97 | -48.7 | 0.3% | 0.89 | 0.5 | 2648 |

By sport (queue model): EPL -0.02, NBA -0.32, NCAAF -0.88, NCAAMB +0.00, NFL +0.00, NHL -0.05

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.02, -0.02, -0.01, -0.01, -0.02, -0.04, -0.11, -0.12, -0.12, -0.11, -0.12, -0.15, -0.15, -1.06, -1.06, -1.06, -1.06, -1.07, -1.07, -1.07, -1.07, -1.08, -1.08, -1.08, -1.08, -1.08, -1.27]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
