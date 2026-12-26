"""The early soccer price and BTTS tests again, staked at a quarter of Kelly with 5 units at most, beside flat 1 unit.

    python -m backtest.quarter_kelly luck     # the same ranking on made-up break-even results, about a minute
    python -m backtest.quarter_kelly run

The bankroll starts at 100 units and moves with each day's results; a day's bets are all sized on that morning's
bankroll. The win chance is the fair one the bet had to beat. Settings that are chosen on past units are chosen on units
at these stakes, for a bankroll held at 100. Bets with no edge at all get no stake. Scored from August 1, 2023, as in
backtest/early_price.py; the bankroll starts there.
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import early_price as X, window as W  # noqa: E402
from backtest.search import data as D, engine as E, evaluate as V, strategies as S  # noqa: E402
from backtest.search.config import Config  # noqa: E402

BANK, FRACTION, CAP = 100.0, 0.25, 5.0
LUCK = os.path.join(X.OUT, "luck_kelly_3y.npy")
SEARCH = os.path.join(ROOT, ".odds_cache", "search", "soccer_clv", "best.json")      # the method the first search came closest with


def share(edge, dec):
    """Full Kelly's share of the bankroll for a bet worth `edge` per unit at decimal odds `dec`."""
    f = np.asarray(edge, float) / (np.asarray(dec, float) - 1)
    return np.where(np.isfinite(f) & (f > 0), f, 0.0)


def play(day, f, pl, bank=BANK):
    """Stakes and the bankroll after each day. Rows must be in day order."""
    day, f, pl = np.asarray(day), np.asarray(f, float), np.asarray(pl, float)
    stake, after = np.zeros(len(f)), []
    cut = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True]) if len(day) else np.zeros(1, int)
    for a, b in zip(cut[:-1], cut[1:]):
        stake[a:b] = np.minimum(FRACTION * f[a:b] * max(bank, 0.0), CAP)
        bank += float(stake[a:b] @ pl[a:b])
        after.append(bank)
    return stake, np.array(after)


def one(P, v, q, pl, clv, f):
    """Bets of a version in day order, their stakes, and the bankroll."""
    i, picks = X.walk(P, v, q, pl * np.minimum(FRACTION * BANK * f, CAP), clv)
    i = i[np.argsort(P.day[i], kind="stable")]
    i = i[f[i] > 0]
    return (i, *play(P.day[i], f[i], pl[i]), picks)


def _init():
    global _F
    X._init()
    P = X._P
    every = np.arange(len(P.t))
    _F = {a: share(X.edge(P, every, a), P.shop) for a in ("pinnacle", "average", "both")}


def _luck(seed):
    P = X._P
    _, n = X.fortnights(P)
    pl, clv, out = D.null_pl(P.t, "shop", seed, P.group), D.null_clv(P.t, "shop", seed + 500_000, P.group), []
    for v, q in X._Q.items():
        i, stake, _, _ = one(P, v, q, pl, clv, _F[v.against])
        ok = len(i) >= 300
        out.append((stake @ pl[i] / n if ok else 0.0, V.z_score(stake * pl[i], P.week[i]) if ok else 0.0))
    return np.array(out).max(0)


def summary(day, block, n, dec, pl, stake):
    """The figures of one way of staking. Lists are in day order."""
    x = stake * pl
    s = V.stats(x, stake, dec)
    by = np.bincount(block, x, n)
    m = by[np.random.default_rng(7).integers(0, n, (4000, n))].mean(1)
    lo, hi = V.roi_range(day, x, stake)
    return dict(bets=len(x), staked=stake.sum(), avg_stake=stake.mean(), top_stake=stake.max(), units=x.sum(), two_weeks=by.mean(), low=np.percentile(m, 5),
                high=np.percentile(m, 95), roi=x.sum() / stake.sum(), roi_low=lo, roi_high=hi, drawdown=s["drawdown"], winning=(by > 0).mean())


