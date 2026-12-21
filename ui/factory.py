"""The Factory page: the six-phase pipeline made visible.

Top: the line. Six stations, how many prices reached each, what each one
stopped and which agents work there. Below: one punched ticket per pick, a hole
for every phase it cleared and a strike where it stopped. Then the factory's
own record, the agents' timings, past runs and the config in force.

Only a pick on the factory's slate is drawn on paper, as everywhere in the app.
All markup is built here as strings; the builders take plain dicts and are
tested without Streamlit (tests/test_factory_page.py).
"""
from __future__ import annotations

import html as _h
from typing import Iterable, Optional

from factory import agents as A, gates as G
from factory.run import NAMES
from ui.factory_css import CSS

AGENT_TITLE = {a.name: a.title for a in A.REGISTRY.values()}
STATION_UNIT = {1: "priced sides", 2: "weighed", 3: "proposed", 4: "accepted", 5: "on the slate", 6: "for the record"}
CLV_WORDS = {"better": "likely to beat the closing price", "worse": "likely to be worse than the closing price",
             "flat": "likely to close about the same", "unknown": "no earlier line to judge from"}


def esc(v) -> str:
    return _h.escape(str(v if v is not None else ""))


def _u(x) -> str:
    return f"{float(x):g}u"


def _env(run: dict, kind: str) -> Optional[dict]:
    return ((run or {}).get("envelopes") or {}).get(kind)


def _first_stop(c: dict) -> str:
    for s in c.get("steps") or []:
        if s.get("state") == "fail":
            return str(s.get("label") or "")
    return ""


def _label(gate: str) -> str:
    return G.LABELS.get(gate, gate)


def _said(c: dict, g: dict, bad: list, soft: list, dropped: dict, why: dict) -> list:
    key = c["pick_key"]
    said = [("Primary Handicapper", c.get("short") or ("take" if c["proposes"] else "pass")),
            ("Contrarian Analyst", ", ".join(f.replace("_", " ") for f in c["risk_flags"]) if c.get("risk_flags") else "nothing against it"),
            ("Bankroll-Aware Sizer", c.get("stake_basis") or "")]
    mv = c.get("movement") or {}
    if mv.get("delta_pts") is not None:
        said.append(("Line Movement Detector", f"sharp line has moved {mv['delta_pts']:+.1f} pts since it opened"))
    for r in g.get("reviews") or []:
        said.append((AGENT_TITLE.get(r.get("agent"), r.get("agent")), r.get("text") or ""))
    if c["proposes"]:
        said.append(("CLV Predictor", CLV_WORDS[g["clv_forecast"]]))
    for x in bad:
        said.append((f"Gate: {_label(x['gate'])}", x["reason"]))
    for x in soft:
        said.append((f"Gate (recorded only): {_label(x['gate'])}", x["reason"]))
    if key in dropped:
        said.append(("Slate", dropped[key]))
    if key in why:
        said.append(("Rationale Writer", why[key]))
    return said


def pick_views(run: dict) -> list:
    """One dict per weighed price: where it got to, its six punches and what each agent said."""
    cands, report, slate = _env(run, "CandidatePicks"), _env(run, "GateReport"), _env(run, "FinalSlate")
    learn = _env(run, "LearningRecord")
    if not cands or not report:
        return []
    gates = {g["pick_key"]: g for g in report["items"]}
    on = {p["pick_key"] for p in (slate or {}).get("items") or []}
    dropped = {d["pick_key"]: d["reason"] for d in (slate or {}).get("dropped") or []}
    why = {i["pick_key"]: i["rationale"] for i in (learn or {}).get("items") or []}
    out = []
    for c in cands["items"]:
        key = c["pick_key"]
        g = gates.get(key) or {"gates": [], "decision": "rejected", "reviews": [], "clv_forecast": "unknown"}
        punch = [{"state": "ok", "label": "Priced"}, {"state": "ok", "label": f"Edge {c['edge_estimate']:+.1f}"}]
        bad = [x for x in g["gates"] if x["binding"] and not x["passed"]]
        soft = [x for x in g["gates"] if not x["binding"] and not x["passed"]]
        if not c["proposes"]:
            stage = 3
            punch.append({"state": "stop", "label": _first_stop(c) or "Passed"})
        else:
            punch.append({"state": "ok", "label": f"{c['confidence_1_5']} of 5"})
            if g["decision"] == "held":
                stage = 4
                punch.append({"state": "warn", "label": "Needs your yes"})
            elif g["decision"] != "accepted":
                stage = 4
                punch.append({"state": "stop", "label": _label(bad[0]["gate"]) if bad else "Gates"})
            else:
                punch.append({"state": "warn", "label": _label(soft[0]["gate"])} if soft else {"state": "ok", "label": "Gates"})
                if key in on:
                    stage = 6
                    punch.append({"state": "ok", "label": "Slate"})
                else:
                    stage = 5
                    punch.append({"state": "stop", "label": "Dropped"})
        rest = ["", "", "", "Not gated", "Not on slate"]
        while len(punch) < 5:
            punch.append({"state": "none", "label": rest[len(punch)]})
        punch.append({"state": "none", "label": "Not recorded"})
        out.append({"pick_key": key, "row": c["row"], "selection": c["selection"], "game": c["game"], "market": c["market"],
                    "sport": c["sport"], "odds": c["odds"], "stake": c["stake_units"], "edge": c["edge_estimate"],
                    "book": c["book"], "stage": stage, "punch": punch, "said": _said(c, g, bad, soft, dropped, why),
                    "decision": g["decision"], "on_slate": key in on, "start_utc": c.get("start_utc") or ""})
    return out


