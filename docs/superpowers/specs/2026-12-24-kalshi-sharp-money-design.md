# Kalshi sharp money: ten backtests (approved 2026-12-24)

## Intent
Find out whether informed ("sharp") money can be detected in Kalshi's own trade tape, for example fewer
bets but more money, and whether following it wins more often than the price already implies.

## Decided with the user
- Kalshi data only. Nothing is read from earlier Kalshi backtests (`.odds_cache/kalshi_mm`) or any sportsbook feed.
- Every league that has appeared in the dashboard: 23 leagues, about 42,900 settled games since April 2025.
- Game-winner markets only. Spreads and totals would be a second round.
- Ten different tests. Each keeps the settings that helped in the one before it.
- Results go in the Backtest tab, after the user picks from mockups. Live picks, stakes and gates do not change.

## The ten tests
1. Money side: the side with most of the money (baseline)
2. Money share higher than bet share
3. Bigger average bet
4. Very large single orders, judged against the league's normal size
5. Price moving against the side with most of the bets
6. Late money against early money
7. Sudden bursts of volume
8. Big orders where the new price holds afterward
9. Fading many small bets on one side
10. The signals that worked, combined into one score

## Rules that keep it honest
- Improve only on games that start before 2026-07-01. Later games stay sealed until all ten are final, then are scored once.
- A signal counts only if it beats the price paid, after Kalshi's taker fee, not merely if it wins often.
- Only trades made before the bet count. The bet pays the ask available at that moment, before the game starts.
- Ten tries: the bar for "it works" is raised to allow for luck.
- Kalshi does not identify traders. Bets can be counted, bettors cannot. Fills that belong to one order are merged first.

## Approaches considered
- Public API, full tape (chosen): free, no sign-in, complete history of settled games.
- Reading the Kalshi Pro screen: only live markets, needs the user's login, no history.
- A sample of games: faster, but too few games in the small leagues and for rare signals such as very large orders.

## Not goals
No betting, no market making, no change to live picks, no use of the user's Kalshi account.
