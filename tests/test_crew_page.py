"""The three crew tabs: what each ship is handed, the backtest panels, the Trial page's picks and the menu. No network."""
import ast
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from calc import desk as D  # noqa: E402
from ui import crew as W, trial as TP  # noqa: E402
from ui.desk_demo import demo_rows  # noqa: E402

FAILS = 0
NOW = datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc)      # noon in Chicago


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not cond else ""))


def test_handicapper():
    print("== the Handicapper's crew")
    cands = demo_rows()
    left = {s["key"]: s["left"] for s in D.funnel(e["capper"] for e in cands)}
    crew = W.handicapper_crew(cands, 3, 2.25)
    check("six crew in order", [c["name"] for c in crew] == ["Price", "Sharp line", "Money", "Form", "Scout", "Stake"])
    check("numbers are the funnel's own", [c["n"] for c in crew[:5]] == [left[k] for k in ("price", "gap", "money", "form", "checks")], str(crew))
    check("the stake is the card with its units", crew[5]["n"] == 3 and "2.25" in crew[5]["note"])
    none = W.handicapper_crew([], 0, 0.0)
    check("no slate is not zero", all(c["n"] is None and "no slate yet" in c["note"].lower() for c in none))
    late = W.handicapper_crew([], 2, 1.0)
    check("picks in play still count with no prices left", late[5]["n"] == 2 and late[0]["n"] is None)


def row(eid, sport="nba", hours=3, trial="cells", status="open", sel="Hawks win", **kw):
    return dict(id="r" + eid, event_id=eid, sport=sport, trial=trial, source="agent-trial", status=status, selection=sel, event_name="A @ B",
                market="h2h", price_decimal=1.9, price_american=-111, risk_units=1.0, start_utc=(NOW + timedelta(hours=hours)).isoformat(), **kw)


def scan(eid, sport="nba", hours=3, sel="Hawks win"):
    return {"event_id": eid, "_sport": sport, "side_label": sel, "matchup": "A @ B", "market": "h2h", "price": -111, "book": "Kalshi",
            "start_utc": (NOW + timedelta(hours=hours)).isoformat(), "trial_pick": {"key": "cells", "rule": "x"}}


def test_trial():
    print("== the Trial's crew and picks")
    ledger = [row("1"), row("2", "nhl", -1), row("3", "nhl", -5, status="win"), row("4", hours=-30), row("5", trial="factory"), row("6", "epl", trial=None)]
    t = TP.today([scan("1", sel="Hawks +3"), scan("7", "mlb"), {"event_id": "8", "_sport": "nba"}], ledger, NOW)
    check("today's picks: recorded first, then the scan, one a game", sorted((p["event_id"], p["selection"]) for p in t) ==
          [("1", "Hawks win"), ("2", "Hawks win"), ("3", "Hawks win"), ("7", "Hawks win")], str([(p["event_id"], p["selection"]) for p in t]))
    late = TP.today([scan("7", hours=20), scan("9", hours=100)], ledger, NOW)
    check("tomorrow's games wait on the page but are not counted as today's", len(TP.upcoming(late, NOW)) == 3 and len(TP.on_day(late, NOW)) == 3, str(len(TP.on_day(late, NOW))))
    crew = W.trial_crew(t, True)
    check("one crew member a sport", [c["name"] for c in crew] == ["NFL", "College", "NBA", "NHL", "MLB", "EPL"])
    check("a started or finished pick still counts", [c["n"] for c in crew] == [0, 0, 1, 2, 1, 0], str([c["n"] for c in crew]))
    check("no slate and no picks says so", all(c["n"] is None for c in W.trial_crew([], False)))
    check("only games still to come are open tickets", [p["event_id"] for p in TP.upcoming(t, NOW)] == ["1", "7"], str(TP.upcoming(t, NOW)))
    check("a broken start time does not break the page", TP.today([dict(scan("9"), start_utc="soon")], [], NOW) == [])
    check("the example slate has a trial pick", any(e.get("trial_pick") for e in demo_rows()))
    tk = TP.ticket_html(TP.today([dict(scan("9"), side_label="<i>x")], [], NOW)[0])
    check("ticket text is escaped", "<i>x" not in tk and "&lt;i&gt;x" in tk and "1.90" in tk)


