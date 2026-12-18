---
type: "dashboard"
updated: "2026-12-17"
tags: [desk, dashboard]
---

# The Desk

Focus: [[Active Focus]]. Today: [[Daily Brief]]. New here: [[How to work at this desk]].

## Monitor 1: market making

Latest run: [[2026-12-17 later-half comparison]]. Leader: [[One-sided value maker]] at +19.86 units (strict fills +6.02). Read with [[Findings]], [[Limitations]] and [[Recommendation]].

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", net_units_generous AS "generous", fee_units AS "fees", fill_rate AS "fill rate", max_drawdown AS "drawdown", avg_inventory AS "avg inv", sharpe, model
FROM "02 Strategies/Market Making"
WHERE type = "strategy"
SORT net_units DESC
```

**Net units by fill assumption**

```chart
type: bar
labels: ["One-sided value maker", "Sell both sides, keep ", "Sell both sides (pair)", "Sell both sides, as fi", "Wide markets only", "Ensemble", "Hold to the result", "Stop adding 30 minutes"]
series:
  - title: "queue model"
    data: [19.86, 5.18, 3.97, 2.76, 0.00, 0.00, -0.02, -0.31]
  - title: "strict"
    data: [6.02, 0.55, -0.56, -6.05, 0.00, 0.00, 0.59, -0.25]
  - title: "generous"
    data: [22.57, 14.91, 12.43, 7.91, 0.00, 0.00, 0.66, -0.27]
tension: 0.1
width: 90%
beginAtZero: true
```

## Monitor 2: sportsbook

Runs: [[Sportsbook comparison]] and [[Sportsbook by season]]. None is proven.

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net", roi AS "ROI %", bets, max_drawdown AS "drawdown", luck_low AS "luck low", luck_high AS "luck high", status
FROM "02 Strategies/Sportsbook"
WHERE ranked = true
SORT net_units DESC
```

## Risk clerk's list

