---
type: "strategy"
rank: 12
status: "tested"
as_form: "simplified + pre-start wind-down"
extends_reference_repo: true
net_units: -0.456
net_units_strict: -0.453
net_units_generous: -0.440
fee_units: 0.327
cents_per_100: -82.650
fill_rate: 0.001
win_rate: 0.235
max_drawdown: 0.456
avg_inventory: 0.213
turnover: 827
sharpe: -1.682
games: 244
earlier_half_units: -0.360
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Stop adding 30 minutes before the start

simplified + pre-start wind-down

## Settings

| setting | value |
|---|---|
| spread | 0.04 |
| stop_add | 30 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.45 | 0.28 | -92.4 | 0.1% | 0.48 | 0.2 | 736 |
| queue model | -0.46 | 0.33 | -82.7 | 0.1% | 0.46 | 0.2 | 828 |
| generous | -0.44 | 0.48 | -46.2 | 0.2% | 0.50 | 0.2 | 1431 |

By sport (queue model): EPL -0.01, NBA -0.30, NCAAF -0.15, NCAAMB +0.00, NFL +0.00, NHL -0.00

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.00, -0.05, -0.03, -0.03, -0.03, -0.03, -0.03, -0.04, -0.04, -0.02, -0.03, -0.05, -0.05, -0.23, -0.23, -0.23, -0.23, -0.25, -0.25, -0.25, -0.25, -0.25, -0.25, -0.25, -0.25, -0.25, -0.46]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
