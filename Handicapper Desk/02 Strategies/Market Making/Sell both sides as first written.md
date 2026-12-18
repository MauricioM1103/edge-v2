---
type: "strategy"
family: "market-making"
rank: 4
status: "tested"
as_form: "pair at default settings"
model: "[[Pair selling model]]"
extends_reference_repo: false
net_units: 2.760
net_units_strict: -6.053
net_units_generous: 7.909
fee_units: 20.302
cents_per_100: 6.161
fill_rate: 0.087
win_rate: 0.509
max_drawdown: 0.263
avg_inventory: 10.890
turnover: 67207
sharpe: 3.248
games: 230
earlier_half_units: 3.316
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Sell both sides, as first written

pair at default settings

## Settings

Defaults.

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -6.05 | 3.84 | -123.1 | 0.5% | 6.05 | 4.5 | 7374 |
| queue model | +2.76 | 20.30 | +6.2 | 8.7% | 0.26 | 10.9 | 67207 |
| generous | +7.91 | 25.12 | +13.8 | 28.9% | 0.05 | 6.9 | 85683 |

By sport (queue model): EPL +0.00, NBA +1.59, NCAAF +0.70, NCAAMB +0.01, NFL +0.84, NHL -0.38

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.02, 0.06, 0.10, 0.17, 0.29, 0.26, 0.42, 0.65, 0.65, 0.72, 0.77, 0.68, 0.56, 0.78, 1.27, 1.29, 1.29, 1.39, 1.39, 1.39, 1.52, 1.83, 2.13, 2.13, 2.14, 2.15, 2.76]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Pair selling model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
