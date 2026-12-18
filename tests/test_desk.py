"""v3 Desk: decision trail, funnel, track-record maths and the paper ledger. No network."""
import datetime as dt
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calc import desk as D  # noqa: E402
from calc import filters as F  # noqa: E402
from calc import handicapper as H  # noqa: E402
from storage import agent_ledger as L  # noqa: E402
from storage import picks as P  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def pick(status, dec=2.0, units=1.0, day="2026-12-01", **kw):
    pl = units * (dec - 1) if status == "win" else -units if status == "loss" else 0.0
    return dict({"day": day, "sport": "nba", "market": "totals", "dec": dec, "units": units, "status": status, "pl": pl,
                 "confidence": 3, "reads": {}}, **kw)


SUP = {"verdict": "supports", "text": "last 5 average 4.8 against 5.5"}


def test_steps():
    print("== decision trail")
    good = F.from_edge({"event_id": "e1", "market": "totals", "side_label": "Under 5.5", "fair_prob": 0.56, "price": -115, "_sport": "nhl"})
    a = H.assess(good, form=SUP, reads={"rest": {"verdict": "supports", "text": "x"}, "venue": {"verdict": "neutral", "text": "y"}})
    keys = [s["key"] for s in a["steps"]]
    check("the trail has the six steps in order", keys == ["price", "sharp", "gap", "money", "form", "checks"], str(keys))
    states = {s["key"]: s["state"] for s in a["steps"]}
    check("a pick that passes has no failed step", a["passes"] and "fail" not in states.values() and a["stopped_at"] is None, str(states))
    check("no money data is a skipped step, not a failed one", states["money"] == "skip")
    check("one check for and none against passes the checks step", states["checks"] == "pass" and a["checks_for"] == 1)
    check("check verdicts are kept by name", a["reads"] == {"rest": "supports", "venue": "neutral"}, str(a["reads"]))
    short = H.assess(F.from_edge({"event_id": "e2", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.72, "price": -220}))
    check("a 1.45 favourite stops at the price band", short["stopped_at"] == "price", str(short["stopped_at"]))
    bare = H.assess(good)
    check("no form read stops at form", bare["stopped_at"] == "form" and not bare["passes"])
    for r in (a, short, bare):
        if (r["stopped_at"] is None) != r["passes"]:
            check("stopped_at agrees with passes", False, r["short"])
            break
    else:
        check("stopped_at agrees with passes", True)
    prop = dict(good, _edge={"is_prop": True})
    ps = {s["key"]: s["state"] for s in H.assess(prop)["steps"]}
    check("form and other checks are skipped for a player prop", ps["form"] == "skip" and ps["checks"] == "skip", str(ps))
    against = H.assess(good, form=SUP, reads={"rest": {"verdict": "contradicts", "text": "x"}, "h2h": {"verdict": "contradicts", "text": "y"}})
    check("two checks against stops at other checks", against["stopped_at"] == "checks" and not against["passes"])


def test_funnel():
    print("== funnel")
    def row(stop=None, taken=False):
        steps = [{"key": k, "state": "fail" if k == stop else "pass"} for k in ("price", "sharp", "gap", "money", "form", "checks")]
        return {"steps": steps, "passes": stop is None, "taken": taken}
    rows = [row("price")] * 5 + [row("gap")] * 2 + [row("form")] * 4 + [row("checks")] + [row()] * 2 + [row(taken=True)] * 3
    f = {s["key"]: s for s in D.funnel(rows)}
    check("starts with everything looked at", f["seen"]["left"] == 17)
    check("each stage removes its own stops", (f["price"]["left"], f["gap"]["left"], f["form"]["left"], f["checks"]["left"]) == (12, 10, 6, 5),
          str([(k, v["left"]) for k, v in f.items()]))
    check("the cap removes passed picks that were not taken", f["cap"]["cut"] == 2 and f["cap"]["left"] == 3)
    check("what is left equals the card", D.funnel(rows)[-1]["left"] == sum(1 for r in rows if r["taken"]))
    check("an empty slate is all zeros", all(s["left"] == 0 for s in D.funnel([])))


