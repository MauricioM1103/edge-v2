"""The three crew ships and their backtest panels, shared by the Handicapper, Trial and Factory tabs.

A ship is command/ship.html with six crew numbers inlined. The numbers come from
what each tab already worked out for today; nothing here reads prices or changes
a pick. The panels draw data/crew_backtest.json (written by tools/crew_backtest.py).
"""
from __future__ import annotations

import html as _h
import json
import os
from datetime import date
from typing import List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "data", "crew_backtest.json")
SHIPS = ("scout", "research", "foundry")
NO_SLATE = "no slate yet"
SPORT = {"nfl": "NFL", "ncaaf": "College", "nba": "NBA", "nhl": "NHL", "mlb": "MLB", "epl": "EPL"}


def esc(v) -> str:
    return _h.escape("" if v is None else str(v))


def rename_page(state) -> None:
    """The Desk tab is now Handicapper. Must run before the menu is drawn: an unknown page there falls back to Command."""
    for k in ("nav_page", "_nav_last"):
        if state.get(k) == "Desk":
            state[k] = "Handicapper"


# ------------------------------------------------------------------ what each crew did today
def _member(name: str, job: str, n: Optional[int], note: str, word: str = "", state: str = "") -> dict:
    if n is None and not word:
        word, note = NO_SLATE, "No slate yet."
    return {"name": name, "job": job, "n": n, "note": note, "word": word, "state": state}


def handicapper_crew(cands: List[dict], on_card: int, at_risk: float) -> List[dict]:
    from calc import desk as D
    f = {s["key"]: s for s in D.funnel(e["capper"] for e in cands)}

    def step(name, job, *keys):
        cut = sum(f[k]["cut"] for k in keys)
        return _member(name, job, f[keys[-1]]["left"] if cands else None, f"{f[keys[-1]]['left']} prices left, {cut} stopped here.")
    return [
        step("Price", "Keeps prices between 1.60 and 2.05.", "price"),
        step("Sharp line", "Wants 46% or better from the sharp line, at a price close to it.", "sharp", "gap"),
        step("Money", "Checks where bets and money disagree.", "money"),
        step("Form", "Wants recent results behind the pick.", "form"),
        step("Scout", "Reads rest, venue, injuries and the other checks.", "checks"),
        _member("Stake", "Takes one a game, eight a day, and sets the units.", on_card if cands or on_card else None,
                f"{on_card} on the card, {at_risk:g} units at risk."),
    ]


def trial_crew(picks: List[dict], slate: bool) -> List[dict]:
    """`picks` are today's trial picks (ui.trial.today)."""
    from calc import trial as T
    out = []
    for sp in T.SPORTS:
        n = sum((p.get("sport") or "").lower() == sp for p in picks)
        plays = [w for mk, w in (("h2h", "winners"), ("spreads", "handicaps"), ("totals", "totals")) if T.rule(sp, mk)]
        out.append(_member(SPORT[sp], f"Bets {' and '.join(plays)} by its own rule.", n if slate or picks else None,
                           f"{n} trial pick{'' if n == 1 else 's'} today."))
    return out


def factory_crew(run: Optional[dict]) -> List[dict]:
    from factory import agents as A
    from factory.run import NAMES
    from ui.factory import _bins
    jobs = {1: "Turns the board into clean, priced sides.", 2: "Measures each price against the sharp line.", 3: "The handicapper proposes, the critics argue.",
            4: "Code accepts or stops each proposal.", 5: "One a game, eight a day, sized.", 6: "Writes the slate down before the games."}
    c = (run or {}).get("counts") or {}
    halted = (run or {}).get("halted_at")
    if not halted and not c.get("signals"):
        return [_member(NAMES[n], jobs[n], None, "") for n in range(1, 7)]
    reached = {1: "signals", 2: "edges", 3: "candidates", 4: "accepted", 5: "slate", 6: "slate"}
    failed = {s["name"] for s in run.get("trace") or [] if s.get("kind") == "agent" and s.get("decision") == "failed"}
    bins, out = _bins(run, 0), []
    for n in range(1, 7):
        if halted and n >= halted:
            here = n == halted
            out.append(_member(NAMES[n], jobs[n], None, f"Halted: {run.get('halt_reason')}" if here else "The run stopped before this station.",
                               "halted" if here else "not reached", "bad" if here else ""))
            continue
        broke = [a.title for a in A.for_phase(n) if a.name in failed]
        b, why = bins[n]
        note = (f"{b} stopped, {why}." if b else f"{why[0].upper()}{why[1:]}.") if n < 6 else "Kept apart from the Handicapper's record."
        out.append(_member(NAMES[n], jobs[n], int(c.get(reached[n]) or 0), note + (f" Failed: {', '.join(broke)}." if broke else ""), "", "bad" if broke else ""))
    return out


