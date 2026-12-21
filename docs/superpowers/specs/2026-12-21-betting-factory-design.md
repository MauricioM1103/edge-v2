# Betting Desk as a factory: design

Date: 2026-12-21. Status: waiting for approval.

## Intent

Turn the agent that makes today's card into a pipeline of six fixed phases.
Each phase hands a checked JSON envelope to the next. Agents propose; code
decides what passes, sizes stakes, enforces limits and records every step.
The point is not more picks. It is that every pick can be traced to the facts
and rules behind it, every rule can be switched or tuned from one file, and a
new idea (a new check, later an AI model) can be added in one seat and
measured before it is trusted.

Success is long-term units won, judged against the luck range the app already
computes. The current agent's two-season backtest sits inside that range, so
nothing here may be described as a proven edge.

## Goals

1. Six phases with typed envelopes, validated by code before the next phase starts.
2. Fourteen narrow agents, each a small code module behind one interface.
3. Deterministic gates that alone decide acceptance.
4. A trace of every run: each agent's input, output, time, cost and each gate decision.
5. One config file for bankroll, books, sports, markets, thresholds, limits and human-review rules.
6. A Factory page in the app that shows the pipeline running, the slate, units won, closing-line value, agent swimlanes and history.
7. The factory runs in shadow beside the current card until it is shown to match or beat it; the switch is a separate decision.

## Non-goals

- Placing bets. The app records paper picks only.
- AI model calls. Every seat is code for now. The interface leaves room for a model later (cost and prompt fields exist in the trace and stay empty).
- A Next.js rewrite. The factory is a Python package in this repo; the dashboard is a page in the existing Streamlit app.
- Extra Odds API spend. The factory reads what the existing slate read already fetched.
- Changing the Board, the paper ledger's existing rows, or the current card while in shadow.

## Anti-goals

- An agent that adds picks or stake without a backtest showing it adds units.
- A gate that an agent can talk its way past.
- A second card that silently disagrees with the first: every difference is shown.
- Any claim of profit.

## Constraints