def _crew(run: dict, n: int) -> str:
    steps = {s["name"]: s for s in (run.get("trace") or []) if s["kind"] == "agent"}
    lis = []
    for a in A.for_phase(n):
        s = steps.get(a.name)
        state = "idle" if s is None else "off" if s["decision"] == "off" else "failed" if s["decision"] == "failed" else "ok"
        word = {"idle": "did not run", "off": "switched off", "failed": "failed", "ok": ""}[state]
        lis.append(f'<li class="{state}" title="{esc(a.job)}"><span class="d" aria-hidden="true"></span>'
                   f'<span>{esc(a.title)}{(" (" + word + ")") if word else ""}</span></li>')
    return f'<ul class="fx-crew" aria-label="Agents at this station">{"".join(lis)}</ul>'


def _bins(run: dict, recorded: int) -> dict:
    """What each station stopped: phase -> (count, text)."""
    c = run.get("counts") or {}
    sig, slate, cands = _env(run, "NormalizedGameSignals"), _env(run, "FinalSlate"), _env(run, "CandidatePicks")
    out = {}
    skipped = next((n for n in (sig or {}).get("notes") or [] if "no price" in n), "")
    out[1] = (int(skipped.split()[0]) if skipped else 0,
              "board rows with no price or no fair value" if skipped else "every row was priced")
    out[2] = (c.get("signals", 0) - c.get("edges", 0), "not weighed: no edge and outside the price rules")
    tally = {}
    for x in (cands or {}).get("items") or []:
        if not x["proposes"]:
            k = _first_stop(x) or "passed"
            tally[k] = tally.get(k, 0) + 1
    top = sorted(tally.items(), key=lambda kv: -kv[1])[:2]
    out[3] = (c.get("edges", 0) - c.get("candidates", 0),
              ("passed by the handicapper: " + ", ".join(f"{n} on {k.lower()}" for k, n in top)) if top else "passed by the handicapper")
    held = c.get("held", 0)
    stopped = c.get("candidates", 0) - c.get("accepted", 0)
    out[4] = (stopped, ("stopped by a gate" + (f" ({held} waiting for your yes)" if held else "")) if stopped
              else "every proposal cleared the gates")
    drops = [d["reason"] for d in (slate or {}).get("dropped") or []]
    out[5] = (len(drops), drops[0] if drops else "nothing dropped")
    out[6] = (0, f"{recorded} newly written to the paper record" if recorded else "nothing new to record")
    return out


