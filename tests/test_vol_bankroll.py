"""Bankroll paths: the known formulas, and the effects that must point the right way."""
import os
import sys

import numpy as np
from scipy.special import ndtr as Phi

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import bankroll as R  # noqa: E402

N = 400
P, O, D = np.full(N, .55), np.full(N, 2.0), np.repeat(np.arange(N // 8), 8)


def test_flat_matches_the_formula():
    r = R.simulate(P, O, D, "flat", unit=1.0, start=1e6, ruin=0, paths=20000)
    assert abs(r["end"].mean() - 1e6 - N * (.55 * 2 - 1)) < .7
    assert abs(r["end"].std() / (2 * (.55 * .45) ** .5 * N ** .5) - 1) < .02


def test_same_day_results_moving_together_widen_the_range():
    a, b = (R.simulate(P, O, D, "flat", start=1e6, ruin=0, rho=x)["end"] for x in (0, .3))
    assert b.std() > 1.2 * a.std() and abs(a.mean() - b.mean()) < 3


def test_full_kelly_on_overconfident_chances_hurts_more_than_quarter():
    full, quarter = (R.simulate(P, O, D, k, p_true=np.full(N, .51)) for k in ("full", "quarter"))
    assert full["drawdown"].mean() > 1.5 * quarter["drawdown"].mean() and np.median(full["end"]) < np.median(quarter["end"])


def test_ruin_stops_the_betting_and_no_edge_means_no_kelly_bet():
    r = R.simulate(np.full(300, .5), np.full(300, 1.9), np.arange(300), "flat", unit=10.0)
    a, m, sd, n = 9, -.05, .95, 300                                  # 9 units down is ruin: chance a drifting walk ever gets there
    want = Phi((-a - m * n) / (sd * n ** .5)) + np.exp(-2 * m * a / sd ** 2) * Phi((-a + m * n) / (sd * n ** .5))
    assert abs(r["ruined"].mean() - want) < .03 and (r["end"] >= 0).all()
    assert (R.simulate(np.full(9, .5), np.full(9, 1.9), np.arange(9), "half")["end"] == 100).all()


def test_drawdown_is_from_the_highest_point():
    x = R.drawdown(np.array([[100., 120., 60., 130.]]))
    assert np.isclose(x[0], .5)


def test_two_bets_on_one_game_win_and_lose_together():
    g, s = np.repeat(np.arange(200), 2), np.ones(400)
    one = R.simulate(P, O, g // 4, "flat", start=1e6, ruin=0)["end"].std()
    same = R.simulate(P, O, g // 4, "flat", start=1e6, ruin=0, game=g, sign=s)["end"]
    other = R.simulate(np.full(400, .5), O, g // 4, "flat", start=1e6, ruin=0, game=g, sign=np.tile([1, -1], 200))["end"]
    assert abs(same.std() / one - 2 ** .5) < .05 and abs(same.mean() - 1e6 - 40) < 1.5 and other.std() < 1e-6
