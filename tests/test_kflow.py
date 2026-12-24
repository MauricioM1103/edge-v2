"""Offline checks for the Kalshi sharp-money backtests. Run: python tests/test_kflow.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    PASS, FAIL = PASS + bool(ok), FAIL + (not ok)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail and not ok else ""))


def trade(sec, count="1.00", yes="0.5000", side="yes", block=False):
    return {"created_time": f"2026-01-02T03:04:{sec:09.6f}Z", "count_fp": count, "yes_price_dollars": yes, "taker_side": side, "is_block_trade": block}


def test_download():
    print("== download")
    from backtest import kflow_data as K
    t = K.unpack_trades(K.pack_trades([trade(5.25, "171.15", "0.0150", "no", True), trade(1)]))
    check("trades keep part contracts, part cents, side and block flag, oldest first",
          t.shape == (2, 5) and t[1].tolist()[1:] == [150, 17115, 0, 1] and t[1][0] - t[0][0] == 4250, str(t.tolist()))
    check("no trades is a saved, empty tape", K.unpack_trades(K.pack_trades([])).shape == (0, 5))
    h = 3600
    check("a normal game keeps its start", K.start_ok("nba", 0, 2.6 * h))
    check("a start too close to the end is refused: its trades could be in-play", not K.start_ok("nba", 0, 1.2 * h))
    check("tennis only needs to be open well past a bet made an hour early", K.start_ok("atp", 0, 0.1 * h) and not K.start_ok("atp", 0, -0.5 * h))

    db = K.connect(":memory:")
    m = {"ticker": "KXNBAGAME-X-A", "event": "KXNBAGAME-X", "league": "nba", "start": 1000000, "close": 1010000, "value": 1.0, "volume": 5.0}
    K.save_markets(db, [m])
    calls = []

    def pages(path, **q):
        calls.append(path)
        return {"trades": [trade(1)], "cursor": "more"} if not q.get("cursor") else None
    check("a download cut off half way saves nothing", not K.fetch_tape(db, m, pages) and K.todo(db, "tape") == [m["ticker"]])

    def good(path, **q):
        calls.append(path)
        return {"trades": [trade(1)], "cursor": ""}
    K.fetch_tape(db, m, good)
    check("once saved, it is not asked for again", K.todo(db, "tape") == [] and len(calls) == 3, str(calls))


def tape(rows):
    """[(seconds before start, dollars per contract, contracts, bought Yes)] -> packed-style array, start at t=0."""
    import numpy as np
    return np.array(sorted([(int(-a * 1000), round(p * 1e4), round(c * 100), y, b[0] if b else 0) for a, p, c, y, *b in rows]), dtype=np.int64).reshape(-1, 5)


def test_signals():
    print("== signals at bet time")
    import numpy as np
    from backtest import kflow as F
    o = F.merge_orders(tape([(5000.00, .5, 10, 1), (4999.98, .5, 10, 1), (4999.96, .6, 10, 1), (4990, .5, 10, 1)]))
    check("three fills in 40 ms are one order", len(o) == 2 and abs(o[0][F.CON] - 30) < 1e-9 and abs(o[0][F.USD] - 16) < 1e-9, str(o.tolist()))
    o = F.merge_orders(tape([(5000.00, .5, 10, 1), (4999.99, .5, 10, 0)]))
    check("opposite sides are never merged", len(o) == 2)
    a, b = tape([(5000, .6, 10, 1)]), tape([(4000, .4, 10, 0), (3000, .4, 10, 1), (2000, .4, 9, 1, 1)])
    o = F.contest_orders(a, b)
    check("a No bought on team B is money for team A", o[:, F.A].tolist() == [1, 1, 0] and abs(o[1][F.USD] - 6) < 1e-9 and abs(o[1][F.PX] - .6) < 1e-9, str(o.tolist()))
    check("block trades are left out", len(o) == 3)
    home = tape([(9 * 3600, .50, 10, 1), (3000, .54, 100, 1)])
    away = tape([(9 * 3600, .20, 10, 1), (4000, .20, 300, 1), (2000, .18, 10, 1)])
    s = F.signals(F.contest_orders(home, away, separate=True), -600.0, 0, {})
    check("soccer: buying the away team is money against the home team", abs(s["money"] - 59 / (59 + 2 + 60 + 1.8)) < 1e-9 and s["bets"] == .4, str(s))
    check("soccer: a price move is read inside each team's own market", abs(s["move"] - .03) < 1e-9, str(s["move"]))
    rows = [(5000 + i * 60, .5, 20, 0) for i in range(9)] + [(5000, .5, 1800, 1)]
    s = F.signals(F.merge_orders(tape(rows)), -600.0, 0, {})
    check("one $900 bet against nine $10 bets: 91% of the money, 10% of the bets", abs(s["money"] - 900 / 990) < 1e-9 and abs(s["bets"] - .1) < 1e-9, str(s))
    s2 = F.signals(F.merge_orders(tape(rows + [(600, .5, 9999, 0), (10, .5, 9999, 0)])), -600.0, 0, {})
    check("a trade at the bet time or later does not count", s2["money"] == s["money"] and s2["n"] == 10)
    q = [[-660, .5, .52], [-600, .51, .53], [-540, .9, .95]]
    check("the price paid is the last quote at or before the bet", F.quote_at(q, -600) == (.51, .53))
    check("no quote, a one-sided quote or a crossed quote means no bet",
          F.quote_at([], -600) is None and F.quote_at([[-600, None, .5]], -600) is None and F.quote_at([[-600, .6, .5]], -600) is None and F.quote_at([[-3000, .5, .51]], -600) is None)
    check("baseball's half fee applies on its own dates only", F.fee_rate("mlb", F.K.ts("2026-09-01T00:00:00Z")) == .035 and F.fee_rate("mlb", F.K.ts("2026-05-01T00:00:00Z")) == .07 and F.fee_rate("nba", F.K.ts("2026-09-01T00:00:00Z")) == .07)
    check("large orders need 200 earlier orders", F.large_cut(np.zeros(F.BINS), .02) is None)
    h = np.zeros(F.BINS); h[F.bin_of(np.array([10.0]))] = 980; h[F.bin_of(np.array([5000.0]))] = 20
    check("the top 2% cut sits between the crowd and the large orders", 10 < F.large_cut(h, .02) <= 5000)


def test_contests():
    print("== which markets make a game")
    from backtest import kflow_data as K
    from tools import kflow_run as R
    db = K.connect(":memory:")
    for lg, ev, teams in (("epl", "KXEPLGAME-1", "ARS LFC TIE"), ("atp", "KXATPMATCH-1", "MIC TIE")):
        for t in teams.split():
            K.save_markets(db, [{"ticker": f"{ev}-{t}", "event": ev, "league": lg, "start": 0, "close": 1, "value": 0, "volume": 0}])
            db.execute("insert into tape values(?,?)", (f"{ev}-{t}", b""))
            db.execute("insert into quote values(?,?)", (f"{ev}-{t}", b""))
    got = {c[1]: [t.rsplit("-", 1)[1] for t in c[3:]] for c in R.contests(db)[0]}
    check("soccer drops the draw; a tennis player coded TIE stays", got == {"epl": ["ARS", "LFC"], "atp": ["MIC", "TIE"]}, str(got))


def world(n=9000, seed=1, edge=0.0, bias=0.0, league="nba", start="2025-09-01T00:00:00Z", days=300):
    """Made-up games with random flow. edge: extra win chance for the side test 2 likes. bias: longshots win less than priced."""
    import numpy as np
    from backtest import kflow as F
    r = np.random.default_rng(seed)
    X = F.empty(n)
    X["league"][:] = league
    X["event"] = np.arange(n)
    X["start"] = F.K.ts(start) + np.sort(r.integers(0, days, n)) * 86400.0
    p = r.uniform(.12, .88, n)
    money = np.clip(p + r.normal(0, .15, n), .01, .99)
    bets = np.clip(p + r.normal(0, .15, n), .01, .99)
    for t in F.TIMES:
        for m in F.MIN_ORDER:
            c = X["at"][t, m]
            c["bid"], c["ask"] = p - .005, p + .005
            c["bbid"], c["bask"] = 1 - c["ask"], 1 - c["bid"]
            c["n"][:], c["usd"][:] = 200, 20000
            c["money"], c["cons"], c["bets"], c["ratio"] = money, money, bets, (money / bets) / ((1 - money) / (1 - bets))
    win = p + edge * np.sign(money - bets) * (abs(money - bets) >= .1) + bias * (p - .5)
    X["value"] = (r.uniform(size=n) < np.clip(win, 0, 1)).astype(float)
    X["value_b"] = 1 - X["value"]
    return X


def test_ladder():
    print("== ladder and seal")
    import tempfile
    import numpy as np
    from backtest import kflow as F
    X = world()
    L = F.ladder(X)
    t1 = L["tests"][0]
    check("ten tests are run", len(L["tests"]) == 10)
    check("with no edge a bet loses about the half spread and the fee", -4 < t1["tuning"]["pays"] < 0.5 and abs(t1["tuning"]["predicts"]) < 2, str(t1["tuning"]))
    E = F.ladder(world(edge=.08))
    t2 = E["tests"][1]
    check("a planted 8-point edge is found by the test that looks for it", t2["tuning"]["pays"] > 3 and t2["tuning"]["t"] > 4, str(t2))
    seal = world(4000, seed=5, edge=.08, start="2026-07-02T00:00:00Z", days=150)
    try:
        F.ladder(seal)
        ok = False
    except ValueError:
        ok = True
    check("tuning refuses a sealed game", ok)
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "frozen.json")
        try:
            F.open_seal(seal, f)
            ok = False
        except FileNotFoundError:
            ok = True
        check("the seal stays shut until settings are frozen", ok)
        F.freeze(E, f)
        R = F.open_seal(seal, f)
        check("the planted edge survives on sealed games", R["tests"][1]["verdict"] == "Pays", str(R["tests"][1]))
        try:
            F.open_seal(seal, f)
            ok = False
        except RuntimeError:
            ok = True
        check("the seal opens once", ok)
        g = os.path.join(d, "g.json")
        F.freeze(F.ladder(world(bias=.12)), g)
        R = F.open_seal(world(6000, seed=6, bias=.12, start="2026-07-02T00:00:00Z", days=150), g)
        check("favorites winning more than priced cannot pass for sharp money", all(t["verdict"] not in ("Pays", "Predicts, but not enough to pay") for t in R["tests"][:9]),
              str([(t["n"], t["verdict"], t["sealed"].get("beyond")) for t in R["tests"]]))
    X = world(300, league="epl")
    X["value"][:], X["value_b"][:] = 0, 0
    for c in X["at"].values():
        c["bbid"][:], c["bask"][:], c["money"][:] = .20, .21, .1
    b = F.pick(X, 1, {"x": .55}, dict(F.SHARED))
    check("soccer pays the away team's own price, and a draw loses", len(b["i"]) == 300 and set(b["ask"]) == {.21} and b["won"].max() == 0)
    X = world(300, league="atp")
    b = F.pick(X, 1, {"x": .55}, dict(F.SHARED, before=10))
    check("tennis is always bet an hour early", set(b["before"].tolist()) == {60})
    check("Holm", np.allclose(F.holm([.01, .02, .03], 3), [.03, .04, .04]) and np.allclose(F.holm([.01, None], 10), [.1, 1]))


def test_gap_table():
    print("== money share against bet share")
    import numpy as np
    from backtest import kflow as F
    X = world(4000)
    for c in X["at"].values():
        c["money"][:], c["bets"][:] = .30, .55                       # B holds 70% of the money and 45% of the bets
    X["value"][:], X["value_b"][:] = 0, 1
    g = F.gap_table(X)
    check("six steps, each game in one of them", [(r["lo"], r["hi"]) for r in g] == [(0, 5), (5, 10), (10, 20), (20, 30), (30, 50), (50, 100)] and sum(r["n"] for r in g) == 4000, str(g))
    r = g[3]
    check("the side with more money share than bet share is the one scored", (r["n"], r["money"], r["bets"], r["win"]) == (4000, 70, 45, 100.0), str(r))
    check("price said is below the cost of a bet", r["said"] < r["need"])
    check("an empty step says so", g[0]["n"] == 0 and g[0]["win"] is None, str(g[0]))


if __name__ == "__main__":
    for t in (test_download, test_signals, test_contests, test_ladder, test_gap_table):
        t()
    print(f"\n{PASS} passed, {FAIL} failed")
    sys.exit(1 if FAIL else 0)
