---
type: research
source: https://github.com/rodlaf/KalshiMarketMaker
licence: MIT
tags: [research, reference-repo]
---

# rodlaf/KalshiMarketMaker

What it does: picks the top markets by a volume-and-spread score, runs one Avellaneda-Stoikov worker per market, caps contracts per market and overall.

What was carried into the backtest (formulas re-implemented, no code copied):

| pattern in the repo | where it is tested |
|---|---|
| Reservation price with an inventory lean and a risk aversion that grows with position | [[Reference bot as shipped]] |
| Spread that widens toward the position limit, with a floor | [[Reference bot as shipped]] |
| Posting a buy only below the middle and a sell only above | [[Reference bot as shipped]] |
| Volume-and-spread market score | [[Reference bot its market selection]] |
| Quoting whenever the market is open | [[Reference bot quoting through the game]] |
| Per-market position cap | every method (`max_pos`) |

What it lacks: a backtester, a fee model, any notion of a game starting, and the second market of the same game.

Result with its shipped settings (gamma 0.2, k 150, sigma 0.10, minimum spread 3c): -1.17 units pre-game, -6.50 when it quotes through the game (later half, queue model, real start times).
