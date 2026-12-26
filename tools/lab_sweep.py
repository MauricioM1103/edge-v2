"""Sweep the agent's settings over the three-year window (free: saved prices; backtest/window.py).

    python tools/lab_sweep.py

Three views:
  1. where the money is by price, before any choice of range;
  2. one setting changed at a time, the rest as the agent runs today;
  3. every combination of price range, price gap, form rule and check veto.

Protocol for 3: combinations are ranked on the seasons before the last one only, and not
by their own result but by the average of each one and its neighbours on the
grid. A setting that only works at one exact value is a fluke; one on a
plateau is more likely real. The top plateau is then read once on the last
season (2026-27 so far).
"""
import argparse
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L, window as W  # noqa: E402

DEV_END = "2026-07-31"


def line(name, s, width=44):
    if not s["n"]:
        return f"  {name[:width]:{width}}  no bets"
    flag = "beyond luck" if s["net"] > s["luck"] else "below luck" if s["net"] < -s["luck"] else ""
    return (f"  {name[:width]:{width}}{s['n']:6} {s['wins']:5}-{s['losses']:<5}{s['net']:+8.1f}u {s['roi']:+6.1f}%"
            f"  luck +/-{s['luck']:5.1f}u  z {s['z']:+5.2f}  {flag}")


