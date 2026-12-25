"""Quarter Kelly: the right size, the 5 unit limit, and a stake that never knows the day's results."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import quarter_kelly as K  # noqa: E402


def test_size_and_limit():
    # 55% at even money: full Kelly 10% of 100 units, a quarter is 2.5
    s, _ = K.play(["a"], K.share([.55 * 2 - 1], [2.0]), [1.0])
    assert np.isclose(s[0], 2.5)
    assert K.play(["a"], K.share([.8 * 2 - 1], [2.0]), [1.0])[0][0] == 5.0
    assert list(K.share([0.0, -.1, np.nan], [2, 2, 2])) == [0, 0, 0]


def test_the_bankroll_moves_only_after_the_day():
    f = K.share([.1, .1, .1], [2.0, 2.0, 2.0])
    s, bank = K.play(["a", "a", "b"], f, [-1.0, -1.0, 1.0])
    assert np.allclose(s, [2.5, 2.5, .25 * .1 * 95]) and np.allclose(bank, [95, 95 + s[2]])
    assert np.allclose(K.play(["a", "a", "b"], f, [1.0, 1.0, 1.0])[0][:2], s[:2])


def test_a_broke_bankroll_stops():
    assert K.play(["a", "b"], [1.0, 1.0], [-1.0, 1.0], bank=4.0)[0][1] <= 1 and K.play(["a"], [1.0], [1.0], bank=-1.0)[0][0] == 0
