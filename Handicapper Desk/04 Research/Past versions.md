---
type: research
tags: [research, past-versions]
---

# What earlier versions of the app contribute

There is no earlier market-making data: the app has only ever read Kalshi prices. What exists is directional.

| data | size | use here |
|---|---|---|
| Two-year sharp-line set | 21,857 graded offers | the sharp book's fair price, matched to 386 of the Kalshi games |
| Version 1 pick logs | 908 picks, +36.9 units, range -4% to +14% | none: not proven, and not about quoting |
| Stored picks | 20 settled, 9-11 | too few |

Carried forward:

- **The sharp fair price.** Used by [[One-sided value maker]] and [[Quote around the sharp fair price]]. Centring quotes on it lost (-2.1 units). Buying only the cheap side gave +11.1 over all matched games (+19.9 on the later half, -8.7 on the earlier), with a range from -14.8 to +37.4.
- **The gap size does not help.** Units by minimum gap to the sharp price, from the first run (estimated start times; not recomputed with the real ones): 1c: +9.0; 2c: -3.8; 3c: -1.8; 5c: -2.8. Bigger "edges" were not better, the same pattern the two-year set showed for sportsbook prices.

Discarded: per-sport rule picking from the past (it lost on the two-year set and there is not enough Kalshi history to try it here).
