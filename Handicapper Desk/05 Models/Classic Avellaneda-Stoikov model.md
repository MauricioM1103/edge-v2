---
type: model
family: market-making
summary: "Textbook formula: lean the centre against the position, add a width from risk and order arrival"
code: "backtest/mm.py"
tags: [model, market-making]
---

# Classic Avellaneda-Stoikov model

The textbook maker. It moves its centre away from the middle in proportion to what it holds, and quotes a width set by risk aversion, volatility and how fast orders arrive.

```
centre     r = s - q * gamma * var
half-width d = (1 / gamma) * ln(1 + gamma / k) + 0.5 * gamma * var
bid, ask   = r - d, r + d
```

- `s` the middle price, `q` the position in lots (one lot is one full order), `gamma` risk aversion, `k` how fast fills thin out away from the middle.
- **Corrected form:** `var` is measured volatility per minute, squared, times the minutes left. `k` is fitted from the trade tape.
- **As pasted:** volatility is a fixed 0.05, time runs from 1 to 0, and the width term is also subtracted from the centre, so both quotes sit too low.

What the replay showed: the fitted width lands on the best price, so it trades a lot and pays for it. -11.40 units corrected, -15.84 as pasted. See [[Findings]].

## Strategies that use it

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", max_drawdown AS "drawdown"
FROM "02 Strategies/Market Making"
WHERE model = this.file.link
SORT net_units DESC
```

Plain list: [[Classic Avellaneda-Stoikov corrected]], [[Classic Avellaneda-Stoikov as pasted]].

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Costs: [[Kalshi fees]]. Fills: [[Queue position and fills]].
