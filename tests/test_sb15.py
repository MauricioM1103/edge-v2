"""Fifteen-approach walk-forward (backtest/sb15.py): the limits, the bankroll, the scores, and above all
that no choice can see a result from its own month or later. No network."""
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import sb15 as S  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def picks(rows):
    """rows: (key, gm, day, month, dec, plu, rank, stake, p)"""
    return S.Picks(*zip(*rows))


def near(a, b, tol=1e-9):
    return abs(a - b) < tol


def synthetic(seed=3, months=10, games=120, flip_from=None):
    """Made-up offers and all-books rows with every field the approaches read. With `flip_from` (a month
    index) every result from that month on is reversed: nothing decided before it may change."""
    rnd = random.Random(seed)
    two, books = [], []
    for m in range(months):
        ym = f"{2030 + m // 12}-{m % 12 + 1:02d}"
        for g in range(games):
            day = f"{ym}-{rnd.randint(1, 28):02d}"
            gid = f"g{m}-{g}"
            sport = rnd.choice(("nhl", "nba", "mlb"))
            for market, sides in (("h2h", ("home", "away")), ("totals", ("over", "under"))):
                p = rnd.uniform(0.3, 0.7)
                won_first = rnd.random() < p
                moved = rnd.random() < 0.5
                mv = rnd.uniform(-4, 4)
                for k, side in enumerate(sides):
                    fair = p if k == 0 else 1 - p
                    won = won_first if k == 0 else not won_first
                    if flip_from is not None and m >= flip_from:
                        won = not won
                    dec = round(1 / fair * rnd.uniform(0.93, 1.03), 4)
                    dec = min(max(dec, 1.3), 4.9)
                    point = None if market == "h2h" else 5.5
                    bk = {"BetOnline.ag": dec, "GTbets": round(dec * rnd.uniform(0.95, 1.0), 4), "1xBet": round(dec * rnd.uniform(0.94, 1.08), 4),
                          "Coolbet": round(dec * rnd.uniform(0.94, 1.02), 4), "Tipico": round(dec * rnd.uniform(0.93, 1.0), 4),
                          "Matchbook": round(dec * 1.01, 4)}
                    move = {"move_pp": round(mv if k == 0 else -mv, 2), "move_pt": 0.0, "prev_h": 24.0} if moved else \
                           {"move_pp": None, "move_pt": None, "prev_h": None}
                    cons, ex = round(fair + rnd.uniform(-0.02, 0.02), 5), round(fair + rnd.uniform(-0.02, 0.02), 5)
                    two.append({"game_id": gid, "sport": sport, "market": market, "side": side, "point": point, "home_team": "H", "away_team": "A",
                                "day": day, "lead_h": 4.0, "fair": round(fair, 5), "dec": dec, "book": "BetOnline.ag",
                                "edge_pp": round((fair - 1 / dec) * 100, 3), "is_fav": fair > 0.5 if market == "h2h" else None,
                                "form": rnd.choice(("supports", "neutral", "contradicts")), "reads": {k2: "neutral" for k2 in S.L.READS},
                                "pl": round(dec - 1, 4) if won else -1.0, "score": "1-0", **move})
                    books.append({"game_id": gid, "sport": sport, "market": market, "side": side, "point": point, "day": day, "lead_h": 4.0,
                                  "fair": round(fair, 5), "pin": round(1 / fair * 0.975, 4), "books": bk, "cons": cons, "n_cons": 4, "ex": ex,
                                  "w": 1 if won else 0, "home": side == "home", "weekday": 2, **move})
    return two, books


def same_bets(a, b, upto=None):
    """Same bets and stakes (results aside), optionally only before month index `upto`."""
    sa = slice(None) if upto is None else a.month < upto
    sb = slice(None) if upto is None else b.month < upto
    return (len(a.key[sa]) == len(b.key[sb]) and bool(np.array_equal(a.key[sa], b.key[sb]))
            and bool(np.array_equal(a.gm[sa], b.gm[sb])) and bool(np.allclose(a.stake[sa], b.stake[sb])))


