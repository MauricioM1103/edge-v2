---
type: "strategy"
rank: 11
status: "tested"
as_form: "binary form: pressure grows to the start, guard, cap 30"
extends_reference_repo: false
net_units: -0.376
net_units_strict: -0.159
net_units_generous: 0.524
fee_units: 0.745
cents_per_100: -37.702
fill_rate: 0.001
win_rate: 0.269
max_drawdown: 0.470
avg_inventory: 0.573
turnover: 1494
sharpe: -1.804
games: 244
earlier_half_units: -0.893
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
| strict | -0.16 | 0.34 | -39.6 | 0.1% | 0.33 | 0.2 | 603 |
| queue model | -0.38 | 0.75 | -37.7 | 0.1% | 0.47 | 0.6 | 1494 |
| generous | +0.52 | 2.66 | +9.9 | 0.8% | 0.21 | 1.3 | 7935 |

By sport (queue model): EPL -0.08, NBA -0.37, NCAAF +0.24, NCAAMB -0.01, NFL -0.02, NHL -0.13

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.09, 0.05, 0.06, 0.06, 0.01, -0.02, -0.06, -0.09, -0.09, -0.12, -0.14, -0.17, -0.17, -0.07, -0.08, -0.08, -0.08, -0.15, -0.15, -0.19, -0.21, -0.22, -0.23, -0.23, -0.25, -0.26, -0.38]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