Market-making approaches whose worst run-down is larger than what they made.

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", max_drawdown AS "drawdown", avg_inventory AS "avg inv"
FROM "02 Strategies/Market Making"
WHERE max_drawdown > net_units AND games > 0
SORT max_drawdown DESC
LIMIT 8
```

## Filing cabinet

```dataview
TABLE date, family, games, best, best_net_units
FROM "03 Backtests"
SORT date DESC
```

```dataview
TABLE WITHOUT ID file.link AS "model", summary AS "what it is"
FROM "05 Models"
WHERE type = "model"
SORT file.name ASC
```

## Open questions

```dataview
TABLE WITHOUT ID file.link AS "insight", status, confidence
FROM "04 Research"
WHERE type = "insight" AND status != "settled"
SORT file.mtime DESC
```

## Tape: latest journal entries

```dataview
LIST
FROM "06 Journal"
WHERE type = "journal"
SORT file.name DESC
LIMIT 5
```

## Ranking (plain copy, market making)

| # | approach | net units | strict | generous | fees | c/100 | fill % | drawdown | avg inv | traded | games | sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | [[One-sided value maker]] | +19.86 | +6.02 | +22.57 | 10.30 | +89.7 | 10.9 | 9.63 | 5.0 | 33193 | 85/170 | +1.44 |
| 2 | [[Sell both sides keep the excess]] | +5.18 | +0.55 | +14.91 | 5.93 | +38.1 | 12.5 | 5.81 | 4.6 | 20400 | 106/230 | +0.61 |
| 3 | [[Sell both sides pair]] | +3.97 | -0.56 | +12.43 | 8.05 | +26.4 | 12.5 | 0.33 | 4.6 | 22542 | 106/230 | +4.00 |
| 4 | [[Sell both sides as first written]] | +2.76 | -6.05 | +7.91 | 20.30 | +6.2 | 8.7 | 0.26 | 10.9 | 67207 | 214/230 | +3.25 |
| 5 | [[Wide markets only]] | +0.00 | +0.00 | +0.00 | 0.00 | +0.0 | 0.0 | 0.00 | 0.0 | 0 | 0/3 | +0.00 |
| 6 | [[Ensemble]] | +0.00 | +0.00 | +0.00 | 0.00 | +0.0 | 0.0 | 0.00 | 0.0 | 0 | 0/3 | +0.00 |
| 7 | [[Hold to the result]] | -0.02 | +0.59 | +0.66 | 0.08 | -13.8 | 0.0 | 1.87 | 0.2 | 240 | 16/244 | -0.01 |
| 8 | [[Stop adding 30 minutes before the start]] | -0.31 | -0.25 | -0.27 | 0.15 | -229.5 | 0.0 | 0.31 | 0.2 | 200 | 12/244 | -1.44 |
| 9 | [[Size shrinks with volatility]] | -0.31 | -0.23 | -0.33 | 0.20 | -219.2 | 0.0 | 0.31 | 0.2 | 213 | 16/244 | -1.65 |
| 10 | [[Fast-market guard]] | -0.33 | -0.25 | -0.31 | 0.18 | -261.6 | 0.0 | 0.33 | 0.2 | 190 | 14/244 | -1.61 |
| 11 | [[Size shrinks with position]] | -0.34 | -0.23 | -0.36 | 0.21 | -219.9 | 0.0 | 0.34 | 0.2 | 231 | 16/244 | -1.58 |
| 12 | [[Simplified tuned]] | -0.35 | -0.25 | -0.33 | 0.21 | -220.0 | 0.0 | 0.35 | 0.2 | 240 | 16/244 | -1.56 |
| 13 | [[Lean with order flow]] | -0.43 | -0.29 | -0.28 | 0.27 | -245.4 | 0.0 | 0.43 | 0.2 | 260 | 19/244 | -1.99 |
| 14 | [[Reference bot its market selection]] | -0.50 | -0.20 | -0.55 | 0.39 | -169.3 | 0.1 | 0.50 | 0.8 | 440 | 33/99 | -2.76 |
| 15 | [[Quote around the sharp fair price]] | -0.56 | -0.39 | -0.87 | 0.56 | -179.8 | 0.1 | 0.56 | 0.5 | 464 | 32/170 | -2.56 |
| 16 | [[Binary-adapted corrected]] | -0.77 | -0.55 | +0.06 | 0.70 | -85.4 | 0.1 | 0.77 | 0.6 | 1352 | 66/244 | -3.76 |
| 17 | [[Binary-adapted as pasted]] | -1.08 | -0.77 | +0.69 | 1.41 | -46.6 | 0.3 | 1.08 | 0.6 | 3469 | 85/244 | -3.97 |
| 18 | [[Simplified as pasted]] | -1.10 | -0.74 | +1.13 | 1.10 | -68.0 | 0.2 | 1.10 | 0.6 | 2424 | 85/244 | -3.02 |
| 19 | [[Reference bot as shipped]] | -1.17 | -0.65 | -0.89 | 0.87 | -172.1 | 0.1 | 1.17 | 0.8 | 1018 | 70/244 | -4.38 |
| 20 | [[Spread widens with volatility]] | -3.09 | -3.10 | +7.68 | 6.64 | -25.7 | 1.6 | 3.09 | 5.6 | 18073 | 233/244 | -4.98 |
| 21 | [[Reference bot quoting through the game]] | -6.50 | -13.06 | +9.41 | 3.00 | -70.4 | 3.1 | 8.04 | 6.4 | 13855 | 59/60 | -0.82 |
| 22 | [[Join the best bid and ask]] | -9.65 | -8.69 | -1.34 | 48.67 | -10.5 | 10.0 | 9.65 | 31.8 | 137861 | 236/244 | -3.34 |
| 23 | [[Classic Avellaneda-Stoikov corrected]] | -11.40 | -3.62 | -7.50 | 19.43 | -44.9 | 2.6 | 11.40 | 2.9 | 38085 | 229/244 | -6.00 |
| 24 | [[Classic Avellaneda-Stoikov as pasted]] | -15.84 | -7.91 | -15.75 | 14.28 | -209.3 | 4.4 | 15.84 | 33.3 | 11348 | 236/244 | -5.98 |
| 25 | [[Quote through the game]] | -20.35 | -21.95 | -8.16 | 7.20 | -109.2 | 6.4 | 20.68 | 1.9 | 27957 | 59/60 | -2.50 |
