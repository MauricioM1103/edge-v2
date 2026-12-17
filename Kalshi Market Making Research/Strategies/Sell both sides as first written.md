---
type: "strategy"
rank: 4
status: "tested"
as_form: "pair at default settings"
extends_reference_repo: false
net_units: 1.112
net_units_strict: -7.323
net_units_generous: 7.824
fee_units: 20.311
cents_per_100: 2.491
fill_rate: 0.086
win_rate: 0.500
max_drawdown: 1.494
avg_inventory: 10.889
turnover: 66982
sharpe: 0.718
games: 230
earlier_half_units: 2.543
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
| strict | -7.32 | 4.17 | -125.3 | 0.6% | 7.32 | 4.4 | 8768 |
| queue model | +1.11 | 20.31 | +2.5 | 8.6% | 1.49 | 10.9 | 66983 |
| generous | +7.82 | 25.03 | +13.8 | 28.7% | 0.05 | 6.8 | 85342 |

By sport (queue model): EPL +0.00, NBA +1.59, NCAAF -0.91, NCAAMB +0.05, NFL +0.77, NHL -0.38

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.01, 0.07, 0.10, 0.18, 0.30, 0.27, 0.22, 0.47, 0.47, 0.54, 0.60, 0.50, 0.39, -0.84, -0.43, -0.40, -0.40, -0.31, -0.31, -0.31, -0.17, 0.14, 0.44, 0.44, 0.45, 0.46, 1.11]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
