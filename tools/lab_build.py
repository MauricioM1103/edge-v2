"""Build the strategy lab's dataset (see backtest/lab.py).

    python tools/lab_build.py --plan                          # what it would buy; spends nothing
    python tools/lab_build.py --max-credits 0                 # only snapshots already on disk
    python tools/lab_build.py --max-credits 12000 --step 3    # buy up to that many credits

Spans two years ending yesterday unless --start/--end are given. Snapshots
already on disk are always used, whatever --step says.
"""
import argparse
import collections
import datetime as dt
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
from backtest import agent_walkforward as W  # noqa: E402
from backtest import lab  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--max-credits", type=int, default=0)
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--end", default=(dt.date.today() - dt.timedelta(days=1)).isoformat())
    ap.add_argument("--start", default=None)
    ap.add_argument("--name", default="two_years")
    ap.add_argument("--min-dec", type=float, default=lab.MIN_DEC, help="keep prices down to this (default 1.25)")
    a = ap.parse_args()
    end = dt.date.fromisoformat(a.end)
    start = dt.date.fromisoformat(a.start) if a.start else end.replace(year=end.year - 2) + dt.timedelta(days=1)
    t0 = time.time()
    r = lab.build(start, end, step=a.step, max_credits=0 if a.plan else a.max_credits, plan_only=a.plan, min_dec=a.min_dec)
    if a.plan:
        print(f"{start} to {end}, step {a.step}: {r['snapshots']} snapshots, {r['on_disk']} on disk, "
              f"{r['to_buy']} to buy = {r['to_buy'] * W.COST} credits", r["by_sport"])
        sys.exit(0)
    rows = r["rows"]
    print(f"{start} to {end}: {r['snapshots']} snapshots ({r['missing']} not fetched), spent {r['spent']} credits, "
          f"{r['games']} games, {len(rows)} offers graded, {r['ungraded']} could not be graded, {time.time() - t0:.0f}s")
    print("  offers by sport:", dict(collections.Counter(x["sport"] for x in rows)))
    print("  offers by month:", dict(sorted(collections.Counter(x["day"][:7] for x in rows).items())))
    print("  saved", lab.save(a.name, r))
