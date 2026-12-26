"""Walk-forward strategy search. No network, no Odds API credits.

    python tools/search_run.py build                 # prices and signals from the saved files
    python tools/search_run.py luck                  # sets the bar: the whole search on made-up results
    python tools/search_run.py run                   # the search on real results, stops at the targets or the last round
    python tools/search_run.py luck --rank clv       # the same, ranking on beating the closing price
    python tools/search_run.py run --rank clv
    python tools/search_run.py reproduce             # rebuild the best method's bets from best.json alone
    python tools/search_run.py show --rank clv --row 92    # write up any method that was tried
    python tools/search_run.py final                 # one look at the sealed leagues, only for a method that met the targets

Options: --pool soccer|us   --config my.json   --jobs 5   --out folder   --since 2023-08-01
Bets are scored from --since on (backtest/window.py); earlier games only train. The first search, scored from September
2021, is in <pool>/ and <pool>_clv/.
my.json changes any field of backtest/search/config.py, for example
    {"test_months": 6, "windows": ["expanding"], "rounds": 60, "targets": {"roi": 0.08, "bets": 500}}
Results: .odds_cache/search/<pool>_3y/ or <pool>_clv_3y/
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import sys
import time
from dataclasses import replace

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import window as W  # noqa: E402
from backtest.search import data as D, engine as E, loop as L, report as R  # noqa: E402
from backtest.search.config import Config  # noqa: E402

BASE = os.path.join(ROOT, ".odds_cache", "search")
SEALED = os.path.join(BASE, "sealed_csv")


def _pool(name):
    return E.Pool(pd.read_pickle(os.path.join(BASE, name + ".pkl")))


def space(cfg, prices):
    """What the luck runs were made for; a run with anything else needs its own."""
    from backtest.search import strategies as S
    d = cfg.to_dict()
    return json.loads(json.dumps(dict({k: v for k, v in d.items() if k != "luck_runs"}, signals=S.SIGNALS, bands=S.BANDS, prices=prices)))


def _prices(pool):
    with open(os.path.join(BASE, pool + ".pkl"), "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("do", choices=("build", "luck", "run", "reproduce", "show", "final"))
    a.add_argument("--pool", choices=("soccer", "us"), default="soccer")
    a.add_argument("--config")
    a.add_argument("--row", type=int, help="for show: the row of tried.csv, counted from 0")
    a.add_argument("--rank", choices=("profit", "clv"))
    a.add_argument("--jobs", type=int, default=5)
    a.add_argument("--since", default=W.START, help="first day scored; US prices start in October 2023, so there one month of history is enough")
    a.add_argument("--out")
    a = a.parse_args()
    cfg, t = Config.load(a.config), time.time()
    cfg = replace(cfg, score_from=a.since)
    if a.pool == "us" and a.since and cfg.first_train == Config().first_train:
        cfg = replace(cfg, first_train=1)
    if a.rank:
        cfg = replace(cfg, rank=a.rank)
    if cfg.rank == "clv" and a.pool == "us":
        raise SystemExit("The US rows have no early price to hold against the close.")
    if a.do == "show" and a.row is None:
        raise SystemExit("show needs --row, a row of tried.csv counted from 0")
    out = a.out or os.path.join(BASE, a.pool + ("_clv" if cfg.rank == "clv" else "") + "_3y")
    os.makedirs(out, exist_ok=True)
    say = lambda s: print(f"[{time.time() - t:5.0f}s] {s}", flush=True)  # noqa: E731
    luck, tied = os.path.join(out, "luck.npy"), os.path.join(out, "luck_space.json")
    if a.do == "build":
        for name, df in (("soccer", D.soccer_offers(jobs=6)), ("us", D.us_offers())):
            df.to_pickle(os.path.join(BASE, name + ".pkl"))
            say(f"{name}: {len(df)} offers, {df.game.nunique()} games, {df.day.min()} to {df.day.max()}")
    elif a.do == "luck":
        runs = L.luck(_pool(a.pool), cfg, a.pool, a.jobs, say=say)
        np.save(luck, runs)
        json.dump(space(cfg, _prices(a.pool)), open(tied, "w"))
        say(f"bar {L.bar(runs, cfg):.2f}; best score by luck: middle {np.median(runs[:, -1]):.2f}, highest {runs[:, -1].max():.2f}")
    elif a.do == "run":
        if not os.path.exists(luck) or json.load(open(tied)) != space(cfg, _prices(a.pool)):
            raise SystemExit("Run `luck` first: the bar must be set for this exact search before real results are seen.")
        runs = np.load(luck)
        P = _pool(a.pool)
        h = L.search(P, cfg, a.pool, L.bar(runs, cfg), a.jobs, say)
        b = R.save(out, P, cfg, a.pool, h, runs)
        say(("MET THE TARGETS" + (", but US games cannot be confirmed yet" if a.pool == "us" else "")) if h.met else f"No method passed. The closest fails: {', '.join(b['misses'] + ([] if b['stats']['score'] > b['bar'] else ['luck bar (it met every profit target)' if not b['misses'] else 'luck bar']))}")
        print("\n".join(b["rules"]), "\nNow:", b["now"])
        print({k: round(v, 3) for k, v in b["stats"].items()}, f"ROI range {b['roi_low']:+.1%} to {b['roi_high']:+.1%}; luck did as well in {b['luck_share']:.0%} of searches")
        x = pd.read_csv(os.path.join(out, "bets.csv"))
        W.show("the closest method", x.day, x.odds, x.pnl, x.stake)
    elif a.do == "show":
        b = R.show(out, os.path.join(out, f"row{a.row}"), _pool(a.pool), a.row, np.load(luck))
        print("\n".join(b["rules"]), "\nNow:", b["now"], "\nFails:", b["misses"])
        print({k: round(v, 3) for k, v in b["stats"].items()}, f"ROI range {b['roi_low']:+.1%} to {b['roi_high']:+.1%}; luck did as well in {b['luck_share']:.0%} of searches")
    elif a.do == "reproduce":
        print(R.reproduce(out, _pool(a.pool)))
    else:
        n = 0                                          # games in the sealed files, counted without reading a score
        for f in glob.glob(os.path.join(SEALED, "*.csv")):
            if not f.endswith("_1920.csv"):
                with open(f, encoding="utf-8-sig", errors="replace") as fh:
                    n += sum(bool(x.get("HomeTeam")) for x in csv.DictReader(fh))
        print(json.dumps(R.final(out, _pool(a.pool), lambda: D.soccer_offers(SEALED, jobs=8), os.path.join(BASE, "final_record.json"), n), indent=1, default=float))


if __name__ == "__main__":
    main()
