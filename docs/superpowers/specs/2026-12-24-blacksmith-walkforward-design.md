# Blacksmith five-check method: walk-forward sweep

Status: rules shown and data choice approved in chat on Dec 24, 2026 ("Both and run multiple backtest until finding the best variation for the most profit per week"). Written before any result was seen.

## Goal
Find the variation of the capper's five-check method with the most units of profit per week, and say honestly whether it holds up on games it was not chosen on.

## Approaches considered
1. Try variations on all games and report the best. Rejected: the best of thousands always looks good by luck.
2. Search on earlier games, open a sealed later period once (picked).
3. Saved US data only. Rejected by the user in favour of both sources.

## Data
- US sports: saved offers in .odds_cache/lab (two_years, win_2023). Best price at the app's US books, graded. EPL rows dropped (the soccer files cover it). Offers exist for about half of all days.
- Soccer: football-data.co.uk, six leagues, Aug 2019 to Dec 2026. Bets priced at bet365's closing price. 2019/20 is history only.
- Long-run records: ESPN finals already on disk (US), the soccer files themselves.

## The five checks (each passes or not)
1. Matchup: past meetings in two years (2 or more) hit this bet more often than the price needs. Variation: with no meetings, use the rating estimate.
2. Trends: average of the team's hit rate and the opponent's rate of allowing it, last 25 games (variation: last 5), beats the price.
3. Line: the market's move is steady or toward the side (variations: toward by 1 point or more; away). Unknown = not passed.
4. Crowd (a stand-in, no split history exists): not the favourite, not an over, not a "hot" underdog (2+ more wins than the favourite in the last five).
5. Intangibles: rest. More rest than the opponent, or equal rest at home. Totals: tired side = under, both fresh = over.
Own estimate: a rating model on the last 25 games. Value = estimate minus the chance in the price.

## Variations
checks needed 2 to 5; value none/0/2/5 points; price 1.50-2.05, 1.50-3.50, 2.05-3.50, 1.50-6.00; side any/underdog or draw/favourite; market all/sides/totals; scope all/US/soccer/each US sport; stake flat 1u or 1/2/3u for 3/4/5 checks. One bet a game, 8 a day.

## Judging
- Search period: up to Feb 28, 2026. Sealed period: Mar 1 to Dec 2026, opened once.
- Score: net units per week with offers in scope. At least 300 search bets.
- Shortlist fixed before opening: most profit per week overall; best US-only; the steadiest (highest low end of the range).
- Luck check: replay the whole sweep on made-up results drawn from the market's own chances.
- Self-tuning walk-forward: each month bet the variation with the best past profit per week.
- Pass: 300+ sealed bets (or all available, said plainly), a 90% range above zero, and better than today's Handicapper on the same games.

## Not changed
No picks, tabs or settings in the app. No Odds API credits.

## Changes made before the sealed games were opened
A first sweep of the earlier games was run, then an independent review of the code (sealed results not looked at by anyone). Fixed as a result:
- Soccer handicap favourite is the side giving goals, not the shorter price.
- US prices rarely carry a line move, so US sports are a four-check test; the line variations are dropped there.
- The walk-forward no longer drops variations by their bet count over the whole period. Its months before and after the seal are reported apart.
- Renamed teams share one record; loose name matches removed; preseason games left out of records.
- The soccer daily cap fills in kickoff order.
- Quarter lines count half results in the hit rates; mistyped soccer prices dropped.
- Profit per week is over every calendar week of the source, quiet weeks included (one US sport is charged for all US weeks).
- Today's Handicapper can only be compared on the US and EPL offers it reads.

## Result (opened once, Dec 24, 2026)
17,398 scored versions with 300+ bets, 1,810 in profit on the earlier games. Best +1.29u a week; the same search on made-up results did as well or better in 56 of 100 runs.
Sealed, Mar 1 to Dec 21, 2026: most profit -1.52u a week (390 bets), best US -3.09u (700), steadiest (MLB) -1.08u (361), best soccer +0.16u (59 bets, range -0.47 to +0.81), approved default rules -1.75u (1,268), monthly self-tuning -3.17u (689). None passes. Today's Handicapper: +0.32u a week (419 bets, range -0.48 to +1.09, settings chosen with these games in view, so not a clean test).
