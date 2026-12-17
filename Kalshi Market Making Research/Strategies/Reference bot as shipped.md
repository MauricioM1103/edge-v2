---
type: "strategy"
rank: 14
status: "tested"
as_form: "rodlaf: its Avellaneda-Stoikov form"
extends_reference_repo: true
net_units: -0.966
net_units_strict: -0.633
net_units_generous: -0.667
fee_units: 1.062
cents_per_100: -81.365
fill_rate: 0.002
win_rate: 0.085
max_drawdown: 0.966
avg_inventory: 0.804
turnover: 1780
sharpe: -4.374
games: 244
earlier_half_units: -1.211
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Reference bot as shipped

rodlaf: its Avellaneda-Stoikov form

## Settings

| setting | value |
|---|---|
| gamma | 0.2 |
| k | 150.0 |
| model | ref |
| sigma | 0.1 |
| skew | 0.001 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.63 | 0.58 | -83.3 | 0.1% | 0.67 | 0.3 | 1139 |
| queue model | -0.97 | 1.06 | -81.4 | 0.2% | 0.97 | 0.8 | 1780 |
| generous | -0.67 | 2.69 | -18.1 | 0.5% | 0.79 | 2.2 | 5536 |

By sport (queue model): EPL -0.14, NBA -0.50, NCAAF -0.02, NCAAMB -0.02, NFL -0.09, NHL -0.20

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.02, -0.15, -0.15, -0.15, -0.20, -0.24, -0.31, -0.37, -0.37, -0.40, -0.41, -0.46, -0.48, -0.46, -0.51, -0.52, -0.54, -0.60, -0.60, -0.63, -0.66, -0.68, -0.74, -0.74, -0.76, -0.77, -0.97]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
