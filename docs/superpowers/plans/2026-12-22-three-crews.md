# Three Crews Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Execution: native, in this session. No commit steps: the user commits when asked.

**Goal:** Handicapper, Trial and Factory each get a main tab with their own ship and crew, and one new backtest each.

**Architecture:** `backtest/crews.py` joins version 1 predictions to saved offers, runs the frozen comparisons and judges them; a tool writes `data/crew_backtest.json`, which ships with the app. `command/ship.html` draws any of three ships from an injected payload; `ui/crew.py` builds payloads, embeds the ship and draws the backtest panel. Pages stay in their own files.

**Tech stack:** Python 3, Streamlit, canvas. No new packages.

**Spec:** `docs/superpowers/specs/2026-12-22-three-crews-design.md`

## Global Constraints

- No new Odds API request. No change to pick rules, stakes, gates or stored records.
- Comparisons, arms and verdict rule exactly as in the spec; do not change them after seeing results.
- Works at 375 px, by keyboard, with reduced motion. Original artwork.
- Results file: summary figures and dated cumulative units only.
- Tests: standalone `check()` scripts, offline, `python run_tests.py --offline`.

## Review Focus

- Slate not loaded or feed failed: scene draws, numbers read "no slate yet" (Task 2, 3).
- Results file missing or malformed: panel says not run, page still draws (Task 2).
- Session still holding "Desk": lands on Handicapper (Task 3).
- Text from the feed containing `</script>`: cannot break out of the scene (Task 2).
- Factory halted or an agent failed: visible without opening anything (Task 3).

### Task 1: The three tests

**Files:** create `backtest/crews.py`, `tools/crew_backtest.py`, `tests/test_crews.py`, output `data/crew_backtest.json`.

**Produces:**
- `join(offers, predictions: {sport: [pred]}, same) -> list[dict]`: moneyline offers with `old` (the side's old-model chance); exact day, exactly one match, else dropped.
- `agrees(o) -> bool`: `o["old"] >= 1/o["dec"]`.
- `handicapper_arms(rows)`, `trial_arms(rows)`, `factory_arms(rows)` -> named lists of bets.
- `compare(a, b, draws=4000, seed=7) -> {"diff","lo","hi","verdict"}`: return per bet of a minus b, resampling whole days of both together. Verdict `clear` / `could be luck` / `too few to say` (either arm under 50).
- `run(rows) -> dict` as written to the results file.

- [ ] Failing tests: join drops doubleheaders and off-by-a-day games; draw uses `p_draw`; `agrees` at exactly break-even is True; swapping a gate removes only that gate; cap of eight for Handicapper and Factory, none for Trial; `compare` with 49 bets is too few, with identical arms is could be luck, with one arm always winning is clear; changing a later result leaves earlier picks unchanged; push counts 0.
- [ ] Implement. Counts from the real data must equal the spec table (210/237; 362/403/187, 108/90/40, 14/20/7, 11/10/5; 447, 285, 375, 454, 214). The tool refuses to write otherwise.
- [ ] Run the tool once and keep the output.

### Task 2: The ships and the panel

**Files:** create `command/ship.html`, `ui/crew.py`, `tests/test_crew_page.py`.

**Consumes:** `data/crew_backtest.json`.
**Produces:**
- `handicapper_crew(cands, on_card, at_risk)`, `trial_crew(rows)`, `factory_crew(run)` -> six `{"name","job","n","note"}`; `n` is None with no slate.
- `ship_html(ship: "scout"|"research"|"foundry", crew) -> str` (reuses `ui.command._js`), `draw_ship(ship, crew)`.
- `load_results(path=None) -> dict | None`, `panel_html(which, results) -> str`.

- [ ] Failing tests: Handicapper numbers equal `calc.desk.funnel` stages (Sharp line uses `gap`); None gives "no slate yet"; `</script>` in text cannot close the tag; no outside script; panel shows question, arms, counts, range and verdict word; missing or malformed file gives the not-run panel.
- [ ] Implement, art from theme A in `mockups/three-crews-options.html`.

### Task 3: The tabs

**Files:** create `ui/trial.py`; modify `app.py`, `ui/desk.py`, `ui/factory.py`, `ui/command.py`, `ui/desk_demo.py`; tests in `tests/test_crew_page.py`, `tests/test_factory_page.py`.

- [ ] Failing tests: menu order from the spec; old page name maps to Handicapper; example slate has at least one trial pick; Factory station detail opens itself when halted or an agent failed.
- [ ] `ui/desk.py`: ship first, "On trial" source removed, panel after the tabs, `desk_state` also returns `ledger`.
- [ ] `ui/trial.py` `render_trial(settings)`: ship, today's picks, in play, record and rules (`_trial_view` moved here), older trial as second view, panel.
- [ ] `ui/factory.py`: ship in place of the line; the line goes into a "What each station stopped" section.
- [ ] `app.py` menu and module reload list; Command caption says Handicapper tab.

### Task 4: Verify

- [ ] `python run_tests.py --offline`; example slate (`?demo=1`) at desktop and 375 px for all three tabs, console clean, reduced motion; one check that live tabs make no request the Desk did not already make.
