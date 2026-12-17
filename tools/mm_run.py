"""Compare ways of making a market on Kalshi game markets (see backtest/mm.py).

    python tools/mm_build.py --recent 40 --matched 220     # once: download the history (free)
    python tools/mm_run.py                                 # the table
    python tools/mm_run.py --light 60                      # a quick look on 60 games

Games are split by date. Anything with a setting to choose (a spread, a lean,
a threshold) has it chosen on the EARLIER half only, at the middle fill
assumption; every row is then read on the LATER half, under three fill
assumptions (see backtest/mm.py):

    strict     a trade at our price never reaches us when we only joined the queue
    queue      we wait behind DEPTH contracts at a price we join, and keep our place
    generous   every trade at our price reaches us

Rows are ranked by net units under the queue model. One unit is $15.
DEPTH is the median top-of-book size seen on busy game markets (one live
sample, 2026-12-17: about 900 to 17,000 by sport), so the top rows are also
re-read at a shallower and a deeper queue.
"""
import argparse
import json
import os
import sys
import time
from dataclasses import asdict, replace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import mm as M  # noqa: E402
from backtest import mm_data as D  # noqa: E402

DEPTH = 3000.0
DEPTHS = (1000.0, 10000.0)
OUT = os.path.join(D.ROOT, ".odds_cache", "kalshi_mm_results.json")
SIMPLE_GRID = {"spread": [0.01, 0.02, 0.03, 0.04], "skew": [0.0025, 0.005, 0.01]}


def pair_list(feats, sib):
    """(market, its sibling) for games saved with both team markets."""
    return [(f, sib[f["ticker"]]) for f in feats if f["ticker"] in sib]


def approaches(train, sib, log=print):
    """[(name, family, settings, extends_repo, runner)] with every tunable setting already chosen on
    `train`. runner(games, queue, depth) -> per-game results."""
    k = M.fit_k(train)
    log(f"  order-arrival decay fitted on the earlier games: k = {k:.0f} per dollar")
    simple = M.tune(train, M.P(model="simple"), SIMPLE_GRID, 0.0, DEPTH)
    log(f"  simplified, tuned: spread {simple.spread * 100:.0f}c, lean {simple.skew * 100:.2f}c per lot")
    classic = M.tune(train, M.P(model="classic", k=k), {"gamma": [0.5, 2.0, 8.0, 30.0]}, 0.0, DEPTH)
    binary = M.tune(train, M.P(model="binary", guard=3, edge_asym=True, max_pos=30, terminal=0.02),
                    {"spread": [0.02, 0.03], "skew": [0.0025, 0.005], "alpha": [1.0, 2.0]}, 0.0, DEPTH)
    vol = M.tune(train, M.P(model="simple", spread=0.01), {"vol_mult": [2.0, 4.0, 8.0], "skew": [0.0025, 0.005, 0.01]}, 0.0, DEPTH)
    flow = M.tune(train, simple, {"flow_beta": [0.5, 1.0, 2.0]}, 0.0, DEPTH)
    guard = M.tune(train, simple, {"guard": [2.0, 3.0]}, 0.0, DEPTH)
    fairp = M.tune(train, simple, {"fair_w": [0.5, 1.0]}, 0.0, DEPTH)
    value = M.tune(train, M.P(model="touch", window="pre_hold"), {"one_sided": [1.0, 2.0, 3.0]}, 0.0, DEPTH)

    # ensemble: the best quoting model on the earlier games, then each extra kept only if it helped there
    cands = {"simplified": simple, "classic": classic, "binary": binary, "volatility": vol}
    base_name = max(cands, key=lambda n: M.score(M.run(train, cands[n], 0.0, DEPTH))["units"])
    ens = cands[base_name]
    kept = [base_name]
    best = M.score(M.run(train, ens, 0.0, DEPTH))["units"]
    for label, change in (("order-flow lean", {"flow_beta": flow.flow_beta}), ("fast-market guard", {"guard": guard.guard or 3.0}),
                          ("stop adding 30 min out", {"stop_add": 30}), ("wide markets only", {"select": "wide"}),
                          ("size shrinks with position", {"size_mode": "inv"}), ("hold to the result", {"window": "pre_hold"})):
        trial = replace(ens, **change)
        u = M.score(M.run(train, trial, 0.0, DEPTH))["units"]
        if u > best + 1e-9:
            ens, best = trial, u
            kept.append(label)
    log(f"  ensemble: {' + '.join(kept)}")

    ref = M.P(model="ref", gamma=0.2, k=150.0, sigma=0.10, min_spread=0.03, skew=0.001)
    out = [(n, fam, p, n.startswith("Reference") or rep, (lambda fs, q, d, p=p: M.run(fs, p, q, d)))
           for n, fam, p, rep in _list(ref, classic, simple, binary, vol, flow, guard, fairp, value, ens, kept)]

    # both sides of a game: settings chosen on the earlier games that were saved with both markets
    tp = pair_list(train, sib)
    best_p, best_u = M.Pair(), None
    for off in (0, 1):
        for ms in (101, 102):
            for imb in (20, 50):
                for stop in (0, 30):
                    cand = M.Pair(offset=off, min_sum=ms, max_imb=imb, stop_add=stop)
                    u = M.score(M.run_pair(tp, cand, 0.0, DEPTH))["units"]
                    if best_u is None or u > best_u + 1e-9:
                        best_p, best_u = cand, u
    log(f"  pair: {best_p.offset}c above the best ask, asks must add to {best_p.min_sum}+, at most {best_p.max_imb} ahead, "
        f"wind-down {best_p.stop_add} min ({len(tp)} earlier games with both markets)")
    for name, fam, pp in (("Sell both sides (pair)", "new: two markets of one game, no view on the result", best_p),
                          ("Sell both sides, keep the excess", "pair, unmatched side held to the result", replace(best_p, window="pre_hold")),
                          ("Sell both sides, as first written", "pair at default settings", M.Pair())):
        out.append((name, fam, pp, False, (lambda fs, q, d, pp=pp: M.run_pair(pair_list(fs, sib), pp, q, d))))
    return out