- Python 3, no new dependencies (the hosted app's install must not change). Envelopes are plain dicts checked by a small validator written here.
- The hosted app's disk is wiped on restart. Traces are kept on disk locally and in memory on the hosted app; only the factory's picks persist there, through the existing paper-ledger copy.
- No secrets, real stakes or account details in traces that could be committed; the trace folder is gitignored.
- Tests are standalone scripts with `check()` run by `python run_tests.py --offline`. No network in tests.

## Approaches considered

1. **Shadow, then switch (chosen).** A real six-phase pipeline that reuses the existing maths, run beside the current card and compared with it on live slates and on the two-season backtest. Costs the most design; gives real gates and a safe switch.
2. **Label the current scan.** Convert the scan's results into envelopes after the fact. Quick, but the gates would be descriptions rather than checkpoints.
3. **New Next.js app with a Python service.** Closest to the brief's wording; weeks of rebuilding working screens and a second service to host.

Chosen by the user on 2026-12-21, with agents as code first and AI later.

## How it works today (what the factory wraps)

`ui/pages.py::_render_agent_panel` scans every game against the sharp line and
produces `edges` (one row per priced side: sport, teams, market, side, point,
book, price, fair probability, edge). A block near line 2590 then, per row,
fetches bets-versus-money (`apis/splits`), recent form (`apis/form`) and the
other checks (`calc/reads` via `_extra_reads`), calls
`calc/handicapper.assess`, and caps the day with `calc/handicapper.cap` (one
per game, eight a day). `storage/agent_ledger` records the card on paper and
grades it. `calc/trial` already runs a second rule set "on trial" beside the
agent and records it separately; the factory's shadow record uses that same
mechanism.

## Package layout

```
factory/
  config.py      load and validate factory.json; defaults
  schema.py      the validator and the six envelope specs
  agents/        one module per agent, each exposing propose(envelope, ctx) -> dict
  gates.py       deterministic gates; each returns {gate, passed, reason}
  phases.py      the six phases: which agents run, how proposals merge, which gates follow
  run.py         the orchestrator: sequencing, retries, validation, halting, trace
  trace.py       trace records, storage, summaries for the dashboard
  sources.py     read-only access to the slate rows and the fetchers the scan already uses
  compare.py     factory slate versus the current card
  learn.py       closing-line value and per-agent scorecards
factory.example.json   committed; factory.json (local) overrides it
ui/factory.py    the Factory page
tests/test_factory_*.py
```

## The agent interface

```python
def propose(envelope: dict, ctx: Ctx) -> dict
```

`envelope` is the previous phase's validated envelope. `ctx` carries the
config, the run clock and `sources` limited to what that agent is allowed to
read. The return value is a proposal fragment with a fixed spec per agent. An
agent never writes an envelope, never calls another agent and never touches
the ledger. Each agent module declares `NAME`, `PHASE`, `REQUIRED` (does the
phase halt without it) and `READS` (which sources it may use).

## Envelopes

Every envelope has the same head: `{"envelope": <name>, "version": 1,
"run_id", "created_at", "phase", "items": [...], "notes": [...]}`. Items are
keyed by a stable `pick_key` from phase 2 on:
`sport|event_id|market|side|point`.

1. **NormalizedGameSignals** (per game): `game_id, sport, home, away, start_utc, started`,
   `odds` (per market and side: best book, best decimal price, sharp fair probability, fair source, quote age in seconds),
   `news` (injuries out per team, weather, probable starters; each with `status: read | unknown`),
   `movement` (per market and side: opener fair, current fair, change in points, age in hours, or `unknown`).
2. **EdgeReport** (per priced side): `pick_key, game_id, sport, market, selection, point, book, odds_decimal, odds_american, fair_prob, fair_source, edge_pct, ev_pct, confidence (0-1)`,
   `context` (form verdict and text; each matchup read with verdict and text), `is_prop`.
3. **CandidatePicks** (per proposed pick): the brief's strict fields `sport, game, market, selection, odds, stake_units, edge_estimate, rationale, risk_flags`, plus `pick_key, book, fair_prob, confidence_1_5, steps` (the decision trail), `against` (the contrarian's case), `stake_basis`.
4. **GateReport** (per candidate): `pick_key, gates: [{gate, passed, reason}], reviews: [{agent, verdict, text}], decision: accepted | rejected | held, clv_forecast`.
5. **FinalSlate**: `picks` (accepted candidates in rank order with final `stake_units`), `total_exposure_units`, `projected_units`, `dropped` (accepted picks the portfolio left out, with the reason).
6. **LearningRecord**: `picks` (each with its written rationale, ledger id and shadow or live flag), `settled` (results and closing-line value for earlier picks), `scorecards` (per agent).

Exact field types and required/optional flags live in `factory/schema.py`; the
validator checks type, required keys, allowed values, number ranges and that
no unknown top-level keys appear. A failed validation halts the run at that
phase and is written to the trace.

## Agents (each does one thing)

| Phase | Agent | Responsibility | Built from |
|---|---|---|---|
| 1 | Odds Monitor | Normalize each game's prices, sharp line and quote age | scan rows, `calc/agent` |
| 1 | News and Injury Scanner | Attach injuries, weather and starters, or `unknown` | `apis/injuries`, `apis/weather` |
| 1 | Line Movement Detector | Opener versus now for each side | `apis/openers` |
| 2 | Historical Matchup Analyst | Form, rest, venue, head-to-head and rating reads | `apis/form`, `calc/reads` |
| 2 | Model Consensus Builder | The fair probability, its source and a confidence, with the exchange cross-check | `calc/agent`, `calc/reads.exchange` |
| 2 | Market Inefficiency Detector | Edge and expected value of the best price against fair | `calc/filters.from_edge` |
| 3 | Primary Handicapper | Propose picks with a 1-5 confidence and the decision trail | `calc/handicapper.assess` |
| 3 | Contrarian Analyst | Write the case against each proposal and add risk flags (public side, checks against, line moving away, stale quote, unknown injuries) | `apis/splits`, phase 1 and 2 facts |
| 3 | Bankroll-Aware Sizer | Propose `stake_units` from confidence, inside the config's ladder and cap | `calc/handicapper.UNITS`, config |
| 4 | Risk Reviewer | Decide whether a candidate's flags call for human review under the config | config |
| 4 | CLV Predictor | Forecast whether the price will be better or worse at the start, from movement so far; recorded and scored later, never a gate at first | movement |
| 4 | Contradiction Checker | Catch a rationale that disagrees with its own facts, and two candidates on opposite sides of one game | envelopes 2 and 3 |
| 5 | Portfolio Optimizer | Propose the order and the cut under the exposure limits | `calc/handicapper.cap` |
| 6 | Rationale Writer | Write the plain-language reason from envelope facts only | `calc/handicapper` note text |
| 6 | Post-Pick Tracker | Record, grade, compute closing-line value and score each agent | `storage/agent_ledger`, `backtest/archive` |

