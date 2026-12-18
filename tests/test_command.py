"""The Imperial Edge Command page's data: the roster, the reporting line, statuses from the log, clearances. No network."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import command_page as C  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def test_roster():
    print("== the real roster")
    roster = json.load(open(os.path.join(ROOT, "command", "agents.json"), encoding="utf-8"))
    log = json.load(open(os.path.join(ROOT, "command", "log.json"), encoding="utf-8"))
    d = C.build(roster, log, {})
    wings = {w["id"] for w in d["wings"]}
    check("fifteen agents", len(d["agents"]) == 15, str(len(d["agents"])))
    check("every agent sits in a wing that exists", all(a["wing"] in wings for a in d["agents"]))
    check("every wing has an agent", wings == {a["wing"] for a in d["agents"]})
    check("every report reaches the Boss through the Marshal", all(a["chain"][-1] == "boss" and (a["id"] == "marshal" or "marshal" in a["chain"]) for a in d["agents"]),
          str([a["id"] for a in d["agents"] if a["chain"][-1:] != ["boss"]]))
    check("every status is one of three", all(a["status"] in C.STATUSES for a in d["agents"]))
    check("every log entry names a real agent", all(e["agent"] in {a["id"] for a in d["agents"]} for e in log))
    check("a blocked agent says what it needs", all(a["needs"] for a in d["agents"] if a["status"] == "blocked"))


def test_status():
    print("== status comes from the newest entry")
    roster = {"wings": [{"id": "w"}], "agents": [{"id": "a", "wing": "w", "reports_to": "b"}, {"id": "b", "wing": "w", "reports_to": "boss"},
                                                 {"id": "c", "wing": "w", "reports_to": "c"}]}
    log = [{"ts": "2026-01-02T10:00:00", "agent": "a", "status": "blocked", "text": "new", "needs": "x"},
           {"ts": "2026-01-01T10:00:00", "agent": "a", "status": "on shift", "text": "old"},
           {"ts": "2026-01-03T10:00:00", "agent": "zz", "status": "on shift", "text": "nobody"},
           {"ts": "2026-01-03T10:00:00", "agent": "b", "status": "dancing", "text": "bad status"}]
    d = C.build(roster, log, {})
    a, b, c = d["agents"]
    check("the newest entry wins, whatever the file order", a["status"] == "blocked" and a["last"] == "new" and a["needs"] == "x")
    check("no entry: idle, and it says so", b["status"] == "idle" and b["last"] == "No report filed yet." and b["last_ts"] == "")
    check("an unknown agent or status is left out of the log", [e["agent"] for e in d["log"]] == ["a", "a"])
    check("the log reads newest first", d["log"][0]["text"] == "new")
    check("reporting line", a["chain"] == ["b", "boss"])
    check("a loop in the reporting line ends instead of hanging", c["chain"] == ["c"])


def test_board():
    print("== the leaderboard and clearances")
    res = {"central": "queue", "rows": [
        {"name": "low", "queue": {"units": -2.0, "markets": 5, "drawdown": 2.0}, "strict": {"units": -1.0}},
        {"name": "top", "queue": {"units": 3.456, "markets": 9, "drawdown": 0.3}, "strict": {"units": -0.5}},
        {"name": "none", "queue": {"units": 0.0, "markets": 0}, "strict": {}},
        {"name": "claimed", "queue": {"units": 1.0, "markets": 4, "drawdown": 0.1}, "strict": {"units": 1.0}},
        {"name": "signed", "queue": {"units": 0.5, "markets": 4, "drawdown": 0.1}, "strict": {"units": 0.5}}]}
    cl = {"top": "paper trial", "claimed": "production-ready",
          "signed": {"level": "production-ready", "marshal": "2026-12-20", "boss": "2026-12-21"}}
    b = C.board(res, cl)
    by = {r["name"]: r for r in b}
    check("sorted by net units, best first", [r["name"] for r in b] == ["top", "claimed", "signed", "low"], str([r["name"] for r in b]))
    check("an approach with no games is left out", "none" not in by)
    check("numbers rounded to two places", by["top"]["net"] == 3.46 and by["top"]["strict"] == -0.5)
    check("clearance defaults to not cleared", by["low"]["clearance"] == "not cleared")
    check("a named clearance is shown", by["top"]["clearance"] == "paper trial")
    check("production-ready without both sign-offs is not accepted", by["claimed"]["clearance"] == "awaiting sign-off")
    check("production-ready with the Marshal's and the Boss's sign-off stands", by["signed"]["clearance"] == "production-ready")
    half = C.board(res, {"top": {"level": "production-ready", "marshal": "2026-12-20"}})
    check("The Marshal alone cannot clear it", half[0]["clearance"] == "awaiting sign-off")
    check("no results: an empty board, no crash", C.board({}, {}) == [])


def test_arsenal():
    print("== the add-on arsenal")
    real = json.load(open(os.path.join(ROOT, "command", "addons.json"), encoding="utf-8"))
    a = C.arsenal(real)
    check("five departments of ten", [len(d["items"]) for d in a] == [10] * 5, str([len(d["items"]) for d in a]))
    check("every status is one of three", all(i["status"] in C.ADDON_STATUSES for d in a for i in d["items"]))
    check("no add-on is listed twice", len({i["name"] for d in a for i in d["items"]}) == 50)
    check("ready count matches the items", all(d["ready"] == sum(i["status"] == "ready" for i in d["items"]) for d in a))
    b = C.arsenal([{"id": "x", "name": "X", "items": [{"name": "a", "what": "", "status": "ready"}, {"name": "b", "what": "", "status": "sort of"},
                                                      {"name": "c", "what": ""}]}])
    check("an unknown or missing status is never shown as ready", [i["status"] for i in b[0]["items"]] == ["ready", "not installed", "not installed"])
    check("ready is counted after that", b[0]["ready"] == 1)
    check("no file: an empty arsenal, no crash", C.arsenal([]) == [] and C.build({}, [], {})["addons"] == [])


def test_desk():
    print("== the card and Board for the hologram")
    picks = [
        {"pick_date": "2026-12-16", "status": "win", "risk_units": 1.0, "price_decimal": 2.5, "projected_prob": .5, "implied_prob": .4, "selection": "Old win", "sport": "nba", "start_utc": "2026-12-16T23:00:00Z"},
        {"pick_date": "2026-12-16", "status": "loss", "risk_units": 0.5, "price_decimal": 1.9, "projected_prob": .5, "implied_prob": .5, "selection": "Old loss", "sport": "nhl", "start_utc": "2026-12-16T23:00:00Z"},
        {"pick_date": "2026-12-17", "status": "open", "risk_units": 0.25, "price_decimal": 2.0, "projected_prob": .53, "implied_prob": .5, "selection": "Started", "sport": "nba", "start_utc": "2026-12-17T20:00:00Z"},
        {"pick_date": "2026-12-17", "status": "open", "risk_units": 0.75, "price_american": -200, "projected_prob": .7, "implied_prob": .6667, "selection": "Later", "sport": "nfl", "start_utc": "2026-12-18T02:00:00Z"}]
    tickets = [{"selection": "Kept", "sport": "nba", "price_american": 150.0, "risk_units": 0.3, "start_utc": "2026-12-18T02:00:00Z", "status": "open"}]
    d = C.desk(picks, tickets, "2026-12-17T21:00:00Z")
    check("the card is the newest pick date only", [c["label"] for c in d["card"]] == ["Started", "Later"], str([c["label"] for c in d["card"]]))
    check("a started open pick is in play, a later one is not", [c["in_play"] for c in d["card"]] == [True, False])
    check("American odds become decimal", d["card"][1]["price"] == 1.5 and d["board"][0]["price"] == 2.5)
    check("edge is projected minus implied, in points", d["card"][0]["edge"] == 3.0)
    check("record counts settled picks only", (d["record"]["w"], d["record"]["l"]) == (1, 1))
    check("units won: a win pays price minus one, a loss costs the stake", d["record"]["units"] == 1.0, str(d["record"]["units"]))
    check("units risked on settled picks", d["record"]["risked"] == 1.5)
    check("open risk is today's unsettled stakes", d["at_risk"] == 1.0)
    check("no files: an empty desk, no crash", C.desk([], [], "2026-12-17T21:00:00Z") == {"date": "", "card": [], "board": [], "record": {"w": 0, "l": 0, "units": 0.0, "risked": 0.0}, "at_risk": 0.0})
    check("a pick with no price or stake does not crash", C.desk([{"pick_date": "2026-12-17", "status": "open"}], [{}], "2026-12-17T21:00:00Z")["card"][0]["price"] == 0.0)


if __name__ == "__main__":
    test_desk()
    test_arsenal()
    test_roster()
    test_status()
    test_board()
    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