def line_html(run: dict, recorded: int = 0) -> str:
    """The production line: six stations, the count that reached each, what each stopped, and its agents."""
    c = run.get("counts") or {}
    reached = {1: c.get("signals", 0), 2: c.get("edges", 0), 3: c.get("candidates", 0), 4: c.get("accepted", 0),
               5: c.get("slate", 0), 6: c.get("slate", 0)}
    halted = run.get("halted_at")
    bins = _bins(run, recorded)
    lis = []
    for n in range(1, 7):
        if halted and n > halted:
            cls, count, unit, slips = "fx-st idle", "not reached", "", ""
            bin_html = '<div class="fx-bin"><b class="zero">&nbsp;</b>the run stopped before this station</div>'
        elif halted and n == halted:
            cls, count, unit, slips = "fx-st halt", "Halted", "", ""
            bin_html = f'<div class="fx-bin"><b>Stopped here</b>{esc(run.get("halt_reason"))}</div>'
        else:
            k = int(reached[n])
            cls, count, unit = "fx-st", str(k), STATION_UNIT[n]
            slips = "<i></i>" * min(k, 6) + (f'<i class="more">+{k - 6}</i>' if k > 6 else "")
            b, text = bins[n]
            bin_html = (f'<div class="fx-bin"><b class="{"zero" if not b else ""}">{b} stopped</b>{esc(text)}</div>' if n < 6
                        else f'<div class="fx-bin"><b class="zero">&nbsp;</b>{esc(text)}</div>')
        lis.append(
            f'<li class="{cls}"><div class="fx-st-h"><div class="fx-st-n">{n}</div><div class="fx-st-nm">{NAMES[n]}</div>'
            f'<div class="fx-st-c"> {esc(count)} </div><div class="fx-st-u">{esc(unit)}</div></div>'
            f'<div class="fx-st-b"><div class="fx-belt" aria-hidden="true">{slips}</div>{bin_html}</div>{_crew(run, n)}</li>')
    empty = '<p class="fx-none">No prices on the board to work with right now.</p>' if not halted and not c.get("signals") else ""
    return f'<ol class="fx-line" aria-label="The six phases of the last run">{"".join(lis)}</ol>{empty}'


def _punch_html(v: dict) -> str:
    cells = "".join(f'<div class="{p["state"]}"><span class="fx-hole {p["state"]}" aria-hidden="true"></span><b>{esc(p["label"])}</b></div>'
                    for p in v["punch"])
    return f'<div class="fx-punch">{cells}</div>'


def _one(v: dict, recorded: bool, open_: bool = False) -> str:
    if recorded:
        v = dict(v, punch=v["punch"][:5] + [{"state": "ok", "label": "Recorded"}])
    said = "".join(f"<div><dt>{esc(a)}</dt><dd>{esc(t)}</dd></div>" for a, t in v["said"])
    stake = f'<small>{_u(v["stake"])}</small>' if v["stake"] else ""
    return (f'<article class="{"fx-tk ticketish" if v["on_slate"] else "fx-row"}">'
            f'<div class="fx-top"><div><div class="fx-pick">{esc(v["selection"])}</div>'
            f'<div class="fx-meta">{esc(v["sport"].upper())} &middot; {esc(v["game"])} &middot; {esc(v["book"])}</div></div>'
            f'<div class="fx-px">{v["odds"]:.2f}{stake}</div></div>{_punch_html(v)}'
            f'<details{" open" if open_ else ""}><summary>What each agent said</summary><dl class="fx-said">{said}</dl></details></article>')


def tickets_html(run: dict, recorded: Optional[Iterable[str]] = None) -> str:
    """Slate picks as punched paper tickets, then held picks, then everything stopped along the way."""
    if run.get("halted_at"):
        return ""
    views = pick_views(run)
    rec = set(recorded or ())
    slate = [v for v in views if v["on_slate"]]
    held = [v for v in views if v["decision"] == "held"]
    rest = sorted((v for v in views if not v["on_slate"] and v["decision"] != "held"), key=lambda v: (-v["stage"], -v["edge"]))
    out = ['<div class="fx-h2">The slate<small>one ticket per pick, punched at each phase it cleared</small></div>']
    if slate:
        out.append('<div class="fx-grid">' + "".join(_one(v, v["pick_key"] in rec, i == 0) for i, v in enumerate(slate)) + "</div>")
    else:
        out.append('<p class="fx-none">No picks made the slate on this run.</p>')
    if held:
        out.append('<div class="fx-h2">Held for you<small>the gates will not pass these without your yes</small></div>'
                   '<div class="fx-grid">' + "".join(_one(v, False) for v in held) + "</div>")
    if rest:
        shown = rest[:30]
        more = f" Showing the {len(shown)} that got furthest." if len(rest) > len(shown) else ""
        out.append(f'<details class="fx-more"><summary>Stopped along the way ({len(rest)})</summary><div>'
                   f'<p class="fx-none">Each row shows the phase that stopped it.{more}</p>'
                   f'<div class="fx-grid">' + "".join(_one(v, False) for v in shown) + "</div></div></details>")
    return "".join(out)


