"""What was known about two teams before a bet. Every number takes a cut-off day and only sees games before it."""
from __future__ import annotations

import math
from functools import lru_cache
from typing import Optional

import numpy as np

from backtest import blacksmith as B

GOALS = 13                       # scores 0 to 12 a side are enough for a soccer game


def shares(market, side, point, hs, as_):
    """(share of the stake that wins, share that loses). A quarter line can win or lose half."""
    p = B.profit(market, side, point, 2.0, hs, as_)
    return max(p, 0.0), max(-p, 0.0)


@lru_cache(maxsize=None)
def _grid(market, side, point):
    """The shares for every final score."""
    g = np.array([[shares(market, side, point, i, j) for j in range(GOALS)] for i in range(GOALS)])
    return g[:, :, 0], g[:, :, 1]


_FACT = np.array([math.factorial(k) for k in range(GOALS)], float)


def score_chances(eh, ea):
    k = np.arange(GOALS)
    m = np.outer(np.exp(-eh) * eh ** k / _FACT, np.exp(-ea) * ea ** k / _FACT)
    return m / m.sum()


def outcome(chances: Optional[np.ndarray], market, side, point):
    """Expected win and lose shares of a bet under a score grid."""
    if chances is None:
        return np.nan, np.nan
    w, l = _grid(market, side, point)
    return float((chances * w).sum()), float((chances * l).sum())


class Shots(B.History):
    """Shots on target instead of goals; turned into goals with the league's own conversion so far."""

    def goals(self, home, away, day, scored: B.History):
        e, g, s = self.expected(home, away, day), scored._league(day), self._league(day)
        if e is None or g is None or not s or min(s) <= 0:
            return None
        return max(0.05, e[0] * g[0] / s[0]), max(0.05, e[1] * g[1] / s[1])


def last_days(H: B.History, team, day):
    """Days off before the game. The fixture list is public, so this uses the real day."""
    return H.rest(team, day)


def describe(H: B.History, S: Shots, home, away, day, cut, legs):
    """Signals for every leg of one game at one moment. `cut`: results from this day on were not known yet."""
    e = H.expected(home, away, cut)
    s = S.goals(home, away, cut, H)
    ge, gs = (score_chances(*x) if x else None for x in (e, s))
    wh, wa = H.wins(home, cut), H.wins(away, cut)
    rh, ra = last_days(H, home, day), last_days(H, away, day)
    out = []
    for g in legs:
        q = (g["market"], g["side"], g["point"], home, away, cut)
        hot = False
        if g["side"] in ("home", "away") and not g["fav"] and wh is not None and wa is not None:
            hot = (wh - wa if g["side"] == "home" else wa - wh) >= 2
        ew, el = outcome(ge, *q[:3])
        sw, sl = outcome(gs, *q[:3])
        out.append(dict(g, ew=ew, el=el, sw=sw, sl=sl, rate25=H.hit_rate(*q, B.LONG), rate5=H.hit_rate(*q, B.SHORT),
                        h2h=H.meet_rate(*q), crowd=B._crowd_ok(g["market"], g["side"], g["fav"], hot),
                        rest=B._rest_ok(g["market"], g["side"], rh, ra, "soccer")))
    return out


__all__ = ["shares", "outcome", "score_chances", "Shots", "describe"]
