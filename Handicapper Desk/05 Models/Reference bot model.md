---
type: model
family: market-making
summary: "The quoting rules of rodlaf/KalshiMarketMaker, re-implemented for the replay"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Reference bot model

The public bot this research started from. Its formulas were re-implemented; no code was copied. See [[Reference repo]].

```
risk       dg = gamma * (1 + 4 * ratio^2)
width      w  = max((dg * sigma^2 * tau + (2 / dg) * ln(1 + dg / k)) * (1 + 2 * min(1, |ratio|)), min_spread)
centre     r  = s - q * skew * s - q * dg * sigma^2 * tau
```

- Here `q` is the position in contracts, as the bot counts it; the other models count lots.
- `ratio` is the position as a share of the cap, from -1 to 1. Risk aversion and width both grow as the cap gets close.
- The side that would add to the position is pushed away by `w * |ratio| * 3`; the other side is pulled in, never tighter than half the minimum spread.
- A bid is only ever posted below the middle and an ask above it.
- It also chooses which markets to quote by a volume-and-spread score.

What the replay showed: -1.17 units as shipped, -6.50 when it quotes through the game. It has no fee model and no notion of a game starting. See [[Findings]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Reference bot as shipped]], [[Reference bot its market selection]], [[Reference bot quoting through the game]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
