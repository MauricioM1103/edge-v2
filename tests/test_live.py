"""In-play tickets: which logged picks are in play, and how they stand. No network."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calc import live as V  # noqa: E402

FAILS = 0
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 18, 2, 0, tzinfo=UTC)


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def pick(**kw):
    return dict({"id": "a1", "sport": "nhl", "event_id": "9", "event_name": "Dallas Stars @ Edmonton Oilers", "market": "h2h",
                 "selection": "Dallas Stars wins", "point": None, "status": "open", "risk_units": 1.0, "price_decimal": 1.95,
                 "start_utc": "2026-12-18T01:00:00+00:00", "three_way": False, "market_family": "game"}, **kw)


def ev(state="in", hs=1, as_=2, detail="2nd Period - 11:20"):
    return {"id": "9", "status_state": state, "status_detail": detail, "is_live": state == "in", "is_final": state == "post",
            "home": {"name": "Edmonton Oilers", "abbr": "EDM", "score": hs}, "away": {"name": "Dallas Stars", "abbr": "DAL", "score": as_}}


def test_in_play():
    print("== which picks are in play")
    rows = [pick(), pick(id="b", start_utc="2026-12-18T03:00:00+00:00"), pick(id="c", status="win"),
            pick(id="d", start_utc="2026-12-17T10:00:00+00:00"), pick(id="e", start_utc=None), pick(id="f", start_utc="garbage")]
    got = [p["id"] for p in V.in_play(rows, NOW)]
    check("a started, open pick is in play", "a1" in got, str(got))
    check("a game still to come is not", "b" not in got)
    check("a graded pick is not", "c" not in got)
    check("a pick from 16 hours ago is left to the grader", "d" not in got)
    check("a pick with no usable start time is skipped", "e" not in got and "f" not in got)
    check("soonest start first", [p["id"] for p in V.in_play([pick(id="late", start_utc="2026-12-18T01:30:00+00:00"), pick()], NOW)] == ["a1", "late"])
    check("a pick already drawn as a ticket is not repeated", V.in_play(rows, NOW, shown={(9, None, "Dallas Stars wins")}) == [])
    check("another player's prop in the same market is not hidden by it",
          len(V.in_play([pick(market="player_points", selection="A Over 1.5")], NOW, shown={("9", "player_points", "B Over 1.5")})) == 1)
    check("status is read whatever its case", len(V.in_play([pick(status="Open")], NOW)) == 1)
    check("the window closes after eight hours", V.in_play([pick(start_utc="2026-12-17T18:00:00+00:00")], NOW) == [])


def test_state():
    print("== how an in-play pick stands")
    s = V.state(pick(), ev())
    check("the away side leading puts an away moneyline ahead", s["grade"] == "winning", str(s))
    check("score is given away first", s["score"] == "DAL 2, EDM 1", s["score"])
    check("the clock is passed through", s["detail"] == "2nd Period - 11:20")
    check("it is live", s["phase"] == "live")
    check("trailing reads behind", V.state(pick(), ev(hs=3))["grade"] == "losing")
    check("level reads tied", V.state(pick(), ev(hs=2))["grade"] == "tied")
    sp = pick(market="spreads", selection="Edmonton Oilers +1.5", point=1.5)
    check("a spread counts its points", V.state(sp, ev())["grade"] == "winning" and V.state(sp, ev(hs=0, as_=3))["grade"] == "losing")
    ov = pick(market="totals", selection="Over 5.5", point=5.5)
    o = V.state(ov, ev())
    check("an over still short is not called behind: it says what it needs", o["grade"] is None and o["note"] == "needs 3 more", str(o))
    check("an over already passed is ahead", V.state(ov, ev(hs=4, as_=3))["grade"] == "winning")
    un = pick(market="totals", selection="Under 5.5", point=5.5)
    u = V.state(un, ev())
    check("an under still short says how much room is left", u["grade"] is None and u["note"] == "room for 2 more", str(u))
    check("an under with no room left says so", V.state(un, ev(hs=3, as_=2))["note"] == "no room left")
    check("an under already passed is behind", V.state(un, ev(hs=3, as_=3))["grade"] == "losing")
    check("a whole-number total sitting on the line can still push", V.state(pick(market="totals", selection="Over 6", point=6), ev(hs=3, as_=2))["note"] == "needs 2 more")
    check("a moneyline carries no note", V.state(pick(), ev())["note"] == "")
    pr = V.state(pick(market="player_points", selection="Roope Hintz Over 1.5", point=1.5, market_family="prop"), ev())
    check("a player prop shows the game but is not called ahead or behind", pr["grade"] is None and pr["score"] == "DAL 2, EDM 1", str(pr))
    check("a team the feed does not name is not guessed", V.state(pick(selection="Boston Bruins wins"), ev())["grade"] is None)
    fin = V.state(pick(), ev(state="post", detail="Final"))
    check("a finished game waits for the grader", fin["phase"] == "final" and fin["grade"] is None, str(fin))
    none = V.state(pick(), None)
    check("no scoreboard entry is not called live", none["phase"] == "open" and none["score"] == "" and none["grade"] is None and none["detail"] == "Started, no live score", str(none))
    off = V.state(pick(), ev(state="post", hs=0, as_=0, detail="Postponed"))
    check("a postponed game is not called final", off["phase"] == "wait" and off["detail"] == "Postponed" and off["score"] == "", str(off))
    check("a level three-way game puts the team pick behind", V.state(pick(sport="epl"), ev(hs=1, as_=1))["grade"] == "losing")
    check("a favourite giving points must lead by more", V.state(pick(market="spreads", selection="Dallas Stars -1.5", point=-1.5), ev())["grade"] == "losing")
    check("an under on a whole number that one more score would push says so",
          V.state(pick(market="totals", selection="Under 6", point=6), ev(hs=3, as_=2))["note"] == "on the number")
    pre = V.state(pick(), ev(state="pre", hs=None, as_=None, detail="7:00 PM"))
    check("a delayed start says so", pre["phase"] == "wait" and pre["detail"] == "Start delayed", str(pre))
    check("missing scores do not break it", V.state(pick(), ev(hs=None, as_=None))["score"] == "")


def prop(sel="Roope Hintz Over 1.5", point=1.5, market="player_points", **kw):
    return pick(market=market, selection=sel, point=point, market_family="prop", **kw)


def stat(value=None, status="ok"):
    return {"status": status, "value": value, "player": "Roope Hintz", "label": "points", "detail": ""}


def test_props():
    print("== how an in-play player prop stands")
    s = V.state(prop(), ev(), stat(0.0))
    check("an over short of its line says what the player has and still needs", s["grade"] is None and s["note"] == "has 0, needs 2 more", str(s))
    s = V.state(prop(), ev(), stat(2.0))
    check("an over past its line is ahead", s["grade"] == "winning" and s["note"] == "has 2", str(s))
    s = V.state(prop("Roope Hintz Under 1.5"), ev(), stat(1.0))
    check("an under below its line says how much room is left", s["grade"] is None and s["note"] == "has 1, no room left", str(s))
    s = V.state(prop("A Under 6.5", 6.5), ev(), stat(4.0))
    check("an under with room says so", s["note"] == "has 4, room for 2 more", str(s))
    s = V.state(prop("A Under 6.5", 6.5), ev(), stat(7.0))
    check("an under past its line is behind", s["grade"] == "losing" and s["note"] == "has 7", str(s))
    check("a half number keeps its decimal", V.state(prop("A Over 5.5", 5.5), ev(), stat(0.5))["note"] == "has 0.5, needs 6 more")
    s = V.state(prop(), ev())
    check("with no box score the prop still shows clock and score only", s["grade"] is None and s["note"] == "" and s["phase"] == "live", str(s))
    check("a box score that could not be read adds nothing", V.state(prop(), ev(), stat(status="unavailable"))["note"] == "")
    check("a player not in the game yet adds nothing while it is live", V.state(prop(), ev(), stat(status="dnp"))["note"] == "")
    check("a stat is ignored on a game pick", V.state(pick(), ev(), stat(5.0))["note"] == "")
    done = ev(state="post", detail="Final")
    s = V.state(prop(kept=True), done, stat(2.0))
    check("a remembered prop shows its result at the final", s["phase"] == "done" and s["grade"] == "win" and s["note"] == "had 2", str(s))
    check("and a loss", V.state(prop(kept=True), done, stat(1.0))["grade"] == "loss")
    check("landing on a whole-number line is a push", V.state(prop("A Over 2", 2, kept=True), done, stat(2.0))["grade"] == "push")
    s = V.state(prop(kept=True), done, stat(status="dnp"))
    check("a player who did not play has no result", s["grade"] is None and s["note"] == "did not play", str(s))
    check("a ledger prop still waits for the grader", V.state(prop(), done, stat(2.0))["phase"] == "final")
    from ui.desk import live_ticket_html
    h = live_ticket_html(prop(), V.state(prop(), ev(), stat(2.0)), 15.0)
    check("the ticket shows the standing with the count", ">Ahead, has 2<" in h and "is-ahead" in h, h[-300:-150])
    h = live_ticket_html(prop(), V.state(prop(), ev(), stat(0.0)), 15.0)
    check("the ticket shows the count when there is no standing yet", ">Has 0, needs 2 more<" in h)


def test_ticket():
    print("== the in-play ticket")
    from ui.desk import live_ticket_html
    st = {"phase": "live", "detail": "2nd Period - 11:20", "score": "DAL 2, EDM 1", "grade": "winning", "note": ""}
    h = live_ticket_html(pick(), st, 15.0)
    check("it carries the pick, the clock and where it stands", "Dallas Stars wins" in h and "2nd Period - 11:20" in h and ">Ahead<" in h and "is-ahead" in h)
    check("the score is there for a screen reader", '<span class="rn-sr">DAL 2, EDM 1</span>' in h)
    check("price and stake are on the stub", ">1.95<" in h and "1u, $15" in h, h[-260:])
    board = pick(price_decimal=None, price_american=110.0, risk_units=1.04, selection="<i>x</i> Under 11.5")
    board.pop("book", None)
    hb = live_ticket_html(board, dict(st, grade=None, note="room for 2 more"), 15.0)
    check("a Board row with only an American price still shows its decimal price", ">2.10<" in hb, hb[-260:])
    check("a missing book leaves no stray word", "None" not in hb)
    check("a note stands in for ahead or behind", ">Room for 2 more<" in hb and "is-open" in hb)
    check("the selection is escaped", "<i>x</i>" not in hb and "&lt;i&gt;x" in hb)
    check("no score, no score block", "tk-score" not in live_ticket_html(pick(), dict(st, score=""), 15.0))


if __name__ == "__main__":
    test_props()
    test_ticket()
    test_in_play()
    test_state()
    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
