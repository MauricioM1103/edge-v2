---
type: "strategy"
rank: 2
status: "tested"
as_form: "pair, unmatched side held to the result"
extends_reference_repo: false
net_units: 6.101
net_units_strict: 2.150
net_units_generous: 16.319
fee_units: 6.030
cents_per_100: 44.036
fill_rate: 0.127
win_rate: 0.692
max_drawdown: 5.813
avg_inventory: 4.693
turnover: 20782
sharpe: 0.693
games: 230
earlier_half_units: 12.526
run: "2026-12-17 later-half comparison"
tags: [strategy, market-making]
---

# Sell both sides, keep the excess

pair, unmatched side held to the result

## Settings

| setting | value |
|---|---|
| max_imb | 50 |
| min_sum | 102 |
| window | pre_hold |

## Result on the later half

| fill assumption | net units | fees (units) | cents per 100 traded | fill rate | max drawdown | avg inventory | contracts traded |
|---|---|---|---|---|---|---|---|
| strict | +2.15 | 0.26 | +365.5 | 0.5% | 1.20 | 0.3 | 882 |
| queue model | +6.10 | 6.03 | +44.0 | 12.7% | 5.81 | 4.7 | 20782 |
| generous | +16.32 | 11.67 | +62.3 | 43.7% | 2.94 | 6.0 | 39292 |

By sport (queue model): EPL +0.00, NBA -6.45, NCAAF +10.17, NCAAMB -1.14, NFL +1.53, NHL +1.99

**Equity curve (queue model)**

```chart
type: line
labels: ["11-14", "11-15", "11-16", "11-17", "11-18", "11-20", "11-21", "11-22", "11-23", "11-24", "11-25", "11-26", "11-27", "11-28", "11-29", "11-30", "12-01", "12-02", "12-04", "12-05", "12-06", "12-12", "12-13", "12-14", "12-15", "12-16", "12-17"]
series:
  - title: "cumulative units"
    data: [3.27, 2.93, 2.85, 2.98, 4.19, 3.23, 3.50, 4.64, 4.79, 4.12, 3.20, 7.27, 4.55, 5.70, 8.96, 8.99, 9.12, 7.24, 7.36, 7.36, 8.34, 9.23, 10.42, 10.42, 10.42, 10.61, 6.10]
tension: 0.1
width: 90%
beginAtZero: true
```

## Links

- Run: [[2026-12-17 later-half comparison]]
- [[Dashboard]]