def test_no_feed():
    print("== the pages with no prices")
    from streamlit.testing.v1 import AppTest

    def page(which):
        import socket

        def no(*a, **k):
            raise OSError("network is off for this check")
        socket.getaddrinfo = no
        from calc import desk as D
        from storage import agent_ledger
        from ui import desk, factory, trial
        err = '<div class="hint err">The odds feed did not answer.</div>'
        state = {"feed": "The odds feed did not answer.", "data": {"rows": [], "messages": [err]}, "cands": [], "card": [], "passed": [], "new": 0, "ledger": [],
                 "everything": [], "paper": [], "backtest": [], "unit_dollars": 0.0, "shown": (), "playing": [], "on_card": 0, "at_risk": 0.0, "date_txt": "", "live": D.record([])}
        keep = desk.desk_state, trial.desk_state, agent_ledger.list_picks, socket.getaddrinfo
        desk.desk_state = trial.desk_state = lambda s: state
        agent_ledger.list_picks = lambda *a, **k: []
        try:
            {"h": desk.render_desk, "t": trial.render_trial, "f": factory.render_factory}[which]({})
        finally:
            desk.desk_state, trial.desk_state, agent_ledger.list_picks = keep[:3]
    import socket
    real = socket.getaddrinfo
    for w, name in (("h", "Handicapper"), ("t", "Trial"), ("f", "Factory")):
        at = AppTest.from_function(page, args=(w,), default_timeout=60).run()
        body = " ".join(m.value for m in at.markdown)
        check(f"{name} draws, warns once and keeps its backtest", not at.exception and body.count("did not answer") == 1 and 'class="cb"' in body,
              f"{[e.message for e in at.exception]} {body.count('did not answer')}")
    socket.getaddrinfo = real
    check("the Factory keeps its own record and past runs", "own record" in body and "Past runs" in body and "not been read on this visit" not in body)


def test_live_source():
    print("== in-play trial picks")
    from storage import agent_ledger
    from ui import desk as UD
    now = datetime.now(timezone.utc)
    live = lambda i, t: dict(row(i, trial=t), start_utc=(now - timedelta(hours=1)).isoformat(), source=agent_ledger.TRIAL_SOURCE)
    keep = agent_ledger.list_picks
    agent_ledger.list_picks = lambda *a, **k: [live("1", "cells"), live("2", "factory"), dict(live("3", None), source=agent_ledger.SOURCE)]
    try:
        check("the trial block reads the trial's rows and no others", [p["event_id"] for p in UD.in_play_now((), "trial")] == ["1"])
        check("the Handicapper block still reads only its own", [p["event_id"] for p in UD.in_play_now(())] == ["3"])
    finally:
        agent_ledger.list_picks = keep


def test_factory():
    print("== the Factory's crew")
    import test_factory_run as TR
    from factory import agents as A
    _, out, _, _ = TR._run()
    crew = W.factory_crew(out)
    c = out["counts"]
    check("six stations", [x["name"] for x in crew] == ["Signals", "Edges", "Candidates", "Gates", "Slate", "Record"])
    check("numbers are the run's own", [x["n"] for x in crew] == [c["signals"], c["edges"], c["candidates"], c["accepted"], c["slate"], c["slate"]])
    check("no run is no slate", all(x["n"] is None and x["word"] == "no slate yet" for x in W.factory_crew(None)))
    _, empty, _, _ = TR._run(rows=[])
    check("a run on nothing is no slate", all(x["n"] is None for x in W.factory_crew(empty)))
    keep = A.REGISTRY["primary_handicapper"].fn
    A.REGISTRY["primary_handicapper"].fn = lambda env, ctx: 1 / 0
    try:
        _, bad, _, _ = TR._run()
    finally:
        A.REGISTRY["primary_handicapper"].fn = keep
    b = W.factory_crew(bad)
    check("a halted run shows where, and nothing after it", [x["word"] for x in b[2:]] == ["halted"] + ["not reached"] * 3 and b[2]["state"] == "bad"
          and b[0]["n"] and b[3]["n"] is None, str(b))


def test_ship():
    print("== the ship")
    crew = W.handicapper_crew(demo_rows(), 1, 1.0)
    crew[0]["note"] = "</script><script>alert(1)</script>"
    page = W.ship_html("scout", crew)
    check("text cannot close the script tag", "</script><script>alert" not in page)
    check("one document, no outside script", "<script src" not in page and "window.EMBED = true" in page)
    try:
        W.ship_html("other", crew)
        check("an unknown ship is refused", False)
    except KeyError:
        check("an unknown ship is refused", True)


def test_scene_height():
    print("== no gap left behind when leaving a scene")
    for name in ("index.html", "ship.html", "sharp.html"):
        page = open(os.path.join(ROOT, "command", name), encoding="utf-8").read()
        check(f"{name} sizes its own frame and never the box around it", 'setAttribute("data-fit"' in page and "parentElement" not in page)


def arm(n=100, net=5.0, roi=5.0):
    return {"n": n, "wins": 60, "losses": n - 60, "pushes": 0, "net": net, "roi": roi, "curve": [["2026-05-01", 1.0], ["2026-05-02", net]]}


