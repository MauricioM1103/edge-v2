---
type: "strategy"
family: "market-making"
rank: 1
status: "tested"
as_form: "hybrid: rest only on the cheap side, hold"
model: "[[Sharp fair value model]]"
extends_reference_repo: false
net_units: 19.856
net_units_strict: 6.017
net_units_generous: 22.568
fee_units: 10.300
cents_per_100: 89.733
fill_rate: 0.109
win_rate: 0.459
max_drawdown: 9.631
avg_inventory: 4.985
turnover: 33192
sharpe: 1.441
games: 170
earlier_half_units: -8.713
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
| strict | +6.02 | 0.29 | +879.1 | 0.5% | 2.30 | 0.6 | 1027 |
| queue model | +19.86 | 10.30 | +89.7 | 10.9% | 9.63 | 5.0 | 33193 |
| generous | +22.57 | 20.21 | +49.8 | 27.4% | 9.87 | 7.1 | 67999 |

By sport (queue model): EPL +15.14, NBA -4.71, NCAAF +10.41, NCAAMB +0.00, NFL +1.06, NHL -2.05

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06"]
series:
  - title: "cumulative units"
    data: [3.97, 0.04, -0.42, -1.60, -0.64, 0.03, 6.79, 13.77, 13.57, 16.00, 16.35, 12.51, 9.15, 6.72, 9.40, 11.40, 11.79, 11.79, 12.13, 16.57, 19.86]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Sharp fair value model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
