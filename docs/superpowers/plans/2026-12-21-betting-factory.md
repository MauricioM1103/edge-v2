# Betting Desk Factory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A six-phase pick pipeline (`factory/`) with checked envelopes, code gates, a trace, one config file and a Factory page, running in shadow beside the current card.

**Architecture:** A pure-Python package. `factory.run.run()` drives six phases; each phase runs small agent modules that return proposal fragments, merges them into an envelope, validates it and applies gates. Agents reuse the existing maths in `calc/` and read facts through one `Sources` object that the existing scan shares. The app calls the factory after its own scan and records the result as a trial.

**Tech Stack:** Python 3 standard library, Streamlit (existing). No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-21-betting-factory-design.md`

## Global Constraints

- No new entries in `requirements.txt`.
- Tests are standalone scripts in `tests/test_factory_*.py` using the project's `check(name, cond, detail="")` pattern, ending with `sys.exit(1 if FAILS else 0)`; no network; run with `python run_tests.py --offline`.
- The current card must not change: `python run_tests.py --offline` stays green after every task, and Task 9's parity test passes.
- Default config makes the same picks as today. Gates beyond today's rules are record-only by default.
- `.factory/` and `factory.json` are gitignored; `factory.example.json` is committed.
- No commit or push without the user's word. Where a task says "checkpoint", run the full offline suite instead of committing.
- Agents never write envelopes, call each other or touch the ledger. Only `factory/phases.py` merges and only `factory/gates.py` decides.
- User-facing words: plain English, no "pp", no jargon; "sharp line", "price", "units".

- From the research (SSSF repo, and Buchdahl on closing-line value): every gate and every phase defaults to fail, so a gate that raises, returns nothing or is missing counts as failed; each gate has at least one test case that must fail; the run carries its own `accepted: bool`, separate from the gates, false whenever a phase halted or a count check failed.
- Every agent fragment carries `agent` and `schema_version`; a fragment whose version the phase does not know is a hard failure at the boundary. Validation failures are counted per run in the trace.
- Closing-line value is `price taken / no-vig closing sharp price - 1`, as a percentage. Each record stores how the vig was removed, when the price was taken and when the closing price was seen. The page reports the mean with its standard error and the number of picks, and says that fewer than about 50 picks proves nothing.
- The trace stays as JSON files (the hosted disk is wiped and the app has no database); each step has `run_id`, `phase`, `seq` and `parent` so it can move to a database later.

## Review Focus

1. A scan row with no fair value or price (`from_edge` returns None): the factory skips it with a note; the run does not halt.
2. A fetcher raising or returning None (splits, form, injuries): the fact is `unknown`/`not read`; the pick is judged exactly as the scan judges it today.
3. An agent raising on one item: recorded in the trace with the error; a required agent halts that phase and the page says which; no partial slate is recorded.
4. A config with an unknown key or a wrong type: `load()` raises `ConfigError` naming the key; the app shows the message and runs with defaults in shadow.
5. Two player props in one game at the same line: distinct `pick_key`s; neither overwrites the other in the shadow record.

---

## Amendments from the plan review (these override the task text below where they differ)

1. **Parity against the real scan, not a copy (Tasks 4, 9).** Task 4 first records a golden test of the current block on fixture rows, then extracts the loop at `ui/pages.py` ~2650-2707 plus the cap into a pure `factory.sources.scan_card(edges, spec, src, trial=None) -> None` (mutating rows exactly as today) that `pages.py` calls. Task 9's parity test calls the same function. `compare.scan_card_fixture` is dropped.
2. **The factory never writes openers (Task 5).** Add `apis.openers.peek(event_id, market, side, now=None, path=PATH) -> dict | None` (read-only). Line Movement uses `peek` only.
3. **No extra fetches, same rows (Tasks 4, 6, 7).** `Sources.freeze()` is called after the scan; a frozen `Sources` answers from its memo and returns `not read` otherwise. Candidates are exactly the rows where `float(e["edge"] or 0) > 0 or filters.keeps(spec, b)` (the scan's `_agent_look`); trial-only rows never become candidates. A table is cached only when its fetch succeeded, as today (a raising fetch is retried on the next row).
4. **Gates recompute; they do not read agent verdicts (Task 8).** The rule gates (`price_band`, `min_fair`, `min_edge`, `form`, `checks`, `public_side`) recompute from EdgeReport numbers, `context` and config, with a test that their conjunction equals `assess()["passes"]` on every fixture row. `no_contradiction` is record-only and looks only at `proposes: True` candidates. `human_review` is computed by code from stake and flag count; the Risk Reviewer's text is advisory. Gates take no `reviews` argument.
5. **`not_started` is record-only in shadow** unless Task 4's reading of the scan confirms started rows are already filtered before the handicapper block; the finding is written into the gate's docstring.
6. **Cap semantics (Tasks 5 to 9).** Every item carries `row` (index in scan order), `game_id` (`event_id or matchup`, as `from_edge`) and `day` (UTC start date). Phase 5 calls `calc.filters.apply_strategy(spec_from_config(cfg), bets_in_row_order)`, the function the scan uses, so ties and the per-day count match. `one_per_game` is removed from phase 4 and lives only in phase 5. `portfolio_ok` counts per `day`.
7. **`pick_key` uses the row's raw market** (`e["market"]`, so `spreads_h1` and alternates stay distinct). A duplicate key within one envelope is a validation error.
8. **Ledger hygiene (Task 10).** Add `last_fair`, `last_price`, `seen_at` to `storage/remote.py`'s volatile fields; in `agent_ledger.merge` the row with the later `seen_at` keeps those three fields; factory rows are deduplicated by `_slot(row)` with the trial key, the way trial rows are. `log_factory` overrides `confidence`, `form`, `reads`, `steps` and `capper_note` with the factory's own values.
9. **Shadow hook (Task 11).** `desk_state` pops `_factory_in` before the scan, skips the factory in demo mode, calls `log_factory(push=False)` before the single existing `agent_ledger.push()`, and does nothing when the ledger is not in sync. `_src` is stashed inside the handicapper branch where it exists.
10. **Interfaces.** `slate_digest` covers each candidate row's key, price, fair value, form verdict, splits read, read verdicts, the config digest and the clock's date. The list of gate names lives in `factory/config.py` (`GATE_NAMES`) and `factory/gates.py` asserts it implements exactly those. EdgeReport `context` stores the verbatim splits, form and reads dicts the scan passed to `assess`, and the bet passed to `assess` carries `_edge` with `is_prop`.
11. Dollar stakes and the Kalshi depth cut are not modelled in shadow; `compare` shows units only and says so.

### Task 1: Config

**Files:** Create `factory/__init__.py`, `factory/config.py`, `factory.example.json`; modify `.gitignore` (add `.factory/`, `factory.json`); test `tests/test_factory_core.py`.

**Interfaces — Produces:**
- `class ConfigError(ValueError)`
- `DEFAULTS: dict` with exactly these keys: `mode` ("shadow"), `bankroll` ("from_app"), `unit` ("from_app"), `books` (None = app's), `sports` (None), `markets` (None), `price_min` 1.60, `price_max` 2.05, `min_fair` 0.46, `max_price_gap_points` 1.5, `stake_ladder` {"1":0.5,"2":0.75,"3":1.0,"4":1.25,"5":1.5}, `max_stake_units` 5.0, `daily_exposure_units` None, `picks_per_day` 8, `one_per_game` True, `per_sport_share` None, `quote_age_limit_s` 900, `price_tolerance` 0.02, `retries` 1, `binding_gates` ["not_started","price_band","min_fair","min_edge","form","checks","public_side","stake_rules","one_per_game","no_contradiction"], `human_review` {"enabled": False, "stake_units_at_least": 2.0, "risk_flags_at_least": 3}, `agents` {} (name -> False to switch off), `trace_keep` 200.
- `load(path: str | None = None) -> dict`: reads `factory.json`, else `factory.example.json`, else `DEFAULTS`; overlays on `DEFAULTS`; raises `ConfigError` on unknown key, wrong type, `mode` not in ("shadow","live"), `price_min >= price_max`, or a `binding_gates` name not in `factory.gates.GATES` (import lazily).
- `validate(cfg: dict) -> dict`.

- [ ] Write tests: defaults load with no file; a file overriding `picks_per_day` to 5 is honoured; unknown key `pick_per_day` raises `ConfigError` whose message contains `pick_per_day`; `mode: "auto"` raises; `price_min` 2.2 raises; `factory.example.json` loads and equals `DEFAULTS`.
- [ ] Run `python tests/test_factory_core.py`; expect failure: no module `factory`.
- [ ] Implement. Run; expect pass. Checkpoint.

### Task 2: Schema validator and envelope specs

**Files:** Create `factory/schema.py`; test in `tests/test_factory_core.py`.

**Interfaces — Produces:**
- `class EnvelopeError(ValueError)` with `.errors: list[str]`.
- A spec language of plain dicts: `{"type": "str"|"num"|"int"|"bool"|"list"|"dict"|"any", "required": bool, "nullable": bool, "enum": [...], "min": x, "max": x, "items": spec, "fields": {name: spec}, "extra": bool}`.
- `check(value, spec, path="") -> list[str]` (empty = valid; each error is `path: message`).
- `SPECS: dict[str, dict]` for `NormalizedGameSignals`, `EdgeReport`, `CandidatePicks`, `GateReport`, `FinalSlate`, `LearningRecord`, with the fields the design lists; unknown top-level keys are errors; item dicts allow no extras except under `context`, `news`, `movement`, `odds`.
- `envelope(name, run_id, phase, items, notes=None, created_at=None, **extra) -> dict` building the common head with `version: 1`.
- `validate(env: dict) -> dict` raising `EnvelopeError`.
- `pick_key(sport, event_id, market, side, point, player="") -> str` = `"|".join(...)` with `point` rendered `""` when None and as `repr(float)` otherwise, all lower-cased except ids.

- [ ] Tests: a minimal valid envelope of each kind validates; missing `pick_key` in an EdgeReport item reports `items[0].pick_key`; `stake_units` of -1 fails; `decision: "maybe"` fails; an unknown top-level key fails; two props differing only by player give different `pick_key`s; `point` None and 0.0 give different keys.
- [ ] Run, see fail, implement, pass. Checkpoint.

### Task 3: Trace

**Files:** Create `factory/trace.py`; test in `tests/test_factory_core.py`.

**Interfaces — Produces:**
- `class Trace: __init__(run_id: str, started_at: str)`, `.step(phase: int, kind: str, name: str, ms: float, input_digest: str, output, decision: str | None = None, error: str | None = None, cost: float = 0.0) -> dict` (assigns `seq`), `.steps: list[dict]`, `.to_dict() -> dict`.
- `digest(obj) -> str`: sha1 of canonical JSON (sort keys, `default=str`), first 12 hex.
- `save(run: dict, folder: str = ".factory/runs", keep: int = 200) -> str | None` (one file `<started_at-compact>_<run_id>.json`; prune oldest; returns None and never raises when the disk is not writable).
- `recent(folder=".factory/runs", n=20) -> list[dict]` newest first; `load(path) -> dict`.
- `MEMORY: list[dict]` (newest runs, capped at 20) appended by `remember(run)` for the hosted app.

- [ ] Tests (temp folder): steps get increasing `seq`; digest is stable under key order; save then recent round-trips; with `keep=3` and five saves three files remain; save into a path under a file returns None.
- [ ] Run, fail, implement, pass. Checkpoint.

### Task 4: Sources, shared with the scan

**Files:** Create `factory/sources.py`; modify `ui/pages.py` (the block from `_extra_reads` to the `_hc.assess` call, about lines 2585-2690); test `tests/test_factory_sources.py`.

**Interfaces — Produces:**
- `class Sources: __init__(self, raw_games: dict, fetch: dict, now=None)`. `fetch` maps names to callables so tests inject fakes: `splits_fetch(sport)`, `splits_for_pick(...)`, `form_results(sport, days)`, `form_recent(games, sport)`, `form_check(...)`, `injuries_fetch(sport)`, `injuries_for_team(tab, team)`, `probables(sport)`, `probable_for(tab, team)`, `weather_for_game(sport, home, start)`, `opener_note(...)`. `Sources.live(raw_games)` builds it from `apis.*`.
- `splits(e: dict, b: dict) -> dict | None`, `form(e, b) -> dict | None`, `reads(e, b) -> dict` — the exact logic now inline in `ui/pages.py`, each memoised per `id(e)`, each swallowing fetch errors as today.
- `was_read(e, what: str) -> bool` (`what` in "splits","form","reads") so the factory can mark `not read` without triggering a fetch.

- [ ] Tests with fake fetchers: `form` is fetched once per sport across many rows; a raising `splits_fetch` gives None and does not raise; `reads` for an NFL total includes `weather` when the fake returns one and never calls `probables`; `was_read` is False before and True after; half-market rows are the caller's concern (not filtered here).
- [ ] Run, fail, implement `Sources`.
- [ ] Replace the inline code in `ui/pages.py` with a `Sources.live(_raw_games)` instance (`_src`) and calls `_src.splits(e, _b)`, `_src.form(e, _b)`, `_src.reads(e, _b)`, keeping the same conditions around them (`is_prop`, `_half`, the form-supports-and-in-band rule, the trial's `wants_reads`). Keep `_op.flush()` and the splits status line. Stash `_src` and the list of looked-at rows in `st.session_state["_factory_in"] = {"src": _src, "edges": edges}` when `quiet`.
- [ ] Run `python run_tests.py --offline`; expect the previous total plus the new checks, 0 failed.

### Task 5: Agent interface and phase 1

**Files:** Create `factory/agents/__init__.py`, `factory/agents/odds_monitor.py`, `news_scanner.py`, `line_movement.py`; create `factory/phases.py` (phase 1 only); test `tests/test_factory_phases.py`.

**Interfaces — Produces:**
- `class Ctx` (in `factory/agents/__init__.py`): fields `config: dict`, `clock: datetime`, `sources: Sources | None`, `rows: list[dict]` (scan rows), `ledger_today: list[dict]`, `run_id: str`.
- Every agent module: `NAME: str`, `PHASE: int`, `REQUIRED: bool`, `READS: tuple[str, ...]`, `propose(envelope: dict | None, ctx: Ctx) -> dict`.
- `REGISTRY: dict[int, list[module]]` in phase order.
- Phase 1 fragments: Odds Monitor `{"games": {game_id: {game_id, sport, home, away, start_utc, started, odds: {"market|side|point|player": {book, odds_decimal, odds_american, fair_prob, fair_source, quote_age_s, row: index}}}}}` built from `ctx.rows` via `calc.filters.from_edge`; rows `from_edge` rejects are listed under `"skipped"` with a reason. News Scanner `{"news": {game_id: {"status": "read"|"not read"|"unknown", "injuries": ..., "weather": ..., "starters": ...}}}` using only what `sources.was_read` says is already in memory. Line Movement `{"movement": {game_id: {key: {"opener_fair", "current_fair", "change_points", "age_h"} | {"status": "unknown"}}}}`.
- `phases.merge_1(fragments: dict[str, dict], ctx) -> envelope` → `NormalizedGameSignals`.

- [ ] Tests on a canned three-game slate (`tests/factory_fixtures.py`: `rows()` returning scan-shaped rows for an NBA total, an NHL moneyline, a prop, one row with no fair value; `fake_sources()`): the envelope validates; the no-fair row appears in `notes` and not in items; `started` is true for a game whose start is before the clock; news is `not read` for a game no row triggered a read for.
- [ ] Run, fail, implement, pass. Checkpoint.

### Task 6: Phase 2 (edges)

**Files:** Create `factory/agents/matchup_analyst.py`, `consensus_builder.py`, `inefficiency_detector.py`; extend `factory/phases.py`; tests in `tests/test_factory_phases.py`.

**Interfaces — Produces:**
- Inefficiency Detector: per side `{pick_key, edge_pct, ev_pct}` from `from_edge` (`edge_pct` = fair minus implied, in points; `ev_pct` = fair × price − 1, in %).
- Consensus Builder: `{pick_key, fair_prob, fair_source, confidence}`; `confidence` = 1.0 when the source is the sharp book and the quote is within `quote_age_limit_s`, 0.7 for a fallback source, 0.5 when stale; plus the exchange read when present.
- Matchup Analyst: `{pick_key, context: {"form": {verdict, text} | {"status": "not read"}, "reads": {name: {verdict, text}}, "splits": {...} | None}}`. It asks `sources` for form, reads and splits under exactly the scan's conditions (not a prop, not a half market; reads only when form supports and the side passes `calc.filters.keeps(H.SPEC-equivalent from config, b)`), so the same facts are read and no more.
- `phases.merge_2(...) -> EdgeReport`; code gate `count_check(prev, env)`.

- [ ] Tests: edge and EV match `from_edge` to 1e-9 on each fixture row; a prop has `context.form.status == "not read"`; a side outside the price band has no `reads`; the envelope validates; an item whose `pick_key` was not in phase 1 fails `count_check`.
- [ ] Run, fail, implement, pass. Checkpoint.

### Task 7: Phase 3 (candidates)

**Files:** Create `factory/agents/primary_handicapper.py`, `contrarian.py`, `sizer.py`; extend `phases.py`; tests in `tests/test_factory_phases.py`.

**Interfaces — Produces:**
- Primary Handicapper: for every EdgeReport item the scan would assess, calls `calc.handicapper.assess(bet, splits, form, reads)` and returns `{pick_key, proposes: bool, confidence_1_5, steps, reasons, rationale (assess note), form, money, checks_for, checks_against}`.
- Contrarian Analyst: `{pick_key, against: str, risk_flags: [str]}` with flags from this fixed list: `public_side`, `checks_against`, `line_moving_away` (movement change against the side by 1 point of probability or more), `stale_quote`, `injuries_unknown`, `thin_edge` (edge below 0), `long_wait` (start more than 24 hours away).
- Sizer: `{pick_key, stake_units, stake_basis}` from `config["stake_ladder"][str(confidence)]`, capped at `max_stake_units`; 0 when not proposed.
- `merge_3 -> CandidatePicks`: one item per assessed side (proposed or not) with the brief's fields `sport, game, market, selection, odds, stake_units, edge_estimate, rationale, risk_flags` plus `pick_key, book, fair_prob, confidence_1_5, steps, against, stake_basis, proposes`.

- [ ] Tests: on the fixture, the set of proposed `pick_key`s equals the rows where `assess()["passes"]`; stakes equal `H.UNITS[confidence]`; a side with a "public" split carries `public_side`; a config ladder of all 1.0 gives 1.0 stakes; envelope validates.
- [ ] Run, fail, implement, pass. Checkpoint.

### Task 8: Gates, phase 4 and phase 5

**Files:** Create `factory/gates.py`, `factory/agents/risk_reviewer.py`, `clv_predictor.py`, `contradiction_checker.py`, `portfolio_optimizer.py`; extend `phases.py`; test `tests/test_factory_gates.py`.

**Interfaces — Produces:**
- `GATES: dict[str, callable]`, each `gate(cand: dict, env: dict, signals: dict, ctx: Ctx) -> {"gate", "passed": bool, "reason": str}`: `not_started`, `price_band`, `min_fair`, `min_edge`, `form`, `checks`, `public_side` (these five restate `assess`'s rules from the candidate's `steps`/`reasons`, so a candidate with `proposes: False` fails the matching gate with the same reason text), `stake_rules`, `one_per_game`, `no_contradiction`, and record-only by default: `price_available`, `quote_fresh`, `no_same_team_twice`, `human_review`.
- `apply(cands_env, signals_env, reviews: dict, ctx) -> GateReport envelope`: every gate runs on every candidate; `decision` = `rejected` if any gate in `config["binding_gates"]` fails, else `held` if `human_review` is binding and fails and no approval exists, else `accepted`. Non-binding failures appear with `"binding": False`.
- Risk Reviewer `{pick_key, verdict: "ok"|"review", text}`; CLV Predictor `{pick_key, forecast: "better"|"worse"|"flat"|"unknown", text}` (from movement: the price is expected to get worse when the sharp line has moved toward the side); Contradiction Checker `{pick_key, verdict: "ok"|"contradiction", text}` for: rationale says form supports while `context.form.verdict` is not `supports`; two candidates on opposite sides of one game and market.
- `factory/approvals.py`: `load(path=".factory/approvals.json") -> dict[pick_key, {"decision": "approved"|"rejected", "at"}]`, `decide(pick_key, decision, path=...)`; an approval counts only for the run that re-gates the pick (all other gates must pass again).
- Portfolio Optimizer `{order: [pick_key], dropped: [{pick_key, reason}]}` = `calc.handicapper.cap` order (one per game by edge, then `picks_per_day` by edge).
- `phases.merge_5(...) -> FinalSlate` then code re-check `portfolio_ok(slate, ctx) -> list[str]` (count ≤ `picks_per_day`, exposure ≤ `daily_exposure_units` when set, one per game when `one_per_game`); `projected_units` = Σ stake × EV.

- [ ] Tests: a started game is rejected by `not_started`; a 2.40 price by `price_band`; a stale quote fails `quote_fresh` but the pick is still `accepted` by default and `rejected` when `quote_fresh` is added to `binding_gates`; two candidates in one game leave one on the slate and one in `dropped` with a reason; `human_review` enabled holds a 2-unit pick; nine acceptable candidates give eight picks; exposure equals the sum of stakes; a gate that raises is recorded as failed with the error and never passes.
- [ ] Run, fail, implement, pass. Checkpoint.

### Task 9: Orchestrator and parity

**Files:** Create `factory/run.py`, `factory/compare.py`; tests `tests/test_factory_run.py`.

**Interfaces — Produces:**
- `run(rows: list[dict], config: dict, sources, clock: datetime, ledger_today: list[dict] | None = None) -> dict` returning `{"run_id", "started_at", "ms", "mode", "halted_at": int | None, "error": str | None, "envelopes": {1..6: env}, "trace": [...], "slate": FinalSlate | None, "counts": {phase: {"in", "out"}}}`. Each agent call is timed and retried `config["retries"]` times on exception; a switched-off agent is skipped with a trace step; a required agent failing, or an envelope failing validation, sets `halted_at` and stops; nothing after the halt runs.
- `slate_digest(rows) -> str` over each row's `pick_key`, price and fair value; `run_cached(rows, ..., cache: dict)` reuses the last run when the digest matches.
- `compare.diff(rows: list[dict], run: dict) -> {"both": [...], "only_current": [...], "only_factory": [...]}` where current = rows with `capper.taken`; each entry carries `pick_key`, label, both stakes, and for one-sided entries the gate or reason that explains it.
- `compare.scan_card_fixture(rows, sources) -> rows` (test helper that applies the same assess-and-cap block the scan uses, so parity can be tested without Streamlit).

- [ ] Tests: on the fixture slate the factory's slate `pick_key`s and stakes equal the scan card's (parity); `diff` shows all in `both`; an agent that raises twice halts at its phase with `error` set and `slate` None; with `retries: 1` an agent that fails once then succeeds does not halt; switching off the Contrarian Analyst still produces a valid slate; the same rows twice hit the cache; every trace step has `phase`, `name`, `ms`, `input_digest`.
- [ ] Backtest parity: `tests/test_factory_run.py::test_backtest_parity` loads the saved lab rows when `data/agent_backtest/` has them (skip with a printed note otherwise), adapts them with `factory.run.from_lab_rows(rows) -> EdgeReport`, runs phases 3 to 5 per day and checks the picks equal `backtest.lab.handicapper(rows)`.
- [ ] Run, fail, implement, pass. Run the full offline suite.

### Task 10: Phase 6 (record, closing-line value, scorecards)

**Files:** Create `factory/learn.py`, `factory/agents/rationale_writer.py`, `post_pick_tracker.py`; modify `storage/agent_ledger.py` (add `log_factory`, `touch_last_price`); tests `tests/test_factory_learn.py`.

**Interfaces — Produces:**
- `agent_ledger.FACTORY_KEY = "factory"`; `log_factory(slate: dict, rows_by_key: dict, path=None, now=None, push=True) -> int`: one row per `pick_key` not already stored under that key, pre-game only, built with `row_from_edge` then `source=TRIAL_SOURCE, trial="factory", pick_key=..., risk_units=<factory stake>, steps, capper_note=<rationale>, methodology="Factory (shadow, paper)"`. `is_trial` already excludes these from the agent's record.
- `touch_last_price(updates: dict[pick_key, {"last_fair", "last_price", "seen_at"}], path=None) -> int` for open factory rows whose game has not started; at most one write per minute.
- `learn.clv(row: dict) -> {"clv_pct": float | None, "status": "ok"|"unknown"}`: `price_decimal * last_fair - 1`, times 100 (price taken over the no-vig closing price, minus 1); `unknown` without `last_fair`. `learn.clv_summary(rows) -> {"n", "mean_pct", "stderr_pct", "beat": int}`.
- `learn.scorecards(rows: list[dict], runs: list[dict]) -> dict[agent, {...}]`: for the CLV Predictor, forecasts made and share correct; for the Contrarian Analyst, record of picks by flag count; for others, runs, errors and median ms.
- Rationale Writer `{pick_key, rationale}` composed only from envelope fields; Post-Pick Tracker `{recorded: int, settled: [...], clv: {...}}` — the only agent module allowed to call the ledger, and only through `learn`.

- [ ] Tests (temp ledger path): a slate of two picks writes two rows once and none on a second call; two props with the same line stay separate; a started game is not written; `touch_last_price` updates only unstarted factory rows; `clv` is +4.0% for taken 2.00 with last fair 0.52 and `unknown` without it; `clv_summary` of [+4, 0, -2] has n 3 and mean 0.667; factory rows never appear in `calc.desk.agent_picks(...)`.
- [ ] Run, fail, implement, pass. Run the full offline suite.

### Task 11: Shadow hook in the app

**Files:** Modify `ui/desk.py::desk_state`; test in `tests/test_factory_run.py` (pure helper only).

**Interfaces — Produces:** `factory.run.shadow(rows, sources, settings, now) -> dict | None`: loads config (on `ConfigError` uses defaults and returns the message in `run["config_error"]`), runs `run_cached`, calls `agent_ledger.log_factory` and `touch_last_price` (never when `mode` is not `shadow`/`live`), saves and remembers the trace, never raises. `desk_state` calls it with `st.session_state["_factory_in"]` when present and returns the run under `"factory"`.

- [ ] Test: `shadow` with a raising agent returns a run with `halted_at` and writes nothing to the ledger; with a bad config returns `config_error` and still runs.
- [ ] Implement; run the full offline suite; load the local app once and confirm the Desk card is unchanged.

### Task 12: The Factory page

**Files:** Create `ui/factory.py`; modify `app.py` (page list and route, after Desk); CSS in the existing style module the Desk uses; test `tests/test_factory_page.py` (HTML builders only).

Built after the user picks a mockup. Pure builders, each returning an HTML string: `status_strip(run)`, `swimlanes(run)`, `slate_html(run, unit_dollars)`, `held_html(run)`, `compare_html(diff)`, `record_html(rows)`, `history_html(runs)`, `trace_html(run)`. `render_factory(settings)` calls `desk_state` and draws them.

- [ ] Tests: each builder escapes text (`<b>` in a team name appears as `&lt;b&gt;`); a halted run shows the phase and the error; an empty slate says no picks passed and names the gate that stopped the most; record-only failures read "would have failed".
- [ ] Implement, run tests, verify in the running app at desktop and 375px.
