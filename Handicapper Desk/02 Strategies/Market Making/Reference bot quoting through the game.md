---
type: "strategy"
family: "market-making"
rank: 21
status: "tested"
as_form: "rodlaf: how the bot actually runs"
model: "[[Reference bot model]]"
extends_reference_repo: true
net_units: -6.501
net_units_strict: -13.064
net_units_generous: 9.410
fee_units: 2.997
cents_per_100: -70.386
fill_rate: 0.031
win_rate: 0.390
max_drawdown: 8.044
avg_inventory: 6.415
turnover: 13854
sharpe: -0.824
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
| strict | -13.06 | 3.19 | -153.7 | 2.9% | 14.39 | 4.5 | 12751 |
| queue model | -6.50 | 3.00 | -70.4 | 3.1% | 8.04 | 6.4 | 13855 |
| generous | +9.41 | 4.64 | +68.3 | 4.8% | 6.10 | 8.4 | 20659 |

By sport (queue model): EPL -1.70, NBA -2.50, NCAAF -0.59, NCAAMB -2.26, NFL -0.65, NHL +1.20

**Equity curve (queue model)**

```chart
type: line
labels: ["12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.41, -0.57, -2.95, -2.46, -2.05, 0.78, -6.50]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Reference bot model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
