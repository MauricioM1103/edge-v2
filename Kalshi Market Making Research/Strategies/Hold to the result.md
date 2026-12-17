---
type: "strategy"
rank: 5
status: "tested"
as_form: "simplified, positions kept to settlement"
extends_reference_repo: false
net_units: 1.048
net_units_strict: 1.119
net_units_generous: 0.878
fee_units: 0.346
cents_per_100: 127.410
fill_rate: 0.001
win_rate: 0.500
max_drawdown: 1.143
avg_inventory: 0.228
turnover: 1234
sharpe: 0.645
games: 244
earlier_half_units: -1.460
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
| strict | +1.12 | 0.30 | +159.1 | 0.1% | 0.73 | 0.2 | 1055 |
| queue model | +1.05 | 0.35 | +127.4 | 0.1% | 1.14 | 0.2 | 1234 |
| generous | +0.88 | 0.59 | +63.9 | 0.2% | 0.92 | 0.2 | 2061 |

By sport (queue model): EPL +0.44, NBA +0.03, NCAAF +0.58, NCAAMB +0.00, NFL +0.00, NHL +0.00

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.06, 0.30, 0.31, 0.31, 0.68, 0.68, 0.61, 1.05, 1.05, 1.50, 1.83, 1.45, 1.45, 2.19, 2.19, 2.19, 2.19, 2.18, 2.18, 2.18, 2.18, 2.18, 2.18, 2.18, 2.18, 2.18, 1.05]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
