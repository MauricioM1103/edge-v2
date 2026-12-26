"""Prices joined to games: the right team, the right day, the right way round."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import prices as X  # noqa: E402


def test_codes_are_learned_from_days_venues_and_results():
    r = np.random.default_rng(0)
    names = [f"Team {i}" for i in range(12)]
    code = dict(zip(names, "AB ABC B CD D E F G H I J K".split()))                   # AB+C against A+BC style clashes
    f, ev = [], []
    for d in pd.date_range("2025-01-01", periods=60).strftime("%Y-%m-%d"):
        t = r.permutation(12)
        for k in range(4):
            h, a, m = names[t[2 * k]], names[t[2 * k + 1]], int(r.integers(1, 20) * r.choice([-1, 1]))
            f.append((d, h, a, m))
            ev.append((d, code[a], code[h], m > 0))
    got = X.learn(ev, pd.DataFrame(f, columns=["day", "home", "away", "margin"]))
    assert got == {v: k for k, v in code.items()}


def test_sides_and_settling():
    b = pd.DataFrame(dict(kind=["spread", "spread", "ml", "total", "total"], side=["home", "away", "away", "over", "under"], point=[-3.5, 3.0, np.nan, 44.0, 44.5]))
    stat, sign, line = X.normal(b)
    assert stat.tolist() == ["margin"] * 3 + ["total"] * 2 and sign.tolist() == [1, -1, -1, 1, -1] and line.tolist() == [3.5, 3.0, 0, 44, 44.5]
    # home wins by 3, total 44: home -3.5 loses, away +3 pushes, away loses, over 44 pushes, under 44.5 wins
    assert X.settle(sign, line, np.array([3, 3, 3, 44, 44]), np.full(5, 2.0)).tolist() == [-1, 0, -1, 0, 1]


def test_kalshi_fee_is_added_to_the_price():
    assert np.isclose(X.kalshi_odds(.50, .07), 1 / (.50 + .0175))


def test_quote_must_be_fresh_and_tight():
    start = 1e6
    q = lambda *v: [[start - 900, *v[0]], [start - 360, *v[1]]]  # noqa: E731
    assert X.last_quote(q((.4, .42), (.45, .47)), start) == (.45, .47)
    assert X.last_quote(q((.4, .42), (.02, .96)), start) is None                    # the last one is a gap, not a price
    assert X.last_quote([[start - 4000, .4, .42]], start) is None
