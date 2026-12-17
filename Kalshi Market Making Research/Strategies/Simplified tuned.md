---
type: "strategy"
rank: 15
status: "tested"
as_form: "simplified form"
extends_reference_repo: false
net_units: -0.978
net_units_strict: -0.795
net_units_generous: -0.743
fee_units: 0.512
cents_per_100: -118.817
fill_rate: 0.001
win_rate: 0.200
max_drawdown: 0.989
avg_inventory: 0.228
turnover: 1234
sharpe: -1.513
games: 244
earlier_half_units: -0.396
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Simplified, tuned

simplified form

## Settings

| setting | value |
|---|---|
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.80 | 0.42 | -113.0 | 0.1% | 0.82 | 0.2 | 1055 |
| queue model | -0.98 | 0.51 | -118.8 | 0.1% | 0.99 | 0.2 | 1234 |
| generous | -0.74 | 0.73 | -54.1 | 0.2% | 0.82 | 0.2 | 2061 |

By sport (queue model): EPL -0.01, NBA -0.31, NCAAF -0.65, NCAAMB +0.00, NFL +0.00, NHL -0.01

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.01, -0.03, -0.01, -0.01, -0.02, -0.02, -0.10, -0.10, -0.10, -0.09, -0.10, -0.12, -0.12, -0.74, -0.74, -0.74, -0.74, -0.76, -0.76, -0.76, -0.76, -0.76, -0.76, -0.76, -0.76, -0.76, -0.98]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
