---
type: "strategy"
family: "market-making"
rank: 3
status: "tested"
as_form: "new: two markets of one game, no view on the result"
model: "[[Pair selling model]]"
extends_reference_repo: false
net_units: 3.968
net_units_strict: -0.561
net_units_generous: 12.428
fee_units: 8.049
cents_per_100: 26.404
fill_rate: 0.125
win_rate: 0.623
max_drawdown: 0.334
avg_inventory: 4.643
turnover: 22542
sharpe: 3.996
games: 230
earlier_half_units: 4.964
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Sell both sides (pair)

new: two markets of one game, no view on the result

## Settings

| setting | value |
|---|---|
| max_imb | 50 |
| min_sum | 102 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.56 | 0.35 | -154.9 | 0.2% | 0.56 | 0.3 | 543 |
| queue model | +3.97 | 8.05 | +26.4 | 12.5% | 0.33 | 4.6 | 22542 |
| generous | +12.43 | 13.12 | +45.8 | 43.7% | 0.09 | 6.0 | 40691 |

By sport (queue model): EPL +0.00, NBA +1.66, NCAAF +1.24, NCAAMB -0.06, NFL +1.22, NHL -0.10

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.03, 0.55, 0.57, 0.70, 0.83, 0.59, 0.89, 1.20, 1.35, 1.50, 1.52, 1.45, 1.38, 1.79, 2.15, 2.19, 2.32, 2.77, 2.89, 2.89, 2.94, 3.15, 3.40, 3.40, 3.40, 3.41, 3.97]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Pair selling model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