def test_record():
    print("== track record")
    r = D.record([])
    check("no picks: zero bets, no ROI, too early", r["n"] == 0 and r["roi"] is None and r["verdict"] == "too early")
    picks = [pick("win")] * 6 + [pick("loss")] * 4 + [pick("push")] + [pick("open")]
    r = D.record(picks)
    check("counts wins, losses, pushes and open", (r["wins"], r["losses"], r["pushes"], r["open"]) == (6, 4, 1, 1))
    check("net is +2u on 11u staked", abs(r["net"] - 2.0) < 1e-9 and abs(r["staked"] - 11.0) < 1e-9)
    check("ROI is net over staked", abs(r["roi"] - 2.0 / 11.0 * 100) < 1e-9)
    check("ten decided bets is too early", r["verdict"] == "too early")
    check("even-money luck sd is sqrt(decided bets)", abs(r["luck_sd"] - math.sqrt(10)) < 1e-9, str(r["luck_sd"]))
    check("break-even at 2.00 is 50%", abs(r["breakeven_pct"] - 50.0) < 1e-9)
    big = [pick("win")] * 60 + [pick("loss")] * 40
    r = D.record(big)
    check("60-40 at even money is ahead of luck", r["verdict"] == "ahead of luck" and r["net"] > r["luck_band"], f"{r['net']} vs {r['luck_band']:.1f}")
    r = D.record([pick("win")] * 52 + [pick("loss")] * 48)
    check("52-48 at even money is inside the luck range", r["verdict"] == "inside luck range", f"{r['net']} vs {r['luck_band']:.1f}")
    check("and it says how many more bets would settle it", r["bets_to_prove"] and r["bets_to_prove"] > 1000, str(r["bets_to_prove"]))
    r = D.record([pick("win")] * 40 + [pick("loss")] * 60)
    check("40-60 is behind", r["verdict"] == "behind")
    r = D.record([pick("win", dec=1.5, units=2.0)] * 30 + [pick("loss", dec=1.5, units=2.0)] * 10)
    check("luck sd scales with stake and price", abs(r["luck_sd"] - math.sqrt(40 * 4 * 0.5)) < 1e-9, str(r["luck_sd"]))


def test_equity_and_breakdowns():
    print("== curve and breakdowns")
    picks = [pick("win", day="2026-12-01"), pick("loss", day="2026-12-01"), pick("loss", day="2026-12-02"),
             pick("loss", day="2026-12-03"), pick("win", day="2026-12-04"), pick("open", day="2026-12-05")]
    e = D.equity(picks)
    check("one point per day, open picks left out", [d["day"][-2:] for d in e["days"]] == ["01", "02", "03", "04"])
    check("running total by day", [d["net"] for d in e["days"]] == [0.0, -1.0, -2.0, -1.0], str([d["net"] for d in e["days"]]))
    check("worst drawdown is peak to trough", e["max_drawdown"] == 3.0, str(e["max_drawdown"]))
    check("the band widens as bets add up", e["days"][-1]["band"] > e["days"][0]["band"] > 0)
    mix = [pick("win", sport="nba")] * 3 + [pick("loss", sport="nhl")] * 2 + [pick("open", sport="mlb")]
    b = D.breakdown(mix, lambda p: p["sport"])
    check("breakdown groups settled picks, biggest first", [(x["group"], x["n"]) for x in b] == [("nba", 3), ("nhl", 2)], str(b))
    ct = D.checks_table([pick("win", reads={"rest": "supports"}), pick("loss", reads={"rest": "supports"}),
                         pick("win", reads={"rest": "contradicts", "h2h": "neutral"})])
    got = {(r["check"], r["lean"]): (r["wins"], r["losses"]) for r in ct}
    check("each row keeps its own luck verdict", all(r["verdict"] == "too early" for r in ct))
    check("per-check table counts by verdict", got == {("rest", "supports"): (1, 1), ("rest", "contradicts"): (1, 0), ("h2h", "neutral"): (1, 0)}, str(got))


