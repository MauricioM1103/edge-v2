---
type: "strategy"
family: "market-making"
rank: 20
status: "tested"
as_form: "simplified + volatility"
model: "[[Simplified inventory model]]"
extends_reference_repo: true
net_units: -3.092
net_units_strict: -3.105
net_units_generous: 7.682
fee_units: 6.640
cents_per_100: -25.660
fill_rate: 0.016
win_rate: 0.150
max_drawdown: 3.092
avg_inventory: 5.636
turnover: 18072
sharpe: -4.977
games: 244
earlier_half_units: -3.317
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Spread widens with volatility

simplified + volatility

## Settings

| setting | value |
|---|---|
| spread | 0.01 |
| vol_mult | 2.0 |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -3.10 | 1.75 | -177.2 | 0.3% | 3.10 | 1.7 | 2628 |
| queue model | -3.09 | 6.64 | -25.7 | 1.6% | 3.09 | 5.6 | 18073 |
| generous | +7.68 | 47.16 | +6.9 | 16.7% | 0.35 | 5.4 | 167415 |

By sport (queue model): EPL -0.37, NBA -0.97, NCAAF -0.77, NCAAMB -0.05, NFL +0.05, NHL -0.99

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.19, -0.34, -0.41, -0.42, -0.59, -0.55, -0.89, -1.04, -1.04, -1.14, -1.19, -1.38, -1.52, -1.86, -1.96, -1.95, -1.96, -2.10, -2.12, -2.23, -2.28, -2.33, -2.44, -2.46, -2.51, -2.59, -3.09]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Simplified inventory model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