def results():
    r = lambda d, lo, hi, v: {"diff": d, "lo": lo, "hi": hi, "verdict": v}
    few = r(None, None, None, "too few to say")
    pair = lambda res: {"arms": {"form": arm(), "model": arm(net=-3.0, roi=-3.0), "both": arm(40)}, "result": res}
    span = lambda a, b: {"games": 10, "first": a, "last": b}
    return {"start": "2024-12-12", "end": "2026-09-27",
            "sports": {"nfl": span("2024-12-12", "2026-01-04"), "nhl": span("2024-12-15", "2026-04-13"), "epl": span("2024-12-14", "2026-09-20"), "mlb": span("2025-03-18", "2026-09-26")},
            "tests": {"handicapper": {"arms": {"agrees": arm(), "disagrees": arm()}, "result": r(-7.0, -21.0, 8.0, "could be luck")},
                      "trial": {"mlb": pair(r(-10.0, -19.5, -1.1, "clear")), "nhl": pair(r(12.0, 2.0, 20.0, "clear")), "epl": pair(few), "nfl": pair(few)},
                      "factory": {"arms": {k: arm() for k in ("as_is", "price", "sharp", "form", "checks")}, "mlb_bets": 72,
                                  "results": {"price": r(-2.0, -9.0, 5.0, "could be luck"), "sharp": r(-8.0, -16.0, 0.3, "could be luck"),
                                              "form": r(-12.0, -20.0, -4.0, "clear"), "checks": few}}}}


def text(h):
    import html
    import re
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style>.*?</style>", "", h, flags=re.S))))


def test_panels():
    print("== the backtest panels")
    d = results()
    p = {k: W.panel_html(k, d) for k in ("handicapper", "trial", "factory")}
    t = {k: text(v) for k, v in p.items()}
    check("each asks its own question", len({W.QUESTION[k] for k in p}) == 3 and all(W.QUESTION[k] in t[k] for k in p))
    check("all three name the same period", all("Dec 12, 2024" in x and "Sep 27, 2026" in x for x in t.values()))
    check("a verdict on every comparison", [v.count('class="cb-row') for v in p.values()] == [1, 4, 4])
    check("the answer follows the results", "can't tell" in t["handicapper"].lower() and "better in NHL" in t["trial"] and "worse in MLB" in t["trial"]
          and "worse when it replaced form" in t["factory"], "|".join(x[:400] for x in t.values()))
    check("counts, units and return are shown", all("100 bets" in x and "+5.0u" in x and "+5.0%" in x for x in t.values()))
    check("the range is in words, not only drawn", "-21.0 to +8.0" in t["handicapper"])
    check("too few bets draws no range", "Too few to say" in t["trial"] and "None" not in t["trial"] and "nan" not in t["trial"].lower())
    check("both checks together is shown without a verdict", "both" in t["trial"].lower() and "40 bets" in t["trial"])
    check("season dates are on every panel", all("Mar 18, 2025" in x and "Jan 4, 2026" in x for x in t.values()))
    check("the leanings of the test are stated", all(w in x for x in t.values() for w in ("same period", "actually played", "Not tested", "by chance")))
    check("the Factory says it is mostly baseball and where prices still stop", "72 of 100" in t["factory"] and "1.35 to 2.13" in t["factory"] and "46%" in t["factory"])


def test_missing_results():
    print("== no results file")
    tmp = tempfile.mkdtemp()
    bad = os.path.join(tmp, "bad.json")
    open(bad, "w").write("{oops")
    half = os.path.join(tmp, "half.json")
    json.dump({"tests": {"trial": {}}}, open(half, "w"))
    check("a missing or broken file reads as none", W.load_results(os.path.join(tmp, "none.json")) is None and W.load_results(bad) is None)
    for d in (None, W.load_results(half), {"tests": []}, 5):
        check("the panel says the test has not been run", all("has not been run" in text(W.panel_html(k, d)) for k in ("handicapper", "trial", "factory")))
    real = W.load_results()
    check("the shipped file draws all three", real is not None and all("has not been run" not in text(W.panel_html(k, real)) for k in ("handicapper", "trial", "factory")))
    from backtest import crews
    check("the shipped file holds the design's counts", crews.count_problems(real) == [])


def test_menu():
    print("== the menu")
    src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
    check("the shared styles reload with the pages", src.index('"ui.tote"') < src.index('"ui.style"'))
    from ui.tote import TOTE_CSS
    check("the clock sits below Streamlit's own buttons on the hosted app", ".topbar-clock{ position:relative; top:16px;" in TOTE_CSS)
    tree = ast.parse(open(os.path.join(ROOT, "app.py"), encoding="utf-8").read())
    pages = next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "pages")
    check("the three crews follow Command", pages == ["Command", "Handicapper", "Trial", "Factory", "Board", "Results", "Analysis", "Tools", "Ledger",
                                                      "Performance", "Calibration", "Backtest", "Settings"], str(pages))
    s = {"nav_page": "Desk", "_nav_last": "Desk"}
    W.rename_page(s)
    check("a session left on Desk lands on Handicapper", s == {"nav_page": "Handicapper", "_nav_last": "Handicapper"})
    s = {"nav_page": None}
    W.rename_page(s)
    check("other sessions are left alone", s == {"nav_page": None})


if __name__ == "__main__":
    for f in (test_handicapper, test_trial, test_no_feed, test_live_source, test_factory, test_ship, test_scene_height, test_panels, test_missing_results, test_menu):
        f()
    print("\nall passed" if not FAILS else f"\n{FAILS} failed")
    sys.exit(1 if FAILS else 0)
