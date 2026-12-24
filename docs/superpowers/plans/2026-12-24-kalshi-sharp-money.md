# Kalshi Sharp Money Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (native). No commits until the user says so.

**Goal:** Test ten ways of reading sharp money from Kalshi's trade tape, on games kept apart from the ones used to tune them.

**Architecture:** A resumable downloader fills one SQLite file with games, trades and quotes. A pure module turns each game into signal numbers known at bet time, then runs the ladder of ten tests on the tuning games. Settings are frozen to a file, and only then can the sealed games be scored, once.

**Tech Stack:** Python, requests, numpy, sqlite3, scikit-learn (test 10 only). Tests are standalone `check()` scripts, like the rest of `tests/`.

**Spec:** docs/superpowers/specs/2026-12-24-kalshi-sharp-money-design.md

## Global Constraints
- Kalshi public API only, no credentials sent. Nothing read from `.odds_cache/kalshi_mm` or any other saved backtest.
- Tuning games start before 2026-07-01T00:00Z. Later games are sealed: outcomes may not be read until settings are frozen.
- Taker fee = 0.07 * P * (1 - P) per contract. Profit = settlement value - ask - fee.
- Data lives in `.odds_cache/kalshi_flow/flow.db` (gitignored). The app ships only the small result file `data/kalshi_flow.json`.
- Live picks, stakes and gates are untouched.

## Decisions
- **Start time:** Kalshi's milestone `start_date`. A game with none is dropped. So is a game whose listed start is later than close minus 1.5 h, because its "pre-game" trades could be in-play. Tennis, UFC and boxing start times are loose, so those are always bet 60 minutes before the listed start and dropped only if the market closed within about 36 (tennis) or 30 (fights) minutes of that bet. Drops are reported by league.
- **Tape window:** the 24 hours before the start. Quotes: one-minute candles from 70 to 5 minutes before the start, used for the price paid. Price moves in tests 5 and 8 come from trade prices.
- **Block trades** are negotiated off the book, so they are left out of every signal and counted in the report.
- **Order:** same market, same taker side, each fill within 50 ms of the last. An order's money = contracts * price paid for the side bought.
- **Contest:** every game is one contest between two teams, with money for A = Yes on A + No on B. In soccer the draw market is left out, each team is bet at its own ask, and a draw loses.
- **Ask:** for a two-way game, side A costs A's yes ask and side B costs 1 - A's yes bid (A = first ticker alphabetically). The candle used is the last one ending at or before the bet time.
- **Eligible:** at least 20 orders and $500 before the bet, a spread of 5c or less, ask between 5c and 95c.
- **Settlement:** Kalshi's settlement value, whatever it is (a tie is $0.50, a cancelled game settles at Kalshi's fair price).
- **Three scores per test**, in cents per contract: "Predicts" = settlement - midpoint. "Beyond price" = Predicts minus the tuning-games average for every eligible side in the same sport and 5c price band, so backing favorites cannot pass for sharp money. "Pays" = settlement - ask - fee, with ROI per $1 beside it. Errors are clustered by day; ranges are 90%.

## The ladder
Shared settings start at: bet 10 minutes before the start, count every order, eligible rule above.

Share = A's part of the total. "Follow" bets the side the number favors. Own settings are chosen first, then the shared one.

| # | Rule | Own settings tried | Shared setting tried next, kept if it helps |
|---|---|---|---|
| 1 | Follow the side with money share >= x | x = 55, 65, 75, 85% | minimum money $500, $2k, $10k |
| 2 | Follow the side whose money share - bet share >= x | 5, 10, 20, 30 points | bet 60, 30, 10 min before |
| 3 | Follow the side whose average bet is >= x times the other's (5+ bets each side) | 1.5, 2, 3, 5 | ignore orders under $0, $5, $25 |
| 4 | Large = top x% by dollars of the league's previous 60 days (200+ orders needed, else no bet). Follow if net large money is >= 50% of all large money | 5, 2, 1% | ask range 5-95, 20-80c |
| 5 | Follow the minority if the other side has bet share >= x and the price moved >= y toward the minority over 6 h | 55, 65%; 1, 3c | spread <= 5, 2c |
| 6 | Follow the side whose share in the last L min is >= y above its earlier share (10+ orders in each part) | L 60, 180; y 10, 20 points | - |
| 7 | Busiest 5 min >= x times the 24 h average 5 min, quiet minutes included. Follow the side with >= 60% of the burst's money | 10, 30, 60x | - |
| 8 | Large orders (top 2%) whose price, h min later, had not slipped back below what they paid. Follow net >= 50% as in 4 | h 15, 30, 60 | - |
| 9 | Small = under $x. If one side has >= y of 50+ small bets, bet the other side | $25, $100; 65, 80% | - |
| 10 | Follow the side whose predicted chance - ask - fee >= x | 0, 1, 2 points | - |

