"""Strategy lab (backtest/lab.py): scoring, picking and the date split. No network."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def row(game="g1", day="2026-01-01", dec=2.0, pl=1.0, edge=-1.0, market="h2h", side="home", sport="nhl", form="supports", **reads):
    return {"game_id": game, "day": day, "dec": dec, "pl": pl, "edge_pp": edge, "fair": 0.5, "market": market, "side": side,
            "sport": sport, "form": form, "is_fav": True, "lead_h": 5.0, "point": None, "reads": reads}


if __name__ == "__main__":
    print("== scoring")
    s = L.score([row(pl=1.0), row(game="g2", pl=-1.0), row(game="g3", pl=1.0), row(game="g4", pl=0.0)])
    check("counts wins, losses and net", (s["n"], s["wins"], s["losses"], s["net"]) == (4, 2, 1, 1.0), str(s))
    check("luck range is 1.645 x sqrt(sum of price-1)", abs(s["luck"] - 1.645 * 2.0) < 1e-9 and abs(s["z"] - 0.5) < 1e-9, str(s))
    check("no bets scores as zeros", L.score([])["n"] == 0 and L.score([])["z"] == 0.0)

    print("== sharp line moves")
    mv = lambda game, pp, pt=0.0, **k: dict(row(game=game, **k), move_pp=pp, move_pt=pt)
    offers = [mv("a", 2.0), mv("b", 1.0), mv("c", -3.0), mv("d", 0.2, 0.5, market="spreads"), mv("e", 4.0, -0.5, market="totals"),
              dict(row(game="f"), move_pp=None, move_pt=None), mv("g", 5.0, dec=1.1)]
    ids = lambda xs: sorted(x["game_id"] for x in xs)
    check("backs a win chance that rose enough, or a number that moved its way", ids(L.sharp_move(1.5, 0.5)(offers)) == ["a", "d"],
          str(ids(L.sharp_move(1.5, 0.5)(offers))))
    check("a number that moved against outranks a better win chance", "e" not in ids(L.sharp_move(1.5, 0.5)(offers)))
    check("fading takes the other side of the same moves", ids(L.sharp_move(1.5, 0.5, fade=True)(offers)) == ["c", "e"],
          str(ids(L.sharp_move(1.5, 0.5, fade=True)(offers))))
    check("no earlier line, no bet; price range still applies", ids(L.sharp_move(0.0, 0.5, min_dec=1.05)(offers)) == ["a", "b", "d", "g"],
          str(ids(L.sharp_move(0.0, 0.5, min_dec=1.05)(offers))))
    check("the price may not sit too far under the sharp line", ids(L.sharp_move(1.5, 0.5, max_gap=0.5)(offers)) == [])
    two = [mv("a", 1.0, side="home"), mv("a", 3.0, side="away")]
    check("one side per game, the bigger move", [x["side"] for x in L.sharp_move(0.5)(two)] == ["away"])
    game = {"home_team": "H", "away_team": "A", "_snap": "2026-01-02T17:00:00+00:00", "bookmakers": [],
            "_prev": {"_snap": "2026-01-01T17:00:00+00:00", "bookmakers": [{"key": "pinnacle", "title": "Pinnacle", "markets": [
                {"key": "h2h", "outcomes": [{"name": "H", "price": -110}, {"name": "A", "price": -110}]},
                {"key": "spreads", "outcomes": [{"name": "H", "price": -110, "point": -2.5}, {"name": "A", "price": -110, "point": 2.5}]},
                {"key": "totals", "outcomes": [{"name": "Over", "price": -110, "point": 5.5}, {"name": "Under", "price": -110, "point": 5.5}]}]}]}}
    m = L.line_move({"market": "h2h", "side": "home", "fair": 0.55, "point": None}, game)
    check("a moneyline move is the change in win chance", (m["move_pp"], m["move_pt"], m["prev_h"]) == (5.0, 0.0, 24.0), str(m))
    check("a favourite laying more has moved toward it",
          L.line_move({"market": "spreads", "side": "home", "fair": 0.5, "point": -3.5}, game)["move_pt"] == 1.0 and
          L.line_move({"market": "spreads", "side": "away", "fair": 0.5, "point": 3.5}, game)["move_pt"] == -1.0)
    check("a total going up is toward the over",
          L.line_move({"market": "totals", "side": "over", "fair": 0.5, "point": 6.5}, game)["move_pt"] == 1.0 and
          L.line_move({"market": "totals", "side": "under", "fair": 0.5, "point": 6.5}, game)["move_pt"] == -1.0)
    check("no earlier snapshot gives no move", L.line_move({"market": "h2h", "side": "home", "fair": 0.5, "point": None},
                                                           dict(game, _prev=None))["move_pp"] is None)

    print("== two-leg bets")
    leg = lambda game, dec, pl, fair, day="2026-01-01", book="B1": dict(row(game=game, day=day, dec=dec, pl=pl), fair=fair, book=book)
    legs = [leg("a", 1.2, 0.2, 0.83), leg("b", 1.25, 0.25, 0.80), leg("c", 1.15, -1.0, 0.86), leg("d", 1.3, 0.3, 0.75),
            leg("e", 1.2, 0.2, 0.82, day="2026-01-02")]
    got = L.pairs(legs, 1.25, 1.65)
    check("legs pair off best first within a day", [p["game_id"] for p in got] == ["c+a", "b+d"], str([p["game_id"] for p in got]))
    check("one losing leg loses the bet; two winners pay the product",
          len(got) == 2 and got[0]["pl"] == -1.0 and abs(got[1]["pl"] - 0.625) < 1e-9 and abs(got[1]["dec"] - 1.625) < 1e-9,
          str([(p["dec"], p["pl"]) for p in got]))
    check("a lone leg is left out", all("e" not in p["game_id"] for p in got))
    check("the combined price must land in the range", L.pairs(legs, 1.25, 1.4)[0]["dec"] <= 1.4 and
          all(1.25 <= p["dec"] <= 1.4 for p in L.pairs(legs, 1.25, 1.4)))
    check("two legs never come from one game", L.pairs([leg("a", 1.2, 0.2, 0.8), leg("a", 1.2, 0.2, 0.8)], 1.0, 2.0) == [])
    push = L.pairs([leg("a", 1.2, 0.0, 0.83), leg("b", 1.25, 0.25, 0.8)], 1.0, 2.0)[0]
    check("a pushed leg leaves a single on the other", push["pl"] == 0.25, str(push["pl"]))
    q = [mv("a", 3.5, -0.25, market="totals"), mv("b", -3.5, 0.25, market="totals")]
    check("a quarter-point move is judged by the number, not the win chance", ids(L.sharp_move(1.5)(q)) == ["b"] and
          ids(L.sharp_move(1.5, fade=True)(q)) == ["a"], str(ids(L.sharp_move(1.5)(q))))
    mixed = [leg("a", 1.2, 0.2, 0.83, book="B1"), leg("b", 1.25, 0.25, 0.80, book="B2"), leg("c", 1.2, 0.2, 0.7, book="B1")]
    check("both legs must be priced at one book", [p["game_id"] for p in L.pairs(mixed, 1.0, 2.0)] == ["a+c"] and
          [p["game_id"] for p in L.pairs(mixed, 1.0, 2.0, same_book=False)] == ["a+b"])
    check("a pair scores like any bet", L.score(L.pairs(legs, 1.25, 1.7))["n"] == 2)

    print("== every book's price")
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    import lab_books as B
    import lab_math as M
    bk = lambda title, mk, outs: {"title": title, "markets": [{"key": mk, "outcomes": outs}]}
    o = lambda name, price, point=None: {"name": name, "price": price, **({"point": point} if point is not None else {})}
    g = {"home_team": "H", "away_team": "A", "_sport": "mlb", "bookmakers": [
        bk("Pinnacle", "spreads", [o("H", -150, 1.5), o("A", 130, -1.5)]),
        bk("BookA", "spreads", [o("H", -140, 1.5), o("A", 120, -1.5)]),
        bk("BookB", "spreads", [o("H", -110, 2.5), o("A", -110, -2.5)]),
        bk("Matchbook", "spreads", [o("H", -145, 1.5), o("A", 140, -1.5)])]}
    got = {x[1]: x for x in B.offers(g)}
    fair = (150 / 250) / (150 / 250 + 100 / 230)
    check("the sharp chance is its price with the margin removed", abs(got["home"][4] - fair) < 1e-9 and
          abs(got["home"][4] + got["away"][4] - 1) < 1e-9, str(got["home"][4]))
    check("only books quoting the same number are compared", set(got["home"][6]) == {"BookA", "Matchbook"}, str(got["home"][6]))
    check("exchanges are kept apart from ordinary books", len(got["home"][7]) == 1 and len(got["home"][8]) == 1)
    check("a book's price is read as decimal", abs(got["home"][6]["BookA"] - (1 + 100 / 140)) < 1e-3 and got["home"][2] == 1.5)
    check("a game the sharp book does not quote gives nothing", B.offers(dict(g, bookmakers=g["bookmakers"][1:])) == [])
    check("results against the line: 6 wins where 5 were expected is +0.63 sd",
          abs(M.zscore(6, [0.5] * 10) - 1 / (10 * 0.25) ** 0.5) < 1e-9)
    sc = M.bets_score([(2.0, 1, 0.5), (2.0, 0, 0.5), (3.0, 1, 0.3)])
    check("bets are scored on price and result, expectation on the sharp chance",
          abs(sc["net"] - 2.0) < 1e-9 and abs(sc["expected"] - (0 + 0 - 0.1) / 3 * 100) < 1e-9 and sc["wins"] == 2, str(sc))

    two = M.bets_score([(2.0, 1, 0.5, "m"), (2.0, 0, 0.5, "m")])
    check("both sides of one market at fair even money cannot win or lose: no luck in it", abs(two["sd"]) < 1e-9 and two["net"] == 0.0, str(two))
    apart = M.bets_score([(2.0, 1, 0.5, "m1"), (2.0, 0, 0.5, "m2")])
    check("the same two bets in different games carry luck", abs(apart["sd"] - 2 ** 0.5) < 1e-9, str(apart))

    print("== walk-forward")
    import lab_walk as WF
    wrows = [{"day": f"2025-{m:02d}-{d:02d}", "id": (m, d)} for m in range(1, 10) for d in (3, 17)]
    seen = []
    res = WF.walk(wrows, lambda past, month: seen.append((max(r["day"] for r in past), min(r["day"] for r in month),
                                                          len(past), len(month))) or list(month), warmup=6)
    check("no bets in the first six months, one decision a month after", sorted(res) == ["2025-07", "2025-08", "2025-09"], str(sorted(res)))
    check("every decision sees only games dated before its month", all(a < b for a, b, _, _ in seen), str(seen))
    check("the history grows by exactly the month just played", [n for _, _, n, _ in seen] == [12, 14, 16] and
          all(k == 2 for _, _, _, k in seen), str(seen))
    mk = lambda day, w, gid: {"day": day, "w": w, "fair": 0.5, "books": {"GTbets": 2.1}, "game_id": gid, "market": "h2h"}
    hist_bad = [mk(f"2025-{1 + i % 6:02d}-10", 0, f"a{i}") for i in range(120)]
    hist_good = [mk(f"2025-{1 + i % 6:02d}-10", 1 if i % 4 else 0, f"b{i}") for i in range(120)]
    month = [mk("2025-07-05", 1, "c1")]
    gated = WF.rule_month(lambda r: True, 1.0)
    check("a rule with a losing record so far is not bet", gated(hist_bad, month) == [])
    check("the same rule with a winning record so far is bet", len(gated(hist_good, month)) == 1)
    check("a rule with too little history is not bet", gated(hist_good[:50], month) == [])
    check("ungated, the rule is bet whatever its record", len(WF.rule_month(lambda r: True, None)(hist_bad, month)) == 1)

    print("== a filter for every sport and market")
    import numpy as np
    import lab_cells as C
    def crow(gid, day, side, dec, edge, pl, form="neutral"):
        return {"game_id": gid, "day": day, "sport": "nhl", "market": "h2h", "side": side, "point": None, "dec": dec, "fair": 0.5,
                "edge_pp": edge, "is_fav": dec < 2, "form": form, "lead_h": 5.0, "pl": pl,
                "reads": {k: "neutral" for k in L.READS}, "cons": None, "ex": None, "weekday": 2}
    crs = []
    for i in range(8):
        day = f"2025-{1 + i:02d}-10"
        crs += [crow(f"g{i}", day, "home", 1.95, -1.0, 0.95), crow(f"g{i}", day, "away", 2.00, -0.5, -1.0)]
    cms = sorted({r["day"][:7] for r in crs})
    cell = C.Cell(crs, cms, C.filters())
    home, every = C.filters().index((C.NAMES.index("home side"),)), 0
    check("a filter bets one offer a game: the best against the sharp line", cell.picks[every].sum() == 8 and
          all(cell.rows[i]["side"] == "away" for i in np.nonzero(cell.picks[every])[0]))
    check("a side filter bets that side", cell.picks[home].sum() == 8 and abs(cell.nets(cell.pl)[home].sum() - 8 * 0.95) < 1e-9)
    check("too few bets: the cell is not bet", C.choose(np.array([10.0, 59.0]), np.array([9.0, 50.0])) is None)
    check("a good return on enough bets is chosen", C.choose(np.array([100.0, 100.0]), np.array([1.0, 20.0])) == 1)
    check("a small return shrinks below the bar", C.choose(np.array([100.0]), np.array([2.0])) is None)
    check("with a default, a cell uses it until something has enough bets",
          C.choose(np.array([10.0, 20.0]), np.array([-5.0, 3.0]), min_bets=40, default=0) == 0)
    plan, cbets = C.walk({"c": cell}, {"c": cell.pl}, min_bets=3)
    check("walk-forward: no bet before month seven, and each month's filter comes from earlier months only",
          [m for m, _ in plan["c"]] == [6, 7] and all(f == home for _, f in plan["c"]) and len(cbets) == 2, str(plan))
    flipped = cell.pl.copy()
    flipped[cell.month >= 6] *= -1                      # later results reversed: earlier choices must not change
    plan2, _ = C.walk({"c": cell}, {"c": flipped}, min_bets=3)
    check("changing a month's results cannot change what was chosen for it", plan2["c"][0] == plan["c"][0])
    start, _ = C.walk({"c": cell}, {"c": cell.pl}, warmup=0, min_bets=3)
    check("scored from the first month, nothing is known yet, so nothing is chosen", start["c"][0] == (0, None), str(start["c"][:2]))
    sim = C.simulate({"c": cell}, np.random.default_rng(1))["c"]
    wins = [sum(1 for i, r in enumerate(cell.rows) if r["game_id"] == f"g{g}" and sim[i] > 0) for g in range(8)]
    check("made-up results: exactly one side of a two-way game wins", wins == [1] * 8, str(wins))
    agent_rows = [r for r in L.load("two_years_wide")][:4000] if os.path.exists(os.path.join(L.LAB_DIR, "two_years_wide.json")) else []
    if agent_rows:
        mine = {id(r) for r in agent_rows if C.FAMILY[0][1](r)}
        ref = L.agent(**dict(L.AGENT_NOW, per_day=None))(agent_rows)
        check("the family's first member is the agent's own rules", all(id(r) in mine for r in ref) and len(ref) > 0)

    print("== picking")
    a, b, c = row(edge=-2.0), row(edge=0.5, side="away"), row(game="g2", edge=-1.0)
    got = L.one_per_game([a, b, c], lambda x: x["edge_pp"])
    check("one bet per game, the best ranked", [x["edge_pp"] for x in got] == [0.5, -1.0], str(got))
    many = [row(game=f"g{i}", edge=float(i)) for i in range(5)]
    check("daily cap keeps the best", sorted(x["edge_pp"] for x in L.one_per_game(many, lambda x: x["edge_pp"], 2)) == [3.0, 4.0])
    r = L.rule(min_dec=1.6, max_dec=2.05, form=("supports",), need={"move": "supports"}, avoid={"rest": "contradicts"})
    offers = [row(game="a", move="supports"), row(game="b", move="supports", rest="contradicts"),
              row(game="c", move="neutral"), row(game="d", dec=2.5, move="supports"), row(game="e", form="neutral", move="supports")]
    check("a rule applies price, form, need and avoid", [x["game_id"] for x in r(offers)] == ["a"], str([x["game_id"] for x in r(offers)]))
    check("net checks counts for minus against", L.net_checks(row(rest="supports", venue="supports", h2h="contradicts", move="neutral")) == 1)

    print("== the date split never leaks")
    rows = [row(game=f"g{i}", day=f"2026-0{m}-15") for i, m in enumerate((1, 2, 3, 4, 5, 6))]
    tr, se, ho = L.split(rows, "2026-02-28", "2026-04-30")
    check("train, select and holdout are in date order and disjoint",
          [len(tr), len(se), len(ho)] == [2, 2, 2] and max(x["day"] for x in tr) < min(x["day"] for x in se)
          and max(x["day"] for x in se) < min(x["day"] for x in ho))

    print("== fitted methods")
    train = [row(game=f"w{i}", sport="nhl", pl=1.0) for i in range(300)] + [row(game=f"l{i}", sport="mlb", pl=-1.0) for i in range(300)]
    seg = L.fit_segments(train)
    check("segments learn which sport paid", L.segment_score(seg, row(sport="nhl")) > 0 > L.segment_score(seg, row(sport="mlb")))
    w = L.fit_logit(train)
    check("the win model moves the sharp probability the right way",
          L.logit_prob(w, row(sport="nhl")) > 0.5 > L.logit_prob(w, row(sport="mlb")), str((L.logit_prob(w, row(sport="nhl")), L.logit_prob(w, row(sport="mlb")))))
    flat = L.fit_logit([row(game=f"x{i}", pl=1.0 if i % 2 else -1.0) for i in range(400)])
    check("and stays at the sharp line when there is nothing to learn", abs(L.logit_prob(flat, row()) - 0.5) < 0.02)

    print("== the agent on dataset rows")
    ok = row(dec=1.9, edge=-0.5, market="totals", side="over")
    ok["fair"] = 0.52
    picked = L.handicapper([ok, dict(ok, game_id="g2", dec=2.6), dict(ok, game_id="g3", form="contradicts")])
    check("takes the in-band, form-backed bet only", [x["game_id"] for x in picked] == ["g1"], str([x["game_id"] for x in picked]))

    print("== the adjustable agent matches the real one at today's settings")
    import random
    rnd = random.Random(3)
    verd = ("supports", "contradicts", "neutral", "unknown")
    offers = []
    for i in range(600):
        r = row(game=f"g{i // 2}", day=f"2026-01-{1 + i % 9:02d}", dec=round(rnd.uniform(1.3, 2.6), 2), edge=round(rnd.uniform(-4, 1.5), 2),
                form=rnd.choice(verd[:3]), market=rnd.choice(("h2h", "spreads", "totals")), side=rnd.choice(("home", "away")),
                **{k: rnd.choice(verd) for k in L.READS})
        r["fair"] = round(rnd.uniform(0.35, 0.7), 3)
        offers.append(r)
    key = lambda xs: sorted((x["game_id"], x["market"], x["side"], x["dec"]) for x in xs)
    real, adj = L.handicapper(offers), L.agent(**L.AGENT_NOW)(offers)
    check("same picks as calc.handicapper", len(real) > 20 and key(real) == key(adj), f"{len(real)} vs {len(adj)}")
    check("a wider price range takes more", len(L.agent(price_min=1.3, price_max=2.6)(offers)) > len(adj))
    check("dropping the form rule takes more", len(L.agent(form=None)(offers)) > len(adj))

    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