def _list(ref, classic, simple, binary, vol, flow, guard, fairp, value, ens, kept):
    X, N = True, False      # X: extends a pattern of the reference repo; N: new here
    rows = [
        ("Reference bot as shipped", "rodlaf: its Avellaneda-Stoikov form", ref),
        ("Reference bot, quoting through the game", "rodlaf: how the bot actually runs", replace(ref, window="all")),
        ("Reference bot, its market selection", "rodlaf: volume-and-spread score", replace(ref, select="ref")),
        ("Classic Avellaneda-Stoikov as pasted", "classic form, your defaults", M.P(model="classic_raw", gamma=0.1, sigma=0.05, k=1.5)),
        ("Classic Avellaneda-Stoikov, corrected", "classic form, measured volatility, fitted k", classic),
        ("Simplified as pasted", "simplified form, your defaults", M.P(model="simple", spread=0.02, skew=0.01)),
        ("Simplified, tuned", "simplified form", simple),
        ("Binary-adapted as pasted", "binary form, your defaults", M.P(model="binary_raw", gamma=0.1, sigma=0.05, alpha=1.0, spread=0.02)),
        ("Binary-adapted, corrected", "binary form: pressure grows to the start, guard, cap 30", binary),
        ("Join the best bid and ask", "control: no model", M.P(model="touch")),
        ("Spread widens with volatility", "simplified + volatility", vol),
        ("Lean with order flow", "simplified + tape imbalance", flow),
        ("Fast-market guard", "simplified + pause after a jump", guard),
        ("Stop adding 30 minutes before the start", "simplified + pre-start wind-down", replace(simple, stop_add=30)),
        ("Hold to the result", "simplified, positions kept to settlement", replace(simple, window="pre_hold")),
        ("Quote through the game", "simplified, in-play too", replace(simple, window="all")),
        ("Wide markets only", "simplified + selection (2c+ spread)", replace(simple, select="wide")),
        ("Size shrinks with position", "simplified + size logic", replace(simple, size_mode="inv")),
        ("Size shrinks with volatility", "simplified + size logic", replace(simple, size_mode="vol")),
        ("Quote around the sharp fair price", "hybrid: value-centred quotes", fairp),
        ("One-sided value maker", "hybrid: rest only on the cheap side, hold", value),
        ("Ensemble", "chosen on earlier games: " + " + ".join(kept), ens),
    ]
    ext = {"Classic Avellaneda-Stoikov, corrected", "Spread widens with volatility", "Wide markets only",
           "Size shrinks with position", "Size shrinks with volatility", "Stop adding 30 minutes before the start"}
    return [(n, fam, p, n in ext) for n, fam, p in rows]


