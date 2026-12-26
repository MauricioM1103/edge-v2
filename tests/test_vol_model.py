"""The score model: no peeking, and it finds a changing spread only when there is one."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import games as G, model as M  # noqa: E402


def scores(seed=0, n=2400, teams=20):
    r = np.random.default_rng(seed)
    d = pd.date_range("2022-01-01", periods=n // 6).strftime("%Y-%m-%d")
    out, power = [], r.normal(0, 5, teams)
    for i, day in enumerate(d):
        t = r.permutation(teams)
        for k in range(6):
            h, a = t[2 * k], t[2 * k + 1]
            out.append((day, f"T{h}", f"T{a}", int(max(0, round(100 + power[h] + 2 + r.normal(0, 9)))), int(max(0, round(100 + power[a] + r.normal(0, 9))))))
    return pd.DataFrame(out, columns=["day", "home", "away", "hs", "as_"])


def test_features_never_read_later_scores_or_the_same_day():
    s = scores()
    cut = s.day.iloc[1500]
    w = s.copy()
    late = w.day >= cut
    w.loc[late, ["hs", "as_"]] = np.random.default_rng(5).integers(0, 200, (int(late.sum()), 2))
    a, b = G.features(s, "nba"), G.features(w, "nba")
    cols = [c for c in a if c[:2] in ("x_", "t_", "v_")]
    k = (a.day <= cut).to_numpy()
    assert len(cols) > 6 and np.allclose(a.loc[k, cols], b.loc[k, cols])
    assert not np.allclose(a.loc[~k, cols], b.loc[~k, cols])


def test_same_day_twice_is_flagged():
    s = scores().iloc[:12].copy()
    s = pd.concat([s, s.iloc[[0]].assign(hs=1, as_=2)], ignore_index=True)
    assert G.features(s, "mlb").double.sum() == 2


def made(vary, seed=0, n=6000):
    r = np.random.default_rng(seed)
    x, v = r.normal(size=n), r.normal(size=n)
    y = 4 * x + r.normal(size=n) * 10 * np.exp(vary * v)
    return pd.DataFrame(dict(day=np.sort(r.choice(pd.date_range("2021-01-01", periods=1400).strftime("%Y-%m-%d"), n)), x_a=x, v_a=v, y=y))


def loss(y, mean, sd):
    return float(np.mean(np.log(sd) + ((y - mean) / sd) ** 2 / 2))


def test_finds_a_changing_spread_and_its_size():
    d = made(.3)
    p = M.walk(d, "y", ["x_a"], ["v_a"])
    k = p["mean"].notna()
    d, p = d[k], p[k]
    assert loss(d.y, p["mean"], p.sd) < loss(d.y, p["mean"], p.fixed) - .05
    assert abs(np.mean(((d.y - p["mean"]) / p.sd) ** 2) - 1) < .06                 # the right size, not only the right order
    hi = d.v_a > 1
    assert abs(p.sd[hi].mean() / (10 * np.exp(.3 * d.v_a[hi])).mean() - 1) < .1


def test_does_not_invent_one():
    d = made(0.0, 1)
    p = M.walk(d, "y", ["x_a"], ["v_a"])
    k = p["mean"].notna()
    assert loss(d.y[k], p["mean"][k], p.sd[k]) > loss(d.y[k], p["mean"][k], p.fixed[k]) - .003 and p.sd[k].std() < .5


def test_later_results_never_change_an_earlier_prediction():
    d = made(.3)
    w = d.copy()
    late = w.day >= "2024-01-10"
    w.loc[late, "y"] = 1e3
    a, b = M.walk(d, "y", ["x_a"], ["v_a"]), M.walk(w, "y", ["x_a"], ["v_a"])
    k = (d.day < "2024-02-01").to_numpy()                                           # January's model was fitted before January
    assert np.allclose(a[k], b[k], equal_nan=True) and not np.allclose(a[~k], b[~k], equal_nan=True)


def test_totals():
    d = M.totals(np.array([9.0, 45.0]), np.array([4.5, 13.0]))
    k = np.arange(d.shape[1])
    assert np.allclose(d.sum(1), 1) and np.allclose((d * k).sum(1), [9, 45], atol=.05) and np.allclose(((d * k ** 2).sum(1) - (d * k).sum(1) ** 2) ** .5, [4.5, 13], atol=.05)
