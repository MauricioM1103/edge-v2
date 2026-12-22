# Three crews, one fleet: design

Date: 2026-12-22. Status: waiting for approval.

## Intent

The app has three pick makers, and they are hard to tell apart: the
Handicapper lives on a tab called Desk, the trial version is a view buried
inside it, and the Factory has its own tab. Give each its own main tab, its own
ship and crew in the same space as the Command station, and its own new
backtest over one shared period, using data from the version 1 app.

## Goals

1. Three tabs beside Command: **Handicapper**, **Trial**, **Factory**.
2. Each opens on an animated crew scene (theme A, "One fleet"): scout ship (cyan), research ship (violet), foundry ship (orange). Look: `mockups/three-crews-options.html`, theme A.
3. The crew show real numbers from today's run, not decoration.
4. One new backtest per tab, all on the same games and dates, each asking a question no existing backtest asks.
5. Results are shown with the range luck alone could produce, and "too few" where there are too few.

## Non-goals

- Changing any pick rule, stake, gate or stored record. A result here changes nothing by itself.
- New Odds API requests. Tests use saved data; the tabs use the slate read the app already makes.
- Replacing the existing Backtest tab or its tests.

## Anti-goals

- A result presented as proof of profit.
- Rules adjusted after seeing results. The comparisons below are fixed now; no profit figure for any old-model comparison has been looked at.
- A page that is mostly text.

## Constraints

- Streamlit, no new packages. Scenes are plain canvas, embedded the way `ui/command.py` embeds the station.
- `.odds_cache/` and the version 1 folder exist only on the user's PC. The hosted app gets a small results file in the repo, as `data/agent_backtest/` does today.
- Original artwork only. No film characters, ships, logos or names.
- Works at 375 px wide, by keyboard, and with reduced motion. All text is also in the page, not only in the canvas.
- Tests are standalone `check()` scripts run by `python run_tests.py --offline`.

## Approaches considered

1. **One shared scene page, three ships (chosen).** One canvas file draws whichever ship it is told to. One crew figure, one set of controls, three rooms. Least code, and the ships stay a family.
2. **Three separate scene files.** Free to differ, but every fix is made three times.
3. **Add the ships inside the Command station.** Fewer files, but that page is already large and the tabs would not stand alone.

Theme A was picked by the user on 2026-12-22 over "Own worlds" and "Race night".

## The tabs

Menu order: Command, Handicapper, Trial, Factory, Board, Results, Analysis, Tools, Ledger, Performance, Calibration, Backtest, Settings.
The Desk is renamed, not removed. A session still holding "Desk" as its page lands on Handicapper.

Every tab runs top to bottom: ship name and a one-line job, scene, crew buttons, today's picks, live paper record, the new backtest.

| Tab | Crew (what each number is today) | Below the scene |
|---|---|---|
| Handicapper | Price, Sharp line, Money, Form, Scout, Stake: see below | Everything on the Desk now, except the "On trial" view |
| Trial | NFL, College, NBA, NHL, MLB, EPL: trial picks taken today in that sport | Today's trial picks, its rule table, its live record, and the older "NHL, NBA and college football only" trial as a second view |
| Factory | Signals, Edges, Candidates, Gates, Slate, Record: items in and out of that phase | The current Factory page; its drawn production line is replaced by the scene. What each station stopped and why, agent errors and any halt reason stay as a compact list under it |

Handicapper numbers come from the existing funnel (`calc/desk.py`): Price is what is left after the price band; Sharp line after both sharp-line steps; Money, Form and Scout after their own steps (Scout is "Other checks"); Stake is the picks on the card after one per game and eight a day, with their total units.

Tapping a crew member shows its job and today's number. If the slate has not loaded or the feed failed, the scene still draws and the numbers read "no slate yet". The feed warning stays.

## The backtests

**Shared data.** The version 1 app saved a win probability for every game, computed in date order with ratings updated only after each game. These have never been used in this dashboard. They are joined to the saved prices in `.odds_cache/lab/two_years_wide.json`.

- Period: 2024-12-12 to 2026-09-27.
- Join: same sport, both teams, same calendar day. One match or the game is dropped.
- Checked: 2,863 games join (MLB 1,392, NHL 750, EPL 414, NFL 307) and the final score agrees in all of them. One doubleheader is dropped as ambiguous.

