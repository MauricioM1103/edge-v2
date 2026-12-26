"""Implied volatility: round trips, and whole-number margins instead of a smooth curve."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import implied as V  # noqa: E402


def test_smooth_formulas_round_trip():
    p, c = V.Phi(3 / 13), V.Phi((3 - 5.5) / 13)
    assert np.allclose(V.two_lines(p, 5.5, c), (3, 13))
    pts = np.array([-3.5, 0.5, 3.5, 7.5])
    assert np.allclose(V.ladder(pts, V.Phi((3 - pts) / 13)), (3, 13))
    assert np.isnan(V.two_lines(.5, 3.5, .6)[1])                    # winning by 4 cannot be likelier than winning


def test_in_play():
    assert [V.live_win(x, 3, 13, 0) for x in (1, 0, -1)] == [1.0, .5, 0.0]
    assert V.live_win(0, 0, 13, .5) == .5 and V.live_win(7, 0, 13, .1) > V.live_win(7, 0, 13, .9)
    assert np.isclose(V.live_sigma(V.live_win(4, 3, 13, .4), 4, 3, .4), 13)


def test_margins_are_whole_numbers_with_no_ties_and_key_numbers():
    r = np.random.default_rng(1)
    m = np.rint(r.normal(0, 13, 20000))
    m[(np.abs(m) == 2) | (np.abs(m) == 4)] = np.sign(m[(np.abs(m) == 2) | (np.abs(m) == 4)]) * 3        # pile up on 3, as football does
    m = m[m != 0]
    k = V.Margins.fit(m, np.zeros(len(m)), np.full(len(m), 13.0))
    d = k.dist(3.0, 13.0)
    assert np.isclose(d.sum(), 1) and k.chances(3.0, 13.0, 0)[1] < 1e-3
    w, push, lose = k.chances(3.0, 13.0, 3)
    assert push > .07 and np.isclose(w + push + lose, 1)
    assert k.chances(3.0, 13.0, 3.5)[1] == 0


def test_margin_volatility_round_trip_at_a_short_line():
    k = V.Margins(np.r_[.02, np.ones(199)])
    for mu in (1.0, 2.5, 7.0):
        w, push, l = k.chances(mu, 12.0, 2.5)
        p = k.chances(mu, 12.0, 0)
        got = k.implied([(0, p[0] / (p[0] + p[2])), (2.5, w / (w + l))])
        assert np.allclose(got, (mu, 12.0), atol=.05), (mu, got)


def test_home_and_away_wins_by_one_can_differ():
    r = np.random.default_rng(2)
    m = r.choice([-1, 1, -3, 3], 8000, p=[.11, .17, .36, .36])                      # baseball: the home side wins by one more often
    k = V.Margins.fit(m, np.zeros(8000), np.full(8000, 4.0), apart=True)
    d = k.dist(0.0, 4.0)
    assert d[k.place(1)] > 1.3 * d[k.place(-1)]


def test_calculator(monkeypatch):
    monkeypatch.setattr(V, "saved", lambda sport: (V.Margins(np.r_[0.0, np.ones(100)]), 13.0))
    t = V.main(["nfl", "--spread=-7", "--odds=-110,-110", "--win=-320,+260"])
    home = lambda t: float(t.split("home by ")[1].split(" ")[0])  # noqa: E731
    assert abs(home(t) - 7) < .7 and 8 < float(t.split("volatility ")[1].split(";")[0]) < 16
    assert home(V.main(["nfl", "--spread=7", "--win=+260,-320"])) == -home(t)
    assert "Home wins 50.0%" in V.main(["nba", "--lead=0", "--left=0.5"])


def test_calculator_gives_the_average_margin(monkeypatch):
    w = np.r_[0.0, np.ones(100)]
    w[3] = 4.0                                                    # a key number below the spread pulls the average down
    k = V.Margins(w)
    monkeypatch.setattr(V, "saved", lambda sport: (k, 13.0))
    d = k.dist(9.0, 13.0)
    win, cover = d @ (k.k > 0), (d @ (k.k > 7)) / (d @ (k.k != 7))
    t = V.main(["nfl", "--spread=-7", f"--odds={-100 * cover / (1 - cover) if cover > .5 else 100 * (1 - cover) / cover},{100 * cover / (1 - cover) if cover > .5 else -100 * (1 - cover) / cover}", f"--win={-100 * win / (1 - win)},{100 * win / (1 - win)}"])
    assert abs(float(t.split("home by ")[1].split(" ")[0]) - d @ k.k) < .15
