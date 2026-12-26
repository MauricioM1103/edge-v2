"""Early soccer prices: does betting the best early price win, and how many units every two weeks?

The one idea the strategy search found to beat the closing price: take a bookmaker's early price when it is better than
the fair price (Pinnacle's, or the market average). Here only that idea is tried, on match winner, totals and spreads,
and versions are ranked on units won per two weeks at a flat 1 unit a bet, so a bigger stake cannot pass for a bigger edge.

    python -m backtest.early_price luck      # sets the bar: the same ranking on made-up break-even results
    python -m backtest.early_price run       # real results

Settings (how far above fair, which odds) are chosen before each 3-month period from earlier games only. Bets are
scored from August 1, 2023 (backtest/window.py); the games from September 2020 on are only learned from before that.
The first run, scored from September 2021, is in versions.csv and luck.npy.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import window as W  # noqa: E402
from backtest.search import data as D, engine as E, evaluate as V  # noqa: E402

OUT = os.path.join(ROOT, ".odds_cache", "early_price")
POOL = os.path.join(ROOT, ".odds_cache", "search", "soccer.pkl")
EDGES = (0.0, 0.01, 0.02, 0.03, 0.05)
BANDS = ((1.2, 2.05), (1.2, 3.5), (1.5, 3.5), (2.05, 8.0), (1.2, 8.0))
GRID = list(itertools.product(EDGES, BANDS))
FIRST, STEP, MIN_BETS, DAY_BETS = 12, 3, 100, 20
LUCK_RUNS, JOBS = 200, 5
LUCK, VERSIONS = os.path.join(OUT, "luck_3y.npy"), os.path.join(OUT, "versions_3y.csv")


@dataclass(frozen=True)
class Version:
    market: str        # h2h, totals, spreads or all
    against: str       # what the price must beat: pinnacle, average, both
    side: str          # any or fav
    tune: str          # past units, past units over their spread (sure), or past price against the close (clv)
    train: int         # months of past games used, 0 = all


def versions():
    out = [Version(*v) for v in itertools.product(("h2h", "totals", "spreads", "all"), ("pinnacle", "average", "both"),
                                                  ("any", "fav"), ("units", "sure", "clv"), (0, 24))]
    # totals have no favourite, and handicaps change line too often to be held against the close
    return [v for v in out if not (v.market == "totals" and v.side == "fav") and not (v.tune == "clv" and v.market in ("spreads", "all"))]


def edge(P, r, against):
    a, b = P.shop[r] * P.sharp[r] - 1, P.shop[r] * P.fair[r] - 1
    return a if against == "pinnacle" else b if against == "average" else np.minimum(a, b)      # NaN stays NaN: no bet


def candidates(P, v):
    """(rows, bets of each setting). Results are not read here."""
    m = P.has("when", "early") & P.has("sport", "soccer")
    if v.market != "all":
        m = m & P.has("market", v.market)
    if v.side == "fav":
        m = m & P.fav
    r = np.flatnonzero(m)
    e = edge(P, r, v.against)
    o = np.lexsort((P.side[r], P.game[r], -np.nan_to_num(e, nan=-9.0), P.slot[r], P.day[r]))
    r, e = r[o], e[o]
    dec, bets = P.shop[r], []
    with np.errstate(invalid="ignore"):
        for need, (lo, hi) in GRID:
            p = np.flatnonzero((e >= need) & (dec >= lo) & (dec <= hi))
            bets.append(p[E.limit(P.game[r][p], P.day[r][p], DAY_BETS)])
    return r, bets


def first(P):
    """Months of games before the first test month: at least FIRST, and up to the scoring window."""
    return max(FIRST, W.month_number(W.START) - int(P.month.min()))


def walk(P, v, q, pl, clv):
    """Rows bet in the test periods, and the setting used in each. q is candidates(P, v)."""
    r, bets = q
    m0, n = int(P.month.min()), int(P.month.max()) + 1 - int(P.month.min())
    mon = P.month[r] - m0
    x = np.nan_to_num(clv[r]) if v.tune == "clv" else pl[r]
    A = np.zeros((3, len(bets), n + 1))
    for i, b in enumerate(bets):
        for j, w in enumerate((x[b], x[b] ** 2, None)):
            A[j, i, 1:] = np.cumsum(np.bincount(mon[b], w, n))
    out, picks = [], []
    for at in range(first(P), n + STEP, STEP):
        at = min(at, n)
        lo, _ = E.train_months("rolling" if v.train else "expanding", v.train, 0, at)
        s, sq, c = A[:, :, at] - A[:, :, lo]
        z = np.where((c >= MIN_BETS) & (s > 0), s / np.sqrt(np.maximum(sq, 1e-12)) if v.tune == "sure" else s, -np.inf)
        k = int(np.argmax(z)) if np.isfinite(z).any() else -1
        picks.append(k)                                   # the last one is the setting for games after the data
        if at == n:
            break
        if k >= 0:
            b = bets[k]
            out.append(b[(mon[b] >= at) & (mon[b] < at + STEP)])
    return (r[np.concatenate(out)] if out else np.zeros(0, int)), picks


def fortnights(P):
    """Two-week number of every row, and how many there are from the first test month on. Quiet ones count."""
    f = P.week // 2
    test = P.month >= P.month.min() + first(P)
    return f - f[test].min(), int(f[test].max() - f[test].min()) + 1


def scores(P, q, pl, clv, fort, n_fort):
    """For every version: units per two weeks, and units over their spread by week."""
    out = []
    for v, qq in q.items():
        i, _ = walk(P, v, qq, pl, clv)
        enough = len(i) >= 300
        out.append((pl[i].sum() / n_fort if enough else 0.0, V.z_score(pl[i], P.week[i]) if enough else 0.0))
    return np.array(out)


def _init():
    global _P, _Q
    _P = E.Pool(pd.read_pickle(POOL))
    _Q = {v: candidates(_P, v) for v in versions()}


def _luck(seed):
    f, n = fortnights(_P)
    return scores(_P, _Q, D.null_pl(_P.t, "shop", seed, _P.group), D.null_clv(_P.t, "shop", seed + 500_000, _P.group), f, n).max(0)


def luck(jobs=JOBS):
    with ProcessPoolExecutor(jobs, initializer=_init) as ex:
        runs = np.array(list(ex.map(_luck, range(9000, 9000 + LUCK_RUNS))))
    np.save(LUCK, runs)
    return runs


def report(P, v, i, n_fort, fort):
    pl, stake = P.pl("shop")[i], np.ones(len(i))
    s = V.stats(pl, stake, P.shop[i])
    by = np.bincount(fort[i], pl, n_fort)
    c = P.clv("shop")[i]
    lo, hi = V.roi_range(P.t.day.to_numpy()[i], pl, stake)
    k = np.random.default_rng(7).integers(0, n_fort, (4000, n_fort))
    m = by[k].mean(1)
    return dict(asdict(v), bets=s["bets"], units=s["profit"], per_two_weeks=by.mean(), low=np.percentile(m, 5), high=np.percentile(m, 95),
                roi=s["roi"], roi_low=lo, roi_high=hi, clv=float(np.nanmean(c)) if (~np.isnan(c)).any() else np.nan,
                second=P.pl("second")[i].sum(), drawdown=s["drawdown"], streak=s["losing_streak"], winning=float((by > 0).mean()), worst=by.min(),
                z=V.z_score(pl, P.week[i]))


def run():
    _init()
    P, runs = _P, np.load(LUCK)
    fort, n = fortnights(P)
    rows, kept = [], {}
    for v, q in _Q.items():
        i, picks = walk(P, v, q, P.pl("shop"), P.clv("shop"))
        kept[v] = i
        rows.append(dict(report(P, v, i, n, fort), now=picks[-1]))
    t = pd.DataFrame(rows)
    t["luck_units"] = [(runs[:, 0] >= x).mean() for x in t.per_two_weeks]
    t["luck_sure"] = [(runs[:, 1] >= x).mean() for x in t.z]
    t.sort_values("per_two_weeks", ascending=False).to_csv(VERSIONS, index=False)
    return P, t, kept, runs, n


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1:] == ["luck"]:
        x = luck()
        print("bar, units per two weeks:", np.percentile(x[:, 0], 95).round(2), " sureness:", np.percentile(x[:, 1], 95).round(2))
    else:
        P, t, kept, runs, n = run()
        pd.set_option("display.width", 250)
        t = t.sort_values("per_two_weeks", ascending=False)
        print(n, "two-week blocks;", len(t), "versions;", (t.units > 0).sum(), "in profit")
        print(t.head(12).round(3).to_string(index=False))
        for v in [Version(*t.iloc[0][["market", "against", "side", "tune", "train"]])]:
            i = np.sort(kept[v])
            W.show(f"best: {v}", P.t.day.to_numpy(str)[i], P.shop[i], P.pl("shop")[i])
        for m, g in t.groupby("market"):
            print("\nbest", m, "\n", g.head(2).round(3).to_string(index=False))
