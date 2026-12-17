---
type: "strategy"
rank: 19
status: "tested"
as_form: "simplified form, your defaults"
extends_reference_repo: false
net_units: -2.488
net_units_strict: -1.873
net_units_generous: 0.123
fee_units: 1.520
cents_per_100: -97.176
fill_rate: 0.004
win_rate: 0.259
max_drawdown: 2.519
avg_inventory: 0.636
turnover: 3841
sharpe: -1.708
games: 244
earlier_half_units: -1.208
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Simplified as pasted

simplified form, your defaults

## Settings

Defaults.

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -1.87 | 0.72 | -145.4 | 0.2% | 1.87 | 0.2 | 1933 |
| queue model | -2.49 | 1.52 | -97.2 | 0.4% | 2.52 | 0.6 | 3841 |
| generous | +0.12 | 5.17 | +1.1 | 1.6% | 1.22 | 1.5 | 16060 |

By sport (queue model): EPL -0.07, NBA -0.72, NCAAF -1.51, NCAAMB -0.01, NFL -0.05, NHL -0.12

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.03, -0.02, -0.01, -0.01, -0.06, -0.09, -0.24, -0.30, -0.30, -0.33, -0.36, -0.44, -0.44, -1.91, -1.93, -1.93, -1.93, -2.01, -2.01, -2.05, -2.06, -2.07, -2.10, -2.10, -2.12, -2.13, -2.49]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
