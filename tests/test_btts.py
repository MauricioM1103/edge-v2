"""BTTS test: right game, right hour, right fee."""
import datetime as dt
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import btts as B  # noqa: E402


def test_names():
    for a, b in (("Manchester United", "Man United"), ("Paris Saint-Germain", "Paris SG"), ("Atlético Madrid", "Ath Madrid"), ("Bayern Munich", "Bayern Munich"), ("Inter Milan", "Inter"), ("M\u00b4gladbach", "M'gladbach"), ("M\u2019gladbach", "M'gladbach"), ("Bilbao", "Ath Bilbao"), ("PSG", "Paris SG")):
        assert B.alike(a, b) > .72, (a, b, B.alike(a, b))
    assert B.alike("Manchester City", "Man United") < .72 and B.alike("Real Madrid", "Ath Madrid") < .72
    assert B.alike("Paris FC", "Paris FC") > B.alike("Paris FC", "Paris SG") and B.alike("Stade Rennais", "Rennes") > .72


def test_the_quote_is_never_from_after_the_moment():
    bars = [[3600, "0.50", "0.52", "1"], [7200, "0.60", "0.62", "1"], [10800, "0.98", "0.99", "1"]]
    assert B.quote(bars, 7300) == (.60, .62) and B.quote(bars, 7199) == (.50, .52)
    assert B.quote(bars, 100) is None and B.quote(bars[:1], 3600 * 5) is None
    assert B.quote([[3600, "0.40", "0.52", "1"]], 3600) is None             # too wide


def test_early_hour_is_before_the_game():
    sat = dt.datetime(2026, 12, 19, 15, tzinfo=B.UK)
    assert dt.datetime.fromtimestamp(B.saved_hour(sat.timestamp()), B.UK) == dt.datetime(2026, 12, 18, 18, tzinfo=B.UK)
    assert B.saved_hour(dt.datetime(2026, 12, 18, 20, tzinfo=B.UK).timestamp()) is None


def test_profit_and_fee():
    g = dict(league="E0", day="2026-12-19", ko=dt.datetime(2026, 12, 19, 15, tzinfo=B.UK).timestamp(), both=1.0, early=None, close=(.5, .4, .3))
    m = dict(ticker="t", bars=[[g["ko"] - 60, "0.48", "0.50", "1"]])
    t = B.offers([(m, g)], {"close": np.zeros(6)}).set_index("side")
    assert np.isclose(t.cost["yes"], .5 + .07 * .25) and np.isclose(t.pl["yes"], 1 / t.cost["yes"] - 1) and t.pl["no"] == -1
