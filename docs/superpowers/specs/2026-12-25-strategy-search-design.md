# Walk-forward strategy search

Approved in conversation 2026-12-25 ("Approve it"), download included.

## Intent
A pandas/numpy system that searches for a betting method in the spirit of the Blacksmith handicapper (price value, form, head to head, rest, odds movement, going against the crowd), walks every candidate forward, and keeps going until one meets the targets or the rounds run out.
It must be able to answer "nothing here works". A lucky winner presented as a method is the failure to avoid.

Not in scope: app tabs, live picks, placing bets, Odds API credits.

## What is known going in
- Every price already on disk has been used in an earlier test. Best of 17,398 earlier versions: +1.29u a week in search, -1.52u sealed.
- 16 further football-data.co.uk leagues, 2019/20 to 2026/27, were downloaded on 2026-12-25 to `.odds_cache/search/sealed_csv`. Only headers were looked at. They are other leagues over the same years, so they test "other games", not "later games".

## Words
- **Family**: the shape of a method. Scope, market, side, when it bets, which price it takes, 1 to 3 signals, staking, what it is tuned on, window type and length. The outer search picks families.
- **Settings**: the thresholds and the price band inside a family. Picked again before every test period, from training games only.
- **Candidate that met the targets** vs **confirmed**: only the one-time sealed test can confirm.

## Data
Soccer offers come at two moments. *Early*: the first saved price. *Close*: the closing price. Nothing from the close may be a feature of an early bet.
Prices: `book` = bet365; `shop` = the best price among bookmakers named in the file that a second named bookmaker backs within 3% (soccer only). A price 15%+ above fair is treated as a typing mistake. The file's `Max` column does not say who offered it, so it is not bettable here; exchange prices are left out (commission, access).
Fair = no-vig average price at that same moment; `sharp` = no-vig Pinnacle at that moment, missing when Pinnacle is missing (from 2025/26 on, mostly).
US offers: the saved rows, one price per game.

## Signals (each with a small grid of thresholds tried in training)
value, sharp value, own goal model, own shots-on-target model, last 25, last 5, cold last 5 (go against), head to head, line move toward, line move away (close only), crowd stand-in, rest.

## Walk-forward
Test periods of 3 months. Training = previous 12 or 24 months (rolling) or everything before (expanding). First test period starts 12 months after a scope's first price. For each test period: score each setting on training months, take the best with 100+ training bets; if none is above zero, sit the period out.
Tuned on `profit` (t-score of units) or, for early bets, `clv` (price taken against the closing fair price; steadier than results; not for handicaps, whose line moves in a third of games).
One bet a game, 8 a day, ordered by kickoff then signal strength.

## Search
Round 1: hand-written families from the handicapper's rules and one per signal. Later rounds: 24 each, half changes to the best so far, a fifth crosses of two good ones, the rest random. Up to 40 rounds.
Ranked by z = units won / its standard deviation, walk-forward test bets only. These are not out-of-sample for the choice of family, which is why the luck bar and the seal exist.

## Targets (all in one config)
300+ out-of-sample bets; net profit after vig; ROI 5%+; profit factor 1.05+; drawdown under 40u; losing streak under 15; still in profit at the second-best named price when it uses `shop`; and z above the luck bar.
Only soccer families can win, because only soccer has sealed games. US sports get their own search whose best is reported as "cannot be confirmed yet".

## Luck runs
The whole search is rerun on made-up results of a break-even game: within a game and market one side wins with chance in step with 1/price, and winners are paid so that every bet is worth exactly zero. Beating this means beating zero, not just losing less than the vig. Same seeds and pool, always all rounds. The bar is the 95th percentile of the best z after **all** rounds, one fixed number, whatever round the real search stops at.
The search space and the bar are fixed before the first run on real results. A later change of space counts as a further search: its luck runs must include the earlier ones.

