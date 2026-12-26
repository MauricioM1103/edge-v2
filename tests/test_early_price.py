"""The early-price test: no peeking, and it can tell an edge from luck."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
from backtest import early_price as X  # noqa: E402
from backtest.search import engine as E  # noqa: E402
from test_search_engine import offers  # noqa: E402

V1 = X.Version("h2h", "average", "any", "units", 0)


def _pool(edge=0.0, seed=0):
    t = offers(edge=edge, seed=seed)
    t["day"] = (t.day.to_numpy("datetime64[D]") + 1096).astype(str)       # 2023 to mid-2025, inside the scoring window
    t["when"], t["sport"], t["fair"] = "early", "soccer", .52       # every price beats the fair one, so there is something to bet
    return E.Pool(t)


def test_later_results_never_change_an_earlier_bet():
    P = _pool()
    q = X.candidates(P, V1)
    pl = np.random.default_rng(1).normal(.2, 1, len(P.t))
    a, _ = X.walk(P, V1, q, pl, pl)
    cut = P.month.min() + 18
    wild = pl.copy()
    wild[P.month >= cut] = np.random.default_rng(2).normal(0, 60, int((P.month >= cut).sum()))
    b, _ = X.walk(P, V1, q, wild, wild)
    assert len(a) and list(a[P.month[a] < cut]) == list(b[P.month[b] < cut])


def test_one_bet_a_game_and_the_day_cap():
    P = _pool()
    r, bets = X.candidates(P, V1)
    for b in bets:
        assert len(set(P.game[r[b]])) == len(b)
        assert not len(b) or np.bincount(P.day[r[b]]).max() <= X.DAY_BETS


def test_no_pinnacle_price_means_no_pinnacle_bet():
    P = _pool()
    P.sharp = np.full(len(P.t), np.nan)
    assert all(len(b) == 0 for b in X.candidates(P, X.Version("h2h", "pinnacle", "any", "units", 0))[1])
    assert all(len(b) == 0 for b in X.candidates(P, X.Version("h2h", "both", "any", "units", 0))[1])


def test_quiet_weeks_count():
    P = _pool()
    f, n = X.fortnights(P)
    span = (pd.Timestamp(P.t.day.max()) - pd.Timestamp(P.t.day.min())).days
    assert abs(n - (span - 365) / 14) <= 3
    assert f[P.month >= P.month.min() + X.FIRST].max() == n - 1
