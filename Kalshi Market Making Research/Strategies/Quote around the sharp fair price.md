---
type: "strategy"
rank: 18
status: "tested"
as_form: "hybrid: value-centred quotes"
extends_reference_repo: false
net_units: -2.061
net_units_strict: -2.025
net_units_generous: -2.238
fee_units: 0.837
cents_per_100: -263.214
fill_rate: 0.003
win_rate: 0.147
max_drawdown: 2.061
avg_inventory: 0.679
turnover: 1174
sharpe: -1.234
games: 170
earlier_half_units: -0.789
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Quote around the sharp fair price

hybrid: value-centred quotes

## Settings

| setting | value |
|---|---|
| fair_w | 0.5 |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -2.02 | 0.53 | -371.2 | 0.2% | 2.02 | 0.5 | 818 |
| queue model | -2.06 | 0.84 | -263.2 | 0.3% | 2.06 | 0.7 | 1175 |
| generous | -2.24 | 1.22 | -202.5 | 0.4% | 2.31 | 1.2 | 1658 |

By sport (queue model): EPL -0.05, NBA -0.24, NCAAF -1.63, NCAAMB +0.00, NFL -0.05, NHL -0.09

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06"]
series:
  - title: "cumulative units"
    data: [-0.10, -0.15, -0.17, -0.17, -0.20, -0.20, -0.17, -0.20, -0.22, -0.19, -0.20, -0.21, -0.21, -1.93, -1.98, -1.99, -1.99, -2.04, -2.04, -2.05, -2.06]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