if __name__ == "__main__":
    print("== one bet per game and market, 5 units a bet, 25 a day")
    P = picks([(1, 10, "2030-07-01", 6, 2.0, 1.0, 0.5, 1.0, np.nan), (2, 10, "2030-07-01", 6, 2.1, -1.0, 0.9, 1.0, np.nan),
               (3, 11, "2030-07-01", 6, 1.9, 0.0, 0.1, 9.0, np.nan)])
    b = S.settle(P)
    check("two sides of one game and market: only the better-ranked is bet", sorted(b.key.tolist()) == [2, 3], str(b.key.tolist()))
    check("a 9-unit stake is cut to 5", near(float(b.stake[b.key == 3][0]), 5.0))
    check("a push returns the stake (no profit, no loss)", near(float(b.pnl[b.key == 3][0]), 0.0))
    check("a lost bet costs its stake", near(float(b.pnl[b.key == 2][0]), -1.0))
    many = picks([(i, 100 + i, "2030-07-02", 6, 2.0, 1.0, 100 - i, 4.0, np.nan) for i in range(10)])
    b = S.settle(many)
    check("a day stops at 25 units: six at 4, the seventh gets the last 1", len(b) == 7 and near(b.stake.sum(), 25.0) and near(b.stake[-1], 1.0),
          str(b.stake.tolist()))
    check("the day's units go to the best-ranked bets", b.key.tolist() == list(range(7)), str(b.key.tolist()))
    check("the control skips every limit", near(S.settle(many, raw=True).stake.sum(), 40.0) and len(S.settle(P, raw=True)) == 3)
    two_days = picks([(i, 200 + i, f"2030-07-{3 + i // 30:02d}", 6, 2.0, 1.0, 1.0, 1.0, np.nan) for i in range(60)])
    check("the daily limit starts again the next day", near(S.settle(two_days).stake.sum(), 50.0))
    check("no picks, no bets", len(S.settle(S.Picks.empty())) == 0)

    print("== quarter-Kelly and the bankroll")
    check("Kelly share: 55% at 2.00 is 10% of bankroll", near(float(S.kelly_fraction(0.55, 2.0)), 0.10))
    check("no edge, no stake", float(S.kelly_fraction(0.50, 2.0)) == 0.0 and float(S.kelly_fraction(0.40, 2.0)) == 0.0)
    K = picks([(1, 1, "2030-07-01", 6, 2.0, 1.0, 1.0, 1.0, 0.55), (2, 2, "2030-07-02", 6, 2.0, -1.0, 1.0, 1.0, 0.55),
               (3, 3, "2030-07-03", 6, 2.0, 1.0, 1.0, 1.0, 0.50), (4, 4, "2030-07-03", 6, 2.0, 1.0, 1.0, 1.0, 0.90)])
    b = S.settle(K, kelly=True)
    check("first stake is a quarter of 10% of 100 units = 2.5", near(float(b.stake[0]), 2.5), str(b.stake.tolist()))
    check("the next day's stake uses the bankroll after the win (102.5)", near(float(b.stake[1]), 0.25 * 0.10 * 102.5), str(b.stake.tolist()))
    check("a bet with no edge gets nothing and is not counted", 3 not in b.key.tolist())
    check("a huge Kelly stake is still cut to 5 units", near(float(b.stake[b.key == 4][0]), 5.0))
    W = picks([(1, 1, "2030-01-01", 0, 2.0, 1.0, 1.0, 1.0, 0.55), (2, 2, "2030-07-02", 6, 2.0, -1.0, 1.0, 1.0, 0.55)])
    check("results in the history-only months do not move the bankroll", near(float(S.settle(W, kelly=True).stake[1]), 2.5))
    check("bankroll is $1,500 at $15 a unit", S.BANK_UNITS == 100.0)

    print("== scores")
    M = picks([(1, 1, "2030-07-01", 6, 2.0, 1.0, 1.0, 2.0, np.nan), (2, 2, "2030-07-02", 6, 3.0, -1.0, 1.0, 1.0, np.nan),
               (3, 3, "2030-07-03", 6, 2.0, -1.0, 1.0, 3.0, np.nan), (4, 4, "2030-08-01", 7, 1.5, 0.5, 1.0, 4.0, np.nan),
               (5, 5, "2030-08-02", 7, 2.0, 0.0, 1.0, 1.0, np.nan), (9, 9, "2030-02-01", 1, 2.0, 1.0, 1.0, 5.0, np.nan)])
    s = S.metrics(S.settle(M), n_months=9, boot=200)
    check("only the test months are scored", s["bets"] == 5 and s["test_months"] == 3, str(s["bets"]))
    check("net units use the stakes: +2 -1 -3 +2 +0 = 0", near(s["net"], 0.0), str(s["net"]))
    check("flat net is the same bets at one unit: +1 -1 -1 +0.5 +0 = -0.5", near(s["flat_net"], -0.5), str(s["flat_net"]))
    check("return is net over units staked", near(s["staked"], 11.0) and near(s["roi"], 0.0))
    check("win rate leaves pushes out: 2 of 4", near(s["win_rate"], 50.0) and s["pushes"] == 1)
    check("average odds", near(s["avg_odds"], (2 + 3 + 2 + 1.5 + 2) / 5))
    check("deepest fall: from +2 down to -2 is 4 units", near(s["max_drawdown"], 4.0), str(s["max_drawdown"]))
    check("months up: August only, of three; two had bets", s["months_up"] == 1 and s["months_bet"] == 2, str(s["monthly"]))
    mo = np.array([-2.0, 2.0, 0.0])
    check("monthly t-stat is mean over standard error, empty months counted as zero",
          near(s["t_monthly"], mo.mean() / (mo.std(ddof=1) / np.sqrt(3))) and s["monthly"] == [-2.0, 2.0, 0.0])
    check("bankroll in dollars: lowest point 2 units under the start", near(s["end_bankroll_usd"], 1500.0) and near(s["low_bankroll_usd"], 1470.0))
    check("luck range brackets are ordered and include plausible values", s["boot_p05"] <= s["boot_p95"] and s["boot_p05"] <= 2.0)
    bust = picks([(i, i, f"2030-07-{1 + i // 25:02d}", 6, 2.0, -1.0, 1.0, 1.0, np.nan) for i in range(125)])
    check("losing the whole 100 units is flagged", S.metrics(S.settle(bust), 7, boot=50)["bust"] is True)
    check("an approach with no bets scores zero, not an error", S.metrics(S.settle(S.Picks.empty()), 9)["bets"] == 0)

    print("== thresholds are chosen from earlier months only")
    n = 400
    rng = np.random.default_rng(5)
    month = np.repeat(np.arange(8), n // 8)
    gm = np.arange(n)
    sig = rng.uniform(0, 0.1, n)
    plu = np.where(sig >= 0.05, 1.0, -1.0)                    # high signals win, low ones lose
    keep, chosen = S.walk_threshold(sig, month, gm, plu, (0.0, 0.05), 0.0, 8, k=10, min_past=10)
    check("with no history the default is used", chosen[0] == 0.0)
    check("once the past shows the higher bar pays, it is used", chosen[3] == 0.05 and chosen[7] == 0.05, str(chosen))
    plu2 = plu.copy()
    plu2[month >= 2] *= -1
    keep2, chosen2 = S.walk_threshold(sig, month, gm, plu2, (0.0, 0.05), 0.0, 8, k=10, min_past=10)
    check("changing results from month 2 on changes nothing chosen for months 0-2",
          all(chosen[m] == chosen2[m] for m in range(3)) and bool(np.array_equal(keep[month <= 2], keep2[month <= 2])))
    check("...and does change what is chosen afterwards (the test can tell)", chosen2[7] != chosen[7], str(chosen2))
    g2 = np.repeat(np.arange(n // 2), 2)
    k3, _ = S.walk_threshold(sig, month, g2, plu, (0.0,), 0.0, 8)
    check("one entry per game and market: the stronger signal", int(k3.sum()) == n // 2 and all(
        sig[i] >= sig[i ^ 1] for i in np.nonzero(k3)[0]))
    check("best-in-group keeps the earlier entry on a tie", S.first_in_group(np.array([1, 1, 2]), np.array([3.0, 3.0, 1.0])).tolist() == [True, False, True])

    print("== no look-ahead, end to end (made-up data; results reversed in the last two months)")
    LAST = 8
    (t1, b1), (t2, b2) = synthetic(), synthetic(flip_from=LAST)
    A = S.Data(two=t1, wide=t1, books=b1, v1=[], load_v1=False)
    Bf = S.Data(two=t2, wide=t2, books=b2, v1=[], load_v1=False)
    check("the made-up data differ only in results", [r["dec"] for r in A.T] == [r["dec"] for r in Bf.T] and
          [r["pl"] for r in A.T] != [r["pl"] for r in Bf.T])
    runs = {"3 beats the sharp line": lambda D: S.a3_beats_sharp(D), "5 consensus": lambda D: S.a5_consensus(D)[0],
            "6 exchange agrees": lambda D: S.a6_exchange(D)[0], "7 follow the move": S.a7_follow_move, "8 fade the move": S.a8_fade_move,
            "9 lagging book": lambda D: S.a9_lagging_book(D)[0], "10 logistic model": lambda D: S.a10_logit(D)[0],
            "13a favourites": S.a13_favourites, "13b parlays": S.a13_parlays, "2 the agent": S.a2_agent}
    if S.a11_trees(A)[0] is not None:
        runs["11 tree model"] = lambda D: S.a11_trees(D)[0]
    settled_a, settled_b = {}, {}
    for name, fn in runs.items():
        a, b = S.settle(fn(A)), S.settle(fn(Bf))
        settled_a[name], settled_b[name] = a, b
        ok_before = same_bets(a, b, upto=LAST)
        # what is bet in month LAST itself was chosen before its results existed, so it must match too
        ok_month = same_bets(a, b, upto=LAST + 1)
        check(f"{name}: bets before the change are identical, and so are the first changed month's ({int((a.month < LAST).sum())} bets)",
              ok_before and ok_month and len(a) > 0)
    ka, kb = S.settle(S.a3_beats_sharp(A), kelly=True), S.settle(S.a3_beats_sharp(Bf), kelly=True)
    check("4 quarter-Kelly: stakes before the change are identical", same_bets(ka, kb, upto=LAST) and len(ka) > 0)
    check("4 quarter-Kelly: stakes after it differ (the bankroll moved differently)",
          not np.allclose(ka.stake[ka.month > LAST][:50], kb.stake[kb.month > LAST][:50]))
    ea, la = S.a15_ensemble(A, settled_a)
    eb, lb = S.a15_ensemble(Bf, settled_b)
    check("15 ensemble: leaders up to the first changed month are identical", all(la[m] == lb[m] for m in A.months[1:LAST + 1]))
    check("15 ensemble: its bets up to the first changed month are identical", same_bets(S.settle(ea), S.settle(eb), upto=LAST + 1))
    mv, _ = S.move_signal(A)
    fd, _ = S.move_signal(A, fade=True)
    check("follow and fade never pick the same offer, and only offers with a known move", not (mv & fd).any() and
          bool(np.isfinite(A.t["move_pp"][mv | fd]).all()) and mv.any() and fd.any())
    check("favourites are priced 1.25 to 1.60", bool(((S.a13_favourites(A).dec >= 1.25) & (S.a13_favourites(A).dec <= 1.60)).all()))
    pr = S.a13_parlays(A)
    check("a two-leg parlay of such favourites is priced between 1.56 and 2.56", len(pr) > 0 and bool(((pr.dec >= 1.55) & (pr.dec <= 2.57)).all()))
    b3 = S.settle(S.a3_beats_sharp(A))
    check("approach 3 only bets prices at or above the sharp no-vig price, inside 1.25-5.00", bool(((b3.p * b3.dec >= 1 - 1e-9) & (b3.dec >= 1.25) & (b3.dec <= 5.0)).all()))
    check("...and never more than one bet a game and market", len(set(b3.gm.tolist())) == len(b3))
    check("exchange prices are never the bet price", bool((A.b["best_all"] < np.array([r["books"]["Matchbook"] for r in A.B])).any()))

    print("== the ensemble")
    def bets_of(rows):
        b = picks(rows)
        b.pnl = b.stake * b.plu
        return b
    hist = [(100 + i, 100 + i, "2030-01-05", 0, 2.0, 1.0, 1.0, 1.0, np.nan) for i in range(40)]
    lose = [(300 + i, 300 + i, "2030-01-05", 0, 2.0, -1.0, 1.0, 1.0, np.nan) for i in range(40)]
    X = bets_of(hist + [(1, 1, "2030-02-03", 1, 2.10, 1.10, 1.0, 1.0, np.nan), (2, 2, "2030-02-03", 1, 2.0, -1.0, 1.0, 1.0, np.nan)])
    Y = bets_of(hist + [(1, 1, "2030-02-03", 1, 2.00, 1.00, 1.0, 1.0, np.nan), (3, 3, "2030-02-03", 1, 2.0, 1.0, 1.0, 1.0, np.nan)])
    Z = bets_of(hist + [(1, 1, "2030-02-03", 1, 2.05, 1.05, 1.0, 1.0, np.nan), (2, 2, "2030-02-03", 1, 1.9, -1.0, 1.0, 1.0, np.nan)])
    Lz = bets_of(lose + [(3, 3, "2030-02-03", 1, 2.0, 1.0, 1.0, 1.0, np.nan)])

    class Dm:
        months = ["2030-01", "2030-02"]
    e, lead = S.a15_ensemble(Dm, {"x": X, "y": Y, "z": Z, "loser": Lz})
    check("leaders are the approaches with a winning record before the month", sorted(lead["2030-02"]) == ["x", "y", "z"], str(lead))
    check("a bet needs two leaders on the same side: bets 1 and 2, not 3", sorted(e.key.tolist()) == [1, 2], str(e.key.tolist()))
    check("three agreeing stake 1.5 units, two stake 1", near(float(e.stake[e.key == 1][0]), 1.5) and near(float(e.stake[e.key == 2][0]), 1.0))
    check("priced at the lowest price the agreeing approaches quoted", near(float(e.dec[e.key == 1][0]), 2.0) and near(float(e.plu[e.key == 1][0]), 1.0)
          and near(float(e.dec[e.key == 2][0]), 1.9) and near(float(e.plu[e.key == 2][0]), -1.0))
    e2, lead2 = S.a15_ensemble(Dm, {"x": X, "loser": Lz})
    check("with fewer than two leaders nothing is bet", len(e2) == 0 and lead2["2030-02"] == ["x"])

    print("== version-1 carry-over")
    v1 = ([{"day": f"2030-01-{1 + i:02d}", "sport": "nhl", "cat": "Total", "side": "under", "pl": 0.9 if i % 2 == 0 else -1.0 + 0.3} for i in range(16)]
          + [{"day": f"2030-01-{1 + i:02d}", "sport": "nhl", "cat": "Total", "side": "over", "pl": 1.0 if i < 8 else -1.0} for i in range(16)]
          + [{"day": f"2030-01-{1 + i:02d}", "sport": "nhl", "cat": "TeamTotal", "side": "over", "pl": 1.0} for i in range(20)]
          + [{"day": "2030-01-05", "sport": "nba", "cat": "ML", "side": "team", "pl": 1.0} for i in range(14)])
    seg = S.v1_segments(v1)
    check("a segment needs 15 picks, a profit, and a profit in each half", list(seg) == [("nhl", "totals", "under")], str(list(seg)))
    check("markets the two-year data does not have (team totals) are not carried over", not any(k[1] not in ("h2h", "spreads", "totals") for k in seg))
    check("only picks logged before the month count", S.v1_segments(v1, before="2030-01") == {} and S.v1_segments(v1, before="2030-02") == seg)

    print("== bookmakers quoting a different bet")
    rows = []
    for i in range(120):
        for side, fair, odd, fine in (("over", 0.5, 2.10, 1.90), ("under", 0.5, 1.80, 1.90)):
            rows.append({"sport": "nhl", "market": "totals", "side": side, "fair": fair, "books": {"OddBook": odd, "FineBook": fine, "Betfair": odd}})
    gaps = S.side_gaps(rows)
    check("a book 5% over the sharp line on one side and 10% under on the other is flagged; an even margin is not; exchanges are skipped",
          [g["book"] for g in gaps] == ["OddBook"], str(gaps))
    check("too few quotes: nothing is flagged", S.side_gaps(rows[:100]) == [])

    print("== the real datasets (skipped when they are not on this machine)")
    if all(os.path.exists(os.path.join(S.L.LAB_DIR, f"{n}.json")) for n in ("two_years", "two_years_wide", "books")):
        D = S.Data()
        check("25 months, the first six history only, 19 test months from 2025-06",
              len(D.months) == 25 and D.months[S.WARMUP] == "2025-06", f"{len(D.months)} months, test from {D.months[S.WARMUP]}")
        san = S.sanity(D)
        for name, v in san.items():
            check(f"earlier result reproduced: {name}", v["n"] == v["expected_n"] and abs(v["net"] - v["expected_net"]) < 0.06,
                  f"{v['n']} bets {v['net']:+.2f}u (earlier {v['expected_n']} / {v['expected_net']:+.1f}u)")
        ctl = S.metrics(S.settle(S.a1_every_offer(D), raw=True), len(D.months), boot=50)
        whole = S.settle(S.a1_every_offer(D), raw=True)
        check("the control over every month is every offer", len(whole) == len(D.T) and abs(float(whole.pnl.sum()) + 766.46) < 0.01)
        check("the control loses in the test months too", ctl["net"] < -500 and ctl["bets"] == int((D.t["month"] >= S.WARMUP).sum()), f"{ctl['net']:+.1f}u")
        mixed = D.b["mixed"]
        check("hockey totals are the only rows marked as mixed", all((r["sport"], r["market"]) == ("nhl", "totals") for r, x in zip(D.B, mixed) if x)
              and int(mixed.sum()) > 500)
        ok = True
        for i in np.nonzero(mixed)[0][:400]:
            us = [d for bk, d in D.B[i]["books"].items() if bk in S.US_BOOKS]
            ok &= (not us and np.isnan(D.b["best_all"][i])) or (bool(us) and near(D.b["best_all"][i], max(us)))
        check("for hockey totals the best price comes from US-facing books only", bool(ok))
        flagged = {(g["sport"], g["market"]) for g in S.side_gaps(D.B)}
        check("the price check flags hockey totals and nothing else", flagged == {("nhl", "totals")}, str(flagged))
        ag = S.settle(S.a2_agent(D))
        days = np.unique(ag.day, return_counts=True)[1]
        check("the agent: at most eight a day, stakes 0.5 to 1.5 units, prices 1.60 to 2.05",
              int(days.max()) <= 8 and float(ag.stake.min()) >= 0.5 and float(ag.stake.max()) <= 1.5 and float(ag.dec.min()) >= 1.6 and float(ag.dec.max()) <= 2.05)
        v14, _ = S.a14_v1(D, strict=True)
        first = min((r["day"][:7] for r in D.v1), default="9999-99")
        check("version-1 carry-over (strict) never bets a month that is not after the first logged month",
              all(D.months[m] > first for m in v14.month.tolist()), f"first v1 month {first}, {len(v14)} picks")
    else:
        print("  (lab datasets not found: skipped)")

    print(f"\n{'ALL PASSED' if not FAILS else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
