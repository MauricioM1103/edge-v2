---
type: model
family: market-making
summary: "How the replay decides whether a resting order was filled, and where it stood in line"
code: "backtest/mm.py"
tags: [model, market-making, fills, queue]
---

# Queue position and fills

A resting order is only filled when a real trade in the next minute reaches it. The question is how much of that trade was ours.

- A trade **through** our price always fills us. We were the better price.
- A trade **at** our price fills us in full only if our quote improved on the best price. If we only joined it, others were there first.

Three assumptions for the joined case, reported side by side on every strategy note:

| name | what it assumes | field |
|---|---|---|
| strict | a trade at a price we only joined never reaches us | `net_units_strict` |
| queue model | we wait behind 3,000 contracts and keep our place | `net_units` |
| generous | every trade at our price reaches us | `net_units_generous` |

The ranking uses the queue model. Strict is the worst case. A row that is positive only under the queue model, like the pair method, rests on the queue being as short as assumed.

The 3,000 is an assumption. One evening of recorded order books gave a median of about 400 contracts for college basketball, 2,200 for the NBA and 5,600 for the NHL at the moments the pair method quotes, and nothing for the NFL or college football. That gap is the desk's main open question: [[Queue depth on football game days]].

Other makers cancelling ahead of us is not seen, so the model errs on the slow side.

Desk: [[Dashboard]]. Replay: [[How the backtest works]]. Limits: [[Limitations]].
