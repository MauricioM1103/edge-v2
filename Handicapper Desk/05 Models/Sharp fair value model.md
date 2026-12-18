---
type: model
family: market-making
summary: "Quotes set against the sharp sportsbook's fair price instead of Kalshi's own middle"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Sharp fair value model

Uses the sharp book's no-vig price for the same game as the fair value. The price is only used from the moment it was actually read, never earlier.

- **Value-centred:** the centre is a blend of Kalshi's middle and the fair price (`fair_w`), then the simplified rules apply. See [[Quote around the sharp fair price]].
- **One-sided:** a quote goes up only on the side where Kalshi sits at least `one_sided` cents away from the fair price, at the best bid or ask rather than at a price of its own, and the position is held to the result. It sells only what it already holds. See [[One-sided value maker]].

What the replay showed: centring on the fair price lost. Buying only the cheap side made +19.86 units on the later half and lost 8.7 on the earlier half, so it is not proven. Bigger gaps to the fair price were not better. See [[Findings]] and [[Past versions]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[One-sided value maker]], [[Quote around the sharp fair price]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
