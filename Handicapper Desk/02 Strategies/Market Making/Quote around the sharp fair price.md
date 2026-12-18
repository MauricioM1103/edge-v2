---
type: "strategy"
family: "market-making"
rank: 15
status: "tested"
as_form: "hybrid: value-centred quotes"
model: "[[Sharp fair value model]]"
extends_reference_repo: false
net_units: -0.557
net_units_strict: -0.388
net_units_generous: -0.868
fee_units: 0.563
cents_per_100: -179.837
fill_rate: 0.001
win_rate: 0.062
max_drawdown: 0.557
avg_inventory: 0.504
turnover: 464
sharpe: -2.560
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
| strict | -0.39 | 0.25 | -293.2 | 0.0% | 0.39 | 0.3 | 198 |
| queue model | -0.56 | 0.56 | -179.8 | 0.1% | 0.56 | 0.5 | 464 |
| generous | -0.87 | 0.91 | -168.3 | 0.2% | 0.87 | 1.0 | 774 |

By sport (queue model): EPL -0.05, NBA -0.24, NCAAF -0.12, NCAAMB +0.00, NFL -0.05, NHL -0.09

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06"]
series:
  - title: "cumulative units"
    data: [-0.02, -0.08, -0.10, -0.10, -0.14, -0.14, -0.17, -0.20, -0.22, -0.18, -0.19, -0.20, -0.20, -0.42, -0.47, -0.49, -0.49, -0.53, -0.53, -0.55, -0.56]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Sharp fair value model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
