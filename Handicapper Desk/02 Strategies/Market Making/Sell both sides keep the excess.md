---
type: "strategy"
family: "market-making"
rank: 2
status: "tested"
as_form: "pair, unmatched side held to the result"
model: "[[Pair selling model]]"
extends_reference_repo: false
net_units: 5.184
net_units_strict: 0.554
net_units_generous: 14.912
fee_units: 5.925
cents_per_100: 38.120
fill_rate: 0.125
win_rate: 0.679
max_drawdown: 5.813
avg_inventory: 4.643
turnover: 20400
sharpe: 0.613
games: 230
earlier_half_units: 11.962
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Sell both sides, keep the excess

pair, unmatched side held to the result

## Settings

| setting | value |
|---|---|
| max_imb | 50 |
| min_sum | 102 |
| window | pre_hold |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +0.55 | 0.10 | +267.1 | 0.2% | 1.37 | 0.3 | 311 |
| queue model | +5.18 | 5.93 | +38.1 | 12.5% | 5.81 | 4.6 | 20400 |
| generous | +14.91 | 11.69 | +56.9 | 43.7% | 2.94 | 6.0 | 39327 |

By sport (queue model): EPL +0.00, NBA -6.45, NCAAF +8.86, NCAAMB -1.14, NFL +1.92, NHL +1.99

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [1.57, 2.80, 2.72, 2.85, 4.06, 3.10, 3.81, 4.95, 5.10, 4.43, 3.51, 7.58, 4.86, 4.39, 7.65, 7.69, 7.82, 5.94, 6.06, 6.06, 7.04, 7.93, 9.51, 9.51, 9.51, 9.69, 5.18]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Pair selling model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