def test_backtest_shape():
    print("== backtest rows")
    b = {"sport": "mlb", "market": "totals", "side": "over", "point": 8.5, "home_team": "Padres", "away_team": "Orioles", "day": "2025-09-02",
         "dec": 2.0, "book": "BetOnline.ag", "units": 1.0, "confidence": 3, "form": "supports", "reads": {"rest": "neutral"}, "pl": -1.0, "pl_units": -1.0}
    p = D.from_backtest(b)
    check("a losing backtest bet becomes a loss of its stake", p["status"] == "loss" and p["pl"] == -1.0 and p["label"] == "Over 8.5", str(p))
    w = D.from_backtest(dict(b, market="h2h", side="home", team="Padres", pl=0.95, pl_units=1.19, units=1.25))
    check("a winner keeps its staked profit and names the team", w["status"] == "win" and w["pl"] == 1.19 and w["label"] == "Padres")
    check("a missing folder gives no picks", D.backtest_picks(os.path.join(tempfile.gettempdir(), "no-such-wf-folder")) == [])


def edge(event="g1", label="Under 5.5", price=-115, units=1.0, start_in_h=3.0, **kw):
    now = dt.datetime(2026, 12, 11, 18, 0, tzinfo=dt.timezone.utc)
    e = {"event_id": event, "matchup": "A @ B", "market": "totals", "side_label": label, "point": 5.5, "price": price, "book": "Bovada",
         "fair_prob": 0.56, "book_implied": 0.535, "_sport": "nhl", "status_state": "pre", "agent_pick": True,
         "start_utc": (now + dt.timedelta(hours=start_in_h)).isoformat(), "capper_note": "note",
         "capper": {"units": units, "confidence": 4, "form": "supports", "reads": {"rest": "supports"}, "steps": [{"key": "price", "state": "pass"}]}}
    e.update(kw)
    return e, now


def test_trial_version():
    print("== a trial version of the agent")
    v = D.VARIANTS["focus"]
    mk = lambda sport, day, status="win": {"sport": sport, "day": day, "dec": 2.0, "units": 1.0, "status": status,
                                           "pl": 1.0 if status == "win" else -1.0 if status == "loss" else 0.0}
    picks = [mk("nhl", "2026-12-01"), mk("nhl", v["since"]), mk("NBA", "2026-12-20", "loss"), mk("mlb", "2026-12-20"),
             mk("ncaaf", "2027-01-02", "open"), mk("nfl", "2027-01-03")]
    got = D.variant_picks(picks, "focus")
    check("keeps its sports only, from its start day on", [(p["sport"], p["day"]) for p in got] ==
          [("nhl", v["since"]), ("NBA", "2026-12-20"), ("ncaaf", "2027-01-02")], str(got))
    check("earlier games never count toward the trial", all(p["day"] >= v["since"] for p in got))
    check("a backtest slice keeps every date", len(D.variant_picks(picks, "focus", forward_only=False)) == 4)
    check("the comparison uses the same days", [p["day"] for p in D.since(picks, v["since"])] == [p["day"] for p in picks[1:]])
    r = D.record(got)
    check("and is scored like any record", (r["wins"], r["losses"], r["open"]) == (1, 1, 1) and r["verdict"] == "too early")


