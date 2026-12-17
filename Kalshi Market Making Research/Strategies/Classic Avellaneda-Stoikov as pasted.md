---
type: "strategy"
rank: 24
status: "tested"
as_form: "classic form, your defaults"
extends_reference_repo: false
net_units: -14.224
net_units_strict: -6.338
net_units_generous: -14.267
fee_units: 14.205
cents_per_100: -188.310
fill_rate: 0.044
win_rate: 0.123
max_drawdown: 14.226
avg_inventory: 33.225
turnover: 11329
sharpe: -5.876
games: 244
earlier_half_units: -17.171
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Classic Avellaneda-Stoikov as pasted

classic form, your defaults

## Settings

| setting | value |
|---|---|
| model | classic_raw |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -6.34 | 5.12 | -236.3 | 0.4% | 6.54 | 6.8 | 4023 |
| queue model | -14.22 | 14.20 | -188.3 | 4.4% | 14.23 | 33.2 | 11330 |
| generous | -14.27 | 15.19 | -176.1 | 30.9% | 14.27 | 47.9 | 12150 |

By sport (queue model): EPL -2.13, NBA -3.02, NCAAF -2.34, NCAAMB -0.27, NFL -2.03, NHL -4.43

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.73, -1.57, -1.93, -1.95, -2.63, -3.08, -4.55, -5.66, -5.60, -6.18, -6.32, -6.77, -7.32, -7.67, -8.70, -8.83, -8.94, -9.41, -9.35, -9.78, -10.10, -10.43, -11.69, -11.78, -11.98, -12.38, -14.22]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
