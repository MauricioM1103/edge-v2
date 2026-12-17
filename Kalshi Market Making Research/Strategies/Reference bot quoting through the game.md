---
type: "strategy"
rank: 22
status: "tested"
as_form: "rodlaf: how the bot actually runs"
extends_reference_repo: true
net_units: -5.005
net_units_strict: -12.969
net_units_generous: 11.222
fee_units: 3.021
cents_per_100: -53.795
fill_rate: 0.031
win_rate: 0.390
max_drawdown: 7.265
avg_inventory: 6.407
turnover: 13954
sharpe: -0.648
games: 60
earlier_half_units: 0.000
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Reference bot, quoting through the game

rodlaf: how the bot actually runs

## Settings

| setting | value |
|---|---|
| gamma | 0.2 |
| k | 150.0 |
| model | ref |
| sigma | 0.1 |
| skew | 0.001 |
| window | all |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -12.97 | 3.00 | -160.6 | 2.8% | 14.30 | 4.6 | 12111 |
| queue model | -5.00 | 3.02 | -53.8 | 3.1% | 7.26 | 6.4 | 13955 |
| generous | +11.22 | 4.72 | +80.0 | 4.9% | 6.62 | 8.4 | 21043 |

By sport (queue model): EPL -1.70, NBA -2.50, NCAAF -0.59, NCAAMB -2.24, NFL +0.83, NHL +1.20

**Equity curve (queue model)**

```chart
type: line
labels: ["12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.41, -0.57, -1.47, -0.98, -0.57, 2.26, -5.00]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