def markout(feats, horizon=5):
    """What the middle price does in the minutes after a resting best bid / ask is traded.
    Negative = it moved against the maker who was just filled (adverse selection)."""
    after_bid, after_ask, n_b, n_a = 0.0, 0.0, 0, 0
    for f in feats:
        for i in range(M.WARM, f["n"] - 1 - horizon):
            if f["ts"][i] >= f["start"]:
                break
            j = i + 1
            if f["sells"][j] and min(f["sells"][j]) <= f["bid"][i]:
                after_bid += f["mid"][j + horizon] - f["mid"][i]
                n_b += 1
            if f["buys"][j] and max(f["buys"][j]) >= f["ask"][i]:
                after_ask += f["mid"][i] - f["mid"][j + horizon]
                n_a += 1
    return {"bid_hit_minutes": n_b, "after_bid_hit_c": after_bid / n_b if n_b else 0.0,
            "ask_lift_minutes": n_a, "after_ask_lift_c": after_ask / n_a if n_a else 0.0}


def regimes(feats):
    """Spread and price regimes of the pre-game minutes."""
    spreads, mids = [], []
    for f in feats:
        k = int(np.searchsorted(f["ts"], f["start"]))
        spreads.extend((f["ask"][M.WARM:k] - f["bid"][M.WARM:k]).tolist())
        mids.extend(f["mid"][M.WARM:k].tolist())
    s = np.array(spreads)
    return {"minutes": int(len(s)), "spread_1c": float((s <= 1).mean()), "spread_2c": float((s == 2).mean()),
            "spread_3c_plus": float((s >= 3).mean()), "avg_spread": float(s.mean()),
            "round_trip_fee_c_at_50": 2 * M.fee_cents(M.MAKER, 10, 50) / 10}