The Contrarian Analyst, CLV Predictor and Portfolio Optimizer are new
behaviour. In the first version they are advisory: their output is recorded
and shown, and they change the slate only through gates that reproduce today's
rules. Each earns influence only after a backtest shows it adds units.

## Gates (code only)

Between every phase: schema validation, and a count check (no item may appear
that the previous envelope did not contain; no item may vanish without a
recorded reason).

Phase 4 gates, each a pure function of the candidate, the envelopes and the config:

- `price_available`: the quoted price is still the best price in the latest signals, within the config's tolerance, and the quote is not older than the limit.
- `not_started`: the game has not started.
- `min_edge`: the edge is at or above the config's floor (default: the agent's current allowance of 1.5 points worse than sharp for form-backed game picks, 0 for props).
- `price_band` and `min_fair`: today's 1.60 to 2.05 and 46% rules, from config.
- `stake_rules`: stake is on the ladder, at or under the per-bet cap (5 units) and under the day's remaining exposure.
- `no_correlation`: one pick per game; no second pick on the same team or player the same day.
- `no_contradiction`: the Contradiction Checker found nothing.
- `human_review`: when the config's review rule matches (default: stake at or above a set size, or three or more risk flags), the pick is `held` until approved on the Factory page.

A pick moves on only when every gate passes. Portfolio limits are re-checked
by code after the optimizer proposes: per-day count, total exposure, per-sport share.

## Orchestration

`factory.run.run(slate, config, sources, clock) -> Run`. For each phase in
order: run its agents (each wrapped with a timer, a retry count from config
for exceptions, and an error record), merge proposals with the phase's merge
function, validate the envelope, apply gates, write the trace, continue or
halt. A required agent failing halts the phase; an optional one is recorded as
`unknown` and the run continues. The same call runs in the app, in tests with
canned slates, and over backtest rows.

Trace record per step: `run_id, seq, phase, agent or gate, started_at, ms,
input_digest, output, decision, error, cost` (cost is 0 for code; `prompt`
and `tokens` exist for a later model seat). Stored as one JSON file per run in
`.factory/runs/` (gitignored), newest 200 kept; on the hosted app the newest
runs are held in memory.

## Config

