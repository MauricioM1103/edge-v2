"""Two more ways of picking, on the two-year dataset (see backtest/lab.py):

  A. sharp move  back the side the sharp line has moved toward (or fade it)
  B. whales      short prices, 1.25 to 1.60, as one pick or two combined

    python tools/lab_build.py --max-credits 0 --min-dec 1.08 --name two_years_wide   # once; spends nothing
    python tools/lab_methods.py

Settings are ranked on the first 18 months only (to DEV_END) and then read on
the last 6. Nothing is chosen by looking at the last 6. With a few hundred
settings tried, the best one is ahead partly by luck, so the honest figures
are the fixed "as asked" rows and the share of all settings that made money
in the last 6 months.
"""
import argparse
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L  # noqa: E402

DEV_END = "2026-06-10"
MIN_DEV, MIN_HOLD = 80, 25


def split(bets):
    return [b for b in bets if b["day"] <= DEV_END], [b for b in bets if b["day"] > DEV_END]


def drawdown(bets):
    """Deepest fall from a high point, in units at one unit a bet, and the longest run of losses."""
    peak = run = worst = streak = longest = 0.0
    for b in sorted(bets, key=lambda b: b["day"]):
        run += b["pl"]
        peak = max(peak, run)
        worst = max(worst, peak - run)
        streak = streak + 1 if b["pl"] < 0 else 0
        longest = max(longest, streak)
    return worst, int(longest)


def line(tag, bets, w=46):
    s = L.score(bets)
    if not s["n"]:
        return f"  {tag:<{w}} no bets"
    dd, streak = drawdown(bets)
    need = sum(1.0 / b["dec"] for b in bets) / s["n"] * 100.0        # average break-even, not the break-even of the average price
    return (f"  {tag:<{w}} {s['n']:>5} bets  {s['wins']:>4}-{s['losses']:<4} {s['wins'] / max(1, s['wins'] + s['losses']) * 100:5.1f}% "
            f"(needs {need:4.1f}%)  {s['net']:+7.1f}u  {s['roi']:+5.1f}%  luck +/-{s['luck']:4.1f}u  worst dip {dd:4.1f}u")


def summary(bets):
    s = L.score(bets)
    return {k: round(s[k], 3) for k in ("n", "wins", "losses", "net", "roi", "luck", "z", "avg_dec")}


def where(pred, rank=lambda b: b["fair"], per_day=None):
    return lambda rows: L.one_per_game([b for b in rows if pred(b)], rank, per_day)


def tag(d):
    return " ".join(f"{k}={v}" for k, v in d.items() if v is not None)


def sweep(name, configs, make, rows, top=8):
    """Rank every setting on the first 18 months; print how the best did afterwards."""
    res = []
    for cfg in configs:
        dev, hold = split(make(cfg)(rows))
        res.append({"cfg": cfg, "dev": summary(dev), "hold": summary(hold)})
    ok = [r for r in res if r["dev"]["n"] >= MIN_DEV]
    ok.sort(key=lambda r: r["dev"]["z"], reverse=True)
    judged = [r for r in res if r["dev"]["n"] >= MIN_DEV and r["hold"]["n"] >= MIN_HOLD]
    pos_dev = sum(1 for r in judged if r["dev"]["net"] > 0)
    pos_hold = sum(1 for r in judged if r["hold"]["net"] > 0)
    both = sum(1 for r in judged if r["dev"]["net"] > 0 and r["hold"]["net"] > 0)
    print(f"\n  {name}: {len(res)} settings tried, {len(judged)} with enough bets in both periods")
    print(f"    made money in the first 18 months: {pos_dev}   in the last 6: {pos_hold}   in both: {both}")
    print(f"    best {top} by the first 18 months, and what they did next:")
    for r in ok[:top]:
        d, h = r["dev"], r["hold"]
        print(f"      {tag(r['cfg']):<62} first 18m {d['n']:>4} bets {d['roi']:+5.1f}% (z {d['z']:+.2f})   "
              f"last 6m {h['n']:>4} bets {h['net']:+6.1f}u {h['roi']:+5.1f}% (luck +/-{h['luck']:.1f}u)")
    return {"tried": len(res), "judged": len(judged), "positive_dev": pos_dev, "positive_hold": pos_hold, "positive_both": both,
            "top": ok[:top], "all": res}


