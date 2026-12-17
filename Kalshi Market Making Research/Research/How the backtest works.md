---
type: research
tags: [research, method]
---

# How the backtest works

Code: `backtest/mm.py` (replay), `backtest/mm_data.py` (history), `tools/mm_run.py` (comparison), `tests/test_mm.py`.

```mermaid
flowchart LR
  A[End of minute i: quotes, trades and position so far] --> B[Method names a bid and an ask]
  B --> C[Orders rest through minute i+1]
  C --> D{Real trades of minute i+1}
  D -->|through our price| E[Filled in full]
  D -->|at our price| F[Queue ahead is worked down first]
  D -->|none| G[No fill]
  E --> H[Cash, maker fee, position]
  F --> H
  H --> A
```

```mermaid
flowchart TD
  S[Selling both sides] --> A1[Ask rests in market A]
  S --> B1[Ask rests in market B]
  A1 --> M[Matched pair: sold at a + b, costs 100 at the end]
  B1 --> M
  A1 --> X[One side ahead: capped at 50 contracts]
  X --> F[Bought back at the start, taker fee]
```

- **Data:** Kalshi's public one-minute bid/ask bars and trade tape. A game's tape must add up to its bars' volume or the game is not saved.
- **Game start:** Kalshi's milestone start for the game (`/milestones`), saved in `.odds_cache/kalshi_mm_starts.json`. A market whose saved tape stops before that start is downloaded again (`tools/mm_build.py --refresh`) or left out. The old estimate from the expected expiry is the fallback only.
- **Three fill assumptions:** strict (a trade at a price we only joined never reaches us), queue (we wait behind 3,000 contracts and keep our place; `tools/mm_depth.py` records real books and `tools/mm_depth_pair.py` replays the pair method with them), generous (every trade at our price reaches us).
- **Split:** settings chosen on the earlier half of games by date; every row read on the later half.
- **Units:** $15. Fees as Kalshi publishes them, rounded up per fill.
