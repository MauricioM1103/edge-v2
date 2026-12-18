---
type: model
family: market-making
summary: "No model: rest at the best bid and the best ask and take what comes"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Join the touch control

The control row. It names no price of its own and simply joins the best bid and the best ask.

What the replay showed: -9.65 units, with 48.67 units of fees on about 138,000 contracts. It is the cleanest picture of the problem on these markets: the spread is one cent and the round-trip maker fee at 50c is about one cent. See [[Kalshi fees]] and [[Findings]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Join the best bid and ask]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
