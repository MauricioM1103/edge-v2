"""Pick filters (V1 gates) and the filter backtest's grading. No network."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calc import filters as F  # noqa: E402
from backtest import filter_backtest as B  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def bet(game, fair, dec, day="2026-12-01", market="h2h", side="home", is_fav=None):
    return {"game_id": game, "day": day, "sport": "nba", "market": market, "side": side, "fair": fair, "dec": dec,
            "implied": 1 / dec, "edge_pp": (fair - 1 / dec) * 100, "ev_pct": (fair * dec - 1) * 100,
            "is_fav": (fair > 0.5) if is_fav is None else is_fav}


def test_v1_gates():
    print("== V1 gates")
    ok = bet("g1", 0.50, 2.06)        # EV +3.0%
    thin = bet("g2", 0.50, 2.02)      # EV +1.0%
    long_ok = bet("g3", 0.10, 10.6)   # EV +6.0%, longshot
    long_thin = bet("g4", 0.10, 10.3) # EV +3.0%, longshot: needs 4%
    kept = F.apply_strategy(F.V1, [ok, thin, long_ok, long_thin])
    check("2% expected return passes, 1% does not", ok in kept and thin not in kept)
    check("a longshot needs 4%, not 2%", long_ok in kept and long_thin not in kept)
    a, b = bet("same", 0.50, 2.06), bet("same", 0.40, 2.70, side="away")   # EV +3% and +8%
    kept = F.apply_strategy(F.V1, [a, b])
    check("one pick per game, the higher expected return", kept == [b], str(len(kept)))
    many = [bet(f"g{i}", 0.50, 2.04 + i * 0.01) for i in range(15)]
    kept = F.apply_strategy(F.V1, many)
    check("at most ten a day, the best ten", len(kept) == 10 and min(k["dec"] for k in kept) > 2.08, str(len(kept)))
    two_days = many + [bet(f"h{i}", 0.50, 2.10, day="2026-12-02") for i in range(3)]
    check("the cap is per day", len(F.apply_strategy(F.V1, two_days)) == 13)


def test_v1_strict():
    print("== V1 strict")
    long_ok = bet("g3", 0.10, 10.6)                 # passes V1, fair 10%
    mid = bet("g5", 0.30, 3.55)                     # EV +6.5%, edge +1.8 pts
    tiny_edge = bet("g6", 0.60, 1.70)               # EV +2.0%, edge +1.2 pts
    kept = F.apply_strategy(F.V1_STRICT, [long_ok, mid, tiny_edge])
    check("longshots under 25% are dropped", long_ok not in kept)
    check("a 30% side with a real edge stays", mid in kept and tiny_edge in kept)
    check("the standard filter has no spec", F.board_spec("standard") is None and F.board_spec("nonsense") is None)
    check("menu keys resolve", F.board_spec("v1") == F.V1 and F.board_spec("v1_strict") == F.V1_STRICT)


def test_board_rows():
    print("== Board rows")
    rows = [
        {"event_id": "e1", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.50, "price": 106, "commence_time": "2026-12-01T23:00:00Z", "_sport": "nba"},
        {"event_id": "e2", "market": "h2h", "picked_side_key": "away", "fair_prob": 0.08, "price": 1250, "commence_time": "2026-12-01T23:00:00Z", "_sport": "nba"},
        {"event_id": "e3", "market": "totals", "side_label": "Under 5.5", "picked_side_key": "away", "fair_prob": 0.52, "price": -102, "commence_time": "2026-12-01T23:00:00Z", "_sport": "nhl"},
        {"event_id": "e4", "market": "h2h", "picked_side_key": "home", "fair_prob": None, "price": 100},
    ]
    b = F.from_edge(rows[0])
    check("American +106 becomes 2.06 and EV +3.0%", abs(b["dec"] - 2.06) < 1e-9 and abs(b["ev_pct"] - 3.0) < 1e-6, str(b["ev_pct"]))
    check("a total reads as over/under", F.from_edge(rows[2])["side"] == "under")
    check("a row with no fair value is skipped, not guessed", F.from_edge(rows[3]) is None)
    kept = F.filter_edges(F.V1_STRICT, rows)
    check("filtering keeps Board order and drops the longshot", kept == [rows[0], rows[2]], str(len(kept)))
    check("the same objects come back (the Board marks them in place)", kept[0] is rows[0])


def test_grading():
    print("== backtest grading")
    def c(market, side, dec=2.0, point=None, sport="nba"):
        return {"market": market, "side": side, "dec": dec, "point": point, "sport": sport}
    r = {"home": 110, "away": 100}
    check("moneyline winner pays dec - 1", B.grade(c("h2h", "home", 1.5), r) == 0.5 and B.grade(c("h2h", "away"), r) == -1.0)
    check("spread: home -9.5 covers a 10-point win", B.grade(c("spreads", "home", point=-9.5), r) == 1.0)
    check("spread: home -10.5 does not", B.grade(c("spreads", "home", point=-10.5), r) == -1.0)
    check("spread: away +10.5 covers", B.grade(c("spreads", "away", point=10.5), r) == 1.0)
    check("total: 210 is over 209.5 and under 210.5",
          B.grade(c("totals", "over", point=209.5), r) == 1.0 and B.grade(c("totals", "under", point=210.5), r) == 1.0)
    d = {"home": 1, "away": 1}
    check("soccer draw wins the draw and beats both teams",
          B.grade(c("h2h", "draw", 3.4, sport="epl"), d) == 2.4 and B.grade(c("h2h", "home", sport="epl"), d) == -1.0)
    check("a tie in a two-way sport is a push", B.grade(c("h2h", "home", sport="nfl"), {"home": 20, "away": 20}) == 0.0)


def test_candidates():
    print("== backtest candidates")
    def bk(title, outs, key="h2h"):
        return {"title": title, "markets": [{"key": key, "outcomes": outs}]}
    g = {"id": "g", "home_team": "A", "away_team": "B", "_sport": "nba", "_start": dt.datetime(2026, 12, 2, 1, tzinfo=dt.timezone.utc),
         "_lead_h": 3.0, "bookmakers": [
             bk("Pinnacle", [{"name": "A", "price": -150}, {"name": "B", "price": 130}]),
             bk("Bovada", [{"name": "A", "price": -160}, {"name": "B", "price": 150}]),
             bk("BetUS", [{"name": "A", "price": -155}, {"name": "B", "price": 140}]),
             bk("DraftKings", [{"name": "A", "price": -140}, {"name": "B", "price": 200}]),
         ]}
    cs = {x["side"]: x for x in B.candidates(g)}
    check("both sides are offered", set(cs) == {"home", "away"})
    check("best SHOP price is used, not a retail book's", cs["away"]["book"] == "Bovada" and abs(cs["away"]["dec"] - 2.5) < 1e-9, cs["away"]["book"])
    check("fair is Pinnacle no-vig", abs(cs["away"]["fair"] - (100 / 230) / (150 / 250 + 100 / 230)) < 1e-9)
    check("slate day is Central time (01:00 UTC is the previous evening)", cs["home"]["day"] == "2026-12-01", cs["home"]["day"])
    g2 = dict(g, bookmakers=[bk("Pinnacle", [{"name": "Over", "price": -110, "point": 210}, {"name": "Under", "price": -110, "point": 210}], "totals"),
                             bk("Bovada", [{"name": "Over", "price": -105, "point": 210}, {"name": "Under", "price": -105, "point": 210}], "totals")])
    check("whole-number lines are skipped (they can push)", B.candidates(g2) == [])
    g3 = dict(g, bookmakers=[bk("Bovada", [{"name": "A", "price": -160}, {"name": "B", "price": 150}])])
    check("no Pinnacle line, no bets", B.candidates(g3) == [])
    s = B.score([{"pl": 1.0, "ev_pct": 2.0, "dec": 2.0}, {"pl": -1.0, "ev_pct": 2.0, "dec": 2.0}, {"pl": -1.0, "ev_pct": 2.0, "dec": 2.0}])
    check("score: 1-2 at even money is -33.3% ROI", s["wins"] == 1 and s["losses"] == 2 and abs(s["roi"] + 33.333) < 0.01, str(s["roi"]))


def test_archive():
    print("== permanent odds archive")
    import tempfile, shutil
    from backtest import archive as A
    keep = A.ARCHIVE_DIR
    A.ARCHIVE_DIR = tempfile.mkdtemp(prefix="edge_arch_")
    try:
        def game(gid, quote, start="2026-12-05T01:00:00Z", pin=-150, books=("Pinnacle", "Bovada", "DraftKings")):
            return {"id": gid, "sport_key": "basketball_nba", "commence_time": start, "home_team": "A", "away_team": "B",
                    "bookmakers": [{"title": t, "last_update": quote, "markets": [
                        {"key": "h2h", "outcomes": [{"name": "A", "price": pin}, {"name": "B", "price": 130}]},
                        {"key": "player_points", "outcomes": [{"name": "Over", "price": -110, "point": 20.5}]}]} for t in books]}
        check("a pre-game snapshot is stored", A.store([game("g1", "2026-12-04T20:00:00Z")]) == 1)
        got = {g["id"]: g for g in A.load_all()}
        check("only Pinnacle and shop books are kept", [b["title"] for b in got["g1"]["bookmakers"]] == ["Pinnacle", "Bovada"])
        check("only moneyline, spread and total are kept",
              all(m["key"] == "h2h" for b in got["g1"]["bookmakers"] for m in b["markets"]))
        check("an older snapshot does not replace a newer one", A.store([game("g1", "2026-12-04T18:00:00Z", pin=-999)]) == 0)
        check("a later pre-game snapshot does", A.store([game("g1", "2026-12-04T23:30:00Z", pin=-170)]) == 1
              and A.load_all()[0]["bookmakers"][0]["markets"][0]["outcomes"][0]["price"] == -170)
        check("a snapshot taken after the start is refused", A.store([game("g1", "2026-12-05T02:00:00Z", pin=500)]) == 0
              and A.load_all()[0]["bookmakers"][0]["markets"][0]["outcomes"][0]["price"] == -170)
        check("a game with no Pinnacle line is not stored", A.store([game("g2", "2026-12-04T20:00:00Z", books=("Bovada",))]) == 0)
        check("the stored game can be turned into bets",
              {c["side"] for c in B.candidates(dict(A.load_all()[0], _sport="nba", _lead_h=1.5,
                                                    _start=dt.datetime(2026, 12, 5, 1, tzinfo=dt.timezone.utc)))} == {"home", "away"})
    finally:
        shutil.rmtree(A.ARCHIVE_DIR, ignore_errors=True)
        A.ARCHIVE_DIR = keep


def test_handicapper():
    print("== handicapper agent")
    from calc import handicapper as H
    good = F.from_edge({"event_id": "e1", "market": "totals", "side_label": "Under 5.5", "fair_prob": 0.56, "price": -115,
                        "commence_time": "2026-12-05T01:00:00Z", "_sport": "nhl"})   # 1.87, +2.5 pts
    SUP = {"verdict": "supports", "text": "last 5 average 4.8 against 5.5"}
    a = H.assess(good, form=SUP)
    check("a 1.87 total the sharp line likes, with form behind it, passes", a["passes"] and a["units"] > 0, a["note"])
    check("a total with a real edge and form behind it is 4/5 and 1.25u", a["confidence"] == 4 and a["units"] == 1.25, str(a["confidence"]))
    bare = H.assess(good)
    check("the same total with no form read is a pass", not bare["passes"] and bare["units"] == 0.0 and "form" in bare["reasons"][0], bare["note"])
    short = H.assess(F.from_edge({"event_id": "e2", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.72, "price": -220}))
    check("a 1.45 favourite is passed as too short", not short["passes"] and "shorter" in short["reasons"][0], short["note"])
    longer = H.assess(F.from_edge({"event_id": "e3", "market": "h2h", "picked_side_key": "away", "fair_prob": 0.30, "price": 260}))
    check("a 3.60 underdog is passed as too long", not longer["passes"] and any("longer" in r for r in longer["reasons"]))
    worse = H.assess(F.from_edge({"event_id": "e4", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.50, "price": -110}))
    check("a price 2.4 pts worse than the sharp fair is passed, form or not", not worse["passes"] and worse["units"] == 0.0, worse["note"])
    check("and with form behind it too", not H.assess(F.from_edge({"event_id": "e4", "market": "h2h", "picked_side_key": "home",
          "fair_prob": 0.50, "price": -110}), form=SUP)["passes"])
    near = F.from_edge({"event_id": "e6", "market": "totals", "side_label": "Over 5.5", "fair_prob": 0.515, "price": -110, "_sport": "nhl"})   # -0.9 pts
    na = H.assess(near, form=SUP)
    check("a total 0.9 pts worse than fair passes when form backs it", na["passes"] and na["confidence"] == 3 and na["units"] == 1.0, na["note"])
    check("its note shows the price gap", "-0.9 pts" in na["note"], na["note"])
    check("the same total without form is a pass", not H.assess(near)["passes"])
    edge15 = F.from_edge({"event_id": "e7", "market": "totals", "side_label": "Over 5.5", "fair_prob": 0.5, "price": -106})   # -1.46 pts
    check("1.46 pts worse is inside the allowance, 1.6 is not", H.assess(edge15, form=SUP)["passes"]
          and not H.assess(dict(edge15, edge_pp=-1.6), form=SUP)["passes"])
    prop = dict(near, _edge={"is_prop": True})
    check("a player prop gets no allowance", not H.assess(prop)["passes"] and "worse" in H.assess(prop)["reasons"][0], H.assess(prop)["note"])
    check("a prop at the sharp price still passes with no form", H.assess(dict(good, _edge={"is_prop": True}))["passes"])
    two = [dict(near, game_id="g", day="d", edge_pp=-0.9), dict(near, game_id="g", day="d", edge_pp=-0.2), dict(near, game_id="k", day="d", edge_pp=-1.4)]
    check("cap keeps one play per game, the better price", [b["edge_pp"] for b in H.cap(two)] == [-0.2, -1.4], str(H.cap(two)))
    check("cap keeps eight a day", len(H.cap([dict(near, game_id=i, day="d") for i in range(12)])) == 8)
    check("the spec lets a 1.5-pt gap through", F.HANDICAPPER["min_edge_pp"] == -1.5 and F.keeps(F.HANDICAPPER, near))
    thin = H.assess(F.from_edge({"event_id": "e5", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.52, "price": -105}), form=SUP)
    check("a moneyline with a small edge and only form behind it is 2/5", thin["passes"] and thin["confidence"] == 2 and thin["units"] == 0.75,
          f"{thin['confidence']} {thin['units']}")
    check("stake is units times the unit, capped", H.stake_dollars(1.5, 5.0, 6.0) == 6.0 and H.stake_dollars(1.0, 5.0, 12.5) == 5.0)
    rows = [{"event_id": "g", "market": "totals", "side_label": "Under 5.5", "fair_prob": 0.56, "price": -115, "commence_time": "2026-12-05T01:00:00Z"},
            {"event_id": "g", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.52, "price": -105, "commence_time": "2026-12-05T01:00:00Z"},
            {"event_id": "h", "market": "h2h", "picked_side_key": "away", "fair_prob": 0.30, "price": 260, "commence_time": "2026-12-05T01:00:00Z"}]
    kept = F.filter_edges(F.HANDICAPPER, rows)
    check("the Board filter keeps one play per game, the bigger edge", kept == [rows[0]], str(len(kept)))
    check("the agent is on the Board's menu", F.board_spec("handicapper") == F.HANDICAPPER and "handicapper" in F.BOARD_FILTERS)


if __name__ == "__main__":
    test_v1_gates()
    test_v1_strict()
    test_board_rows()
    test_grading()
    test_candidates()
    test_archive()
    test_handicapper()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