def both(name, fn, dev, hold, width=34):
    a, b = L.score(fn(dev)), L.score(fn(hold))
    return (f"  {name[:width]:{width}}{a['n']:5} {a['net']:+7.1f}u {a['roi']:+6.1f}% z {a['z']:+5.2f}   |"
            f"{b['n']:5} {b['net']:+7.1f}u {b['roi']:+6.1f}% z {b['z']:+5.2f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="two_years")
    a = ap.parse_args()
    rows = W.us_rows(a.name)
    dev = [r for r in rows if r["day"] <= DEV_END]
    hold = [r for r in rows if r["day"] > DEV_END]
    print(f"{len(rows)} offers; earlier seasons {len(dev)}, last season {len(hold)}")
    now = dict(L.AGENT_NOW)

    print("\n=== 1. return by price, every season (one per game, best price against the sharp line)")
    edges = [1.25, 1.40, 1.50, 1.60, 1.70, 1.80, 1.90, 2.00, 2.10, 2.25, 2.50, 3.00, 4.00, 5.00]
    print("  every offer in the price slice                              |  same slice with the agent's other rules")
    for lo, hi in zip(edges, edges[1:]):
        every = L.score(L.rule(min_dec=lo, max_dec=hi - 1e-9)(rows))
        ag = L.score(L.agent(**dict(now, price_min=lo, price_max=hi - 1e-9, per_day=None))(rows))
        print(f"  {lo:.2f}-{hi:.2f} {every['n']:6} {every['net']:+8.1f}u {every['roi']:+6.1f}% z {every['z']:+5.2f}"
              f"            | {ag['n']:5} {ag['net']:+7.1f}u {ag['roi']:+6.1f}% z {ag['z']:+5.2f}")

    print("\n=== 2. one setting at a time (earlier seasons | last season); * = today")
    one = {
        "price_min": [1.25, 1.40, 1.50, 1.60, 1.70, 1.80, 1.90],
        "price_max": [1.90, 2.00, 2.05, 2.10, 2.25, 2.50, 3.00, 5.00],
        "min_fair": [0.0, 0.40, 0.46, 0.50, 0.52],
        "max_gap": [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, None],
        "form": [("supports",), ("supports", "neutral"), None, ("contradicts",)],
        "checks_against": [1, 2, 3, None],
        "per_day": [3, 5, 8, 12, None],
        "markets": [None, ("h2h",), ("spreads",), ("totals",), ("h2h", "spreads"), ("spreads", "totals")],
        "sports": [None, ("nhl",), ("mlb",), ("nba",), ("nfl", "ncaaf"), ("nhl", "nba", "ncaaf"), ("nhl", "mlb", "nba", "ncaaf")],
    }
    for k, vals in one.items():
        print(f"  -- {k}")
        for v in vals:
            star = "*" if v == now.get(k, None) else " "
            print(both(f"{star} {k} = {v}", L.agent(**dict(now, **{k: v})), dev, hold))

    print("\n=== 3. every combination, ranked on the earlier seasons by plateau, then read on the last one")
    grid = {
        "price_min": [1.40, 1.50, 1.60, 1.70, 1.80],
        "price_max": [1.95, 2.05, 2.15, 2.30, 2.50, 3.00],
        "max_gap": [0.5, 1.0, 1.5, 2.0, 3.0, None],
        "form": [("supports",), ("supports", "neutral"), None],
        "checks_against": [1, 2, None],
    }
    keys = list(grid)
    cells = {}
    for combo in itertools.product(*(range(len(grid[k])) for k in keys)):
        p = {k: grid[k][i] for k, i in zip(keys, combo)}
        if p["price_min"] >= p["price_max"]:
            continue
        cells[combo] = (p, L.score(L.agent(**dict(now, **p))(dev)))
    print(f"  {len(cells)} combinations. The best single one would sit about z = +"
          f"{(2 * __import__('math').log(len(cells))) ** 0.5:.1f} ahead by luck alone.")

    def plateau(combo):
        zs = [cells[combo][1]["z"]]
        for d in range(len(keys)):
            for step in (-1, 1):
                nb = tuple(c + (step if i == d else 0) for i, c in enumerate(combo))
                if nb in cells:
                    zs.append(cells[nb][1]["z"])
        return sum(zs) / len(zs)

    ok = [c for c in cells if cells[c][1]["n"] >= 300]
    by_peak = sorted(ok, key=lambda c: -cells[c][1]["z"])
    by_plateau = sorted(ok, key=lambda c: -plateau(c))
    now_combo = next((c for c in cells if all(cells[c][0][k] == now[k] for k in keys)), None)

    def show(c, tag=""):
        p, s = cells[c]
        h = L.score(L.agent(**dict(now, **p))(hold))
        label = (f"{p['price_min']:.2f}-{p['price_max']:.2f} gap {p['max_gap']} form "
                 f"{'any' if p['form'] is None else '+'.join(x[:4] for x in p['form'])} veto {p['checks_against']}")
        print(f"  {tag}{label:48}{s['n']:5} {s['net']:+7.1f}u {s['roi']:+5.1f}% z {s['z']:+5.2f} plat {plateau(c):+5.2f} |"
              f"{h['n']:5} {h['net']:+7.1f}u {h['roi']:+5.1f}% z {h['z']:+5.2f}")
        return h

    print("  settings                                          earlier seasons (and plateau)            | last season")
    print("  -- today's settings")
    if now_combo:
        show(now_combo, "* ")
    print("  -- top 10 by plateau (the honest pick is the first line)")
    hp = [show(c) for c in by_plateau[:10]]
    print("  -- top 10 by their own result (what chasing the best number gives)")
    hk = [show(c) for c in by_peak[:10]]
    mean = lambda hs: sum(h["roi"] * h["n"] for h in hs) / max(1, sum(h["n"] for h in hs))
    print(f"\n  last-season return, bets pooled: top 10 by plateau {mean(hp):+.1f}%, top 10 by own result {mean(hk):+.1f}%")
    every = [L.score(L.agent(**dict(now, **cells[c][0]))(hold)) for c in ok]
    pos = sum(1 for h in every if h["net"] > 0)
    print(f"  of all {len(ok)} combinations with 300+ bets, {pos} ({pos / len(ok) * 100:.0f}%) made money in the last season; "
          f"pooled return {mean(every):+.1f}%")
    for tag, p in (("today's settings", {}), ("top plateau (chosen on the seasons before the last)", cells[by_plateau[0]][0])):
        b = L.agent(**dict(now, **p))(rows)
        W.show(tag, [x["day"] for x in b], [x["dec"] for x in b], [x["pl"] for x in b])
        b = [x for x in b if x["day"] > DEV_END]
        W.show("   last season alone", [x["day"] for x in b], [x["dec"] for x in b], [x["pl"] for x in b])
    with open(os.path.join(L.LAB_DIR, f"{a.name}_sweep_3y.json"), "w", encoding="utf-8") as f:
        json.dump([{"settings": cells[c][0], "dev": cells[c][1], "plateau": plateau(c)} for c in by_plateau], f, default=str)
