---
type: "strategy"
family: "market-making"
rank: 25
status: "tested"
as_form: "simplified, in-play too"
model: "[[Simplified inventory model]]"
extends_reference_repo: false
net_units: -20.348
net_units_strict: -21.949
net_units_generous: -8.157
fee_units: 7.202
cents_per_100: -109.175
fill_rate: 0.064
win_rate: 0.153
max_drawdown: 20.685
avg_inventory: 1.861
turnover: 27957
sharpe: -2.497
games: 60
earlier_half_units: 0.000
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Quote through the game

simplified, in-play too

## Settings

| setting | value |
|---|---|
| spread | 0.04 |
| window | all |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -21.95 | 6.52 | -132.3 | 5.9% | 22.06 | 2.0 | 24884 |
| queue model | -20.35 | 7.20 | -109.2 | 6.4% | 20.68 | 1.9 | 27957 |
| generous | -8.16 | 9.45 | -32.6 | 8.6% | 9.04 | 1.7 | 37484 |

By sport (queue model): EPL -1.91, NBA -4.61, NCAAF -3.52, NCAAMB -3.29, NFL -3.13, NHL -3.88

**Equity curve (queue model)**

```chart
type: line
labels: ["12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.34, -1.96, -6.99, -7.41, -7.93, -11.19, -20.35]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
