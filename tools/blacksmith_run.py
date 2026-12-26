"""Build, sweep and open the Blacksmith five-check test (backtest/blacksmith.py). No credits, no network.

`seasons` shows the finished result by season from August 1, 2023 (backtest/window.py). It chooses nothing and saves nothing.
"""
from __future__ import annotations

import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import blacksmith as B, window as W  # noqa: E402

ROWS = os.path.join(B.DIR, "rows.pkl")
SWEEP = os.path.join(B.DIR, "sweep.json")
OPENED = os.path.join(B.DIR, "opened.json")
BOTH_FROM = "2024-12-12"         # first day with US and soccer offers side by side
MIN_BETS, SIMS, JOBS = 300, 100, 6


def rows():
    return pickle.load(open(ROWS, "rb"))


def build():
    with ProcessPoolExecutor(2) as ex:
        a, b = ex.submit(B.soccer_rows), ex.submit(B.us_rows)
        r = [x for x in a.result() + b.result() if 1.25 <= x["dec"] <= 8]
    r.sort(key=lambda x: (x["day"], x["game"], x["market"], x["side"]))
    pickle.dump(r, open(ROWS, "wb"))
    print(len(r), "offers", r[0]["day"], r[-1]["day"])


def period(T, scope):
    """Offers a scope is judged on: both sources together only from the day both exist."""
    m = B.in_scope(T, scope)
    return m & (T.day >= BOTH_FROM) if scope == "all" else m


def _work(args):
    """Score a slice of the variations. Before the seal unless `full`, which only the walk-forward in open() uses."""
    part, full = args
    T = B.Table(rows())
    if not full:
        T = T.where(T.day < B.SEALED)
    months, mi = np.unique(np.array([d[:7] for d in T.day]), return_inverse=True)
    wk = B.week(T.day)
    scopes = {}
    for s in ("all", "us", "soccer") + B.US:
        m = period(T, s)
        wl = B.week_list(T.where(m if s in ("all", "soccer") else T.sport != "soccer"), s)
        wm = np.zeros(len(months))
        for w in wl:
            d = str(np.datetime64(int(w) * 7 - 3, "D"))[:7]           # the month its Monday falls in
            wm[min(max(np.searchsorted(months, d), 0), len(months) - 1)] += 1
        scopes[s] = (m, wl, wm)
    null = None if full else B.null_results(T, SIMS)
    cache, out = {}, []
    best_null = np.full(SIMS, -np.inf)
    for k, v in part:
        ck = (v["window"], v["fallback"], v["line"])
        if ck not in cache:
            c = B.checks(T, v)
            o = B.order(T, c)
            cache = {ck: (c, o)}
        c, o = cache[ck]
        sm, wl, _ = scopes[v["scope"]]
        weeks = len(wl)
        idx = B.limit(T, o[(B.mask(T, v, c) & sm)[o]])
        if len(idx) < (1 if full else MIN_BETS):      # the walk-forward has its own minimum, from past months only
            continue
        for how in ("flat", "ladder"):
            if how == "ladder" and v["need"] == 5:
                continue                      # the same bets at three times the stake, nothing new
            st = B.stakes(c[idx], how)
            pnl = st * T.pl[idx]
            row = dict(k=k, how=how, bets=len(idx), staked=float(st.sum()), net=float(pnl.sum()), weeks=weeks)
            if full:
                row["m_net"] = np.bincount(mi[idx], pnl, len(months))
                row["m_n"] = np.bincount(mi[idx], minlength=len(months))
                row["m_st"] = np.bincount(mi[idx], st, len(months))
            else:
                w = np.bincount(np.searchsorted(wl, wk[idx]), pnl, weeks)
                row["se"] = float(w.std(ddof=1) / weeks ** .5)
                best_null = np.maximum(best_null, st.astype(np.float32) @ null[idx] / weeks)
            out.append(row)
    return out, best_null, list(months), {s: x[2] for s, x in scopes.items()}


def _all(full):
    V = list(enumerate(B.variations()))
    size = 24 * len({v["scope"] for _, v in V}) * 14
    parts = [(V[i:i + size], full) for i in range(0, len(V), size)]
    with ProcessPoolExecutor(JOBS) as ex:
        res = list(ex.map(_work, parts))
    return [v for _, v in V], [r for x in res for r in x[0]], np.max([x[1] for x in res], 0), res[0][2], res[0][3]


def sweep():
    t = time.time()
    V, R, null, _, _ = _all(False)
    for r in R:
        r.update(v=V[r["k"]], per_week=r["net"] / r["weeks"], roi=r["net"] / r["staked"])
    R.sort(key=lambda r: -r["per_week"])
    pick = {"most": R[0],
            "us": next(r for r in R if r["v"]["scope"] not in ("all", "soccer")),
            "steady": max(R, key=lambda r: r["per_week"] - 1.645 * r["se"])}
    pick["soccer"] = next(r for r in R if r["v"]["scope"] == "soccer")
    doc = dict(tried=len(R), up=sum(r["net"] > 0 for r in R), null=sorted(float(x) for x in null), shortlist=pick, top=R[:25],
               median=float(np.median([r["roi"] for r in R])), sealed_from=B.SEALED)
    json.dump(doc, open(SWEEP, "w"))
    line = lambda r: (f"{r['per_week']:+.2f}u/wk {r['bets']} bets roi {r['roi']:+.1%} low {r['per_week'] - 1.645 * r['se']:+.2f} {r['how']} {r['v']}")  # noqa: E731
    print(f"{doc['tried']} scored, {doc['up']} in profit, median return {doc['median']:+.1%}, {time.time() - t:.0f}s")
    print("best by luck alone: middle", round(float(np.median(null)), 2), "95th", round(float(np.percentile(null, 95)), 2),
          "share of luck runs at or above ours", float((null >= R[0]["per_week"]).mean()))
    for k, r in pick.items():
        print(k, line(r))
    for r in R[:8]:
        print("  ", line(r))