## Sealed test
Only for a candidate that met the targets, once, with a written record made before looking. Same family, same settings per period as chosen on the development leagues, nothing refitted. The record states the expected number of bets and the chance of passing if the true ROI is 5%; below a 50% chance the seal stays shut.
Confirmed on other leagues, same years: 90% range of ROI (resampled weeks) wholly above zero. Not confirmed: anything else.
If no candidate meets the targets the sealed games stay closed and the closest candidate is reported as a miss.

## Outputs
`report/`: equity curve PNG and CSV, bets CSV, stats and by-period/season tables, `best.json` with exact rules, every candidate tried, luck runs. `python tools/search_run.py reproduce` rebuilds the bets from `best.json` alone and checks they match.

## Approaches
Chosen: nested walk-forward with a luck-adjusted stop. Rejected: stop at the first profit (selects luck); extend the fixed 17,398 list (no adaptation, no per-period tuning); vectorbt/backtesting.py (one price series per asset, not one-off events; new installs).

## Research that shaped it
- Kaunitz et al. 2017: betting prices that stand out from the market average made money in simulation; accounts were then limited. Hence `value` with `shop` prices, and the warning.
- Bailey and Lopez de Prado: the best of many trials is biased upward and the count of trials must enter the bar. Hence luck runs per round.

## Changed by the second opinion (fresh Claude reviewer, 2026-12-25)
Break-even luck runs; one fixed bar after all rounds, 200 runs; soccer-only winners; second-best-price rule; Pinnacle missing instead of substituted; no closing-price tuning on handicaps; power check before the seal; search space frozen first.

## Second search (written after the first, before its bar was set)
First search, 960 soccer families: 39 met every profit target, none the luck bar. Families tuned on the closing price had a median return of about +10% to +15% where the rest had -2% to -5%, and their prices beat the closing fair price by 1.5% to 2%. Profit is too noisy to rank an edge that small.
Second search: early bets on match winner and totals only, ranked on beating the closing fair price. Same targets on real results. Its luck runs use made-up closing prices (another game's line move on a break-even price). Bar at the 97.5th percentile instead of the 95th, because it is a second try.
It was designed after seeing the first search's results on these leagues, so only the sealed leagues can confirm it.
Known doubts: Pinnacle's first saved price may have been saved later than the others', which would fake this edge; Pinnacle is missing from the files from 2025/26 on.

## Code review, and the rerun (2026-12-25)
The first and second searches are superseded (kept in `.odds_cache/search/superseded`). Their closest method, "best price beats Pinnacle's fair price by 1%", showed 843 bets, +76.9u, ROI +9.1% and passed the luck bar, failing only the losing-streak limit. It was an artifact:
- bet365's price skipped the backed-by-a-second-bookmaker rule. 245 such bets made about 72 of the 77 units.
- Removing the cut by dividing overrates longshots. With the power method its edge on the close went from +1.5% to about -1%.
Changes: the backing rule covers bet365 and falls back to the average price; fair prices use the power method; bets of one week count as one result in every score; one seal record for all searches; the bar, targets and price file are part of what the luck runs are tied to; bar at the 98.75th percentile (95% overall, shared by four soccer searches).
Left as is: early bets are priced up to three days ahead while training runs to the month's end, so a period's first days can use results up to three days too new.

## Result (corrected searches, 2026-12-25)
| Search | Families | Met every profit target | Passed the luck bar | Both | Closest | Luck did as well |
|---|---|---|---|---|---|---|
| Soccer, ranked on profit | 960 | 56 | 0 | 0 | early away handicaps, value + cold last 5: 1,255 bets, ROI +6.9% | 96% of searches |
| Soccer, ranked on the close | 956 | 10 | 18 | 0 | early best price above Pinnacle's fair: 794 bets, ROI +6.2% (-0.6% to +12.8%) | 72% |
| US sports | 948 | 44 | 0 | 0 | MLB run lines, cold last 5: 533 bets, ROI +8.1% | 97% |

No method passed. The sealed leagues were not opened.
The 18 that beat the close beyond luck are all the same idea, an early best price above Pinnacle's and the market's fair price. They beat the closing fair price by about 1% and returned between -2.4% and +4.0% (middle +2.3%), short of the 5% target.
