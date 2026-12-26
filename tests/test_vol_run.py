"""The whole test on made-up seasons: a planted edge must be found, and no edge must not be."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import run as T  # noqa: E402


def test_the_made_up_bookmaker_is_exactly_fair_without_an_edge():
    pl = np.concatenate([o.pl.to_numpy() for o in T.made_up(False, np.random.default_rng(5), 60000)[3]])
    assert abs(pl.mean() - (1 / 1.045 - 1)) < .012


def test_planted_edge_found_and_no_edge_not_found():
    yes = [T.self_check(True, s) for s in range(4)]
    no = [T.self_check(False, s) for s in range(4)]
    assert sum(r["passed"] for r in yes) >= 3, yes
    assert sum(r["passed"] for r in no) == 0, no


def test_luck_draws_grade_every_market_of_a_game_together():
    r = np.random.default_rng(0)
    game, stat = np.array([0, 0, 1]), np.array(["margin"] * 3)
    win = T.draws(game, stat, np.array([1, -1, 1]), np.array([.6, .4, .5]), np.zeros(3), np.full(3, 2.0), 4000, r)
    assert (win[:, 0] == -win[:, 1]).all() and abs(win[:, 0].mean() - .2) < .05 and abs(np.corrcoef(win[:, 0], win[:, 2])[0, 1]) < .05


def test_market_mean_returns_the_win_chance_it_came_from():
    from backtest.volatility.implied import Margins
    k = Margins(np.r_[0.0, 1.4, np.ones(99)])
    p, sd = np.array([.3, .5, .81]), np.array([4.0, 4.4, 5.0])
    w, _, l = k.chances(T.mean_for(k, p, sd, np.zeros(3)), sd, np.zeros(3))
    assert np.allclose(w / (w + l), p, atol=1e-3)


def test_market_mean_works_when_scores_are_small():
    from backtest.volatility.implied import Margins
    k = Margins(np.r_[0.0, np.ones(12)])                                             # hockey: nothing beyond 12 goals
    p, sd = np.array([.35, .5, .7]), np.full(3, 2.5)
    w, _, l = k.chances(T.mean_for(k, p, sd, np.zeros(3)), sd, np.zeros(3))
    assert np.allclose(w / (w + l), p, atol=1e-3)
