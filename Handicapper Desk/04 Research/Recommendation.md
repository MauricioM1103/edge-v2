---
type: research
updated: 2026-12-17
tags: [research, recommendation]
---

# Recommendation

**Use [[Sell both sides pair]], on paper first.** It is the only approach that made money in both halves of the data with a luck range above zero: +8.9 units ($134) over 470 games in ten weeks (luck range +6.8 to +11.2), with a worst drawdown of about a third of a unit on the later half. That is $13 a week on a $1,500 bankroll, before any real order has tested the fills.

Settings: join the best ask in both team markets; quote only while the two asks add to 102 or more; 10 contracts an order; never more than 50 contracts ahead on one side; buy back the unmatched side at the start; pre-game only; two-outcome games only.

What would make it wrong:

- The queue at the best ask is usually 10,000 contracts or more. Then the result is about zero. One evening of recorded books puts it at about 400 for NCAAMB, 2,200 for NBA and 5,600 for NHL at the moments that matter, and gives nothing for NFL and NCAAF, which carry +6.2 of the +8.9 units and whose books were far deeper whenever they were seen.
- Kalshi raises the maker fee. (Rounding is settled: Kalshi's documentation computes the fee per fill and carries the remainder across an order's fills, so the replay slightly overcharges partly filled orders.)
- Other makers close the two-cent moments faster than a one-minute loop can reach them.

Before any real order: keep `tools/mm_depth.py` recording for two weeks that include NFL and NCAAF game days, then run `tools/mm_depth_pair.py` again.

Not recommended yet: [[One-sided value maker]]. It topped the later half and lost on the earlier one; over all 386 matched games its range runs from -14.8 to +37.4 units.

The app does not place orders. Everything here is a replay.
