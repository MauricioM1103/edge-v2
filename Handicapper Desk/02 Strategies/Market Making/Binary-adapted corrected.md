---
type: "strategy"
family: "market-making"
rank: 16
status: "tested"
as_form: "binary form: pressure grows to the start, guard, cap 30"
model: "[[Binary-adapted model]]"
extends_reference_repo: false
net_units: -0.770
net_units_strict: -0.551
net_units_generous: 0.056
fee_units: 0.701
cents_per_100: -85.384
fill_rate: 0.001
win_rate: 0.212
max_drawdown: 0.770
avg_inventory: 0.555
turnover: 1352
sharpe: -3.760
games: 244
earlier_half_units: -0.586
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Binary-adapted, corrected

binary form: pressure grows to the start, guard, cap 30

## Settings

| setting | value |
|---|---|
| edge_asym | True |
| guard | 3 |
| max_pos | 30 |
| model | binary |
| skew | 0.0025 |
| spread | 0.03 |
| terminal | 0.02 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.55 | 0.28 | -190.7 | 0.0% | 0.55 | 0.2 | 434 |
| queue model | -0.77 | 0.70 | -85.4 | 0.1% | 0.77 | 0.6 | 1352 |
| generous | +0.06 | 2.67 | +1.1 | 0.8% | 0.23 | 1.2 | 7907 |

By sport (queue model): EPL -0.08, NBA -0.37, NCAAF -0.15, NCAAMB -0.01, NFL -0.03, NHL -0.13

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.01, -0.05, -0.04, -0.04, -0.09, -0.12, -0.16, -0.19, -0.19, -0.22, -0.23, -0.27, -0.27, -0.45, -0.47, -0.47, -0.47, -0.54, -0.54, -0.57, -0.60, -0.61, -0.63, -0.63, -0.64, -0.66, -0.77]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Binary-adapted model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
