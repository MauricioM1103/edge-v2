---
type: "strategy"
rank: 3
status: "tested"
as_form: "new: two markets of one game, no view on the result"
extends_reference_repo: false
net_units: 5.416
net_units_strict: 0.118
net_units_generous: 13.305
fee_units: 8.045
cents_per_100: 35.498
fill_rate: 0.127
win_rate: 0.644
max_drawdown: 0.334
avg_inventory: 4.693
turnover: 22887
sharpe: 2.632
games: 230
earlier_half_units: 4.663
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
| strict | +0.12 | 0.56 | +14.5 | 0.5% | 0.54 | 0.3 | 1214 |
| queue model | +5.42 | 8.05 | +35.5 | 12.7% | 0.33 | 4.7 | 22888 |
| generous | +13.30 | 13.03 | +49.1 | 43.7% | 0.09 | 6.0 | 40607 |

By sport (queue model): EPL +0.00, NBA +1.66, NCAAF +2.74, NCAAMB -0.09, NFL +1.20, NHL -0.10

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.06, 0.51, 0.52, 0.65, 0.78, 0.54, 0.82, 1.13, 1.28, 1.43, 1.45, 1.38, 1.31, 3.29, 3.66, 3.68, 3.81, 4.26, 4.38, 4.38, 4.43, 4.64, 4.88, 4.88, 4.88, 4.89, 5.42]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
