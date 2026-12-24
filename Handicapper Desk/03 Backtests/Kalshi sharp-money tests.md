---
type: backtest
family: order-flow
date: 2026-12-24
games: 14413
best: "None. All ten lost after costs"
tags: [backtest, sharp-price]
---

# Kalshi sharp-money tests

Can sharp money be seen in Kalshi's trades, and does following it pay? Ten rules, Kalshi data only, game winners only.

**None made money.** The pattern is there, but the price already includes it.

## Data and split

- 42,458 games in 23 leagues, 49.7 million orders, April 2025 to December 24, 2026. Downloaded fresh; no earlier saved backtest data was used.
- Settings were chosen on 28,045 games before July 1, 2026, then frozen and scored once on 14,413 later games.
- Costs are the asking price plus Kalshi's taker fee. Fee rounding is left out and could make small bets slightly worse. See [[Kalshi fees]].
- Tennis and fights are always bet an hour early, because their start times are loose.

## The ten tests on the later games

Cents are per $1 contract. The range is 90%.

| # | test | rule | bets | won | needed | result | likely range |
|---|---|---|---|---|---|---|---|
| 1 | Most money | Back the side with most of the money. | 10,864 | 61.3% | 63.2% | -1.9c | -2.6c to -1.2c |
| 2 | More money than bets | Back the side with a bigger share of money than of bets. | 9,911 | 62.6% | 64.6% | -2.0c | -2.7c to -1.2c |
| 3 | Bigger average bet | Back the side whose average bet is larger. | 8,576 | 64.0% | 66.0% | -2.0c | -2.8c to -1.2c |
| 4 | Very large orders | Back the side the biggest orders bought. | 7,369 | 64.5% | 66.6% | -2.1c | -2.9c to -1.2c |
| 5 | Price against the crowd | Back the side whose price rose while most bets went the other way. | 425 | 45.8% | 47.5% | -1.8c | -6.1c to +2.5c |
| 6 | Late money | Back the side that gained money in the last hour before the bet. | 3,979 | 44.3% | 46.9% | -2.6c | -3.8c to -1.3c |
| 7 | Sudden bursts | Back the side behind the busiest five minutes. | 11,594 | 59.3% | 61.0% | -1.7c | -2.4c to -1.0c |
| 8 | Large orders that held | Back big orders whose price held for 15 minutes afterward. | 7,085 | 61.8% | 63.8% | -2.0c | -2.9c to -1.1c |
| 9 | Against small bets | Bet against the side most small bets chose. | 5,120 | 44.1% | 46.1% | -2.0c | -3.0c to -0.9c |
| 10 | Combined score | Back the side a blend of all nine signals liked. | 198 | 42.9% | 44.1% | -1.2c | -7.3c to +4.9c |

Tests 5 and 10 have too few bets to call. The other eight are clear losses. For 7 of the ten, no setting held up on the earlier games, so the first setting listed was used.

## Money share against bet share

The side with a bigger share of money than of bets, by the size of the gap in points. This describes the same later games; it is not an eleventh test.

| gap | games | money | bets | price said | won | needed |
|---|---|---|---|---|---|---|
| 0 to 5 | 2,050 | 55% | 53% | 50.3% | 49.5% | 52.4% |
| 5 to 10 | 2,099 | 65% | 58% | 54.6% | 53.8% | 56.6% |
| 10 to 20 | 3,540 | 73% | 58% | 59.4% | 59.2% | 61.4% |
| 20 to 30 | 2,163 | 78% | 53% | 64.9% | 65.9% | 66.8% |
| 30 to 50 | 1,774 | 83% | 45% | 72.9% | 72.7% | 74.6% |
| 50 to 100 | 335 | 87% | 30% | 80.0% | 79.4% | 81.5% |

## What I believe now

- Few bets with a lot of money does point to the likelier winner. The price has already moved by the time the pattern shows.
- Following it loses about what the spread and the fee cost.
- No change made after one test helped enough to carry into the next.

## What this cannot tell

- Kalshi shows trades but not who made them. This measures aggressive money, not known sharp bettors.
- Spreads, totals and props were not tested.
- Hockey was slightly positive on several tests, on small samples, and lost on the earlier games. It is a question, not a finding.

## Rules for next time

- These later games have been opened. Any new idea needs games played after December 24, 2026.
- A first run scored soccer as Yes against No, which made "most money" nearly always mean "buy Yes". It was found from the bet counts before the later games were opened, and all ten were set again.

Results file: `data/kalshi_flow.json`. Plan: `docs/superpowers/plans/2026-12-24-kalshi-sharp-money.md`. In the app: top of the Backtest tab.

Desk: [[Dashboard]].
