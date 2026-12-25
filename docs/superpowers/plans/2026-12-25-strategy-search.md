# Strategy search implementation plan

**Goal:** `backtest/search/` package plus `tools/search_run.py`, tests in `tests/test_search.py`.
**Architecture:** data -> features -> strategies -> engine -> evaluate -> loop. Offers are a DataFrame; hot paths use numpy arrays.
**Tech stack:** Python, pandas, numpy, matplotlib. Nothing to install.
**Spec:** docs/superpowers/specs/2026-12-25-strategy-search-design.md
**Execution:** native, in this session. No commits until the user says so.

## Global constraints
- No network, no Odds API credits. Outputs only under `.odds_cache/search/`.
- Sealed folder is read only by `final`, which refuses to run twice or without a candidate that met the targets.
- A feature may use games before the day and prices from the moment of the bet, nothing else.

## Tasks (each: failing test, code, passing test)
1. **config.py** `Config` dataclass: `test_months=3, first_train=12, day_bets=8, min_train_bets=100, rounds=40, per_round=24, seed=7, luck_runs=200, luck_pct=95, targets=Targets(bets=300, roi=.05, profit_factor=1.05, drawdown=40, streak=15)`; `Config.load(path)` overrides from JSON.
2. **data.py** `soccer_offers(folder) -> DataFrame`, `us_offers() -> DataFrame`, `null_p(df)`.
   Tests: early rows do not change when closing columns change; mistyped prices dropped; `shop` never below `book`; `null_pl` is a break-even game for every side; incomplete or arbitrage-looking markets dropped (sum of 1/price outside 0.97 to 1.20 for `book`).
3. **features.py** `add(H, S, row)`: est, est_sot, rate25, rate5, h2h, rest, crowd. Tests: changing any result on or after the day leaves the features alone.
4. **strategies.py** `Family` (frozen, hashable, JSON round trip), `seeds()`, `mutate`, `cross`, `random_family`, `grid(f)`, `mask`, `stake`. Tests: `away`/`move` never in an early family; `clv` tuning only for early; `shop` only for soccer; same seed gives same families.
5. **engine.py** `Prepared(offers, f)`: index list per setting; `walk(prepared, pl, cfg) -> Result(idx, stake, picks)`. Tests: result of a test month never changes that month's setting (flip all results from month m on: picks up to and including m stay the same); one bet a game; at most 8 a day; rolling and expanding give the right training months; sits out when nothing is above zero.
6. **evaluate.py** `stats(...)`, `by_period`, `met(stats, targets)`, `roi_range`. Tests: hand-computed drawdown, streak, profit factor (a push neither extends nor ends a streak).
7. **loop.py** `search(offers, cfg, pl) -> history`, `luck(...) -> array[runs, rounds]`, fixed bar after all rounds. Tests: planted edge is found and passes; pure noise at the same size does not pass; count of candidates tried equals unique families.
8. **tools/search_run.py** `build | luck | run | report | final | reproduce`. Test: reproduce matches run on a small made-up set; `final` refuses a second time.
9. Run, read results, change the search space if the evidence says so (a second search; its luck runs include the first), report.

## Review focus
- Two offers of one game at the same moment (book and shop) must never both be bet.
- A league file with a missing bookmaker column in one season.
- A period with no offers (US summer 2024).
- Luck runs must use the same rounds and pool as the real run.
- `clv` tuning reads closing prices: training months only.
