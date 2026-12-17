---
type: "strategy"
rank: 13
status: "tested"
as_form: "simplified + size logic"
extends_reference_repo: true
net_units: -0.788
net_units_strict: -0.678
net_units_generous: -0.659
fee_units: 0.477
cents_per_100: -106.396
fill_rate: 0.001
win_rate: 0.200
max_drawdown: 0.836
avg_inventory: 0.236
turnover: 1111
sharpe: -1.493
games: 244
earlier_half_units: -0.350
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
| strict | -0.68 | 0.38 | -111.8 | 0.1% | 0.74 | 0.2 | 909 |
| queue model | -0.79 | 0.48 | -106.4 | 0.1% | 0.84 | 0.2 | 1112 |
| generous | -0.66 | 0.70 | -53.1 | 0.2% | 0.76 | 0.2 | 1861 |

By sport (queue model): EPL -0.01, NBA -0.29, NCAAF -0.48, NCAAMB +0.00, NFL +0.00, NHL -0.01

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.05, 0.01, 0.02, 0.02, 0.01, 0.01, -0.05, -0.06, -0.06, -0.05, -0.06, -0.07, -0.07, -0.57, -0.57, -0.57, -0.57, -0.58, -0.58, -0.58, -0.58, -0.58, -0.58, -0.58, -0.58, -0.58, -0.79]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