**Shared rules.** Moneylines only, because the old model rates winners only. Prices are the saved quotes. Bets are ranked by price against the sharp line, one per game. The Handicapper and Factory tests also keep the eight-a-day cap; the Trial has none, as today. Every bet is 1 unit. A push returns the stake. "The old model agrees" means its chance of that side winning is at least the break-even chance of the price (1 / decimal price). EPL uses its three-way numbers.

| Tab | Question | What is compared | Bets |
|---|---|---|---|
| Handicapper | Do its picks do better when the old model agrees? | The checklist run on moneylines, split into agrees and disagrees | 210 agree, 237 disagree |
| Trial | In which sport is the old model a better check than recent form? | Per sport, the Trial's own price rule with the old model, against the same rule with form. "Both" is shown without a verdict | form / model / both: MLB 362 / 403 / 187, NHL 108 / 90 / 40, EPL 14 / 20 / 7, NFL 11 / 10 / 5 |
| Factory | Which gate could the old model replace? | The line as it is, against the line with one gate swapped for the old model | 447 as it is; swapped for price range 285, price against sharp 375, form 454, other checks 214 |

**Why these are new.** Every comparison has the old model in it, and no existing test does. An earlier draft turned Factory gates off one at a time; `tools/lab_sweep.py` already does that, so it was dropped.

**How a result is judged.** The verdict is always the difference in return per bet, never net units: with net units, any gate that removes bets looks good when the average bet loses. Each difference gets a 90% range from resampling whole days, both sides together (4,000 draws, fixed seed). It reads "clear" only if that range leaves out zero; otherwise "could be luck". If either side has fewer than 50 bets it reads "too few to say", which already covers NFL and EPL. Net units and bet counts are shown beside it.

**What to expect.** With about 200 bets a side, the range is roughly 15 points of return either way. Only a large difference can read "clear", so "could be luck" is the likeliest answer in most rows. There are seven comparisons with enough bets (one Handicapper, two Trial, four Factory), so one false "clear" would not be surprising.

**What each panel must say**

- The period is shared, but seasons differ. Joined games run: NFL 2024-12-12 to 2026-01-04, NHL 2024-12-15 to 2026-04-13, EPL 2024-12-14 to 2026-09-20, MLB 2025-03-18 to 2026-09-26. Most bets are baseball, and the Factory panel says so.
- Today's price and form rules were shaped on this same period and the old model was not, so the comparison leans toward the current rules.
- The old model has some hindsight of its own: it knows the starting pitchers and quarterbacks who actually played, and some NFL and EPL settings were chosen on past seasons.
- With the price-range gate swapped out, the other gates still hold prices to about 1.35 to 2.13. It says nothing about longshots.
- Not tested: NBA and college football (no old predictions), spreads, totals, bets against money, and record-only gates.
- The "at least 46% to win" gate is not swapped: with the price rules on, it never stops a pick.

## Parts

| Part | Job |
|---|---|
| `command/ship.html` | The three ships and crews on one canvas |
| `ui/crew.py` | Builds each ship's numbers, embeds the scene, draws the backtest panels |
| `ui/trial.py` | The Trial page, using the trial functions now in `ui/desk.py` |
| `backtest/crews.py` | The join, the three tests, the judging |
| `tools/crew_backtest.py` | Runs all three on this PC and writes `data/crew_backtest.json` |
| `app.py`, `ui/desk.py`, `ui/factory.py`, `ui/command.py` | Menu, renamed page, scene in place of the drawn line, wording |

`data/crew_backtest.json` holds summary figures and dated cumulative units only: no real picks, stakes or account details. If it is missing or unreadable, the panel says the test has not been run and the rest of the page still works.

## Done means

- All three tabs open in the running app at desktop and phone width with no errors, and the Handicapper and Factory still show everything they show now, bar the two stated moves.
- Counts in the results file equal the table above.
- A test changes a later result and shows no earlier pick changes.
- The offline tests pass, and no new Odds API request is made by any tab.

## Left to the builder

Scene details within theme A, chart styling, function names, test layout.
