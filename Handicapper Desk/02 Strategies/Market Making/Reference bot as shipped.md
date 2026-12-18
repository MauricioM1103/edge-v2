---
type: "strategy"
family: "market-making"
rank: 19
status: "tested"
as_form: "rodlaf: its Avellaneda-Stoikov form"
model: "[[Reference bot model]]"
extends_reference_repo: true
net_units: -1.168
net_units_strict: -0.655
net_units_generous: -0.891
fee_units: 0.873
cents_per_100: -172.098
fill_rate: 0.001
win_rate: 0.057
max_drawdown: 1.168
avg_inventory: 0.766
turnover: 1017
sharpe: -4.378
games: 244
earlier_half_units: -0.973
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
| strict | -0.65 | 0.32 | -309.3 | 0.0% | 0.65 | 0.3 | 318 |
| queue model | -1.17 | 0.87 | -172.1 | 0.1% | 1.17 | 0.8 | 1018 |
| generous | -0.89 | 2.48 | -28.6 | 0.5% | 0.93 | 2.1 | 4666 |

By sport (queue model): EPL -0.14, NBA -0.50, NCAAF -0.19, NCAAMB -0.02, NFL -0.12, NHL -0.20

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.01, -0.13, -0.13, -0.13, -0.18, -0.22, -0.27, -0.33, -0.33, -0.36, -0.38, -0.43, -0.44, -0.64, -0.68, -0.70, -0.72, -0.78, -0.78, -0.81, -0.84, -0.86, -0.94, -0.94, -0.96, -0.97, -1.17]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Reference bot model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
