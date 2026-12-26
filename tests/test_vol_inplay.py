"""In-play: the score used is one that had already happened, and the bet is placed later than the price that triggered it."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import inplay as L  # noqa: E402

PLAYS = [[0, 1, 900.0, 0, 0], [600, 1, 500.0, 7, 0], [4000, 2, 0.0, 7, 7], [9000, 4, 60.0, 7, 10]]


def test_share_of_game_left():
    assert L.left("nfl", 1, 900) == 1 and L.left("nfl", 4, 0) == 0 and L.left("nba", 3, 720) == .5
    assert 0 < L.left("nba", 5, 300) < .15                                           # overtime: five more minutes


def test_only_scores_already_known_are_used():
    r = L.rows("nfl", PLAYS, [[599, .5, .52], [661, .6, .62], [670, .6, .62]], delay=60)
    assert [x["lead"] for x in r] == [0, 7, 7]                                       # the score at 600 is used from 660
    later = L.rows("nfl", PLAYS[:2] + [[4000, 2, 0.0, 99, 7]], [[599, .5, .52], [661, .6, .62]], delay=60)
    assert later == r[:2]


def test_a_bet_needs_the_gap_twice_and_is_bought_at_a_later_price():
    q = [dict(t=0, bid=.40, ask=.42, p=.60), dict(t=60, bid=.41, ask=.43, p=.60), dict(t=120, bid=.55, ask=.57, p=.60), dict(t=180, bid=.70, ask=.72, p=.60)]
    b = L.first_bet(q, edge=.05, wait=1)
    assert b["side"] == 1 and np.isclose(b["cost"], .57 + .07 * .57 * .43)
    assert L.first_bet([q[0], dict(q[1], bid=.58, ask=.60), *q[2:]], edge=.05) is None    # the price jumped back: it had seen a score the formula had not
    assert L.first_bet(q[:2], edge=.05, wait=1) is None


def test_nothing_after_the_last_play():
    assert L.rows("nfl", PLAYS, [[9100, .5, .52], [9200, .5, .52]], delay=60)[-1]["t"] == 9100