Tests 1-3 are also shown with contracts in place of dollars.

**Choosing a setting (tuning games only):** highest t-value of "pays", among settings with at least 300 bets and a positive "predicts" in both halves (before and after 2026-01-01). If none qualifies, use the first listed and say so. A shared setting changes only when it raises the current test's t-value by 0.25 or more.

**Test 10:** logistic regression on signals 1-9 with the market midpoint as a fixed starting point, L2, fitted on tuning games only and judged there month by month, each month predicted from earlier months.

**Verdict (sealed games):** one-sided p from the day-clustered error, Holm-adjusted with m = 10 always; "Pays" and "Beyond price" are two separate families. "Pays" if adjusted p < 0.05 on profit and "beyond price" is positive; "Predicts, but not enough to pay" if only "beyond price" passes; otherwise "Not shown", with the smallest edge the test could have detected. Under 100 sealed bets = "Too few".

**Fragility:** every sealed test is also scored 60 minutes before the start, without tennis and fights, by sport, and leaving out one sport at a time. "Pays" is withdrawn if the first two flip its sign; a sport whose removal flips it is named.

**Limits to state:** only the side that took the price is visible, so a sharp who posts an offer shows up as the opposite side's money. This is "aggressive money", not identified bettors.

## Review Focus
- Quote missing or crossed at bet time: the game is skipped, never filled with a last price.
- A trade stamped at or after the bet time: excluded, even in the same second.
- Postponed game with a moved start: dropped when the start fails the length rule.
- Download cut off half way: rerun continues, and no half-saved market counts as complete.
- "Large" thresholds: built only from days before the game's own day.

### Task 1: Downloader
**Files:** Create `backtest/kflow_data.py`, `tools/kflow_fetch.py`; Test `tests/test_kflow.py`
**Produces:** `SERIES: dict[str, league]`; `connect(path) -> sqlite3.Connection`; tables `market(ticker, event, league, start, close, value, volume)`, `tape(ticker, blob)`, `quote(ticker, blob)`; `pack_trades(list) -> bytes`; `unpack_trades(bytes) -> ndarray[t_ms, price_1e4, count_1e2, yes_taker, block]`; `start_ok(league, start, close) -> bool`
- [ ] Tests: pack/unpack round trip keeps cents and part contracts; `start_ok` rejects a start after close minus 1.5 h; a page failure leaves no `tape` row; a rerun requests nothing already saved.
- [ ] Run, see them fail, implement, see them pass.
- [ ] Run `python tools/kflow_fetch.py` in the background. Expected: every kept market has a tape row; missing ones are listed with a reason.

### Task 2: Signals at bet time
**Files:** Create `backtest/kflow.py`; Test `tests/test_kflow.py`
**Produces:** `merge_orders(trades, gap_ms=50) -> ndarray`; `contests(db) -> list`; `signals(contest, minutes_before, min_order) -> dict`; `quote_at(candles, t) -> (bid, ask) | None`
- [ ] Tests, on hand-made tapes: 3 fills in 40 ms = 1 order; No on B counts as money for A; a trade at the exact bet time is ignored; one $900 bet against nine $10 bets gives money share 91% and bet share 10%; no candle at the bet time returns None.

### Task 3: The ladder and the seal
**Files:** Modify `backtest/kflow.py`; Create `tools/kflow_run.py`; Test `tests/test_kflow.py`
**Produces:** `score(bets) -> dict(n, days, win, breakeven, predicts, pays, roi, range, t, p)`; `ladder(rows) -> dict` (settings and tuning results); `open_seal(rows, frozen) -> dict`
- [ ] Tests: `ladder` raises if handed a sealed game; `open_seal` raises without a frozen file and refuses a second run; on random outcomes drawn from the midpoint, "pays" is negative by about spread and fee and no verdict is "Pays"; with a planted 8-point edge on test 2's signal, test 2 is found; with a planted favorite-longshot bias and random flow, "beyond price" does not pass; tennis is always bet at 60 minutes; sealed rows carry no outcome; one bet per soccer game; Holm example 0.01, 0.02, 0.03 -> 0.03, 0.04, 0.04.
- [ ] Run tuning, freeze, open the seal, save `data/kalshi_flow.json`.

### Task 4: Show it
- [ ] Mockups of the Backtest tab panel, two or three options, then stop for the user's pick. Building the panel gets its own steps after the pick.

## Change made after the first tuning run (sealed games still shut)

Soccer was first scored as three separate Yes/No contests. Bet counts, not results, showed the flaw: about 93% of takers buy Yes, so "most money" bought Yes in 98% of its soccer bets and "against small bets" bought No in all of them. Soccer now works like the other sports: home money against away money, the draw market left out, each team bet at its own ask, a draw losing. All ten tests were then tuned again. This replaces every earlier line about three soccer contests. The first run's settings are kept in `frozen_v1_soccer_flaw.json`.