def ship_html(ship: str, crew: List[dict]) -> str:
    """command/ship.html as one self-contained document with this crew inlined."""
    from ui.command import _js
    if ship not in SHIPS:
        raise KeyError(ship)
    with open(os.path.join(ROOT, "command", "ship.html"), encoding="utf-8") as f:
        page = f.read()
    return page.replace('<script src="crew.js"></script>', "<script>window.EMBED = true; window.CREW = " + _js({"ship": ship, "crew": crew}) + ";</script>")


def draw_ship(ship: str, crew: List[dict]) -> None:
    import streamlit.components.v1 as components
    components.html(ship_html(ship, crew), height=800, scrolling=False)      # the page sets its own height once drawn


# ------------------------------------------------------------------ the backtest panels
QUESTION = {
    "handicapper": "Do the picks do better when the old model agrees?",
    "trial": "In which sport does the old model beat recent form?",
    "factory": "Which gate could the old model replace?",
}
GATE = {"price": "the price range", "sharp": "the price against the sharp line", "form": "form", "checks": "the other checks"}
VERDICT = {"clear": "Clear", "could be luck": "Could be luck", "too few to say": "Too few to say"}
CSS = """<style>
.cb{margin:26px 0 8px;--cb-a:#C98A1B;--cb-b:#5B8DEF}
.cb-q{font-family:var(--f-display);font-weight:800;font-size:30px;line-height:1.05;color:var(--ink)}
.cb .cb-sub,.cb .cb-row p,.cb details li{font-size:14px;line-height:1.5;color:var(--ink-dim);margin:6px 0 0;max-width:76ch}
.cb .cb-ans{font-size:18px;line-height:1.4;font-weight:600;color:var(--ink);margin:12px 0 8px;max-width:62ch}
.cb-key{display:flex;flex-wrap:wrap;gap:4px 20px;margin:12px 0 0;font-size:14px;color:var(--ink-dim)}
.cb-key i{display:inline-block;width:22px;height:0;border-top:3px solid var(--cb-a);margin-right:8px;vertical-align:middle}.cb-key .b{border-top:3px dashed var(--cb-b)}
.cb-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:12px}.cb-grid.one{grid-template-columns:1fr}
.cb-row{border:1px solid var(--rule);border-radius:4px;background:var(--card);padding:14px 16px;min-width:0}
.cb-h{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.cb-h b{font-family:var(--f-display);font-weight:800;font-size:22px;color:var(--ink)}
.cb-h span{font-size:14px;font-weight:700;color:var(--muted);white-space:nowrap}.cb-h .clear{color:var(--ink);border-bottom:2px solid var(--ink)}
.cb svg{display:block;width:100%;height:auto;margin-top:8px}.cb-line{fill:none;stroke-width:2;vector-effect:non-scaling-stroke;stroke-linejoin:round}
.cb-z{stroke:var(--rule-strong);stroke-width:1;vector-effect:non-scaling-stroke}
.cb-t{width:100%;border-collapse:collapse;margin-top:8px;font-size:14px;font-variant-numeric:tabular-nums}
.cb-t th,.cb-t td{padding:5px 0;text-align:right;color:var(--ink-dim);font-weight:500;border:0;border-top:1px solid var(--rule)}.cb-t th{text-align:left;color:var(--ink)}
.cb-r{position:relative;height:26px;margin-top:12px;background:var(--well);border-radius:3px}
.cb-r i{position:absolute;top:8px;height:10px;background:var(--muted);border-radius:4px}.cb-r u{position:absolute;top:0;bottom:0;left:50%;width:2px;margin-left:-1px;background:var(--rule-strong)}
.cb-r s{position:absolute;top:4px;width:4px;height:18px;margin-left:-2px;background:var(--ink);border-radius:2px}
.cb-e{display:flex;justify-content:space-between;font-size:13px;color:var(--muted);margin-top:4px}
.cb details{border:1px solid var(--rule);border-radius:4px;margin-top:12px;padding:0 16px}.cb summary{min-height:44px;display:flex;align-items:center;cursor:pointer;font-size:14px;font-weight:600;color:var(--ink)}
.cb details ul{margin:0 0 14px;padding-left:18px}
@media(max-width:820px){.cb-grid{grid-template-columns:1fr}.cb-q{font-size:26px}.cb-row{padding:12px}}
</style>"""


