"""The Board's memory of tickets it has shown, so a ticket outlives its game's start. No network."""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calc import live as V  # noqa: E402
from storage import board_tickets as B  # noqa: E402

FAILS = 0
UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 18, 0, 0, tzinfo=UTC)      # an hour before the game
T1 = dt.datetime(2026, 12, 18, 2, 0, tzinfo=UTC)      # an hour into it


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def edge(**kw):
    return dict({"_sport": "nhl", "espn_event_id": "9", "event_id": "odds-abc", "matchup": "Dallas Stars @ Edmonton Oilers",
                 "market": "h2h", "side_label": "Dallas Stars wins", "point": None, "price": -105, "book": "Bovada",
                 "stake_dollars": 7.5, "start_utc": "2026-12-18T01:00:00+00:00", "status_state": "pre"}, **kw)


def ev(state="in", hs=1, as_=2, detail="2nd Period - 11:20"):
    return {"id": "9", "status_state": state, "status_detail": detail,
            "home": {"name": "Edmonton Oilers", "abbr": "EDM", "score": hs}, "away": {"name": "Dallas Stars", "abbr": "DAL", "score": as_}}


def test_memory():
    print("== remembering tickets")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "board_tickets.json")
    check("nothing remembered reads as empty", B.rows(T0, path) == [])
    check("a ticket is remembered", B.remember([edge()], 15.0, T0, path) == 1)
    r = B.rows(T0, path)[0]
    check("it is kept in the shape the in-play ticket reads",
          r["event_id"] == "9" and r["selection"] == "Dallas Stars wins" and r["market"] == "h2h" and r["sport"] == "nhl"
          and r["event_name"] == "Dallas Stars @ Edmonton Oilers" and r["book"] == "Bovada" and r["status"] == "open" and r["kept"] is True, str(r))
    check("the stake is kept in units", r["risk_units"] == 0.5, str(r["risk_units"]))
    check("seeing it again does not add a second copy", B.remember([edge()], 15.0, T0, path) == 0 and len(B.rows(T0, path)) == 1)
    B.remember([edge(price=120, stake_dollars=15.0)], 15.0, T0, path)
    r = B.rows(T0, path)[0]
    check("before the game the latest price and stake shown are the ones kept", r["price_american"] == 120 and r["risk_units"] == 1.0, str(r))
    B.remember([edge(price=500, status_state="in")], 15.0, T1, path)
    check("once the game has started the ticket is frozen", B.rows(T1, path)[0]["price_american"] == 120)
    check("a pick first seen during the game is not remembered as a ticket",
          B.remember([edge(side_label="Edmonton Oilers wins", status_state="in")], 15.0, T1, path) == 0 and len(B.rows(T1, path)) == 1)
    check("a row with no stake is not a ticket", B.remember([edge(side_label="X wins", stake_dollars=0)], 15.0, T0, path) == 0)
    check("a row with no start time is not remembered", B.remember([edge(side_label="Y wins", start_utc=None, commence_time=None)], 15.0, T0, path) == 0)
    check("it is in play once the game starts", [p["selection"] for p in V.in_play(B.rows(T1, path), T1)] == ["Dallas Stars wins"])
    later = T1 + dt.timedelta(hours=14)
    check("an old ticket is dropped from the file", B.rows(later, path) == [] and B.remember([], 15.0, later, path) == 0 and B._read(path) == [])
    with open(path, "w") as f:
        f.write("{ not json")
    check("a damaged file reads as empty and is replaced", B.rows(T0, path) == [] and B.remember([edge()], 15.0, T0, path) == 1 and len(B.rows(T0, path)) == 1)
    check("no unit size still remembers the ticket, with no stake", B.remember([edge(side_label="Z wins")], 0.0, T0, path) == 1
          and [r["risk_units"] for r in B.rows(T0, path) if r["selection"] == "Z wins"] == [0.0])


def test_kept_final():
    print("== a remembered ticket after the final whistle")
    kept = {"event_id": "9", "sport": "nhl", "market": "h2h", "selection": "Dallas Stars wins", "point": None, "status": "open", "kept": True,
            "start_utc": "2026-12-18T01:00:00+00:00"}
    s = V.state(kept, ev(state="post", detail="Final"))
    check("it shows its own result, since nothing else will grade it", s["phase"] == "done" and s["grade"] == "win" and s["detail"] == "Final", str(s))
    check("a loss reads as a loss", V.state(kept, ev(state="post", hs=3, detail="Final/OT"))["grade"] == "loss")
    check("a ledger pick still waits for the grader", V.state(dict(kept, kept=False), ev(state="post", detail="Final"))["phase"] == "final")
    prop = dict(kept, market="player_points", selection="A Over 1.5", market_family="prop")
    check("a remembered prop ends without a result", V.state(prop, ev(state="post", detail="Final")) ["grade"] is None)


if __name__ == "__main__":
    test_memory()
    test_kept_final()
    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
