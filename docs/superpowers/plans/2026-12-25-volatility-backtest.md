# Volatility Backtest Implementation Plan

> **For agentic workers:** Execute natively in the session that wrote it (superpowers:executing-plans rules; no commits until the user says so). Tests are pytest files.

**Goal:** Measure whether modelling a score's spread, injuries included, improves bets over fall 2023 to now, and simulate the bankroll.
**Architecture:** pure functions in `backtest/volatility/`, data from `tools/vol_fetch.py` and existing caches, one CLI.
**Tech stack:** Python, numpy, pandas, scipy, matplotlib (all installed).
**Spec:** docs/superpowers/specs/2026-12-25-volatility-backtest-design.md

## Global Constraints
- cut = 00:00 America/New_York on game day; nothing with `known_at >= cut` or a score dated on or after game day reaches a feature.
- scored games: day >= 2023-08-01. No Odds API calls. `.odds_cache/search/sealed_csv` is never read.
- no em dashes in copy; no new packages.

## Review Focus
- a doubleheader (two finals, same teams, same day): both dropped from betting, never matched to the wrong score
- a team name that differs between sources (Oakland/Athletics, Washington): no features rather than another team's
- a player placed on the list twice, or activated without a placement: counted once, never negative
- a tie or a push: stake returned
- a sport with no injury source: runs, and says so

### Task 1: implied volatility (`implied.py`, tests/test_vol_implied.py)
`two_lines(p_win, line, p_cover) -> (mu, sigma)`; `ladder(points, probs) -> (mu, sigma)`; `live_win(lead, mu, sigma, left) -> p`; `live_sigma(p, lead, mu, left) -> sigma`
- [ ] tests: round trip mu 3, sigma 13 through each; NaN when the two lines imply no positive sigma; live_win with left 0 is 1, 0 or .5; fair coin when lead 0 and mu 0

### Task 2: injuries (`injuries.py`, tests/test_vol_injuries.py)
`cut(day) -> epoch`; `nfl(reports, games)`, `mlb(moves)`, `absences(box, kind)` return records; `features(records, team, day) -> dict` using `known_at < cut(day)` only
- [ ] tests: scramble after cut changes nothing; cheating version changes; retroactive date ignored; stamp after kickoff ignored; unstamped report known at 23:59 the day before; double placement counts once

### Task 3: games (`games.py`) 
`table(sport) -> DataFrame` game, day, home, away, margin, total, x_* mean features, v_* spread features; ratings from earlier days only
- [ ] tests: scrambling scores from day d on leaves features up to d unchanged; doubleheaders flagged

### Task 4: model (`model.py`, tests/test_vol_model.py)
`walk(df, target, spread=True) -> DataFrame(mean, sd, z-table id)`; `chance_over(line)`
- [ ] tests on made-up games: recovers a spread that doubles with a feature; beats fixed when it varies and does not when it does not; later scores never change earlier predictions

### Task 5: bankroll (`bankroll.py`, tests/test_vol_bankroll.py)
`simulate(p, dec, day, plan, p_true=None, rho=0, paths=10000, seed=7) -> dict`
- [ ] tests: flat mean and sd match u(po-1) and u*o*sqrt(p(1-p)); more correlation, wider spread; full Kelly on overconfident chances draws down more than quarter

### Task 6: run (`run.py`, tests/test_vol_run.py)
- [ ] made-up season with a planted edge passes, without one fails; run all sports; charts; luck runs

### Task 7: window.py and every existing backtest over fall 2023 to now
### Task 8: independent review, list of backtests updated, report
