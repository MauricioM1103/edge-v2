---
type: "strategy"
family: "market-making"
rank: 18
status: "tested"
as_form: "simplified form, your defaults"
model: "[[Simplified inventory model]]"
extends_reference_repo: false
net_units: -1.099
net_units_strict: -0.739
net_units_generous: 1.134
fee_units: 1.104
cents_per_100: -67.991
fill_rate: 0.002
win_rate: 0.247
max_drawdown: 1.099
avg_inventory: 0.588
turnover: 2424
sharpe: -3.021
games: 244
earlier_half_units: -0.625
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
| strict | -0.74 | 0.32 | -189.7 | 0.1% | 0.74 | 0.2 | 585 |
| queue model | -1.10 | 1.10 | -68.0 | 0.2% | 1.10 | 0.6 | 2424 |
| generous | +1.13 | 4.63 | +12.1 | 1.4% | 0.11 | 1.4 | 14034 |

By sport (queue model): EPL -0.07, NBA -0.72, NCAAF -0.10, NCAAMB -0.01, NFL -0.07, NHL -0.12

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.01, -0.05, -0.05, -0.05, -0.09, -0.12, -0.17, -0.23, -0.23, -0.26, -0.29, -0.37, -0.37, -0.50, -0.52, -0.51, -0.51, -0.60, -0.60, -0.64, -0.65, -0.66, -0.71, -0.71, -0.73, -0.74, -1.10]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
