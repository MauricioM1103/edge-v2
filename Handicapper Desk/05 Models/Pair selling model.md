---
type: model
family: market-making
summary: "Sell Yes in both team markets of one game; exactly one pays, so a matched pair has no view on the result"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Pair selling model

A two-outcome game has two Kalshi markets, one per team. Exactly one of them pays 100. Sell Yes in both at prices that add to more than 100 and the difference is kept whatever happens.

```
profit per matched pair = a + b - 100 - two maker fees      (a, b in cents)
```

- Quote at the best ask in each market, and only while the two asks add to `min_sum` or more (102 is the setting that works; 101 is thinner, 100 loses).
- Never let one side run more than `max_imb` contracts ahead of the other.
- At the start, buy back the unmatched side (taker fee) or keep it to the result.
- Soccer is excluded: a draw pays neither side, so the two markets are not a pair.

What the replay showed: the only approach positive in both halves with a luck range above zero. It depends on how many contracts are already waiting at the price; see [[Queue position and fills]], [[Findings]] and [[Recommendation]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Sell both sides pair]], [[Sell both sides keep the excess]], [[Sell both sides as first written]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