def compare_html(cmp: Optional[dict]) -> str:
    if not cmp:
        return ""
    if cmp.get("error"):
        return (f'<div class="fx-cmp err" role="status"><strong>No comparison</strong>'
                f'<span>The factory did not finish: {esc(cmp["error"])}. The agent\'s card is not affected.</span></div>')
    if cmp["same"]:
        return (f'<div class="fx-cmp" role="status"><strong>Same card as the agent</strong>'
                f'<span>Both took {cmp["factory"]} picks at the same stakes from the same prices.</span></div>')
    items = [f'<li>Only the factory took {esc(p["selection"])} ({_u(p["units"])})</li>' for p in cmp["only_factory"]]
    items += [f'<li>Only the agent took {esc(p["selection"])} ({_u(p["units"])})</li>' for p in cmp["only_scan"]]
    items += [f'<li>{esc(p["selection"])}: agent {_u(p["scan"])}, factory {_u(p["factory"])}</li>' for p in cmp["stake_diff"]]
    return (f'<div class="fx-cmp diff" role="status"><strong>Different from the agent</strong>'
            f'<span>Agent {cmp["scan"]} picks, factory {cmp["factory"]}. Stakes are compared in units.</span><ul>{"".join(items)}</ul></div>')


def agents_html(run: dict) -> str:
    """Swimlanes: every agent by phase, what it did on this run and how long it took."""
    steps = {s["name"]: s for s in (run.get("trace") or []) if s["kind"] == "agent"}
    rows = []
    for n in range(1, 7):
        rows.append(f'<tr class="ph"><td colspan="4">{n} &middot; {NAMES[n]}</td></tr>')
        for a in A.for_phase(n):
            s = steps.get(a.name)
            if s is None:
                state, did, ms = "did not run", "", "0.0 ms"
            else:
                state = {"proposed": "ok", "failed": "failed", "off": "switched off"}.get(s["decision"], s["decision"])
                out = s.get("output") or {}
                did = ", ".join(f"{k} {v}" for k, v in out.items()) if out else (s.get("error") or "")
                ms = f'{s["ms"]:.1f} ms' + (f' &middot; {s["retries"]} retry' if s.get("retries") else "")
            rows.append(f'<tr class="{"failed" if state == "failed" else ""}"><td><b>{esc(a.title)}</b>{" (required)" if a.required else ""}'
                        f'<br>{esc(a.job)}</td><td>{esc(state)}</td><td>{esc(did)}</td><td class="n">{ms}</td></tr>')
    return ('<div class="fx-scroll"><table class="fx-tbl"><thead><tr><th>Agent</th><th>Status</th><th>Proposed</th><th>Time</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def gates_html(run: dict) -> str:
    steps = [s for s in (run.get("trace") or []) if s["kind"] == "gate"]
    if not steps:
        return '<p class="fx-none">No gates ran.</p>'
    rows = "".join(f'<tr><td><b>{esc(_label(s["name"]))}</b></td><td>{"Can stop a pick" if s["output"]["binding"] else "Recorded only"}</td>'
                   f'<td class="n">{s["output"]["passed"]}</td><td class="n">{s["output"]["failed"]}</td></tr>' for s in steps)
    return ('<div class="fx-scroll"><table class="fx-tbl"><thead><tr><th>Gate</th><th>Power</th><th>Passed</th><th>Failed</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def history_html(runs: list) -> str:
    if not runs:
        return '<p class="fx-none">No runs saved yet. Each new slate adds one.</p>'
    rows = []
    for r in runs:
        c, cmp = r.get("counts") or {}, r.get("compare") or {}
        verdict = ("halted at " + NAMES.get(r.get("halted_at"), "?")) if r.get("halted_at") else (
            "same card" if cmp.get("same") else "different" if cmp else "not compared")
        rows.append(f'<tr class="{"failed" if r.get("halted_at") else ""}"><td>{esc(str(r.get("started_at") or "")[:16].replace("T", " "))}</td>'
                    f'<td class="n">{c.get("signals", 0)}</td><td class="n">{c.get("edges", 0)}</td><td class="n">{c.get("candidates", 0)}</td>'
                    f'<td class="n">{c.get("slate", 0)}</td><td>{esc(verdict)}</td><td class="n">{r.get("errors", 0)}</td>'
                    f'<td class="n">{float(r.get("ms") or 0):.0f} ms</td></tr>')
    return ('<div class="fx-scroll"><table class="fx-tbl"><thead><tr><th>Run (UTC)</th><th>Priced</th><th>Weighed</th><th>Proposed</th>'
            f'<th>Slate</th><th>Against the agent</th><th>Agent errors</th><th>Time</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def clv_html(s: dict) -> str:
    wait = f' {s["waiting"]} more are waiting for their games to start.' if (s or {}).get("waiting") else ""
    if not s or not s.get("n"):
        return (f'<div class="fx-clv"><span>No closing prices recorded yet.{wait}</span><p>Each pick\'s price is compared with the last sharp line '
                'seen before its game starts. Beating that line, pick after pick, is the earliest sign of a real edge.</p></div>')
    err = f' &plusmn; {s["stderr_pct"]:.1f}' if s.get("stderr_pct") is not None else ""
    note = "" if s["enough"] else f' Fewer than {s["need"]} picks is too few for this average to mean anything yet.'
    unk = f' {s["unknown"]} more had no closing reading.' if s.get("unknown") else ""
    return (f'<div class="fx-clv"><span><b>{s["beat"]} of {s["n"]}</b> beat the closing price</span>'
            f'<span><b>{s["mean_pct"]:+.1f}%{err}</b> average against the close</span>'
            f'<p>Price taken over the sharp book\'s closing price with the margin removed, minus one.{note}{unk}{wait}</p></div>')


def config_html(cfg: dict) -> str:
    binding = ", ".join(_label(g) for g in cfg["binding_gates"])
    soft = ", ".join(_label(g) for g in G.GATES if g not in cfg["binding_gates"])
    hr = cfg["human_review"]
    rows = [("Mode", "Shadow: runs beside the agent and changes nothing on the Desk" if cfg["mode"] == "shadow" else "Live"),
            ("Price range", f'{cfg["price_min"]:.2f} to {cfg["price_max"]:.2f}'), ("Least fair chance", f'{cfg["min_fair"] * 100:.0f}%'),
            ("Worst price against the sharp line", f'{cfg["max_price_gap_points"]:g} pts'),
            ("Stakes by confidence", ", ".join(f'{k}: {v:g}u' for k, v in sorted(cfg["stake_ladder"].items()))),
            ("Picks a day", f'{cfg["picks_per_day"]}, {"one a game" if cfg["one_per_game"] else "any number a game"}'),
            ("Most at risk in a day", f'{cfg["daily_exposure_units"]:g}u' if cfg["daily_exposure_units"] is not None else "no limit set"),
            ("Gates that can stop a pick", binding), ("Gates that only record", soft),
            ("Your approval", f'needed from {hr["stake_units_at_least"]:g}u or {hr["risk_flags_at_least"]} risk flags' if hr["enabled"] else "off")]
    body = "".join(f"<tr><td>{esc(k)}</td><td><b>{esc(v)}</b></td></tr>" for k, v in rows)
    return (f'<div class="fx-scroll"><table class="fx-tbl"><tbody>{body}</tbody></table></div>'
            '<p class="fx-none">To change any of these, copy <code>factory.example.json</code> to <code>factory.json</code> and edit it. '
            'A setting the factory does not know is refused, not ignored.</p>')


def _demo_run(st):
    from factory import shadow as SH
    from factory.sources import Sources
    from ui.desk_demo import demo_rows
    rows = demo_rows()
    src = Sources(fetch={})
    for e in rows:
        src._rows[id(e)] = (e,) + tuple(e.get("_demo_facts") or (None, None, None))
    return SH.shadow(rows, src.freeze(), store=st.session_state.setdefault("_factory_demo_store", {}), demo=True,
                     opener=lambda *a: None)


def _approvals(st, run: dict) -> None:
    from factory import approvals as AP
    held = [v for v in pick_views(run) if v["decision"] == "held"]
    if not held:
        return
    st.caption("Approve or reject a held pick. An approved pick goes through every gate again.")
    for v in held:
        c1, c2, c3 = st.columns([3, 1, 1])
        c1.text(f'{v["selection"]} at {v["odds"]:.2f}, {v["stake"]:g}u')
        for col, word, text in ((c2, "approved", "Approve"), (c3, "rejected", "Reject")):
            if col.button(text, key=f'fx-{word}-{v["pick_key"]}'):
                if AP.decide(v["pick_key"], word) is None:
                    st.warning("Your answer could not be saved on this machine.")
                st.session_state.pop("_factory_store", None)
                st.rerun()


def render_factory(settings: dict):
    import streamlit as st
    from factory import learn, trace as T
    from storage import agent_ledger
    from ui.components import html
    from ui.desk import desk_state, ruler_html

    html(CSS)
    demo = st.query_params.get("demo") == "1"
    ledger = []
    if demo:
        fac = _demo_run(st)
        html('<div class="hint warn"><strong>Example slate.</strong> These games are made up to show the layout. '
             'Nothing here is recorded. Remove <code>?demo=1</code> from the address for the live factory.</div>')
    else:
        desk_state(settings)                      # the scan; the factory runs beside it on the same rows
        fac = st.session_state.get("_factory_last")
        try:
            ledger = agent_ledger.list_picks()
        except Exception:
            ledger = []
    fac = fac or {}
    run, cfg = fac.get("run"), fac.get("config")
    stats = ""
    if run:
        stats = (f'<dl class="fx-stats"><div><dt>on the slate</dt><dd>{run["counts"]["slate"]}</dd></div>'
                 f'<div><dt>units at risk</dt><dd>{(run["envelopes"].get("FinalSlate") or {}).get("total_exposure_units", 0):g}</dd></div>'
                 f'<div><dt>agents, errors</dt><dd>{len(A.REGISTRY)}, {run["errors"]}</dd></div>'
                 f'<div><dt>last run</dt><dd>{run["ms"]:.0f} ms</dd></div></dl>')
    html('<header class="fx-head"><div><div class="fx-h1" role="heading" aria-level="1">Factory'
         '<span class="fx-mode">Shadow: runs beside the agent</span></div>'
         '<p class="fx-sub">Every price goes through six phases. Agents propose at each one; code checks their work, '
         'and only the gates can accept a pick. The Desk and the agent\'s record are not changed by anything here.</p></div>'
         f'{stats}</header>')
    if fac.get("error"):
        html(f'<div class="hint err">{esc(fac["error"])}</div>')
    if not run:
        if not fac.get("error"):
            html('<div class="hint warn">The factory has not run yet: the board has not been read on this visit. '
                 'Reload the page once the slate has loaded.</div>')
        return
    mine = learn.factory_rows(ledger)
    on_slate = {p["pick_key"] for p in (run["envelopes"].get("FinalSlate") or {}).get("items") or []}
    recorded = {p.get("pick_key") for p in mine if p.get("pick_key") in on_slate}
    html(line_html(run, recorded=int(fac.get("new") or 0)))
    html(compare_html(fac.get("compare")))
    html(tickets_html(run, recorded=recorded))
    if not demo:
        _approvals(st, run)

    html('<div class="fx-h2">The factory\'s own record<small>its picks, written down before each game; kept apart from the agent\'s</small></div>')
    html(ruler_html(learn.record(ledger), "Units won in shadow", "the factory's slate, graded like the agent's picks"))
    from datetime import datetime, timezone
    html(clv_html(learn.clv_summary(mine, now=datetime.now(timezone.utc))))

    seen, runs = set(), []
    for r in list(T.MEMORY) + T.recent(n=20):
        if r.get("run_id") not in seen and bool(r.get("demo")) == demo:
            seen.add(r.get("run_id"))
            runs.append(r)
    runs.sort(key=lambda r: str(r.get("started_at") or ""), reverse=True)
    html(f'<details class="fx-more"><summary>Agents on this run ({len(A.REGISTRY)})</summary><div>{agents_html(run)}</div></details>'
         f'<details class="fx-more"><summary>Gates on this run ({len(G.GATES)})</summary><div>{gates_html(run)}</div></details>'
         f'<details class="fx-more"><summary>Past runs ({len(runs[:20])})</summary><div>{history_html(runs[:20])}</div></details>'
         + (f'<details class="fx-more"><summary>Settings in force</summary><div>{config_html(cfg)}</div></details>' if cfg else ""))
