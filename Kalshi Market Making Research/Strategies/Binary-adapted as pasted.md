---
type: "strategy"
rank: 20
status: "tested"
as_form: "binary form, your defaults"
extends_reference_repo: false
net_units: -2.490
net_units_strict: -2.135
net_units_generous: -0.442
fee_units: 1.728
cents_per_100: -78.595
fill_rate: 0.005
win_rate: 0.212
max_drawdown: 2.490
avg_inventory: 0.648
turnover: 4753
sharpe: -1.774
games: 244
earlier_half_units: -1.219
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Binary-adapted as pasted

binary form, your defaults

## Settings

| setting | value |
|---|---|
| model | binary_raw |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -2.13 | 0.70 | -163.9 | 0.2% | 2.13 | 0.2 | 1954 |
| queue model | -2.49 | 1.73 | -78.6 | 0.5% | 2.49 | 0.6 | 4753 |
| generous | -0.44 | 8.55 | -2.4 | 2.8% | 1.22 | 1.4 | 27877 |

By sport (queue model): EPL -0.09, NBA -0.61, NCAAF -1.62, NCAAMB -0.01, NFL -0.04, NHL -0.12

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.09, -0.12, -0.12, -0.12, -0.17, -0.17, -0.32, -0.38, -0.38, -0.42, -0.46, -0.53, -0.53, -1.97, -2.01, -2.01, -2.01, -2.10, -2.10, -2.14, -2.18, -2.19, -2.24, -2.24, -2.25, -2.27, -2.49]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
