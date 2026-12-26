# Volatility backtest: design (approved Dec 25, 2026)

**Why.** Find out whether a better estimate of how uncertain a score is makes the bets better, and how rough the bankroll ride would be. Not a goal: changing the app or its picks, placing bets, spending Odds API credits.

**The user decided:** the design as proposed, with free sources for the gaps; injuries used in the walk-forward without leaking the future; every backtest runs over the past three years, fall to spring, plus summer for sports that play then.

## Approaches
1. Extend the project's own walk-forward code (picked): past-only training and luck runs are already there.
2. A separate tool: cleaner, but repeats that work.
3. An outside backtesting library: none model a score's spread, and nothing may be installed without asking.

## Injury rule
Every injury fact is a record with `known_at`, the moment the public could have read it. Features for a game use only records with `known_at` before the **cut**, midnight New York time at the start of game day. The same cut applies to scores and ratings.

| Sport | Source | known_at | Used as |
|---|---|---|---|
| NFL | nflverse weekly reports, 2019 on | its own time stamp to 2024. 2025 and 2026 have none: the last minute of the day before the game. In 2019-2024, 99.8% of designations were set by then | last game's starting quarterback Out or Doubtful; count Out or Doubtful by attack and defence; count Questionable |
| MLB | league moves | end of the day the move was published, never the "retroactive to" date | pitchers and hitters now on the list |
| NBA | ESPN box scores | end of the day of the game missed | minutes a game (last 10 team games) of regulars who missed the last game |
| NHL | ESPN box scores | end of the day of the game missed | minutes a game of regular skaters who missed the last game |
| College football | none found | | no injury features |

ESPN's injury lists are never used: on old games they show today's injuries. Starters named after the game (nflverse `home_qb_id`) are used only for later games.

How much an absence matters is learned by the model on past games only. Proof against leaks: (a) scramble every record at or after the cut, features must not move; (b) a deliberately cheating version must fail that same check; (c) scramble later scores, earlier predictions must not move; (d) report results with and without injuries.

## Parts (`backtest/volatility/`)
- `implied.py`: volatility from a win price and a spread price; from many spreads at once; in-play, p = Phi((lead + mu t) / (sigma sqrt t)), t the share of the game left.
- `injuries.py`: records and as-of features. `games.py`: the table of games, scores and features.
- `model.py`: ridge for margin and total; ridge on log squared error for their spread; refit monthly on earlier games. Control: the same mean with one fixed spread. Chances come from past standardized errors, which keeps fat tails.
- `bankroll.py`: 10,000 paths for flat, percentage, quarter, half and full Kelly; same-day correlation, overconfident chances, ruin (down to 10% of the start), drawdown, worst 5% average.
- `run.py`: the tests and charts. `tools/vol_fetch.py`: data.

## Tests
1. Score uncertainty: likelihood and coverage against the fixed-spread control and, where there is one, the market's implied volatility.
2. Bets, past-only: (A) model mean and spread; (B) the market's mean with the model's spread, which isolates volatility; each against its fixed-spread control; NFL closing lines 2023 on, saved US prices where they exist, Kalshi spreads with fees.
3. Closing price: Kalshi's last winner price, labelled as Kalshi's.
4. In-play: is Kalshi's price in NFL and NBA games better than the formula?
5. Luck: the best version against the best version on made-up results where every bet is worth zero before the margin.
6. Made-up seasons: a planted edge must be found and no edge must not be.

## Window
`backtest/window.py`: August 1, 2023 to now, seasons named 2023-24, 2024-25, 2025-26 and 2026-27 (part), each August 1 to July 31, so summer baseball and late playoffs are inside. Earlier games may train a model but are never scored. A test whose data starts later says so. Older frozen results keep their files.

**Known holes.** Saved US sportsbook prices: none from January 9 to December 11, 2024 (buying them costs credits). Kalshi: from April 2025, spreads from fall 2025. These games were used by earlier tests, so a good result still needs new games.

## Changed while building
- Scores are whole numbers: chances come from a bell curve times a learned weight for each margin, so key numbers and pushes are right. Baseball learns home and away wins apart.
- The log-variance model is fitted by likelihood on past out-of-sample errors, not by a regression on log squared errors.
- NHL absences come from ESPN box scores, because the league's own site allows too few requests.
- Days are New York days; exhibitions are left out. Saved sportsbook prices count only within 11 hours of the start.
- NFL closing lines are a forecast test, not a profit claim: nobody can bet at a closing average.
- Kalshi spreads: at most 1,200 evenly spaced games a league, quotes at most 5 cents wide and 10 minutes old. In-play bets need the gap on two prices running.
- Luck draws one result per game, so linked bets move together. The bankroll does the same. A pass needs p at most 5% and a likely range above zero.
- 2025 and 2026 NFL reports have no time stamp, so results are also shown for the stamped seasons alone.
- 16 college football days that the score cache held as empty were read again into this test's own store.
