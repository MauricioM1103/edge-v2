---
type: "strategy"
rank: 10
status: "tested"
as_form: "simplified + pause after a jump"
extends_reference_repo: false
net_units: -0.139
net_units_strict: -0.292
net_units_generous: -0.373
fee_units: 0.199
cents_per_100: -104.000
fill_rate: 0.000
win_rate: 0.143
max_drawdown: 0.199
avg_inventory: 0.186
turnover: 200
sharpe: -0.580
games: 244
earlier_half_units: -0.457
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Fast-market guard

simplified + pause after a jump

## Settings

| setting | value |
|---|---|
| guard | 2.0 |
| spread | 0.04 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.29 | 0.11 | -365.0 | 0.0% | 0.31 | 0.1 | 120 |
| queue model | -0.14 | 0.20 | -104.0 | 0.0% | 0.20 | 0.2 | 200 |
| generous | -0.37 | 0.31 | -98.8 | 0.1% | 0.45 | 0.2 | 566 |

By sport (queue model): EPL -0.01, NBA -0.29, NCAAF +0.16, NCAAMB +0.00, NFL +0.00, NHL -0.01

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.04, -0.03, -0.03, -0.03, -0.03, -0.03, -0.04, -0.04, -0.04, -0.05, -0.06, -0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, 0.06, -0.14]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
