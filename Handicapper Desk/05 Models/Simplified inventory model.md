---
type: model
family: market-making
summary: "A fixed width around the middle, moved a fixed amount per lot held"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Simplified inventory model

The plainest two-sided maker, and the base for most of the variants on the desk.

```
centre     r = s - q * skew
half-width h = spread / 2
bid, ask   = r - h, r + h
```

- `skew` is the price moved per lot held (default 1c), `spread` the full quoted width (default 2c).
- Variants add one thing each: a volatility term on the width, a lean with the trade tape, a pause after a jump, a wind-down before the start, order size that shrinks with position or volatility, or a rule for which markets to quote at all.

What the replay showed: every variant quoted before the game ends between about -3 and 0 units. A quote wide enough to clear the fee is rarely filled; a quote at the best price earns one cent and pays it back in fees. Quoting through the game is far worse. See [[Findings]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Simplified as pasted]], [[Simplified tuned]], [[Spread widens with volatility]], [[Lean with order flow]], [[Fast-market guard]], [[Stop adding 30 minutes before the start]], [[Size shrinks with position]], [[Size shrinks with volatility]], [[Wide markets only]], [[Ensemble]], [[Quote through the game]], [[Hold to the result]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
