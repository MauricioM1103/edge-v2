---
type: "strategy"
family: "market-making"
rank: 24
status: "tested"
as_form: "classic form, your defaults"
model: "[[Classic Avellaneda-Stoikov model]]"
extends_reference_repo: false
net_units: -15.835
net_units_strict: -7.912
net_units_generous: -15.748
fee_units: 14.278
cents_per_100: -209.303
fill_rate: 0.044
win_rate: 0.114
max_drawdown: 15.837
avg_inventory: 33.339
turnover: 11348
sharpe: -5.982
games: 244
earlier_half_units: -17.214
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
| strict | -7.91 | 5.04 | -304.4 | 0.4% | 7.91 | 6.6 | 3899 |
| queue model | -15.84 | 14.28 | -209.3 | 4.4% | 15.84 | 33.3 | 11348 |
| generous | -15.75 | 15.26 | -194.4 | 30.9% | 15.75 | 47.9 | 12150 |

By sport (queue model): EPL -2.13, NBA -3.02, NCAAF -3.89, NCAAMB -0.24, NFL -2.12, NHL -4.43

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [-1.03, -1.93, -2.29, -2.31, -2.99, -3.44, -5.06, -6.21, -6.14, -6.73, -6.87, -7.32, -7.87, -9.25, -10.25, -10.41, -10.52, -10.98, -10.93, -11.35, -11.67, -12.01, -13.34, -13.43, -13.62, -14.02, -15.84]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Model: [[Classic Avellaneda-Stoikov model]]
- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
