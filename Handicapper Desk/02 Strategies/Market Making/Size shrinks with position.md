---
type: "strategy"
family: "market-making"
rank: 11
status: "tested"
as_form: "simplified + size logic"
model: "[[Simplified inventory model]]"
extends_reference_repo: true
net_units: -0.339
net_units_strict: -0.229
net_units_generous: -0.362
fee_units: 0.213
cents_per_100: -219.913
fill_rate: 0.000
win_rate: 0.125
max_drawdown: 0.339
avg_inventory: 0.191
turnover: 231
sharpe: -1.580
games: 244
earlier_half_units: -0.147
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Size shrinks with position

simplified + size logic

## Settings

| setting | value |
|---|---|
| size_mode | inv |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.23 | 0.11 | -251.0 | 0.0% | 0.26 | 0.1 | 137 |
| queue model | -0.34 | 0.21 | -219.9 | 0.0% | 0.34 | 0.2 | 231 |
| generous | -0.36 | 0.32 | -93.6 | 0.1% | 0.36 | 0.2 | 579 |

By sport (queue model): EPL -0.01, NBA -0.29, NCAAF -0.03, NCAAMB +0.00, NFL +0.00, NHL -0.01

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.04, -0.02, -0.02, -0.03, -0.03, -0.03, -0.04, -0.04, -0.03, -0.04, -0.05, -0.05, -0.12, -0.12, -0.12, -0.12, -0.13, -0.13, -0.13, -0.13, -0.13, -0.13, -0.13, -0.13, -0.13, -0.34]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
