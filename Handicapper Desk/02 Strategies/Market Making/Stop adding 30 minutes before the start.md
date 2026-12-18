---
type: "strategy"
family: "market-making"
rank: 8
status: "tested"
as_form: "simplified + pre-start wind-down"
model: "[[Simplified inventory model]]"
extends_reference_repo: true
net_units: -0.306
net_units_strict: -0.245
net_units_generous: -0.265
fee_units: 0.153
cents_per_100: -229.500
fill_rate: 0.000
win_rate: 0.167
max_drawdown: 0.306
avg_inventory: 0.182
turnover: 200
sharpe: -1.441
games: 244
earlier_half_units: -0.145
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Stop adding 30 minutes before the start

simplified + pre-start wind-down

## Settings

| setting | value |
|---|---|
| spread | 0.04 |
| stop_add | 30 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.25 | 0.11 | -257.9 | 0.0% | 0.27 | 0.1 | 143 |
| queue model | -0.31 | 0.15 | -229.5 | 0.0% | 0.31 | 0.2 | 200 |
| generous | -0.27 | 0.23 | -72.7 | 0.1% | 0.27 | 0.1 | 547 |

By sport (queue model): EPL -0.01, NBA -0.30, NCAAF +0.00, NCAAMB +0.00, NFL +0.00, NHL -0.00

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.04, -0.03, -0.03, -0.03, -0.03, -0.03, -0.03, -0.03, -0.02, -0.03, -0.04, -0.04, -0.08, -0.08, -0.08, -0.08, -0.10, -0.10, -0.10, -0.10, -0.10, -0.10, -0.10, -0.10, -0.10, -0.31]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