def move_ok(mode):
    if mode is None:
        return lambda b: True
    if mode == "not against":
        return lambda b: b.get("move_pp") is None or (L.move_strength(b) or 0.0) > -1.5
    return lambda b: b.get("move_pp") is not None and (L.move_strength(b) or 0.0) >= 1.5      # "toward"


def whale(cfg):
    lo, hi = cfg["band"]
    mv = move_ok(cfg.get("move"))

    def pred(b):
        return (lo <= b["dec"] <= hi and (cfg.get("gap") is None or b["edge_pp"] >= -cfg["gap"])
                and (cfg.get("form") is None or b["form"] == cfg["form"])
                and (cfg.get("market") is None or b["market"] == cfg["market"])
                and (cfg.get("sports") is None or b["sport"] in cfg["sports"]) and mv(b))
    return where(pred, per_day=cfg.get("per_day"))


def whale_pairs(cfg):
    legs = whale(dict(cfg, band=cfg["legs"], per_day=None))
    return lambda rows: L.pairs(legs(rows), cfg["combined"][0], cfg["combined"][1])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="two_years_wide")
    a = ap.parse_args()
    rows = L.load(a.name)
    known = [r for r in rows if r.get("move_pp") is not None]
    print(f"{len(rows)} offers, {rows[0]['day']} to {rows[-1]['day']}; first 18 months end {DEV_END}")
    print(f"an earlier sharp line is known for {len(known)} offers ({len(known) / len(rows) * 100:.0f}%), "
          f"in {len({r['game_id'] for r in known})} games")
    hrs = sorted(r["prev_h"] for r in known if r.get("prev_h") is not None)
    if hrs:
        print(f"  the earlier line is {hrs[len(hrs) // 2]:.0f} hours older on average (middle value); range {hrs[0]:.0f} to {hrs[-1]:.0f}")
    out = {"dev_end": DEV_END, "offers": len(rows), "with_move": len(known)}

    # ---------------------------------------------------------------- A
    print("\n=== A. Sharp line movement ===")
    print(" every offer with a known move, one side per game, prices 1.25 to 5.00, whole two years:")
    for label, pick in (("moved toward this side (1.5+ pts, or the number)", L.sharp_move(1.5)),
                        ("moved away from this side (fade)", L.sharp_move(1.5, fade=True)),
                        ("barely moved (under 1.5 pts either way)", where(lambda b: b.get("move_pp") is not None and
                                                                             not b.get("move_pt") and abs(b["move_pp"]) < 1.5,
                                                                             rank=lambda b: b["edge_pp"]))):
        print(line(label, pick(rows)))
    print(" the same 'toward' rule, split by period and by market:")
    dev, hold = split(L.sharp_move(1.5)(rows))
    print(line("first 18 months", dev))
    print(line("last 6 months", hold))
    for mk in ("h2h", "spreads", "totals"):
        print(line(f"{mk}, whole two years", L.sharp_move(1.5, markets=(mk,))(rows)))
    for sp in ("mlb", "nhl", "nba", "ncaaf", "nfl", "epl"):
        print(line(f"{sp}, whole two years", L.sharp_move(1.5, sports=(sp,))(rows)))
    out["move_default"] = {"all": summary(L.sharp_move(1.5)(rows)), "dev": summary(dev), "hold": summary(hold),
                           "fade_all": summary(L.sharp_move(1.5, fade=True)(rows))}
    by_sport = {}
    for r in known:
        by_sport[r["sport"]] = by_sport.get(r["sport"], 0) + 1
    out["with_move_by_sport"] = by_sport
    grid = [{"min_pp": pp, "fade": fd or None, "band": band, "market": mk, "gap": gap}
            for pp, fd, band, mk, gap in itertools.product((0.5, 1.0, 1.5, 2.0, 3.0), (False, True),
                                                           ((1.25, 5.0), (1.25, 2.5), (1.6, 2.05), (2.0, 5.0)),
                                                           (None, "h2h", "spreads", "totals"), (None, 1.5))]
    out["move_sweep"] = sweep("sharp-move settings", grid, lambda c: L.sharp_move(
        c["min_pp"], fade=bool(c["fade"]), min_dec=c["band"][0], max_dec=c["band"][1],
        markets=(c["market"],) if c["market"] else None, max_gap=c["gap"]), rows)

    # ---------------------------------------------------------------- B
    print("\n=== B. Whale bets: short prices ===")
    print(" as asked, no other filter, one pick per game (the likeliest side), whole two years:")
    asked = {}
    for label, cfg in (("single 1.25 to 1.60", {"band": (1.25, 1.6)}), ("single 1.25 to 1.50", {"band": (1.25, 1.5)}),
                       ("single 1.25 to 1.40", {"band": (1.25, 1.4)}), ("single 1.40 to 1.60", {"band": (1.4, 1.6)}),
                       ("single 1.08 to 1.25 (shorter than asked)", {"band": (1.08, 1.25)})):
        bets = whale(cfg)(rows)
        asked[label] = summary(bets)
        print(line(label, bets))
    for label, cfg in (("two picks combined to 1.25-1.60", {"legs": (1.08, 1.35), "combined": (1.25, 1.6)}),
                       ("two picks combined to 1.25-1.45", {"legs": (1.08, 1.3), "combined": (1.25, 1.45)})):
        pr = whale_pairs(cfg)(rows)
        asked[label] = summary(pr)
        print(line(label, pr))
        legs = [x for p in pr for x in p["legs"]]
        asked[label + " / same legs singly"] = summary(legs)
        print(line("   the same legs bet one at a time", legs))
    out["whale_asked"] = asked
    print(" single 1.25 to 1.60 by period, market and sport:")
    base = whale({"band": (1.25, 1.6)})(rows)
    dev, hold = split(base)
    print(line("first 18 months", dev))
    print(line("last 6 months", hold))
    for mk in ("h2h", "spreads", "totals"):
        print(line(mk, [b for b in base if b["market"] == mk]))
    for sp in ("mlb", "nhl", "nba", "ncaaf", "nfl", "epl"):
        print(line(sp, [b for b in base if b["sport"] == sp]))
    out["whale_base"] = {"dev": summary(dev), "hold": summary(hold)}

    grid = [{"band": band, "gap": gap, "form": fm, "move": mv, "market": mk, "per_day": pd}
            for band, gap, fm, mv, mk, pd in itertools.product(((1.25, 1.6), (1.25, 1.5), (1.25, 1.4), (1.4, 1.6), (1.08, 1.25)),
                                                               (None, 1.5, 0.5, 0.0), (None, "supports"),
                                                               (None, "not against", "toward"), (None, "h2h"), (None, 2))]
    out["whale_sweep"] = sweep("single-pick whale settings", grid, whale, rows)
    grid = [{"legs": legs, "combined": comb, "gap": gap, "form": fm, "market": mk}
            for legs, comb, gap, fm, mk in itertools.product(((1.08, 1.35), (1.08, 1.25), (1.12, 1.3)), ((1.25, 1.6), (1.25, 1.45)),
                                                             (None, 1.5, 0.5, 0.0), (None, "supports"), (None, "h2h"))]
    out["pair_sweep"] = sweep("two-pick whale settings", grid, whale_pairs, rows)

    for k in ("move_sweep", "whale_sweep", "pair_sweep"):
        out[k].pop("all")
        for r in out[k]["top"]:
            r["cfg"] = {kk: (list(v) if isinstance(v, tuple) else v) for kk, v in r["cfg"].items()}
    path = os.path.join(L.LAB_DIR, f"{a.name}_methods.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("\nsaved", path)
