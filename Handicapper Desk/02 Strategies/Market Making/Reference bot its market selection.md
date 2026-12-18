---
type: "strategy"
family: "market-making"
rank: 14
status: "tested"
as_form: "rodlaf: volume-and-spread score"
model: "[[Reference bot model]]"
extends_reference_repo: true
net_units: -0.497
net_units_strict: -0.197
net_units_generous: -0.553
fee_units: 0.390
cents_per_100: -169.318
fill_rate: 0.001
win_rate: 0.030
max_drawdown: 0.497
avg_inventory: 0.802
turnover: 440
sharpe: -2.761
games: 99
earlier_half_units: -0.462
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Reference bot, its market selection

rodlaf: volume-and-spread score

## Settings

| setting | value |
|---|---|
| gamma | 0.2 |
| k | 150.0 |
| model | ref |
| select | ref |
| sigma | 0.1 |
| skew | 0.001 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.20 | 0.09 | -296.0 | 0.0% | 0.20 | 0.3 | 100 |
| queue model | -0.50 | 0.39 | -169.3 | 0.1% | 0.50 | 0.8 | 440 |
| generous | -0.55 | 1.01 | -44.4 | 0.4% | 0.55 | 1.8 | 1868 |

By sport (queue model): EPL -0.12, NBA -0.12, NCAAF -0.13, NCAAMB -0.01, NFL -0.10, NHL -0.03

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-26", "11-27", "11-28", "11-29", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.08, -0.08, -0.08, -0.09, -0.11, -0.14, -0.14, -0.14, -0.15, -0.15, -0.31, -0.32, -0.33, -0.33, -0.33, -0.37, -0.37, -0.39, -0.48, -0.48, -0.48, -0.48, -0.50]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Reference bot model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
