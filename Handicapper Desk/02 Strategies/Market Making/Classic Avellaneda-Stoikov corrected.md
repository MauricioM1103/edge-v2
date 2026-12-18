---
type: "strategy"
family: "market-making"
rank: 23
status: "tested"
as_form: "classic form, measured volatility, fitted k"
model: "[[Classic Avellaneda-Stoikov model]]"
extends_reference_repo: true
net_units: -11.401
net_units_strict: -3.619
net_units_generous: -7.497
fee_units: 19.433
cents_per_100: -44.904
fill_rate: 0.026
win_rate: 0.087
max_drawdown: 11.401
avg_inventory: 2.934
turnover: 38085
sharpe: -6.005
games: 244
earlier_half_units: -11.875
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Classic Avellaneda-Stoikov, corrected

classic form, measured volatility, fitted k

## Settings

| setting | value |
|---|---|
| gamma | 30.0 |
| k | 327.16169600474655 |
| model | classic |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -3.62 | 2.16 | -224.8 | 0.2% | 3.62 | 0.6 | 2415 |
| queue model | -11.40 | 19.43 | -44.9 | 2.6% | 11.40 | 2.9 | 38085 |
| generous | -7.50 | 42.27 | -9.6 | 9.2% | 7.50 | 4.6 | 116921 |

By sport (queue model): EPL -1.50, NBA -2.87, NCAAF -3.01, NCAAMB -0.16, NFL -0.46, NHL -3.39

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-0.82, -1.47, -1.70, -1.74, -2.16, -2.37, -3.31, -4.12, -4.10, -4.52, -4.64, -5.14, -5.55, -6.63, -7.55, -7.50, -7.51, -8.07, -8.09, -8.34, -8.52, -8.85, -9.55, -9.59, -9.68, -10.11, -11.40]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Classic Avellaneda-Stoikov model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
