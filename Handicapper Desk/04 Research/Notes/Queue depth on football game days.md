---
type: insight
family: market-making
status: open
confidence: low
created: 2026-12-17
source: "[[Findings]]"
tags: [insight, market-making, queue]
---

# Queue depth on football game days

**Question.** How many contracts wait at the best ask in NFL and college football markets at the moments the two asks add to 102 or more?

**Why it matters.** Those two sports carry +6.2 of the pair method's +8.9 units, and that share rests on an assumed queue of 3,000. Whenever their books were seen they were far deeper.

**What is known.** One evening of recorded books covers the NBA, NHL and college basketball only. See [[Queue position and fills]].

**What would settle it.** Two weeks of `tools/mm_depth.py` recordings that include football game days, then `tools/mm_depth_pair.py` again.

**Bears on.** [[Sell both sides pair]], [[Recommendation]].

Desk: [[Dashboard]].
