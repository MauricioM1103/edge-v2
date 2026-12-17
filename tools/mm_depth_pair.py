"""Re-run the pair method with the queue sizes recorded by tools/mm_depth.py.

The main run waits behind one assumed queue (3,000 contracts) in every game. This
replays the same settings with the queue seen on the live order books at moments a
game's two asks added to 102 or more, sport by sport. A sport with fewer than
MIN_GAMES recorded games keeps the assumed queue.

    python tools/mm_depth_pair.py
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backtest import mm as M            # noqa: E402
from backtest import mm_data as D       # noqa: E402
from tools import mm_run as R           # noqa: E402

LOG = os.path.join(D.ROOT, ".odds_cache", "kalshi_mm_depth_log.jsonl")
OUT = os.path.join(D.ROOT, ".odds_cache", "kalshi_mm_depth_pair.json")
MIN_GAMES = 5


def _q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))]


def measured():
    """Queue at the best ask, by sport, when the two asks of a game added to 102+."""
    snaps = collections.defaultdict(list)
    with open(LOG, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            snaps[(r["t"], r["event"])].append(r)
    sizes, games = collections.defaultdict(list), collections.defaultdict(set)
    for (_, ev), rs in snaps.items():
        if len(rs) == 2 and all(r.get("ask") for r in rs) and sum(r["ask"] for r in rs) >= 102:
            for r in rs:
                sizes[r["series"]].append(r["ask_n"])
                games[r["series"]].add(ev)
    return {s: {"games": len(games[s]), "rows": len(v), "p25": _q(v, .25), "median": _q(v, .5), "p75": _q(v, .75)}
            for s, v in sizes.items()}


def units(pairs, p, depth_of):
    rs = []
    for fa, fb in pairs:
        r = M.simulate_pair(fa, fb, p, 0.0, depth_of(fa["series"]))
        if r:
            rs.append(r)
    by = collections.defaultdict(float)
    for r in rs:
        by[r["series"]] += r["net"] / M.UNIT_CENTS
    return round(sum(by.values()), 2), {s: round(u, 2) for s, u in sorted(by.items())}


if __name__ == "__main__":
    seen = measured()
    saved = json.load(open(R.OUT, encoding="utf-8"))
    params = {r["name"]: r["params"] for r in saved["rows"] if "min_sum" in r["params"]}
    fair, raw = D.load_fair(), D.load_all()
    allf = {m["ticker"]: M.prepare(m, fair.get(m["ticker"])) for m in raw}
    good = lambda f: f["result"] is not None and f["n"] > M.WARM + 5 and f["tape_ok"] and f["start"] - f["ts"][0] > (M.WARM + 30) * 60
    feats, sib = [], {}
    for ev, ms in D.by_event(raw).items():
        fs = [allf[m["ticker"]] for m in ms if good(allf[m["ticker"]])]
        if fs:
            feats.append(fs[0])
            if len(fs) == 2:
                sib[fs[0]["ticker"]] = fs[1]
    train, test = M.split(feats)
    ok = {s: v for s, v in seen.items() if v["games"] >= MIN_GAMES}
    print("queue at the best ask when a game's asks added to 102+ (recorded live):")
    for s, v in sorted(seen.items()):
        print(f"  {s[2:-4]:<8}{v['games']:>3} games  p25 {v['p25']:>8,.0f}  median {v['median']:>8,.0f}  p75 {v['p75']:>8,.0f}"
              + ("" if s in ok else "   (too few games, not used)"))
    cases = {
        "assumed 3,000 everywhere": lambda s: R.DEPTH,
        "recorded median by sport": lambda s: ok[s]["median"] if s in ok else R.DEPTH,
        "recorded upper quartile by sport": lambda s: ok[s]["p75"] if s in ok else R.DEPTH,
    }
    out = {"measured": seen, "used": sorted(ok), "min_games": MIN_GAMES, "rows": []}
    for name, p in params.items():
        pp = M.Pair(**p)
        print(f"\n{name}")
        for label, fn in cases.items():
            later, by = units(R.pair_list(test, sib), pp, fn)
            earlier, _ = units(R.pair_list(train, sib), pp, fn)
            print(f"  {label:<34} later {later:+7.2f}  earlier {earlier:+7.2f}  all {later + earlier:+7.2f}   "
                  + ", ".join(f"{s[2:-4]} {u:+.2f}" for s, u in by.items()))
            out["rows"].append({"name": name, "queue": label, "later": later, "earlier": earlier,
                                "all": round(later + earlier, 2), "later_by_series": by})
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"\nsaved to {OUT}")
