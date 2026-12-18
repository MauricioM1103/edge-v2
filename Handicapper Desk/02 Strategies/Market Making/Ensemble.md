---
type: "strategy"
family: "market-making"
rank: 6
status: "tested"
as_form: "chosen on earlier games: simplified + wide markets only"
model: "[[Simplified inventory model]]"
extends_reference_repo: false
net_units: 0.000
net_units_strict: 0.000
net_units_generous: 0.000
fee_units: 0.000
cents_per_100: 0.000
fill_rate: 0.000
win_rate: 0.000
max_drawdown: 0.000
avg_inventory: 0.000
turnover: 0
sharpe: 0.000
games: 3
earlier_half_units: 0.000
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Ensemble

chosen on earlier games: simplified + wide markets only

## Settings

| setting | value |
|---|---|
| select | wide |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +0.00 | 0.00 | +0.0 | 0.0% | 0.00 | 0.0 | 0 |
| queue model | +0.00 | 0.00 | +0.0 | 0.0% | 0.00 | 0.0 | 0 |
| generous | +0.00 | 0.00 | +0.0 | 0.0% | 0.00 | 0.0 | 0 |

By sport (queue model): EPL +0.00, NBA +0.00, NCAAF +0.00, NCAAMB +0.00, NFL +0.00, NHL +0.00

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-24", "11-27"]
series:
  - title: "cumulative units"
    data: [0.00, 0.00, 0.00]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
