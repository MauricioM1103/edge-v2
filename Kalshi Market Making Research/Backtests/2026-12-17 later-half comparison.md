---
type: "backtest"
date: "2026-12-17"
games: 487
earlier_half: 243
later_half: 244
unit_dollars: 15
queue_depth: 3000.000
best: "One-sided value maker"
best_net_units: 19.039
tags: [backtest, market-making]
---
# 2026-12-17 later-half comparison

487 Kalshi game markets, split by date: settings chosen on the earlier 243, results read on the later 244.
One unit is $15. Quotes rest for a minute; real trades decide fills. Queue model: an order that joins a price waits behind 3,000 contracts.

## Ranking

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

## The market itself

- Spread is 1c in 97% of pre-game minutes, 2c in 3%, 3c or more in 0%.
- Maker fee on a 10-contract round trip at 50c: 1.0c per contract.
- Five minutes after the best bid is hit, the middle has moved -0.03c for the buyer; after the best ask is lifted, -0.00c for the seller.

[[Dashboard]]