def test_cells_trial():
    print("== the per sport and market trial")
    from calc import trial as T
    from calc import filters as F
    def bet(sport="nhl", market="totals", price=-110, fair=0.52, label="Under 5.5", raw=None, **kw):
        e = {"event_id": kw.pop("event", "g1"), "_sport": sport, "market": raw or market, "side_label": label, "price": price,
             "fair_prob": fair, "point": 5.5, "start_utc": "2026-12-20T00:00:00+00:00", **kw}
        return F.from_edge(e)
    check("every sport and market has an entry", set(T.RULES) == {(s, m) for s in T.SPORTS for m in T.MARKETS})
    check("the agent's own numbers are the base", (T.AGENT["lo"], T.AGENT["hi"], T.AGENT["gap"]) == (1.60, 2.05, 1.5))
    b = bet()
    check("hockey totals: form that is merely not against is enough", T.takes(b, "neutral") is not None and T.takes(b, "supports") is not None)
    check("but form against is not", T.takes(b, "contradicts") is None and T.takes(b, None) is None)
    check("two more checks against than for is a veto", T.takes(b, "supports", 0, 2) is None and T.takes(b, "supports", 1, 2) is not None)
    check("a market it sits out is never taken", T.takes(bet(market="spreads", label="A -1.5"), "supports") is None)
    check("football totals keep the agent's rule: form must support", T.takes(bet("nfl"), "neutral") is None and T.takes(bet("nfl"), "supports"))
    check("hockey moneylines may run to 2.25", T.takes(bet(market="h2h", price=+120, fair=0.46, label="A"), "supports") is not None
          and T.takes(bet(market="h2h", price=+130, fair=0.46, label="A"), "supports") is None)
    check("baseball handicaps may start at 1.50", T.takes(bet("mlb", "spreads", price=-190, fair=0.66, label="A +1.5"), "supports") is not None
          and T.takes(bet("mlb", "spreads", price=-210, fair=0.68, label="A +1.5"), "supports") is None)
    check("a price too far behind the sharp line is out", T.takes(bet(price=-110, fair=0.50), "supports") is None)
    check("first halves, props and other sports are not part of it", not T.looks(bet(raw="totals_h1")) and not T.looks(bet(is_prop=True))
          and not T.looks(bet("tennis", "h2h", label="A")))
    two = [dict(bet(), edge_pp=-1.0), dict(bet(market="h2h", price=+100, fair=0.5, label="A"), edge_pp=0.0), dict(bet(event="g2"), edge_pp=-0.5)]
    kept = T.one_per_game(two)
    check("one pick a game: the best price against the sharp line", sorted((k["game_id"], k["market"]) for k in kept) == [("g1", "h2h"), ("g2", "totals")])

    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "agent_picks.json")
        e, now = edge()
        check("the agent's pick is recorded as before", L.log_card([e], path=path, now=now) == 1)
        t, _ = edge(agent_pick=False, trial_pick={"key": "cells", "rule": "form only has to be not against", "form": "neutral", "reads": {}})
        check("the trial may record the same game market beside it", L.log_trial([t], path=path, now=now) == 1 and len(L.list_picks(path)) == 2)
        row = [p for p in L.list_picks(path) if L.is_trial(p)][0]
        check("at one unit, marked as the trial's", row["risk_units"] == 1.0 and row["trial"] == "cells" and row["source"] == L.TRIAL_SOURCE
              and row["trial_rule"] == "form only has to be not against")
        check("a later scan does not add it again", L.log_trial([t], path=path, now=now + dt.timedelta(minutes=5)) == 0)
        o, _ = edge(label="Over 5.5", agent_pick=False, trial_pick={"key": "cells", "rule": "x", "form": "supports"})
        check("nor a second pick in the same game", L.log_trial([o], path=path, now=now) == 0 and len(L.list_picks(path)) == 2)
        late, _ = edge(event="g9", start_in_h=-1, agent_pick=False, trial_pick={"key": "cells", "rule": "x"})
        check("a started game is not recorded", L.log_trial([late], path=path, now=now) == 0)
        t2, _ = edge(event="g7", agent_pick=False, trial_pick={"key": "cells", "rule": "x", "form": "supports"})
        a2, _ = edge(event="g7")
        check("a trial row never blocks the agent's own pick on that market",
              L.log_trial([t2], path=path, now=now) == 1 and L.log_card([a2], path=path, now=now) == 1)
        rows = L.list_picks(path)
        check("merging two copies keeps both kinds of row", len(L.merge(rows, rows)) == 4 and len(L.merge(rows[:2], rows[2:])) == 4)
        picks = [D.from_ledger(p) for p in rows]
        check("the agent's record leaves the trial's rows out", len(D.agent_picks(picks)) == 2 and all(not p["trial"] for p in D.agent_picks(picks)))
        check("the trial's record is its own rows only", len(D.variant_picks(picks, "cells", forward_only=False)) == 2)
        check("and the sports trial still slices the agent's rows only", all(not p["trial"] for p in D.variant_picks(picks, "focus", forward_only=False)))
    check("the trial's start day and sports match its rules", D.VARIANTS["cells"]["since"] == T.SINCE and D.VARIANTS["cells"]["sports"] == T.SPORTS)


