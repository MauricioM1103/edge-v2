---
type: "strategy"
rank: 1
status: "tested"
as_form: "hybrid: rest only on the cheap side, hold"
extends_reference_repo: false
net_units: 19.039
net_units_strict: 6.539
net_units_generous: 21.274
fee_units: 10.312
cents_per_100: 85.109
fill_rate: 0.112
win_rate: 0.446
max_drawdown: 9.359
avg_inventory: 4.746
turnover: 33555
sharpe: 1.459
games: 170
earlier_half_units: -10.087
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# One-sided value maker

hybrid: rest only on the cheap side, hold

## Settings

| setting | value |
|---|---|
| model | touch |
| one_sided | 1.0 |
| window | pre_hold |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +6.54 | 0.60 | +439.7 | 1.1% | 2.43 | 0.7 | 2230 |
| queue model | +19.04 | 10.31 | +85.1 | 11.2% | 9.36 | 4.7 | 33556 |
| generous | +21.27 | 20.28 | +46.2 | 28.0% | 9.14 | 6.9 | 69129 |

By sport (queue model): EPL +15.14, NBA -4.71, NCAAF +9.93, NCAAMB +0.00, NFL +0.73, NHL -2.05

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06"]
series:
  - title: "cumulative units"
    data: [1.93, -1.99, -2.46, -3.64, -2.67, -2.01, 4.49, 11.47, 11.27, 13.70, 14.05, 10.21, 6.85, 5.97, 8.63, 10.58, 10.97, 10.97, 11.31, 15.75, 19.04]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
