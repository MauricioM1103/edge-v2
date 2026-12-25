---
type: backtest
family: sportsbook
date: 2026-12-25
best: "None proven"
tags: [backtest, list]
---

# All backtests

Every backtest in this project, newest first in each group: what it asked, what it found and how to run it again.

**No method here is proven to make money.** Units are 1-unit bets unless a line says otherwise. "Could be luck" means the likely range includes a loss, or that made-up results with no edge did as well too often.

## Whole methods

| Backtest | Date | What it asked | Result | Verdict | Run it |
|---|---|---|---|---|---|
| Quarter Kelly rerun | Dec 25, 2026 | Early soccer prices and BTTS again, staked at a quarter of Kelly from a 100-unit bankroll, 5 units at most. | Strategy search's version: +4.1u, against +49.1u flat, on the same 794 bets. BTTS early price below fair: -3.5u, against +1.4u flat. | Did not help; could be luck | `python -m backtest.quarter_kelly luck`, then `run` |
| Sports and markets, no player props | Dec 25, 2026 | Which sport and market pay best, on the Handicapper's test bets and on every saved price? | College football totals plus NHL moneylines: +18.3u on 71 bets. Combinations that won in 2025 did worse in 2026 than the rest. | Could be luck (20%) | `python tools/market_combos.py` |
| Early soccer price, per two weeks | Dec 25, 2026 | Does taking an early price better than the fair price win, on match winner, totals and spreads? 102 versions. | Best +0.24u per two weeks (869 bets, +3.9%). The strategy search's version makes +0.35u (794 bets, +6.2%). | Could be luck (57% and 37%) | `python -m backtest.early_price luck`, then `run` |
| Both teams to score on Kalshi | Dec 25, 2026 | Is Kalshi's BTTS price ever better than a fair one worked out from the bookmakers' other prices? 1,958 games, five leagues. | Early price below fair: +1.4u on 264 bets, about +0.05u per two weeks. Every Yes lost 4.1%, every No 6.8%. | Could be luck (-5.8% to +7.0%) | `python tools/btts_fetch.py`, then `python -m backtest.btts` |
| Strategy search | Dec 25, 2026 | A computer search through 2,864 methods, each settled on past games and tested on the next ones. | 110 met every profit target; none of them beat luck. Early soccer prices beat the closing price by about 1%. | None passed | `python tools/search_run.py run` |
| Blacksmith five checks | Dec 24, 2026 | Do a Telegram handicapper's rules win? 17,398 versions, scored once on unseen games. | Best before: +1.29u a week. On unseen games that one lost 1.52u a week. | Failed | `python tools/blacksmith_run.py sweep` |
| Three crews | Dec 22, 2026 | Can the first app's win model improve the Handicapper, the Trial or the Factory? | Handicapper: no clear difference. Trial: the old model was clearly worse than form in baseball and hockey. | Changed nothing | `python tools/crew_backtest.py` |
| [[Sportsbook by season]] | Dec 17, 2026 | The fifteen approaches below, judged a season at a time. | Handicapper first: +51.2u staked by confidence, 1,079 bets, 11 of 17 seasons up. | Could be luck (-3 to +106) | `python tools/sb_seasons_run.py` |
| [[Sportsbook comparison]] | Dec 17, 2026 | Fifteen ways of picking, re-settled every month for 19 months. | Lagging book +70.4u, beats the sharp line +51.6u, Handicapper +40.0u. | None proven | `python tools/sb15_run.py` |
| Rule for each sport and market | Dec 13, 2026 | Does a separate filter for each of 18 sport and market pairs help? | -46.8u on 2,574 bets. The Handicapper's own rules everywhere: +35.1u on 901. | Failed | `python tools/lab_cells.py` |
| Month-by-month lab walk | Dec 13, 2026 | Settings, learned models and simple rules, chosen only from earlier months. | Handicapper as it runs: +37.5u on 860 bets. Changing its settings monthly: +18.4u. | Could be luck | `python tools/lab_walk.py` |
| Strategy lab | Dec 11, 2026 | 66 ways of picking: fitted on one year, chosen on the next months, read once on the last ones. | The chosen winner (totals at 1.60 to 2.05) then lost 38.2u. The Handicapper made +13.2u on 262. | Nothing beat the Handicapper | `python tools/lab_run.py` |
| Settings sweep | Dec 11, 2026 | 1,620 combinations of the Handicapper's own settings. | Of those with 300+ bets, 14% made money in the last six months. | Settings left alone | `python tools/lab_sweep.py` |
| Handicapper walk-forward | Dec 10, 2026 | What would the Handicapper have picked in fall 2025 and fall 2026? | +15.0u on 390 bets, +3.9%. | Could be luck (-3.7% to +11.8%) | `python tools/walkforward_agent.py --plan` shows the cost first |
| First-pitch record | Dec 2026 | Can the first app's own record tell which of its picks to follow? | All picks up to 5.00 from Oct 19: -1.2u on 582. Moneylines, spreads and totals only: +10.4u on 56. | Too few bets | `python tools/walkforward_v1.py` |
| Pick filters | Dec 11, 2026, grows daily | Simple filters on prices the app has saved (559 games so far). | Every bet: -4.1%. Home underdogs on the moneyline: +6.1% on 289. | Could be luck (-11% to +24%) | `python tools/backtest_filters.py` |
| 30-day test in the app | Oct 2026 | The app's first backtest: each day's top edges, graded with real scores. | Runs on demand, so there is no fixed result. | Spends Odds API credits | Backtest tab |

## Public money and Kalshi

| Backtest | Date | What it asked | Result | Verdict | Run it |
|---|---|---|---|---|---|
| [[Kalshi sharp-money tests]] | Dec 24, 2026 | Ten ways to follow the big money on Kalshi, scored on 14,413 unseen games. | All ten lost, 1.2 to 2.6 cents per $1 contract after fees. | Failed | `python tools/kflow_run.py` |
| Betting splits, first look | Dec 24, 2026 | Does going with or against the public pay? 371 games on 23 days. | Against the public -15.2% on 207 bets. With the public +7.3% on 198. | Too few games | `python tools/splits_archive_match.py` |
| [[2026-12-17 later-half comparison\|Market making]] | Dec 17, 2026 | Can you earn the gap between buy and sell prices on Kalshi? 25 ways, read on 244 later games. | One-sided value maker +19.9u of $15; most ways lost. | Not proven; depends on the place in the queue | `python tools/mm_run.py` |

## Reading these fairly

- The sportsbook tests share many of the same games, so agreement between them is not separate proof.
- The unseen games for Blacksmith and Kalshi sharp money are used up. A new version of either needs new games.
- Sixteen extra soccer leagues are still sealed for one final test of a method that passes every other check.
- Player props were never in any of these tests; the saved prices have none.

[[Dashboard]]
