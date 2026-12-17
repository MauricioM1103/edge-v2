"""Download Kalshi game history for the market-making backtest (free; see backtest/mm_data.py).

    python tools/mm_build.py --recent 25      # the newest 25 games of each sport, whole tape (slow: in-play trading)
    python tools/mm_build.py --matched 300    # games that have a saved sharp-book fair price, spread over time, pre-game tape

Both team markets of every game are saved (the pair method needs both).

Everything is saved to .odds_cache/kalshi_mm/ and never fetched twice.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L  # noqa: E402
from backtest import mm_data as D  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--recent", type=int, default=0, help="newest N games of each sport, whole tape")
    ap.add_argument("--matched", type=int, default=0, help="N games with a sharp-book fair price, pre-game tape")
    ap.add_argument("--refresh", action="store_true", help="fetch again the saved games whose tape stops before the real start")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    t = time.time()
    from concurrent.futures import ThreadPoolExecutor
    by_series = {s: D.settled_markets(s) for s in D.SERIES}
    jobs = []
    if a.recent:
        for s, ms in by_series.items():
            evs = [m["event_ticker"] for m in D.one_per_event(ms)[:a.recent]]
            jobs += [(m, s, True) for m in D.both_sides(ms, evs)]
    if a.matched:
        fair = D.match_fair({s: by_series[s] for s in D.SPORT}, L.load("two_years_wide"))
        with open(D.FAIR_PATH, "w", encoding="utf-8") as f:
            json.dump(fair, f)
        print(f"{len(fair)} markets have a sharp-book fair price")
        todo = []
        for s in D.SPORT:
            todo += [(m.get("close_time") or "", s, m["event_ticker"]) for m in D.one_per_event([m for m in by_series[s] if m["ticker"] in fair])]
        todo.sort()
        step = max(1, len(todo) // a.matched)
        pick = {}
        for _, s, ev in todo[::step]:
            pick.setdefault(s, []).append(ev)
        for s, evs in pick.items():
            jobs += [(m, s, False) for m in D.both_sides(by_series[s], evs)]
    if a.refresh:
        import os
        stale = {}
        for name in os.listdir(D.DIR):
            d = D.load(name[:-5]) if name.endswith(".json") else None
            if d and d.get("v") == D.VERSION:
                rs = D.real_start(d["event"])
                if rs is not None and not D.covered(d, rs):
                    stale[d["ticker"]] = bool(d.get("full"))
        for s, ms in by_series.items():
            jobs += [(m, s, stale[m["ticker"]]) for m in ms if m["ticker"] in stale]
        print(f"{len(stale)} saved markets stop before the real start")
    print(f"{len(jobs)} markets to have on disk")
    with ThreadPoolExecutor(a.workers) as ex:
        got = sum(1 for d in ex.map(lambda j: D.fetch(j[0], j[1], log=lambda s: None, full=j[2]), jobs) if d)
    print(f"{got} of {len(jobs)} markets on disk, {D.REQUESTS['n']} requests, {time.time() - t:.0f}s")
