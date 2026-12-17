---
type: "strategy"
rank: 8
status: "tested"
as_form: "rodlaf: volume-and-spread score"
extends_reference_repo: true
net_units: -0.046
net_units_strict: 0.110
net_units_generous: 0.034
fee_units: 0.493
cents_per_100: -7.692
fill_rate: 0.002
win_rate: 0.121
max_drawdown: 0.499
avg_inventory: 0.877
turnover: 900
sharpe: -0.144
games: 99
earlier_half_units: -0.424
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Reference bot, its market selection

rodlaf: volume-and-spread score

## Settings

| setting | value |
|---|---|
| gamma | 0.2 |
| k | 150.0 |
| model | ref |
| select | ref |
| sigma | 0.1 |
| skew | 0.001 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +0.11 | 0.27 | +25.3 | 0.1% | 0.43 | 0.4 | 650 |
| queue model | -0.05 | 0.49 | -7.7 | 0.2% | 0.50 | 0.9 | 900 |
| generous | +0.03 | 1.15 | +2.1 | 0.5% | 0.49 | 2.0 | 2436 |

By sport (queue model): EPL -0.12, NBA -0.12, NCAAF +0.34, NCAAMB -0.01, NFL -0.08, NHL -0.06

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-26", "11-27", "11-28", "11-29", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.00, -0.08, -0.08, -0.08, -0.09, -0.10, -0.16, -0.16, -0.16, -0.18, -0.18, 0.12, 0.11, 0.09, 0.09, 0.09, 0.06, 0.06, 0.03, -0.03, -0.03, -0.03, -0.03, -0.05]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