def load_results(path: Optional[str] = None) -> Optional[dict]:
    try:
        with open(path or RESULTS, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _day(s: str) -> str:
    d = date.fromisoformat(s)
    return f"{d:%b} {d.day}, {d.year}"


def _list(names: List[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _chart(a: dict, b: dict, start: str, end: str, label: str) -> str:
    """Running units of both sides on one scale; dates run left to right over the shared period."""
    W, H = 600, 150
    t0, t1 = date.fromisoformat(start).toordinal(), date.fromisoformat(end).toordinal()
    vals = [0.0] + [v for s in (a, b) for _, v in s["curve"]]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1.0
    lo, hi = lo - pad, hi + pad
    x = lambda d: (date.fromisoformat(d).toordinal() - t0) / max(1, t1 - t0) * W
    y = lambda v: (hi - v) / (hi - lo) * H

    def line(s, colour, dash):
        if not s["curve"]:
            return ""
        pts, last = [f"M{x(s['curve'][0][0]):.1f} {y(0):.1f}"], None
        for d, v in s["curve"]:
            pts.append(f"H{x(d):.1f}V{y(v):.1f}")            # units only move on days with bets
        return f'<path class="cb-line" d="{"".join(pts)}" stroke="var({colour})"{dash}/>'
    return (f'<svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" style="height:120px" role="img" aria-label="{esc(label)}"><title>{esc(label)}</title>'
            f'<line class="cb-z" x1="0" x2="{W}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>'
            f'{line(b, "--cb-b", " stroke-dasharray=" + chr(34) + "6 4" + chr(34))}{line(a, "--cb-a", "")}</svg>'
            f'<div class="cb-e"><span>{_day(start)}</span><span>{_day(end)}</span></div>')


def _row(title: str, a: dict, b: dict, a_name: str, b_name: str, res: dict, start: str, end: str, extra: str = "") -> str:
    """One comparison: both running lines, both records, and the range the difference could have been."""
    v = res["verdict"]
    tr = lambda n, s: (f'<tr><th scope="row">{esc(n)}</th><td>{s["n"]} bets</td><td>{s["net"]:+.1f}u</td>'
                       f'<td>{(format(s["roi"], "+.1f") + "%") if s["roi"] is not None else ""}</td></tr>')
    if res["diff"] is None:
        rng = '<p>Fewer than 50 bets on a side, so no range is drawn.</p>'
    else:
        span = max(abs(res["lo"]), abs(res["hi"]), 1.0) * 1.1
        at = lambda q: 50 + q / span * 50
        words = f'{res["diff"]:+.1f} points a bet, likely {res["lo"]:+.1f} to {res["hi"]:+.1f}'
        rng = (f'<div class="cb-r" role="img" aria-label="{words}"><u></u><i style="left:{at(res["lo"]):.1f}%;width:{at(res["hi"]) - at(res["lo"]):.1f}%"></i>'
               f'<s style="left:{at(res["diff"]):.1f}%"></s></div><div class="cb-e"><span>worse with the old model</span><span>better</span></div><p>{words}.</p>')
    label = f'{title}: {a_name} ended at {a["net"]:+.1f} units, {b_name} at {b["net"]:+.1f}'
    return (f'<article class="cb-row"><div class="cb-h"><b>{esc(title)}</b><span class="{"clear" if v == "clear" else ""}">{VERDICT[v]}</span></div>'
            f'{_chart(a, b, start, end, label)}<table class="cb-t"><tbody>{tr(a_name, a)}{tr(b_name, b)}</tbody></table>{rng}{extra}</article>')


def _handicapper(t: dict, start: str, end: str):
    a, b, r = t["arms"]["agrees"], t["arms"]["disagrees"], t["result"]
    if r["verdict"] == "clear":
        ans = f'{"Yes" if r["diff"] > 0 else "No, they did worse"}. The gap is bigger than luck explains.'
    elif r["diff"] is None:
        ans = "Too few bets to say."
    else:
        ans = f'You can\'t tell. Picks it agreed with returned {abs(r["diff"]):.1f} points {"more" if r["diff"] > 0 else "less"} per bet, a gap luck alone could produce.'
    return ans, ("Old model agrees", "Old model disagrees"), [_row("The same picks, split in two", a, b, "Agrees", "Disagrees", r, start, end)]


def _trial(t: dict, start: str, end: str):
    order = [sp for sp in ("mlb", "nhl", "epl", "nfl") if sp in t]
    clear = lambda up: [SPORT[s] for s in order if t[s]["result"]["verdict"] == "clear" and (t[s]["result"]["diff"] > 0) == up]
    few = [SPORT[s] for s in order if t[s]["result"]["diff"] is None]
    up, down = clear(True), clear(False)
    ans = (f"It was clearly better in {_list(up)}." if up else "None of them.") + (f" It was clearly worse in {_list(down)}." if down else "") \
        + (f" {_list(few)} had too few bets to say." if few else "")
    rows = []
    for s in order:
        arms = t[s]["arms"]
        both = arms["both"]
        extra = f'<p>Needing both form and the old model: {both["n"]} bets, {both["net"]:+.1f}u. Shown for interest, not judged.</p>'
        rows.append(_row(SPORT[s], arms["model"], arms["form"], "Old model", "Recent form", t[s]["result"], start, end, extra))
    return ans, ("Old model in place of form", "Recent form, as the trial does now"), rows


def _factory(t: dict, start: str, end: str):
    res, arms = t["results"], t["arms"]
    clear = lambda up: [GATE[k] for k in GATE if res[k]["verdict"] == "clear" and (res[k]["diff"] > 0) == up]
    up, down = clear(True), clear(False)
    ans = (f"It did clearly better when it replaced {_list(up)}." if up else "None of them.") + (f" It did clearly worse when it replaced {_list(down)}." if down else "") \
        + " For the rest, luck could explain the gap."
    rows = [_row(GATE[k][0].upper() + GATE[k][1:], arms[k], arms["as_is"], "Old model instead", "Line as it is", res[k], start, end) for k in GATE]
    return ans, ("Old model in place of that gate", "The line as it is"), rows


def _notes(which: str, d: dict) -> str:
    spans = "; ".join(f'{SPORT[s]} {_day(v["first"])} to {_day(v["last"])}' for s, v in d["sports"].items())
    notes = [
        f"The period is the same for every sport but the seasons differ. Games used: {spans}.",
        "Today's price and form rules were shaped on this same period and the old model was not, so the comparison leans toward today's rules.",
        "The old model has some hindsight of its own: it knows the pitchers and quarterbacks who actually played, and some NFL and EPL settings were chosen on past seasons.",
        "\"Clear\" means the likely range (90%) does not include zero. With several comparisons at once, about one in ten can look clear by chance.",
        "Not tested: NBA and college football, which have no old predictions, spreads, totals, and bets against money.",
    ]
    if which == "factory":
        f = d["tests"]["factory"]
        notes[1:1] = [f'{f["mlb_bets"]} of {f["arms"]["as_is"]["n"]} bets on the line as it is are baseball.',
                      "With the price range swapped out, the other gates still hold prices to about 1.35 to 2.13. It says nothing about longshots.",
                      "The \"at least 46% to win\" gate is not swapped: with the price rules on, it never stops a pick."]
    return "".join(f"<li>{esc(n)}</li>" for n in notes)


def panel_html(which: str, d: Optional[dict]) -> str:
    head = f'{CSS}<section class="cb"><div class="cb-q" role="heading" aria-level="2">{esc(QUESTION[which])}</div>'
    try:
        start, end = d["start"], d["end"]
        ans, key, rows = {"handicapper": _handicapper, "trial": _trial, "factory": _factory}[which](d["tests"][which], start, end)
        if not rows:
            raise KeyError(which)
        when = f"{_day(start)} to {_day(end)}"
        return (f'{head}<p class="cb-ans">{esc(ans)}</p>'
                f'<p class="cb-sub">A new backtest on past games, {when}: winners only, one unit a bet. "The old model" is the win chance your first app gave each game. '
                f'All three crews are tested on the same period.</p>'
                f'<div class="cb-key"><span><i></i>{esc(key[0])}</span><span><i class="b"></i>{esc(key[1])}</span><span>Running units</span></div>'
                f'<div class="cb-grid{" one" if len(rows) == 1 else ""}">{"".join(rows)}</div>'
                f'<details><summary>What this test can and cannot tell you</summary><ul>{_notes(which, d)}</ul></details></section>')
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return f'{head}<p class="cb-sub">This backtest has not been run on this copy of the app.</p></section>'