`factory.json` (falls back to `factory.example.json`): `mode` (`shadow` or
`live`), `bankroll` and `unit` (or `from_app` to use the app's settings),
`books`, `sports`, `markets`, the price band, minimum fair, minimum edge,
stake ladder, per-bet cap, daily exposure cap, picks per day, per-sport share,
quote-age limit, retry count, the human-review rule, and an on/off switch per
agent. Unknown keys are an error, so a typo cannot silently do nothing.

## Shadow, comparison and the switch

In `shadow` mode the app calls the factory with the same slate rows and the
same fetched tables the scan just used, so it costs no extra requests. The
factory's slate is recorded on paper under its own trial key, never as the
agent's record. `compare.py` reports, per slate, picks in both, only in the
current card and only in the factory, with the gate or rule that explains each
difference.

Because the first version reproduces today's rules, the expected result is an
identical card. The switch to `live` is offered only when: the cards match on
every compared live slate for a set number of days, the factory reproduces the
backtest's picks on the saved two-season rows, and the user says so. In `live`
mode the Desk and Command pages read the FinalSlate; the Board is unchanged.

## Closing-line value

For each recorded pick, the Post-Pick Tracker compares the price taken with
the last price for that side saved before the start (`backtest/archive`). This
is the last price the app saw, not the true close, and the page says so. The
CLV Predictor's forecasts are scored against it.

## The Factory page

One new page, after Command and Desk. Top to bottom: the six phases as a
status strip (last run time, items in and out, halted or clear); agent
swimlanes (one row per agent, what it proposed in the last run, time taken);
the current slate with each pick's gate results; picks held for review with
approve and reject; shadow versus current card; units won and closing-line
value with the luck range; run history with a drill-down into any run's trace.
The look follows the app's existing board style; layout options are shown as
mockups before it is built.

## Carried forward from earlier versions

Kept and placed inside the factory: the sharp-line fair value and its
fallbacks (phase 2), the handicapper's price band, form rule and checks
(phases 3 and 4), bets-versus-money (Contrarian Analyst), openers (Line
Movement Detector), one per game and eight a day (phase 5), the paper ledger,
grading and luck range (phase 6), the trial mechanism (shadow record), the
feed-problem note (phase 1 notes), the walk-forward backtests (the proof step
for any new agent). Left alone beside it: the Board, in-play tickets, the
Command station, parlays, Kalshi depth check (a later gate candidate).

## Decisions made after the builder check (the writer's calls, open to correction)

1. **The first version makes the same picks as today.** Gates that go beyond
   today's rules (`price_available` and quote age, cross-game `no_correlation`,
   per-sport share, `human_review`) are record-only by default: the trace and
   the page show "would have failed", and the pick is not dropped. Each can be
   made binding in the config. Human review is off by default.
2. **How the factory gets its facts.** The scan's fetched tables (splits, form,
   injuries, starters, ratings) are gathered into one `Sources` object that the
   scan and the factory share, so nothing is fetched twice. This is the only
   change to the current card's code and it must not change the card (covered
   by a parity test). Phase 1 covers every game for odds and movement, which
   are already in memory. News, form and the matchup reads stay lazy, as today:
   they are read only for sides that pass the price rules, and every other
   side carries `status: "not read"` rather than a guess.
3. **One run, and what it is compared with.** The factory runs once per changed
   slate (a digest of its inputs); a rerun with the same slate reuses the last
   run. It is compared with the scan's card from that same rerun. The day's
   remaining exposure counts picks already recorded today.
4. **Closing-line value without the local archive.** While a recorded pick's
   game has not started, each run updates `last_fair` and `last_price` on its
   record. After the start, value is the price taken against that last sharp
   fair value. This works on the hosted app and costs no requests. A pick never
   seen again before its start is `unknown`. `backtest/archive` is used only
   where it has a later price.
5. **The shadow record.** A new ledger writer stores the factory's own stake,
   trail and rationale, one row per `pick_key`, under the trial key `factory`.
   It never counts in the agent's record. The Factory page shows units won for
   that record beside the agent's.
6. **Backtest parity.** An adapter turns the saved lab rows into EdgeReport
   items with phase 1 marked `unknown`; the factory's phases 3 to 5 must return
   exactly what `backtest.lab.handicapper` returns on the same file.
7. **`pick_key`** is `sport|event_id|market|side|point|player`, with an empty
   player for game markets.
8. **Approvals**, when human review is switched on, live in a local file and are
   re-gated against the newest slate before they count. On the hosted app they
   last for the session only; that limit is shown on the page.

## Delivery order

1. Core: config, schema, orchestrator, trace, with tests on canned slates.
2. Phases 1 to 5 wrapping the existing maths, with a parity test against the current card on canned rows and on saved backtest rows.
3. Phase 6: shadow record, closing-line value, scorecards.
4. The Factory page, after mockups are picked.
5. Shadow hook in the app. The switch to live is not part of this work.

## Left to the builder

Module-internal names, the validator's implementation, the trace file format
details, the merge functions' internals, and test fixtures, provided the
interfaces and envelope fields above hold.
