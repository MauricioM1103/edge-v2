---
type: "strategy"
rank: 9
status: "tested"
as_form: "simplified + size logic"
extends_reference_repo: true
net_units: -0.068
net_units_strict: -0.197
net_units_generous: -0.138
fee_units: 0.278
cents_per_100: -26.502
fill_rate: 0.001
win_rate: 0.300
max_drawdown: 0.192
avg_inventory: 0.210
turnover: 383
sharpe: -0.296
games: 244
earlier_half_units: -0.419
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Size shrinks with volatility

simplified + size logic

## Settings

| setting | value |
|---|---|
| size_mode | vol |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.20 | 0.21 | -102.2 | 0.1% | 0.35 | 0.2 | 289 |
| queue model | -0.07 | 0.28 | -26.5 | 0.1% | 0.19 | 0.2 | 383 |
| generous | -0.14 | 0.42 | -26.0 | 0.2% | 0.23 | 0.2 | 795 |

By sport (queue model): EPL -0.01, NBA -0.27, NCAAF +0.21, NCAAMB +0.00, NFL +0.00, NHL -0.01

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.06, 0.03, 0.04, 0.04, 0.03, 0.03, 0.03, 0.02, 0.02, 0.03, 0.02, 0.01, 0.01, 0.12, 0.12, 0.12, 0.12, 0.11, 0.11, 0.11, 0.11, 0.11, 0.11, 0.11, 0.11, 0.11, -0.07]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
