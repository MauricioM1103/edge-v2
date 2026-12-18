---
type: model
family: market-making
summary: "The simplified form with pressure to get flat that grows as the game approaches"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Binary-adapted model

A contract that pays 100 or 0 at the end punishes a maker who is still holding at the start. This form pushes harder to get flat as time runs out, and widens as the position grows.

```
corrected
centre     r = s - q * skew * (1 + 3 * (1 - tau)^alpha) - terminal * q * (1 - tau)^alpha
half-width h = spread / 2 + widen * |q|

as pasted
centre     r = s - q * gamma * sigma^2 * tau^alpha - terminal * q * (1 - tau)
half-width h = spread / 2 + widen * |q|
```

- `tau` is the share of the pre-game window left, 1 at the first quote and 0 at the start.
- `terminal` is the extra lean per lot at the end, `widen` the half-width added per lot held.

What the replay showed: -0.77 units corrected, -1.08 as pasted. The corrected row also ran with a pause after jumps, wider quotes near 0 and 1, and a cap of 30 contracts, so its number is not the formula alone. The extra pressure does not rescue a method that cannot clear the fee. See [[Findings]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Binary-adapted corrected]], [[Binary-adapted as pasted]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
