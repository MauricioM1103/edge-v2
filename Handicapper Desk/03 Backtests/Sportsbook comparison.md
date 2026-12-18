---
type: backtest
family: sportsbook
date: 2026-12-17
best: "Lagging book (one price well above the others' middle)"
best_net_units: 70.43
tags: [sportsbook, backtest]
---

# Sportsbook comparison

Fifteen ways of picking sportsbook bets, replayed month by month on the two-year saved data (21,857 offers, 25,596 all-books rows). Each month is bet using only games finished before it; the first six months are history only, leaving 19 test months (June 2025 to December 2026). One bet per game and market, 5 units at most per bet, 25 per day, $15 a unit.

**None is proven.** Every approach that made money has a luck range that includes a loss.

## Ranking (live)

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net", flat_units AS "flat", roi AS "ROI %", bets, max_drawdown AS "drawdown", luck_low AS "luck low", luck_high AS "luck high", first_half AS "1st half", second_half AS "2nd half", status
FROM "02 Strategies/Sportsbook"
WHERE ranked = true
SORT net_units DESC
```

## Ranking (plain copy)

| # | approach | net units | flat stake | return | bets | drawdown | luck range | 1st / 2nd half | months up |
|---|---|---|---|---|---|---|---|---|---|
| 1 | [[SB 9 Lagging book one price well above the others' middle\|Lagging book (one price well above the others' middle)]] | +70.4 | +70.4 | +3.1% | 2287 | 43.3 | -35.8 to +179.5 | +87.3 / -16.9 | 10/19 |
| 2 | [[SB 3 Price beats the sharp line flat\|Price beats the sharp line, flat]] | +51.6 | +51.6 | +2.9% | 1771 | 52.6 | -39.1 to +142.1 | +64.5 / -12.9 | 13/19 |
| 3 | [[SB 2 The agent as it runs today stake by confidence\|The agent as it runs today, stake by confidence]] | +40.0 | +37.5 | +4.3% | 860 | 13.2 | -11.6 to +92.3 | +26.8 / +13.2 | 14/19 |
| 4 | [[SB 15 Ensemble two or more leading approaches agree\|Ensemble: two or more leading approaches agree]] | +39.9 | +47.4 | +3.9% | 920 | 32.3 | -39.8 to +119.0 | +52.1 / -12.1 | 12/19 |
| 5 | [[SB 4 Same bets as 3 quarter-Kelly 5u cap bankroll tracked\|Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked]] | +21.8 | +55.1 | +4.1% | 1764 | 15.9 | -10.5 to +53.6 | +16.2 / +5.6 | 14/19 |
| 6 | [[SB 5 Consensus of all books as the fair price\|Consensus of all books as the fair price]] | +16.0 | +16.0 | +4.6% | 347 | 21.9 | -28.7 to +60.7 | +23.1 / -7.1 | 10/19 |
| 7 | [[SB 6 Exchange agrees rates the side above the sharp book\|Exchange agrees (rates the side above the sharp book)]] | +10.7 | +10.7 | +0.5% | 2266 | 37.4 | -67.8 to +94.5 | -2.7 / +13.3 | 10/19 |
| 8 | [[SB 14 Version-1 carry-over only v1 picks logged before the month\|Version-1 carry-over (only v1 picks logged before the month)]] | -2.4 | -2.4 | -2.9% | 81 | 11.9 | -17.7 to +13.0 | +0.0 / -2.4 | 0/19 |
| 9 | [[SB 7 Follow the sharp move\|Follow the sharp move]] | -4.2 | -4.2 | -1.2% | 361 | 26.0 | -41.5 to +32.8 | +6.0 / -10.2 | 6/19 |
| 10 | [[SB 8 Fade the sharp move\|Fade the sharp move]] | -21.5 | -21.5 | -6.1% | 356 | 35.4 | -58.2 to +15.8 | +4.9 / -26.4 | 3/19 |
| 11 | [[SB 13a Short-priced favourites 1.25-1.60 singles\|Short-priced favourites 1.25-1.60, singles]] | -29.6 | -29.6 | -1.2% | 2465 | 46.0 | -80.4 to +20.1 | -19.4 / -10.2 | 9/19 |
| 12 | [[SB 10 Win model simple logistic refitted monthly\|Win model, simple (logistic, refitted monthly)]] | -36.1 | -36.1 | -2.0% | 1790 | 77.1 | -123.7 to +51.2 | -29.9 / -6.2 | 11/19 |
| 13 | [[SB 13b Short-priced favourites 1.25-1.60 two-leg parlays\|Short-priced favourites 1.25-1.60, two-leg parlays]] | -39.7 | -39.7 | -3.5% | 1148 | 60.3 | -98.5 to +17.0 | -30.3 / -9.4 | 8/19 |
| 14 | [[SB 12 Rule per sport and market re-chosen monthly\|Rule per sport and market, re-chosen monthly]] | -55.0 | -55.0 | -1.9% | 2961 | 139.2 | -159.6 to +53.4 | -67.7 / +12.7 | 9/19 |
| 15 | [[SB 11 Win model trees sklearn gradient boosting refitted monthly\|Win model, trees (sklearn gradient boosting, refitted monthly)]] | -145.2 | -145.2 | -4.4% | 3330 | 159.7 | -268.4 to -24.4 | -56.5 / -88.8 | 7/19 |
| 16 | [[SB 1 Every offer 1 unit control; no limits applied\|Every offer, 1 unit (control; no limits applied)]] | -653.4 | -653.4 | -3.6% | 18197 | 655.7 | -747.1 to -562.1 | -325.2 / -328.2 | 1/19 |

## What it shows

- **The agent as it runs today** is the only leading approach positive in both halves (+26.8 / +13.2), with the smallest drawdown (13.2 units). Its settings were chosen with these two years in view; with settings re-chosen each month from earlier games it makes +18.4 units, range -32.7 to +67.9.
- **Lagging book, price beats the sharp line, ensemble, consensus:** all the profit is in the first half; the second half is negative for each.
- **Not reachable at US books:** restricted to US-facing books, "price beats the sharp line" makes +8.8 units and "lagging book" -6.4.
- **Losers:** the tree model (range entirely below zero), rule per sport and market, short-priced favourites, two-leg parlays, fading the move.

## A data fault found on the way

Three European books (1xBet, Coolbet, Unibet NL) price NHL totals as 60-minute bets while the sharp line and the saved scores include overtime. Their overs were graded as winners too often; left in, quarter-Kelly showed +160.7 units and looked proven. Those rows are excluded for NHL totals. The cause is read from the price pattern, not confirmed.

## Checks against earlier results

| check | earlier | now |
|---|---|---|
| every offer, flat | -766.5 | -766.5 |
| offers that beat the sharp line | +28.1 on 379 | +28.1 on 379 |
| agent rules | +35.1 on 901 | +35.1 on 901 |
| rule per sport and market | -46.8 on 2,574 | -46.8 on 2,574 |

## Limits

- Sixteen ranked rows: the top one is flattered by being picked.
- One price snapshot per game; no closing prices, no public-betting data.
- Line moves are known for 8% of offers, usually against a line a week older.
- Version-1 logs cover only the last two months, so that approach has 81 bets.
- No stake limits or account restrictions are modelled.

Code: `backtest/sb15.py`, `tools/sb15_run.py`, `tests/test_sb15.py`.

[[Dashboard]]
