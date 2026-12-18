---
type: "strategy"
family: "market-making"
rank: 7
status: "tested"
as_form: "simplified, positions kept to settlement"
model: "[[Simplified inventory model]]"
extends_reference_repo: false
net_units: -0.022
net_units_strict: 0.587
net_units_generous: 0.663
fee_units: 0.075
cents_per_100: -13.750
fill_rate: 0.000
win_rate: 0.438
max_drawdown: 1.869
avg_inventory: 0.186
turnover: 240
sharpe: -0.015
games: 244
earlier_half_units: -1.035
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Hold to the result

simplified, positions kept to settlement

## Settings

| setting | value |
|---|---|
| spread | 0.04 |
| window | pre_hold |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +0.59 | 0.04 | +616.9 | 0.0% | 0.73 | 0.1 | 143 |
| queue model | -0.02 | 0.08 | -13.8 | 0.0% | 1.87 | 0.2 | 240 |
| generous | +0.66 | 0.19 | +162.3 | 0.1% | 0.95 | 0.1 | 612 |

By sport (queue model): EPL +0.44, NBA +0.03, NCAAF -0.49, NCAAMB +0.00, NFL +0.00, NHL +0.00

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, 0.24, 0.25, 0.25, 0.62, 0.62, 0.62, 1.07, 1.07, 1.51, 1.85, 1.46, 1.46, 1.12, 1.12, 1.12, 1.12, 1.11, 1.11, 1.11, 1.11, 1.11, 1.11, 1.11, 1.11, 1.11, -0.02]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