def test_ledger():
    print("== paper ledger")
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "agent_picks.json")
        e, now = edge()
        check("a new pick is written once", L.log_card([e], path=path, now=now) == 1 and len(L.list_picks(path)) == 1)
        row = L.list_picks(path)[0]
        check("it keeps book, price, units, confidence and checks", row["book"] == "Bovada" and row["price_american"] == -115
              and row["risk_units"] == 1.0 and row["confidence"] == 4 and row["reads"] == {"rest": "supports"}, str(row))
        check("it is stamped when logged and marked as paper", row.get("created_at") and row["source"] == L.SOURCE and row["status"] == "open")
        better, _ = edge(price=+105)
        check("a later scan at a better price changes nothing", L.log_card([better], path=path, now=now + dt.timedelta(minutes=5)) == 0
              and L.list_picks(path)[0]["price_american"] == -115)
        other, _ = edge(label="Over 5.5")
        check("the other side of the same market is not added", L.log_card([other], path=path, now=now) == 0 and len(L.list_picks(path)) == 1)
        late, _ = edge(event="g2", start_in_h=-0.5)
        check("a game that has started is not recorded", L.log_card([late], path=path, now=now) == 0 and len(L.list_picks(path)) == 1)
        live, _ = edge(event="g3", status_state="in")
        check("nor one marked live", L.log_card([live], path=path, now=now) == 0)
        nopick, _ = edge(event="g4", agent_pick=False)
        zero, _ = edge(event="g5", units=0.0)
        check("rows the agent did not take are ignored", L.log_card([nopick, zero], path=path, now=now) == 0)
        second, _ = edge(event="g6")
        check("a different game is a new row", L.log_card([second], path=path, now=now) == 1 and len(L.list_picks(path)) == 2)
        check("the paper ledger is never the app ledger", not P._is_app_ledger(path) and not P._is_app_ledger(L.default_path()))
        rows = L.list_picks(path)
        rows[0]["status"] = "win"
        p = D.from_ledger(rows[0])
        check("a settled ledger row becomes a pick with its profit", p["status"] == "win" and abs(p["pl"] - 1.0 * (1 + 100 / 115 - 1)) < 1e-9
              and abs(p["dec"] - (1 + 100 / 115)) < 1e-9, str(p))
        check("an open one carries no profit", D.from_ledger(rows[1])["status"] == "open" and D.from_ledger(rows[1])["pl"] == 0.0)


def test_feed_note():
    print("== the line that says why the slate looks thin")
    check("nothing to say on a normal read", D.feed_note("", 66, 40, 51) == "")
    check("a feed problem is passed on even when picks are on the card",
          "nba: no odds available" in D.feed_note("Odds feed problem. nba: no odds available (URLError)", 25, 10, 12))
    quiet = D.feed_note("", 25, 0, 0)
    check("no prices and no sharp lines says so, with the counts", "25 games" in quiet and "none" in quiet.lower(), quiet)
    part = D.feed_note("", 25, 4, 0)
    check("no prices with some sharp lines gives the count", "4 of 25" in part, part)
    check("no games at all is not a warning", D.feed_note("", 0, 0, 0) == "")
    both = D.feed_note("Odds feed problem. nhl: no odds available (TimeoutError)", 25, 0, 0)
    check("a feed problem and an empty read are both reported", "nhl" in both and "25 games" in both, both)


if __name__ == "__main__":
    test_steps()
    test_funnel()
    test_record()
    test_equity_and_breakdowns()
    test_backtest_shape()
    test_trial_version()
    test_cells_trial()
    test_ledger()
    test_feed_note()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
