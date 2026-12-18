---
type: research
updated: 2026-12-17
tags: [research, findings]
---

# Findings

From [[2026-12-17 later-half comparison]]: 487 Kalshi game markets, 10 October to 17 December 2026, six sports. Settings were chosen on the earlier 243 games and read on the later 244. One unit is $15. Game starts are Kalshi's own (see [[How the backtest works]]); the first run used estimates, and its numbers are kept at the bottom for comparison.

## The market

- The spread is one cent in 97% of pre-game minutes and two cents in 3%.
- Kalshi charges makers on these markets: 0.0175 x contracts x price x (1 - price), rounded up. On a 10-contract round trip at 50c that is 1.0c per contract, the whole one-cent spread.
- Being filled is not costly by itself: five minutes after the best bid is hit the middle has moved 0.02c against the buyer; after the best ask is lifted, 0.00c.
- Flow is one-sided. Takers buy Yes about 25 times as often as they sell it, in both team markets of a game. A maker in one market ends up short.
- During the game prices move tens of cents in minutes.

## What that does to each family of method

- **One market, both sides quoted** (reference bot, simplified, binary, and every variant of them): between -3 and 0 units. A quote wide enough to clear the fee is rarely filled; a quote at the best price earns the spread and pays it back in fees. The classic formula is worse, -11.4 corrected and -15.8 as pasted: its fitted spread sits at the best price and it pays 19 units of fees.
- **Joining the best bid and ask with no model:** -9.7 units, 49 units of fees on 138,000 contracts.
- **Quoting during the game:** among the worst rows, -6.5 and -20.4 units.
- **Selling both sides of one game:** +4.0 units on the later half, +5.0 on the earlier half, +8.9 over all 470 paired games. See [[Sell both sides pair]].
- **Buying only where Kalshi is cheaper than the sharp book:** +19.9 on the later half, -8.7 on the earlier half. See [[One-sided value maker]].

## How solid the top results are

Resampling games, 5% to 95% range of the total, queue model:

| method | earlier half | later half | all games |
|---|---|---|---|
| Sell both sides (pair) | +3.5 to +6.5 | +2.3 to +5.6 | +6.8 to +11.2 |
| Sell both sides, keep the excess | -2.1 to +26.0 | -10.0 to +20.0 | -4.0 to +37.2 |
| One-sided value maker | -27.2 to +9.6 | +2.0 to +37.7 | -14.8 to +37.4 |

Only the first is positive in both halves with a range that stays above zero.

## What drives the pair result

- It depends on the queue. Units over all games by contracts ahead of us at a price we join: 500: +19.2; 1,000: +15.7; 3,000: +8.9; 5,000: +5.8; 10,000: +1.4; 30,000: -0.2.
- It depends on waiting for two cents. Floor on the sum of the two asks: 100: -1.1; 101: +6.8; 102: +8.9; 103: +0.2 (almost never happens). The two asks add to 102 or more in 13% of pre-game minutes.
- 90% of contracts sold end up matched with the other side.
- By sport, all games: NCAAF +3.5, NFL +2.7, NBA +2.3, NHL +0.5, NCAAMB -0.1. Soccer is excluded (a draw means neither side pays, so the two markets are not a pair).
- A game's result goes with how much was sold (correlation +0.59 in the first run; not recomputed), not with the watched spread or volume.

## The queue, recorded

`tools/mm_depth.py` saved the public order books of open game markets every 10 minutes for 90 minutes on the evening of 2026-12-17: 10 snapshots, 69 games, most of them a day before their start. `tools/mm_depth_pair.py` replays the pair method with what was seen.

Contracts resting at the best ask at moments a game's two asks added to 102 or more:

| sport | games | lower quartile | median | upper quartile |
|---|---|---|---|---|
| NBA | 11 | 899 | 2,239 | 6,351 |
| NHL | 7 | 3,459 | 5,609 | 39,830 |
| NCAAMB | 27 | 150 | 413 | 1,090 |

NFL and NCAAF had no such moment in the recording. Their books were deep the whole time (median best ask 9.8 million contracts in NFL, 83,000 in NCAAF), so their share of the pair result, +6.2 of the +8.9 units, rests on the assumed 3,000 and is probably too high.

Pair method with the recorded queue for NBA, NHL and NCAAMB and 3,000 elsewhere:

| queue | later half | earlier half | all games |
|---|---|---|---|
| assumed 3,000 everywhere | +3.97 | +4.96 | +8.93 |
| recorded median by sport | +3.79 | +4.66 | +8.45 |
| recorded upper quartile by sport | +1.64 | +3.72 | +5.36 |

The recording does not overturn the result where it could be checked, and it cannot check the two sports that carry most of it.

## What real start times changed

Kalshi publishes each game's start as a milestone. All 487 games have one. The estimates matched for EPL and NHL, were up to 23 to 41 minutes early for NBA and NFL, a median 29 minutes early for NCAAF, and for 9 NCAAF games they were late by up to 135 minutes, which let in-play minutes into pre-game results. 201 market files were downloaded again.

| method | later half, estimated starts | later half, real starts |
|---|---|---|
| Sell both sides (pair) | +5.42 | +3.97 |
| Sell both sides, keep the excess | +6.10 | +5.18 |
| One-sided value maker | +19.04 | +19.86 |
| Join the best bid and ask | -10.2 | -9.65 |

## Keep, refine, discard

| | |
|---|---|
| Keep | Pair selling with a 102 floor; closing the unmatched side at the start; pre-game only |
| Refine | The queue model (one evening recorded; nothing yet for NFL and NCAAF near a 102 moment); the value maker (needs more games) |
| Discard | Quoting during play; joining the best bid and ask in one market; the pasted classic formula; volatility-scaled spreads at one-cent ticks |
