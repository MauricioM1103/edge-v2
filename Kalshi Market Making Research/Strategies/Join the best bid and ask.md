---
type: "strategy"
rank: 23
status: "tested"
as_form: "control: no model"
extends_reference_repo: false
net_units: -10.196
net_units_strict: -9.041
net_units_generous: -1.823
fee_units: 48.254
cents_per_100: -11.182
fill_rate: 0.100
win_rate: 0.174
max_drawdown: 10.196
avg_inventory: 31.719
turnover: 136778
sharpe: -3.294
games: 244
earlier_half_units: -13.082
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Join the best bid and ask

control: no model

## Settings

| setting | value |
|---|---|
| model | touch |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -9.04 | 5.82 | -178.4 | 0.7% | 9.11 | 6.6 | 7601 |
| queue model | -10.20 | 48.25 | -11.2 | 10.0% | 10.20 | 31.7 | 136779 |
| generous | -1.82 | 86.25 | -1.0 | 23.3% | 3.45 | 46.6 | 270157 |

By sport (queue model): EPL -1.85, NBA -2.43, NCAAF -3.42, NCAAMB -0.27, NFL +2.32, NHL -4.54

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.81, -1.33, -1.56, -1.58, -2.28, -1.29, -2.63, -3.11, -3.00, -3.44, -3.64, -4.19, -4.76, -6.62, -6.97, -6.90, -7.02, -7.57, -7.55, -7.95, -8.03, -8.14, -8.18, -8.27, -7.96, -8.24, -10.20]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