def soccer():
    _init()
    P, runs = X._P, np.load(LUCK)
    flat_runs = np.load(X.LUCK)
    block, n = X.fortnights(P)
    global KEPT
    KEPT = {}
    day, pl, clv, rows = P.t.day.to_numpy(), P.pl("shop"), P.clv("shop"), []

    def add(name, i, stake, how, bar):
        KEPT[name, how] = (day[i], P.shop[i], stake * pl[i], stake)
        s = summary(day[i], block[i], n, P.shop[i], pl[i], stake)
        rows.append(dict(name=name, stake=how, **s, luck=(bar[:, 0] >= s["two_weeks"]).mean(), luck_sure=(bar[:, 1] >= V.z_score(stake * pl[i], P.week[i])).mean()))

    with open(SEARCH, encoding="utf-8") as fh:
        fam = S.Family.from_dict(json.load(fh)["family"])
    i = E.walk(P, fam, pl, Config(score_from=W.START)).idx
    i = i[np.argsort(P.day[i], kind="stable")]
    add("search version", i, np.ones(len(i)), "flat", flat_runs)
    f = _F["pinnacle"][i]
    add("search version", i[f > 0], play(P.day[i[f > 0]], f[f > 0], pl[i[f > 0]])[0], "kelly", runs)
    for v, q in X._Q.items():
        i, stake, _, _ = one(P, v, q, pl, clv, _F[v.against])
        if len(i) >= 300:
            add(" ".join(str(z) for z in (v.market, v.against, v.side, v.tune, v.train)), i, stake, "kelly", runs)
        i, _ = X.walk(P, v, q, pl, clv)
        if len(i) >= 300:
            add(" ".join(str(z) for z in (v.market, v.against, v.side, v.tune, v.train)), np.sort(i), np.ones(len(i)), "flat", flat_runs)
    return pd.DataFrame(rows), runs


def btts(tries=4000):
    t = pd.read_csv(os.path.join(X.OUT, "btts_offers.csv")).sort_values(["day", "ticker"], kind="stable")
    rows, rng = [], np.random.default_rng(11)
    for when, a in t.groupby("when"):
        d0 = pd.Timestamp(a.day.min())
        n = (pd.Timestamp(a.day.max()) - d0).days // 14 + 1
        for need in (0.0, 0.02):
            d = a[a.edge >= max(need, 1e-9)]
            day, cost, pl = d.day.to_numpy(), d.cost.to_numpy(), d.pl.to_numpy()
            f = share(d.edge / cost, 1 / cost)
            block = ((pd.to_datetime(d.day) - d0).dt.days // 14).to_numpy()
            for how in ("flat", "kelly"):
                go = lambda y: np.ones(len(y)) if how == "flat" else play(day, f, y)[0]  # noqa: E731
                s = summary(day, block, n, 1 / cost, pl, go(pl))
                made = []
                for _ in range(tries):                            # the same bets when each wins exactly as often as its cost says
                    y = np.where(rng.random(len(d)) < cost, 1 / cost - 1, -1.0)
                    made.append(go(y) @ y)
                rows.append(dict(name=f"btts {when} {need:.0%}+", stake=how, **s, luck=(np.array(made) >= s["units"]).mean()))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    if sys.argv[1:] == ["luck"]:
        with ProcessPoolExecutor(X.JOBS, initializer=_init) as ex:
            r = np.array(list(ex.map(_luck, range(9000, 9000 + X.LUCK_RUNS))))
        np.save(LUCK, r)
        print("bar, units per two weeks:", np.percentile(r[:, 0], 95).round(3), " sureness:", np.percentile(r[:, 1], 95).round(2))
    else:
        pd.set_option("display.width", 260, "display.max_columns", 40, "display.max_colwidth", 40)
        t, runs = soccer()
        t.to_csv(os.path.join(X.OUT, "kelly_versions_3y.csv"), index=False)
        k = t[t.stake == "kelly"].sort_values("two_weeks", ascending=False)
        print("bar:", np.percentile(runs[:, 0], 95).round(3), np.percentile(runs[:, 1], 95).round(2), "|", len(k) - 1, "versions with 300+ bets,", int((k.units > 0).sum()), "in profit")
        print(t[t.name == "search version"].round(3).to_string(index=False))
        for name in k[k.name != "search version"].name.head(6).tolist() + t[(t.stake == "flat") & (t.name != "search version")].sort_values("two_weeks").name.tail(1).tolist():
            print(t[t.name == name].sort_values("stake").round(3).to_string(index=False, header=False))
        best = k[k.name != "search version"].name.iloc[0]
        for name, how in (("search version", "flat"), ("search version", "kelly"), (best, "flat"), (best, "kelly")):
            if (name, how) in KEPT:
                W.show(f"{name}, {how}", *KEPT[name, how])
        b = btts()
        b.to_csv(os.path.join(X.OUT, "kelly_btts_3y.csv"), index=False)
        print(b.round(3).to_string(index=False))
