---
type: "strategy"
family: "market-making"
rank: 22
status: "tested"
as_form: "control: no model"
model: "[[Join the touch control]]"
extends_reference_repo: false
net_units: -9.651
net_units_strict: -8.692
net_units_generous: -1.345
fee_units: 48.666
cents_per_100: -10.500
fill_rate: 0.100
win_rate: 0.174
max_drawdown: 9.651
avg_inventory: 31.823
turnover: 137860
sharpe: -3.341
games: 244
earlier_half_units: -12.545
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
| strict | -8.69 | 5.45 | -215.0 | 0.6% | 8.69 | 6.5 | 6063 |
| queue model | -9.65 | 48.67 | -10.5 | 10.0% | 9.65 | 31.8 | 137861 |
| generous | -1.34 | 87.03 | -0.7 | 23.4% | 2.91 | 46.6 | 272337 |

By sport (queue model): EPL -1.85, NBA -2.43, NCAAF -2.89, NCAAMB -0.24, NFL +2.30, NHL -4.54

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.99, -1.56, -1.79, -1.82, -2.51, -1.52, -3.04, -3.37, -3.26, -3.70, -3.90, -4.45, -5.02, -6.13, -6.39, -6.30, -6.42, -6.97, -6.94, -7.34, -7.43, -7.54, -7.67, -7.75, -7.45, -7.73, -9.65]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Join the touch control]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
