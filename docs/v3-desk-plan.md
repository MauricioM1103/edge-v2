# Edge v3: the Desk

## Why
v2 is a price board with the Handicapper bolted on as a filter. Its reasoning is a
paragraph of text in a tooltip-sized note, and nothing records whether its picks win.
v3 makes the Handicapper the product: you see how each pick was made, and every pick
is recorded at the moment it is made so profit is measured, not claimed.

## Honest constraint
Nothing here can promise profit. The backtest is 390 bets, +15.0u flat (+3.9%), which
is inside the range luck alone produces. v3's job is to (a) run the agent's rule exactly,
(b) record every pick with time, book and price before the game, (c) show the running
result next to the luck range, and (d) show which checks are earning their keep.

## What gets built
1. `calc/handicapper.py`: `assess()` also returns `steps`, a structured trail
   (price band, sharp %, price gap, money, form, other checks, cap) each with
   state pass / fail / skip and a short detail. Notes stay as they are.
2. `calc/desk.py` (pure, tested):
   - `funnel(rows)`: how many candidates survive each stage.
   - `record(picks)`: W-L-P, units staked, net units, ROI, average price, and a 90% range
     for ROI from the per-bet returns; `verdict` = "too early" / "inside luck range" /
     "ahead of luck" / "behind".
   - `equity(picks)`: running units by day, max drawdown.
   - `breakdown(picks, key)`: by sport, market, confidence, each check verdict.
   - `backtest_picks()`: loads `.odds_cache/wf_agent/*.json` into the same shape.
3. `storage/agent_ledger.py`: paper ledger `agent_picks.json` (gitignored), reusing
   `storage.picks` (`upsert_agent_pick`, `auto_settle`) with its own path. Rows carry
   units, confidence, steps, check verdicts, book, price, fair %, logged-at time.
   Never written to the real ledger; never synced to the remote ledger repo.
4. `ui/pages.py`: the handicapper block stores the structured result on each row
   (`e["capper"]`). `render_dashboard(collect=True)` / `_render_agent_panel(quiet=True,
   force_filter="handicapper")` run the same scan without drawing the board and return rows.
5. `ui/desk.py` + `ui/desk_style.py`: new default page "Desk":
   - Header: date, card size, units at risk, last scan.
   - Proof strip: paper record and backtest record side by side, each with its luck range.
   - Today's card: one ticket per pick. Pick, price, book, units, confidence, and the
     trail as a row of labelled steps. Expand for the full note and each check's line.
   - Passed on: every candidate the agent looked at and rejected, grouped by the step
     that stopped it.
   - Funnel: candidates -> price band -> price gap -> form -> checks -> one per game -> card.
   - Record tab: equity curve with luck band, breakdowns, pick log with logged-at
     time / book / price, "which checks earn their keep".
6. `app.py`: "Desk" first in the nav, title "Edge v3". v2 pages stay.

## Not in scope
Placing bets. Changing the agent's rule. Closing-line tracking (declined earlier).
Committing or pushing.

## Tests
`tests/test_desk.py` for funnel, record, range, equity, breakdown; `tests/test_filters.py`
extended for `steps`. `python run_tests.py --offline` stays green.
