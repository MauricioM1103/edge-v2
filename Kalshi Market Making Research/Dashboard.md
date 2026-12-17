---
type: "dashboard"
updated: "2026-12-17"
tags: [dashboard]
---

# Kalshi market making: dashboard

Latest run: [[2026-12-17 later-half comparison]]. Findings: [[Findings]]. Recommendation: [[Recommendation]].

## Ranking (live, needs the Dataview plugin)

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", net_units_generous AS "generous", fee_units AS "fees", fill_rate AS "fill rate", max_drawdown AS "drawdown", avg_inventory AS "avg inv", sharpe, as_form AS "form"
FROM "Strategies"
WHERE type = "strategy"
SORT net_units DESC
```

## Ranking (plain copy)

| # | approach | net units | strict | generous | fees | c/100 | fill % | drawdown | avg inv | traded | games | sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | [[One-sided value maker]] | +19.04 | +6.54 | +21.27 | 10.31 | +85.1 | 11.2 | 9.36 | 4.7 | 33556 | 83/170 | +1.46 |
| 2 | [[Sell both sides keep the excess]] | +6.10 | +2.15 | +16.32 | 6.03 | +44.0 | 12.7 | 5.81 | 4.7 | 20782 | 104/230 | +0.69 |
| 3 | [[Sell both sides pair]] | +5.42 | +0.12 | +13.30 | 8.05 | +35.5 | 12.7 | 0.33 | 4.7 | 22888 | 104/230 | +2.63 |
| 4 | [[Sell both sides as first written]] | +1.11 | -7.32 | +7.82 | 20.31 | +2.5 | 8.6 | 1.49 | 10.9 | 66983 | 212/230 | +0.72 |
| 5 | [[Hold to the result]] | +1.05 | +1.12 | +0.88 | 0.35 | +127.4 | 0.1 | 1.14 | 0.2 | 1234 | 20/244 | +0.64 |
| 6 | [[Wide markets only]] | +0.00 | +0.00 | +0.00 | 0.00 | +0.0 | 0.0 | 0.00 | 0.0 | 0 | 0/3 | +0.00 |
| 7 | [[Ensemble]] | +0.00 | +0.00 | +0.00 | 0.00 | +0.0 | 0.0 | 0.00 | 0.0 | 0 | 0/3 | +0.00 |
| 8 | [[Reference bot its market selection]] | -0.05 | +0.11 | +0.03 | 0.49 | -7.7 | 0.2 | 0.50 | 0.9 | 900 | 33/99 | -0.14 |
| 9 | [[Size shrinks with volatility]] | -0.07 | -0.20 | -0.14 | 0.28 | -26.5 | 0.1 | 0.19 | 0.2 | 383 | 20/244 | -0.30 |
| 10 | [[Fast-market guard]] | -0.14 | -0.29 | -0.37 | 0.20 | -104.0 | 0.0 | 0.20 | 0.2 | 200 | 14/244 | -0.58 |
| 11 | [[Binary-adapted corrected]] | -0.38 | -0.16 | +0.52 | 0.75 | -37.7 | 0.1 | 0.47 | 0.6 | 1494 | 67/244 | -1.80 |
| 12 | [[Stop adding 30 minutes before the start]] | -0.46 | -0.45 | -0.44 | 0.33 | -82.7 | 0.1 | 0.46 | 0.2 | 828 | 17/244 | -1.68 |
| 13 | [[Size shrinks with position]] | -0.79 | -0.68 | -0.66 | 0.48 | -106.4 | 0.1 | 0.84 | 0.2 | 1112 | 20/244 | -1.49 |
| 14 | [[Reference bot as shipped]] | -0.97 | -0.63 | -0.67 | 1.06 | -81.4 | 0.2 | 0.97 | 0.8 | 1780 | 71/244 | -4.37 |
| 15 | [[Simplified tuned]] | -0.98 | -0.80 | -0.74 | 0.51 | -118.8 | 0.1 | 0.99 | 0.2 | 1234 | 20/244 | -1.51 |
| 16 | [[Lean with order flow]] | -1.27 | -0.98 | -0.86 | 0.58 | -147.0 | 0.1 | 1.29 | 0.3 | 1296 | 23/244 | -1.42 |
| 17 | [[Classic Avellaneda-Stoikov corrected]] | -1.44 | -0.76 | -0.48 | 1.21 | -106.6 | 0.2 | 1.46 | 0.4 | 2030 | 74/244 | -3.68 |
| 18 | [[Quote around the sharp fair price]] | -2.06 | -2.02 | -2.24 | 0.84 | -263.2 | 0.3 | 2.06 | 0.7 | 1175 | 34/170 | -1.23 |
| 19 | [[Simplified as pasted]] | -2.49 | -1.87 | +0.12 | 1.52 | -97.2 | 0.4 | 2.52 | 0.6 | 3841 | 85/244 | -1.71 |
| 20 | [[Binary-adapted as pasted]] | -2.49 | -2.13 | -0.44 | 1.73 | -78.6 | 0.5 | 2.49 | 0.6 | 4753 | 85/244 | -1.77 |
| 21 | [[Spread widens with volatility]] | -3.06 | -2.81 | +8.07 | 6.63 | -25.8 | 1.6 | 3.06 | 5.7 | 17793 | 233/244 | -4.88 |
| 22 | [[Reference bot quoting through the game]] | -5.00 | -12.97 | +11.22 | 3.02 | -53.8 | 3.1 | 7.26 | 6.4 | 13955 | 59/60 | -0.65 |
| 23 | [[Join the best bid and ask]] | -10.20 | -9.04 | -1.82 | 48.25 | -11.2 | 10.0 | 10.20 | 31.7 | 136779 | 235/244 | -3.29 |
| 24 | [[Classic Avellaneda-Stoikov as pasted]] | -14.22 | -6.34 | -14.27 | 14.20 | -188.3 | 4.4 | 14.23 | 33.2 | 11330 | 235/244 | -5.88 |
| 25 | [[Quote through the game]] | -20.35 | -21.95 | -8.16 | 7.20 | -109.2 | 6.4 | 20.68 | 1.9 | 27957 | 59/60 | -2.50 |

## Reference-repo extensions only (live)

```dataview
TABLE net_units, max_drawdown, avg_inventory
FROM #reference-repo
SORT net_units DESC
```

**Net units by fill assumption (needs the Charts plugin)**

```chart
type: bar
labels: ["One-sided value maker", "Sell both sides, keep ", "Sell both sides (pair)", "Sell both sides, as fi", "Hold to the result", "Wide markets only", "Ensemble", "Reference bot, its mar"]
series:
  - title: "queue model"
    data: [19.04, 6.10, 5.42, 1.11, 1.05, 0.00, 0.00, -0.05]
  - title: "strict"
    data: [6.54, 2.15, 0.12, -7.32, 1.12, 0.00, 0.00, 0.11]
  - title: "generous"
    data: [21.27, 16.32, 13.30, 7.82, 0.88, 0.00, 0.00, 0.03]
tension: 0.1
width: 90%
beginAtZero: true
```

## Runs (live)

```dataview
TABLE date, games, best, best_net_units
FROM "Backtests"
SORT date DESC
```