def score(T, v, how, a, b):
    m = period(T, v["scope"]) & (T.day >= a) & (T.day < b)
    S = T.where(m)
    idx, c = B.select(S, v)
    st = B.stakes(c, how)
    pnl = st * S.pl[idx]
    inside = (T.day >= a) & (T.day < b)
    wl = B.week_list(S if v["scope"] in ("all", "soccer") else T.where(inside), v["scope"])
    w = np.bincount(np.searchsorted(wl, B.week(S.day[idx])), pnl, len(wl))
    lo, hi = B.week_range(w)
    return dict(bets=len(idx), wins=int((S.pl[idx] > 0).sum()), staked=float(st.sum()), net=float(pnl.sum()), weeks=len(w), per_week=float(w.mean()), lo=lo, hi=hi,
                roi=float(pnl.sum() / max(st.sum(), 1)), weekly=[round(float(x), 2) for x in w])


def handicapper(a, b):
    from backtest import lab as L
    r = [x for x in L.load("two_years") if a <= x["day"] < b]
    d = L.handicapper(r)
    wk = np.unique(B.week(np.array([x["day"] for x in r], dtype="U10")))
    w = np.zeros(len(wk))
    for x in d:
        w[np.searchsorted(wk, B.week(np.array([x["day"]], dtype="U10"))[0])] += x["_units"] * x["pl"]
    lo, hi = B.week_range(w)
    st = sum(x["_units"] for x in d)
    return dict(bets=len(d), staked=st, net=float(w.sum()), weeks=len(w), per_week=float(w.mean()), lo=lo, hi=hi, roi=float(w.sum() / max(st, 1)))


def open_sealed():
    if os.path.exists(OPENED) and "--again" not in sys.argv:
        print("already opened; the saved result stands:")
        print(open(OPENED).read()[:3000])
        return
    S = json.load(open(SWEEP))
    T = B.Table(rows())
    out = {k: score(T, r["v"], r["how"], B.SEALED, "2027") for k, r in S["shortlist"].items()}
    out["default"] = score(T, B.DEFAULT, "ladder", B.SEALED, "2027")
    out["handicapper"] = handicapper(B.SEALED, "2027")
    V, R, _, months, wm = _all(True)
    first = months.index("2025-06")
    A = lambda k: np.array([r[k] for r in R])  # noqa: E731
    net, n, st = A("m_net"), A("m_n"), A("m_st")
    weeks = np.array([wm[V[r["k"]]["scope"]] for r in R])
    ch = B.walk_choice(net, n, first, 150, weeks)
    wf = {}
    for name, lo, hi in (("earlier", first, months.index(B.SEALED[:7])), ("sealed", months.index(B.SEALED[:7]), len(months))):
        P = [(ch[m - first], m) for m in range(lo, hi)]
        wf[name] = dict(months=months[lo:hi], net=[float(net[c, m]) if c >= 0 else 0.0 for c, m in P],
                        bets=int(sum(n[c, m] for c, m in P if c >= 0)), staked=float(sum(st[c, m] for c, m in P if c >= 0)),
                        weeks=float(wm["all"][lo:hi].sum()), chosen=[[V[R[c]["k"]], R[c]["how"]] if c >= 0 else None for c, _ in P])
    out["walk_forward"] = wf
    json.dump(out, open(OPENED, "w"))
    for k, r in out.items():
        if k == "walk_forward":
            for name, x in r.items():
                print(k, name, f"{sum(x['net']):+.1f}u on {x['staked']:.0f}u, {x['bets']} bets, {sum(x['net']) / x['weeks']:+.2f}u/wk over {x['weeks']:.0f} weeks,",
                      sum(q > 0 for q in x["net"]), "of", len(x["net"]), "months up")
        else:
            print(k, f"{r['per_week']:+.2f}u/wk ({r['lo']:+.2f} to {r['hi']:+.2f}) {r['bets']} bets roi {r['roi']:+.1%} net {r['net']:+.1f}u over {r['weeks']} weeks")


def seasons():
    """The shortlist exactly as it was frozen, by season. It was picked on the games before SEALED, so only the bets after it are a test."""
    T, S = B.Table(rows()), json.load(open(SWEEP))
    for k, r in list(S["shortlist"].items()) + [("default", dict(v=B.DEFAULT, how="ladder"))]:
        X = T.where(period(T, r["v"]["scope"]) & (T.day >= W.START))
        idx, c = B.select(X, r["v"])
        st = B.stakes(c, r["how"])
        for name, m in (("before the seal (not a test)", X.day[idx] < B.SEALED), ("sealed games", X.day[idx] >= B.SEALED)):
            i = idx[m]
            W.show(f"{k}, {name}", X.day[i], X.dec[i], st[m] * X.pl[i], st[m])


if __name__ == "__main__":
    {"build": build, "sweep": sweep, "open": open_sealed, "seasons": seasons}[sys.argv[1]]()
