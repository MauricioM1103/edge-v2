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
