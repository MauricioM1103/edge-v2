---
type: "strategy"
rank: 21
status: "tested"
as_form: "simplified + volatility"
extends_reference_repo: true
net_units: -3.061
net_units_strict: -2.813
net_units_generous: 8.071
fee_units: 6.631
cents_per_100: -25.808
fill_rate: 0.016
win_rate: 0.150
max_drawdown: 3.061
avg_inventory: 5.667
turnover: 17792
sharpe: -4.876
games: 244
earlier_half_units: -3.354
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
| strict | -2.81 | 1.86 | -139.9 | 0.3% | 2.81 | 1.7 | 3016 |
| queue model | -3.06 | 6.63 | -25.8 | 1.6% | 3.06 | 5.7 | 17793 |
| generous | +8.07 | 46.60 | +7.3 | 16.6% | 0.35 | 5.4 | 165470 |

By sport (queue model): EPL -0.37, NBA -0.97, NCAAF -0.71, NCAAMB -0.07, NFL +0.05, NHL -0.99

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.13, -0.26, -0.33, -0.34, -0.51, -0.47, -0.78, -0.95, -0.95, -1.05, -1.10, -1.29, -1.43, -1.79, -1.92, -1.92, -1.93, -2.07, -2.08, -2.19, -2.25, -2.29, -2.39, -2.41, -2.46, -2.54, -3.06]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
