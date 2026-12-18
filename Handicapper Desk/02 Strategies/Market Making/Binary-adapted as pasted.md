---
type: "strategy"
family: "market-making"
rank: 17
status: "tested"
as_form: "binary form, your defaults"
model: "[[Binary-adapted model]]"
extends_reference_repo: false
net_units: -1.079
net_units_strict: -0.771
net_units_generous: 0.687
fee_units: 1.409
cents_per_100: -46.637
fill_rate: 0.003
win_rate: 0.212
max_drawdown: 1.079
avg_inventory: 0.631
turnover: 3469
sharpe: -3.967
games: 244
earlier_half_units: -0.717
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Binary-adapted as pasted

binary form, your defaults

## Settings

| setting | value |
|---|---|
| model | binary_raw |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.77 | 0.35 | -161.8 | 0.1% | 0.77 | 0.1 | 715 |
| queue model | -1.08 | 1.41 | -46.6 | 0.3% | 1.08 | 0.6 | 3469 |
| generous | +0.69 | 7.98 | +4.0 | 2.6% | 0.12 | 1.3 | 25781 |

By sport (queue model): EPL -0.09, NBA -0.61, NCAAF -0.18, NCAAMB -0.01, NFL -0.06, NHL -0.12

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.03, -0.06, -0.06, -0.06, -0.11, -0.11, -0.16, -0.22, -0.22, -0.26, -0.30, -0.36, -0.36, -0.54, -0.57, -0.57, -0.57, -0.67, -0.67, -0.70, -0.75, -0.75, -0.82, -0.82, -0.84, -0.85, -1.08]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Binary-adapted model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
