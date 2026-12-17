"""Market-making backtest (backtest/mm.py): fees, fills, the queue rule, settlement, no look-ahead. No network."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import mm as M  # noqa: E402
from backtest import mm_data as D  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def market(n=100, bid=50, ask=52, start_at=90, result=1, buys=None, sells=None, bars=None):
    """A flat market of `n` minutes; game start at minute `start_at`."""
    t0 = 1_800_000_000
    bars = bars or [[t0 + 60 * i, bid, ask, 0.0] for i in range(n)]
    key = lambda i: str(t0 + 60 * i)
    return {"ticker": "T", "series": "S", "result": result, "start": t0 + 60 * start_at, "close": t0 + 60 * n,
            "bars": bars, "buys": {key(i): v for i, v in (buys or {}).items()},
            "sells": {key(i): v for i, v in (sells or {}).items()}}


def sim(m, p, queue=0.0):
    return M.simulate(M.prepare(m), p, queue)


if __name__ == "__main__":
    touch = M.P(model="touch", window="pre_hold")

    print("== fees")
    check("maker fee on 10 at 50c is 4.375c, rounded up to 5", M.fee_cents(M.MAKER, 10, 50) == 5.0)
    check("taker fee on 100 at 50c is 175c", M.fee_cents(M.TAKER, 100, 50) == 175.0)
    check("a whole-cent fee is not rounded further", M.fee_cents(M.TAKER, 400, 50) == 700.0)
    check("no contracts, no fee", M.fee_cents(M.MAKER, 0, 50) == 0.0)

    print("== fills and the queue")
    at = sim(market(sells={70: {"50": 30}}), touch)
    check("strict: a trade AT a joined bid does not fill it", at["bought"] == 0, str(at["bought"]))
    at1 = sim(market(sells={70: {"50": 30}}), touch, queue=1.0)
    check("generous: it fills, up to the order size", at1["bought"] == 10, str(at1["bought"]))
    part = sim(market(sells={70: {"50": 30}}), touch, queue=0.2)
    check("a queue share of 0.2 passes 6 of 30", abs(part["bought"] - 6) < 1e-9, str(part["bought"]))
    thru = sim(market(sells={70: {"49": 4}}), touch)
    check("strict: a trade BELOW the bid fills it at the bid", thru["bought"] == 4 and abs(thru["gross"] - (-4 * 50 + 4 * 100)) < 1e-9, str(thru))
    inside = M.P(model="simple", spread=0.0, skew=0.0, window="pre_hold")   # centre 51: bid 51, ask 51 -> pushed to 52
    imp = sim(market(sells={70: {"51": 7}}), inside)
    check("a bid that improves on the best bid is first in line", imp["bought"] == 7, str(imp["bought"]))
    check("a bid never crosses the ask", sim(market(bid=50, ask=51, sells={70: {"50": 7}}), M.P(model="simple", spread=-0.1, skew=0, window="pre_hold"))["bought"] == 0)

    print("== queue position")
    qd = lambda m: M.simulate(M.prepare(m), touch, depth=40)
    check("40 ahead, 30 trade at the price: nothing reaches us", qd(market(sells={70: {"50": 30}}))["bought"] == 0)
    check("40 ahead, 45 trade: the 5 left over fill us", qd(market(sells={70: {"50": 45}}))["bought"] == 5)
    two = qd(market(sells={70: {"50": 30}, 72: {"50": 16}}))
    check("the place in the queue is kept from minute to minute", two["bought"] == 6, str(two["bought"]))
    check("a trade through the price fills us whatever the queue", qd(market(sells={70: {"49": 3}}))["bought"] == 3)
    moved = market(sells={70: {"50": 30}, 80: {"49": 30}})
    for i in range(75, 100):
        moved["bars"][i][1:3] = [49, 51]
    check("a new price starts at the back again", qd(moved)["bought"] == 0, str(qd(moved)["bought"]))
    check("an improving bid has nobody ahead", M.simulate(M.prepare(market(sells={70: {"51": 7}})), inside, depth=40)["bought"] == 7)

    print("== no look-ahead")
    early = sim(market(sells={M.WARM: {"49": 5}}), touch)
    check("trades in the watched first hour fill nothing", early["bought"] == 0)
    first = sim(market(sells={M.WARM + 1: {"49": 5}}), touch)
    check("the first quote rests in the minute after it is set", first["bought"] == 5)
    late = sim(market(sells={95: {"49": 5}}), touch)
    check("nothing fills after the game has started", late["bought"] == 0)
    drop = market()
    drop["bars"][71][1:3] = [40, 42]           # the price falls in minute 71
    drop["sells"] = {str(drop["bars"][71][0]): {"41": 5}}
    d = sim(drop, touch)
    check("a quote set before a fall is filled at its own price", d["bought"] == 5 and d["gross"] == -5 * 50 + 5 * 100, str(d))

    print("== money")
    both = market(sells={70: {"49": 10}}, buys={72: {"53": 10}})
    r = sim(both, touch)
    check("buy 10 at 50, sell 10 at 52: 20c less two 5c fees", r["gross"] == 20 and r["fees"] == 10 and r["net"] == 10 and r["held"] == 0, str(r))
    lose = sim(market(sells={70: {"49": 10}}, result=0), touch)
    check("held to a losing result: stake and fee lost", lose["net"] == -10 * 50 - 5, str(lose["net"]))
    win = sim(market(sells={70: {"49": 10}}, result=1), touch)
    check("held to a winning result: paid 100 each", win["net"] == 10 * 50 - 5, str(win["net"]))
    flat = sim(market(sells={70: {"49": 10}}, result=0), M.P(model="touch", window="pre_flat"))
    check("closed out at the start instead: sold at the bid, taker fee", flat["net"] == 0 - 5 - M.fee_cents(M.TAKER, 10, 50) and flat["held"] == 10, str(flat))
    short = sim(market(buys={70: {"53": 10}}, result=1), touch)
    check("short Yes into a Yes result loses 100 - price", short["net"] == 10 * 52 - 1000 - 5, str(short["net"]))
    check("a void market is skipped", sim(market(result=None), touch) is None)
    cap = sim(market(sells={i: {"49": 10} for i in range(62, 80)}), M.P(model="touch", window="pre_hold", max_pos=30))
    check("the position cap holds", cap["bought"] == 30, str(cap["bought"]))

    print("== quoting formulas")
    b, a = M.quote(M.P(model="simple", spread=0.02, skew=0.01), 0.50, 2, 1, 600, 0.2, 0.4)
    check("simple: centre moves 1c per lot against the position", abs(b - 0.47) < 1e-9 and abs(a - 0.49) < 1e-9, f"{b} {a}")
    b, a = M.quote(M.P(model="classic_raw", gamma=0.1, sigma=0.05, k=1.5), 0.57, 0, 1, 600, 0.2, 0)
    check("classic as pasted: the bid is below zero, the ask sits on the middle", b < 0 and abs(a - 0.57) < 0.001, f"{b:.3f} {a:.3f}")
    b, a = M.quote(M.P(model="classic", gamma=2.0, k=150), 0.50, 0, 1, 400, 0.2, 0)
    check("classic corrected: symmetric about the middle when flat", abs((a + b) / 2 - 0.50) < 1e-9 and 0 < a - b < 0.05, f"{b:.4f} {a:.4f}")
    b2, _ = M.quote(M.P(model="classic", gamma=2.0, k=150), 0.50, 3, 1, 400, 0.2, 0.6)
    check("classic corrected: a long position lowers the bid", b2 < b)
    e1 = M.quote(M.P(model="binary"), 0.50, 2, 0.9, 500, 0.2, 0.4)[0]
    e2 = M.quote(M.P(model="binary"), 0.50, 2, 0.1, 50, 0.2, 0.4)[0]
    check("binary corrected: pressure grows toward the end", e2 < e1, f"{e1:.4f} {e2:.4f}")
    r1 = M.quote(M.P(model="binary_raw", terminal=0.0), 0.50, 2, 0.9, 500, 0.2, 0.4)[0]
    r2 = M.quote(M.P(model="binary_raw", terminal=0.0), 0.50, 2, 0.1, 50, 0.2, 0.4)[0]
    check("binary as pasted: its time term shrinks toward the end", r2 > r1, f"{r1:.5f} {r2:.5f}")
    b, a = M.quote(M.P(model="ref", gamma=0.2, k=150, sigma=0.10, min_spread=0.03, skew=0.001), 0.50, 0, 1, 600, 0.2, 0)
    check("reference: flat quotes are min_spread apart around the middle", abs(a - b - 0.03) < 1e-9 and abs((a + b) / 2 - 0.5) < 1e-9, f"{b} {a}")

    print("== guards and windows")
    jump = market(sells={75: {"49": 10}})
    for i in range(70, 100):
        jump["bars"][i][1:3] = [56, 58]
    jump["sells"] = {str(jump["bars"][75][0]): {"55": 10}}
    g0 = sim(jump, touch)
    g1 = sim(jump, M.P(model="touch", window="pre_hold", guard=3))
    check("fast-market guard: no fill in the minutes after a jump", g0["bought"] == 10 and g1["bought"] == 0, f"{g0['bought']} {g1['bought']}")
    stop = sim(market(sells={85: {"49": 10}}), M.P(model="touch", window="pre_hold", stop_add=10))
    check("no new inventory in the last minutes of the window", stop["bought"] == 0)
    allw = sim(market(n=140, sells={120: {"49": 10}}), M.P(model="touch", window="all"))
    check("the all-day window keeps quoting after the start", allw["bought"] == 10)

    print("== selection, scoring, data")
    fs = [M.prepare(market(bid=50, ask=51)), M.prepare(market(bid=50, ask=53))]
    fs[0]["ticker"], fs[1]["ticker"] = "tight", "wide"
    check("wide-spread selection keeps only 2c+ markets", [r["ticker"] for r in M.run(fs, M.P(model="touch", select="wide", window="pre_hold"))] == ["wide"])
    one = M.P(model="touch", window="pre_hold", one_sided=2.0)
    fair = market(sells={70: {"49": 10}}, buys={72: {"53": 10}})
    ff = M.prepare(fair)
    check("a value method skips a market with no fair price", not M.chosen(one, ff))
    ff["fair"] = 0.56
    v = M.simulate(ff, one)
    check("value method: buys the cheap side, does not sell it short", v["bought"] == 10 and v["sold"] == 10 and v["held"] == 0, str(v))
    ff["fair"] = 0.46
    v = M.simulate(ff, one)
    check("value method: no buying when Kalshi is dear", v["bought"] == 0 and v["sold"] == 10, str(v))
    long = lambda: market(n=300, start_at=250, sells={170: {"49": 10}})
    v = M.simulate(M.prepare(long(), {"fair": 0.56, "lead_h": 2.0}), one)     # read at minute 130, usable from 220
    check("a fair price is not used before it was read (plus the start margin)", v["bought"] == 0, str(v["bought"]))
    v = M.simulate(M.prepare(long(), {"fair": 0.56, "lead_h": 3.0}), one)     # usable from minute 160
    check("and is used once it has been", v["bought"] == 10, str(v["bought"]))
    check("a fair price 15c from Kalshi's own is a mismatch and is dropped", M.prepare(long(), {"fair": 0.66, "lead_h": 3.0})["fair"] is None)
    flip = market(sells={70: {"49": 3}}, buys={85: {"53": 10}})
    f2 = M.simulate(M.prepare(flip), M.P(model="touch", window="pre_hold", stop_add=10))
    check("winding down closes a position but never flips it", f2["bought"] == 3 and f2["sold"] == 3 and f2["held"] == 0, str(f2))
    check("start: expected - 3h when the game length is believable", D.est_start("KXNBAGAME", 100000, 100000 - 1800) == 100000 - 10800)
    check("start: a placeholder expiry falls back to close - longest game", D.est_start("KXNCAAFGAME", 100000, 200000) == 200000 - int(4.3 * 3600))
    check("city names: Los Angeles L is the Lakers, not the Clippers", D.team_match("Los Angeles L", "Los Angeles Lakers") and not D.team_match("Los Angeles L", "Los Angeles Clippers"))
    lab = [{"market": "h2h", "sport": "ncaaf", "game_id": "g", "day": "2026-10-10", "home_team": "Louisiana Tech Bulldogs", "away_team": "Louisiana Ragin Cajuns", "side": sd, "fair": fr, "lead_h": 5.0}
           for sd, fr in (("home", 0.58), ("away", 0.42))]
    kal = {"KXNCAAFGAME": [{"ticker": "KXNCAAFGAME-26OCT10ULLLT-ULL", "event_ticker": "KXNCAAFGAME-26OCT10ULLLT", "yes_sub_title": "Louisiana"},
                           {"ticker": "KXNCAAFGAME-26OCT10ULLLT-LT", "event_ticker": "KXNCAAFGAME-26OCT10ULLLT", "yes_sub_title": "Louisiana Tech"}]}
    mf = D.match_fair(kal, lab)
    check("a name that fits both teams is not given the wrong side's price", mf.get("KXNCAAFGAME-26OCT10ULLLT-ULL", {}).get("fair") in (None, 0.42), str(mf))
    b0, a0 = M.quote(M.P(model="ref", gamma=0.2, k=150, sigma=0.10, min_spread=0.03, skew=0.001, size=10), 0.50, 1.0, 1, 600, 0.2, 0.2)
    check("reference: inventory enters in contracts (10 held moves the bid about 6c)", abs(b0 - 0.439) < 0.003, f"{b0:.4f}")
    quiet = [M.prepare(market(bid=50, ask=51)) for _ in range(8)]
    for i, q in enumerate(quiet):
        q["ticker"], q["ts"] = f"g{i}", q["ts"] + 86400 * i
    base = M.reference_pool(quiet[:6])
    quiet[7]["obs_volume"] = 1e9
    check("selection of a game is not changed by a later game", M.reference_pool(quiet) & {f"g{i}" for i in range(6)} == base)
    s = M.score([{"ticker": "a", "day": 1, "net": 300.0, "fees": 10, "gross": 310, "bought": 10, "sold": 10, "quoted": 10, "filled": 2, "avg_inv": 1, "held": 0, "peak_cost": 500, "low": -100, "series": "S"},
                 {"ticker": "b", "day": 2, "net": -600.0, "fees": 10, "gross": -590, "bought": 10, "sold": 0, "quoted": 10, "filled": 1, "avg_inv": 3, "held": 10, "peak_cost": 520, "low": -700, "series": "S"}])
    check("units are cents / 1500", abs(s["units"] - (-0.2)) < 1e-9 and abs(s["drawdown"] - 0.4) < 1e-9, str(s))
    check("fill rate and win rate", abs(s["fill_rate"] - 0.15) < 1e-9 and s["win_rate"] == 0.5)
    check("no results scores as zero", M.score([])["units"] == 0.0)
    ms = [{"ticker": "E1-A", "event_ticker": "E1", "close_time": "2"}, {"ticker": "E1-B", "event_ticker": "E1", "close_time": "2"},
          {"ticker": "E2-TIE", "event_ticker": "E2", "close_time": "1"}, {"ticker": "E2-X", "event_ticker": "E2", "close_time": "1"}]
    check("one market per game, never the draw", [m["ticker"] for m in D.one_per_event(ms)] == ["E1-B", "E2-X"], str([m["ticker"] for m in D.one_per_event(ms)]))
    a, b = M.split([{"start": 3}, {"start": 1}, {"start": 2}, {"start": 4}])
    check("the split is by time", [x["start"] for x in a] == [1, 2] and [x["start"] for x in b] == [3, 4])

    print("== both sides of one game")
    A = lambda **k: M.prepare(market(bid=50, ask=51, **k))
    B = lambda **k: M.prepare(market(bid=49, ask=50, result=0, **k))
    pr = M.simulate_pair(A(buys={70: {"52": 10}}), B(buys={72: {"51": 10}}), M.Pair())
    check("a matched pair sold at 51 + 50 keeps 1c each less two fees", pr["gross"] == 10 * 101 - 1000 and pr["fees"] == 10 and pr["held"] == 0, str(pr))
    one_leg = M.simulate_pair(A(buys={70: {"52": 10}}), B(), M.Pair())
    check("an unmatched side is bought back at the start, at the ask, with the taker fee",
          one_leg["held"] == 10 and one_leg["gross"] == 0 and one_leg["fees"] == 5 + M.fee_cents(M.TAKER, 10, 51), str(one_leg))
    held = M.simulate_pair(A(buys={70: {"52": 10}}), B(), M.Pair(window="pre_hold"))
    check("or kept: short the winner loses 100 - price", held["net"] == 10 * 51 - 1000 - 5, str(held["net"]))
    cap = M.simulate_pair(A(buys={i: {"52": 10} for i in range(62, 85)}), B(), M.Pair(max_imb=30, window="pre_hold"))
    check("one side cannot run more than the limit ahead of the other", cap["held"] == 30, str(cap["held"]))
    thin = M.simulate_pair(A(buys={70: {"52": 10}}), M.prepare(market(bid=48, ask=49, result=0)), M.Pair())
    check("no quotes while the two asks add up to less than the floor", thin["sold"] == 0)
    check("a three-way game (both can lose) is not paired", M.simulate_pair(A(result=0), B(), M.Pair()) is None)
    q = M.simulate_pair(A(buys={70: {"51": 30}, 72: {"51": 16}}), B(), M.Pair(window="pre_hold"), depth=40)
    check("the pair's asks wait in the queue too", q["held"] == 6, str(q["held"]))

    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