def fmt(v, w=7, d=2):
    return f"{v:>{w}.{d}f}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--light", type=int, default=0, help="use only this many games (spread over time)")
    a = ap.parse_args()
    t0 = time.time()
    fair = D.load_fair()
    raw = D.load_all()
    if a.light and len(raw) > a.light:
        raw = sorted(raw, key=lambda m: m["start"])[::max(1, len(raw) // a.light)]
    allf = {m["ticker"]: M.prepare(m, fair.get(m["ticker"])) for m in raw}
    good = lambda f: f["result"] is not None and f["n"] > M.WARM + 5 and f["tape_ok"] and f["start"] - f["ts"][0] > (M.WARM + 30) * 60
    feats, sib = [], {}
    for ev, ms in D.by_event(raw).items():
        fs = [allf[m["ticker"]] for m in ms if good(allf[m["ticker"]])]
        if not fs:
            continue
        feats.append(fs[0])                    # one market per game for the single-market methods
        if len(fs) == 2:
            sib[fs[0]["ticker"]] = fs[1]
    void = len(D.by_event(raw)) - len(feats)
    print(f"  {len(sib)} of the games have both team markets saved")
    train, test = M.split(feats)
    day = lambda f: time.strftime("%Y-%m-%d", time.gmtime(f["start"]))
    print(f"{len(feats)} games ({void} void or too short left out), prepared in {time.time() - t0:.0f}s")
    print(f"  earlier half {len(train)} games {day(train[0])} to {day(train[-1])}; later half {len(test)} games {day(test[0])} to {day(test[-1])}")
    print(f"  with a sharp-book fair price: {sum(1 for f in train if f['fair'] is not None)} earlier, {sum(1 for f in test if f['fair'] is not None)} later")
    series = sorted({f["series"] for f in feats})
    print("  by sport: " + ", ".join(f"{s[2:-4]} {sum(1 for f in feats if f['series'] == s)}" for s in series))

    print("\n== the market itself (all games, pre-game minutes)")
    rg, mo = regimes(feats), markout(feats)
    print(f"  spread is 1c in {rg['spread_1c'] * 100:.0f}% of minutes, 2c in {rg['spread_2c'] * 100:.0f}%, 3c+ in {rg['spread_3c_plus'] * 100:.0f}% (average {rg['avg_spread']:.2f}c)")
    print(f"  maker fee on a 10-contract round trip at 50c: {rg['round_trip_fee_c_at_50']:.1f}c per contract")
    print(f"  5 minutes after the best bid is hit the middle is {mo['after_bid_hit_c']:+.2f}c for the buyer ({mo['bid_hit_minutes']} minutes)")
    print(f"  5 minutes after the best ask is lifted it is {mo['after_ask_lift_c']:+.2f}c for the seller ({mo['ask_lift_minutes']} minutes)")

    print("\n== choosing settings on the earlier half")
    t1 = time.time()
    apps = approaches(train, sib)
    print(f"  ({time.time() - t1:.0f}s)")

    rows = []
    t2 = time.time()
    for name, family, p, repo, go in apps:
        res = {"strict": go(test, 0.0, None), "queue": go(test, 0.0, DEPTH), "generous": go(test, 1.0, None)}
        sc = {q: M.score(r) for q, r in res.items()}
        by_series = {s: M.score([r for r in res["queue"] if r["series"] == s])["units"] for s in series}
        tr = M.score(go(train, 0.0, DEPTH))
        daily = {}
        for r in res["queue"]:
            d = time.strftime("%Y-%m-%d", time.gmtime(r["day"] * 86400))
            daily[d] = daily.get(d, 0.0) + r["net"] / M.UNIT_CENTS
        rows.append({"name": name, "family": family, "repo": repo, "params": asdict(p), "strict": sc["strict"], "queue": sc["queue"],
                     "generous": sc["generous"], "earlier_units": tr.get("units", 0.0), "by_series": by_series,
                     "daily": sorted(daily.items()),
                     "depths": {str(int(d)): M.score(go(test, 0.0, d)).get("units", 0.0) for d in DEPTHS}})
    for r in rows:
        r["middle"] = r["queue"]
    rows.sort(key=lambda r: (bool(r["middle"].get("markets")), r["middle"]["units"]), reverse=True)
    print(f"\n== later half, ranked by net units under the queue model ({time.time() - t2:.0f}s)")
    print(f"  {'#':>2} {'approach':<42}{'units':>8}{'strict':>8}{'gener.':>8}{'fees':>7}{'c/100':>7}{'win%':>6}{'fill%':>6}{'drawdn':>7}{'inv':>6}{'traded':>8}{'games':>8}{'t-stat':>7}{'earlier':>8}{'peak $':>8}")
    for i, r in enumerate(rows, 1):
        m = r["middle"]
        if not m.get("markets"):
            print(f"  {i:>2} {r['name']:<42}   no games")
            continue
        print(f"  {i:>2} {r['name']:<42}{fmt(m['units'], 8)}{fmt(r['strict']['units'], 8)}{fmt(r['generous']['units'], 8)}{fmt(m['fee_units'], 7)}"
              f"{fmt(m['per_100'], 7, 1)}{fmt(m['win_rate'] * 100, 6, 0)}{fmt(m['fill_rate'] * 100, 6, 1)}{fmt(m['drawdown'], 7)}{fmt(m['avg_inv'], 6, 1)}"
              f"{m['turnover']:>8.0f}{m['traded']:>4}/{m['markets']:<3}{fmt(m['sharpe'], 7)}{fmt(r['earlier_units'], 8)}{m['peak_dollars']:>8.0f}")
    print("  units = net at $15 a unit; c/100 = net cents per 100 contracts traded; inv = average contracts held; "
          "games = games with a fill / games quoted; t-stat = average daily result over its spread, times root days; "
          "earlier = the same method on the half its settings were chosen on; peak $ = most money tied up in one game")

    print("\n== top three, by sport (units, queue model) and at a shallower / deeper queue")
    for r in rows[:3]:
        print(f"  {r['name']}: " + ", ".join(f"{s[2:-4]} {u:+.2f}" for s, u in r["by_series"].items()))
        print(f"      queue of {DEPTHS[0]:,.0f}: {r['depths'][str(int(DEPTHS[0]))]:+.2f}   of {DEPTHS[1]:,.0f}: {r['depths'][str(int(DEPTHS[1]))]:+.2f}")
        p = r["params"]
        base = asdict(M.Pair()) if "min_sum" in p else asdict(M.P())
        print(f"      settings: " + (", ".join(f"{k}={v}" for k, v in p.items() if v != base.get(k)) or "defaults"))

    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            r.pop("middle", None)
        json.dump({"games": len(feats), "train": len(train), "test": len(test), "central": "queue", "depth": DEPTH,
                   "defaults": {**asdict(M.Pair()), **asdict(M.P())}, "regimes": rg, "markout": mo, "rows": rows}, f, indent=1)
    print(f"\nsaved to {OUT}; total {time.time() - t0:.0f}s")
