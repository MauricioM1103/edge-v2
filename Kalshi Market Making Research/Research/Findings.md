---
type: research
updated: 2026-12-17
tags: [research, findings]
---

# Findings

From [[2026-12-17 later-half comparison]]: 487 Kalshi game markets, 10 October to 17 December 2026, six sports. Settings were chosen on the earlier 243 games and read on the later 244. One unit is $15.

## The market

- The spread is one cent in 97% of pre-game minutes and two cents in 3%.
- Kalshi charges makers on these markets: 0.0175 x contracts x price x (1 - price), rounded up. On a 10-contract round trip at 50c that is 1.0c per contract, the whole one-cent spread.
- Being filled is not costly by itself: five minutes after the best bid is hit the middle has moved 0.03c against the buyer; after the best ask is lifted, 0.00c.
- Flow is one-sided. Takers buy Yes about 25 times as often as they sell it, in both team markets of a game. A maker in one market ends up short.
- During the game prices move tens of cents in minutes.

## What that does to each family of method

- **One market, both sides quoted** (reference bot, classic, simplified, binary, and every variant of them): between -3 and 0 units. A quote wide enough to clear the fee is rarely filled; a quote at the best price earns the spread and pays it back in fees.
- **Joining the best bid and ask with no model:** -10.2 units, 48 units of fees on 137,000 contracts.
- **Quoting during the game:** the worst rows, -5 and -20 units.
- **Selling both sides of one game:** +5.4 units on the later half, +4.7 on the earlier half, +10.1 over all 470 paired games. See [[Sell both sides pair]].
- **Buying only where Kalshi is cheaper than the sharp book:** +19.0 on the later half, -10.1 on the earlier half. See [[One-sided value maker]].

## How solid the top results are

Resampling games, 5% to 95% range of the total, queue model:

| method | earlier half | later half | all games |
|---|---|---|---|
| Sell both sides (pair) | +3.0 to +6.4 | +2.8 to +8.3 | +7.0 to +13.5 |
| Sell both sides, keep the excess | -1.7 to +27.7 | -8.4 to +20.5 | -2.4 to +40.0 |
| One-sided value maker | -28.6 to +7.8 | +1.9 to +36.2 | -16.1 to +35.5 |

Only the first is positive in both halves with a range that stays above zero.

## What drives the pair result

- It depends on the queue. Units over all games by contracts ahead of us at a price we join: 500: +19.3; 1,000: +15.8; 3,000: +10.1; 5,000: +7.0; 10,000: +1.6; 30,000: +0.2.
- It depends on waiting for two cents. Floor on the sum of the two asks: 100: -3.3; 101: +4.7; 102: +10.1; 103: +0.4 (almost never happens). The two asks add to 102 or more in 13% of pre-game minutes.
- 90% of contracts sold end up matched with the other side.
- By sport, all games: NCAAF +4.7, NFL +2.7, NBA +2.3, NHL +0.5. Soccer is excluded (a draw means neither side pays, so the two markets are not a pair).
- A game's result goes with how much was sold (correlation +0.59), not with the watched spread (-0.07) or volume (+0.12).

## Keep, refine, discard

| | |
|---|---|
| Keep | Pair selling with a 102 floor; closing the unmatched side at the start; pre-game only |
| Refine | The queue model (needs recorded depth); the value maker (needs more games) |
| Discard | Quoting during play; joining the best bid and ask in one market; the pasted classic formula; volatility-scaled spreads at one-cent ticks |
