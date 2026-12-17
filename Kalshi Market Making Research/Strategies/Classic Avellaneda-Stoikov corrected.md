---
type: "strategy"
rank: 17
status: "tested"
as_form: "classic form, measured volatility, fitted k"
extends_reference_repo: true
net_units: -1.443
net_units_strict: -0.761
net_units_generous: -0.478
fee_units: 1.208
cents_per_100: -106.645
fill_rate: 0.002
win_rate: 0.108
max_drawdown: 1.457
avg_inventory: 0.381
turnover: 2030
sharpe: -3.676
games: 244
earlier_half_units: -1.031
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making, reference-repo]
---

# Classic Avellaneda-Stoikov, corrected

classic form, measured volatility, fitted k

## Settings

| setting | value |
|---|---|
| gamma | 30.0 |
| k | 170.32224137976132 |
| model | classic |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | -0.76 | 0.33 | -159.5 | 0.1% | 0.78 | 0.1 | 716 |
| queue model | -1.44 | 1.21 | -106.6 | 0.2% | 1.46 | 0.4 | 2030 |
| generous | -0.48 | 4.06 | -6.9 | 1.0% | 0.73 | 0.9 | 10409 |

By sport (queue model): EPL -0.10, NBA -0.61, NCAAF -0.35, NCAAMB -0.01, NFL -0.08, NHL -0.29

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [0.01, -0.03, -0.04, -0.04, -0.09, -0.12, -0.28, -0.40, -0.40, -0.41, -0.43, -0.52, -0.60, -0.89, -0.93, -0.95, -0.95, -1.05, -1.05, -1.08, -1.10, -1.10, -1.16, -1.16, -1.18, -1.18, -1.44]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
