"""The volatility a betting market implies.

The textbook version treats a margin as a smooth bell curve: win chance = Phi(mean / sigma). Football margins pile up on 3
and 7, a hockey game never ends level, and on short lines that alone throws the answer off by a factor of two. Margins
keeps the bell curve but works on whole numbers, with each margin's extra weight learned from earlier games.

    python -m backtest.volatility.implied nfl --spread=-3 --odds=-110,-110 --win=-150,+130
    python -m backtest.volatility.implied nba --lead 6 --mean 3 --left 0.25 [--price 0.80]

Everything is from the home team's side; odds are home, away. The margin weights come from the last backtest.volatility.run.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr as Phi, ndtri as Q


def two_lines(p_win, line, p_cover):
    """(mean, sigma) of the margin from the chance to win and the chance to win by more than `line`."""
    z = Q(p_win) - Q(p_cover)
    s = line / z if z else np.inf
    return (s * Q(p_win), s) if np.isfinite(s) and s > 0 else (np.nan, np.nan)


def ladder(points, probs):
    """(mean, sigma) from the chance to win by more than each of several points: a straight line through Q(chance)."""
    x, z = np.asarray(points, float), Q(np.asarray(probs, float))
    ok = np.isfinite(z)
    if len(set(x[ok])) < 2:
        return np.nan, np.nan
    b, a = np.polyfit(x[ok], z[ok], 1)
    return (-a / b, -1 / b) if b < 0 else (np.nan, np.nan)


def live_win(lead, mean, sigma, left):
    """Chance to win during the game. `left` is the share of the game still to play; `mean` is the margin expected at the start."""
    if left <= 0:
        return 1.0 if lead > 0 else 0.0 if lead < 0 else 0.5
    return float(Phi((lead + mean * left) / (sigma * left ** .5)))


def live_sigma(p, lead, mean, left):
    z = Q(p)
    s = (lead + mean * left) / (z * left ** .5) if z and left > 0 else np.nan
    return float(s) if s > 0 else np.nan


class Margins:
    """Whole-number margins: a bell curve times a weight for each margin. In baseball home and away wins get their own weights:
    the home team wins by one far more often than it loses by one, because it stops batting once ahead."""

    def __init__(self, weight):
        """`weight` for sizes 0, 1, 2 ..., the same for home and away; fit() learns them apart."""
        self.top = len(weight) - 1
        self.k = np.arange(-self.top, self.top + 1)
        self.w = np.asarray(weight, float)[np.abs(self.k)]

    @classmethod
    def fit(cls, margin, mean, sd, top=None, prior=25.0, apart=False):
        """Seen over expected for each margin, pulled to 1 where few games are expected. Give it past games only. `apart`: learn home and away wins separately."""
        m, mu, s = (np.asarray(x, float) for x in (margin, mean, sd))
        top = top or int(min(100, max(12, 1.5 * np.abs(m).max())))
        me = cls(np.ones(top + 1))
        seen = np.bincount(me.place(m), minlength=2 * top + 1).astype(float)
        seen = seen if apart else (seen + seen[::-1]) / 2
        curve, w = me._curve(mu, s), np.ones(2 * top + 1)
        for _ in range(8):                                  # weights change the total, so repeat until they settle
            want = (1 / (curve @ w)) @ curve * w
            if not apart:
                want = (want + want[::-1]) / 2
            w = w * (seen + prior) / (want + prior)
            if seen[top] == 0:                              # no ties in this sport
                w[top] = 0.0
        me.w = w
        return me

    def _curve(self, mu, s):
        """The bell curve's share of each whole number."""
        return np.diff(Phi((np.arange(-self.top, self.top + 2) - .5 - mu[..., None]) / s[..., None]), axis=-1)

    def dist(self, mean, sd):
        """Chance of every margin from -top to top; one row a game when given lists."""
        d = self._curve(np.asarray(mean, float), np.asarray(sd, float)) * self.w
        return d / d.sum(-1, keepdims=True)

    def place(self, margin):
        """Where a margin sits in dist()."""
        return np.clip(np.asarray(margin).astype(int), -self.top, self.top) + self.top

    def chances(self, mean, sd, line):
        """(win, push, lose) for winning by more than `line`."""
        d, line = self.dist(mean, sd), np.asarray(line, float)[..., None]
        return (d * (self.k > line)).sum(-1), (d * (self.k == line)).sum(-1), (d * (self.k < line)).sum(-1)

    def implied(self, quotes, start=(0.0, 12.0)):
        """(mean, sigma) that best match [(line, chance to beat it with pushes left out)]."""
        line, p = np.array(quotes, float).T

        def miss(x):
            w, _, l = self.chances(np.full(len(line), x[0]), np.full(len(line), np.exp(x[1])), line)
            return Q(np.clip(w / np.maximum(w + l, 1e-12), 1e-6, 1 - 1e-6)) - Q(np.clip(p, 1e-6, 1 - 1e-6))
        r = least_squares(miss, (start[0], np.log(start[1])), bounds=((-80, np.log(.3)), (80, np.log(80))))
        return (float(r.x[0]), float(np.exp(r.x[1]))) if np.abs(r.fun).max() < .15 else (np.nan, np.nan)


SHAPES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".odds_cache", "volatility", "shapes.json")


def saved(sport, path=SHAPES):
    """(margin weights, usual volatility) of a sport; a plain curve when the backtest has not been run here."""
    usual = dict(nfl=13.0, ncaaf=16.0, nba=13.5, nhl=2.5, mlb=4.4)[sport]
    if not os.path.exists(path):
        return Margins(np.r_[0.0, np.ones(100)]), usual
    with open(path) as f:
        x = json.load(f)[sport]
    k = Margins(np.ones(len(x["shape"]) // 2 + 1))
    k.w = np.array(x["shape"])
    return k, x["usual"]


def no_cut(odds):
    """The home side's chance from "-150,+130", with the bookmaker's cut taken out evenly on the bell-curve scale."""
    a, b = (1 / (1 + (v / 100 if v > 0 else 100 / -v)) for v in map(float, odds.split(",")))
    return float(Phi((Q(a) - Q(b)) / 2))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Implied volatility from a spread and a moneyline, or during a game.")
    ap.add_argument("sport", choices=("nfl", "ncaaf", "nba", "nhl", "mlb"))
    for n in ("spread", "lead", "mean", "sigma", "left", "price"):
        ap.add_argument("--" + n, type=float)
    ap.add_argument("--odds", default="-110,-110")
    ap.add_argument("--win")
    a = ap.parse_args(argv)
    k, usual = saved(a.sport)
    if a.lead is not None:
        if a.left is None:
            ap.error("--lead needs --left, the share of the game still to play")
        s = a.sigma or usual
        text = f"Home wins {live_win(a.lead, a.mean or 0.0, s, a.left):.1%} with volatility {s:.1f}."
        if a.price:
            text += f" A price of {a.price:.0%} implies volatility {live_sigma(a.price, a.lead, a.mean or 0.0, a.left):.1f}."
    elif a.spread is not None and a.win:
        mean, s = k.implied([(0, no_cut(a.win)), (-a.spread, no_cut(a.odds))], (-a.spread, usual))
        if np.isfinite(s):                             # the average margin and its real spread, key numbers counted
            d, u = k.dist(mean, s), k.dist(mean, usual)
            mean, s = float(d @ k.k), float((d @ k.k ** 2 - (d @ k.k) ** 2) ** .5)
            usual = float((u @ k.k ** 2 - (u @ k.k) ** 2) ** .5)
        text = f"The market expects home by {mean:+.1f} with volatility {s:.1f}; {usual:.1f} is usual for this sport." if np.isfinite(s) else "These two prices do not fit any single volatility."
        if abs(a.spread) < 4 and np.isfinite(s):
            text += " On a line this short a one-cent move changes the answer a lot."
    else:
        ap.error("give --spread and --win, or --lead and --left")
    print(text)
    return text


if __name__ == "__main__":
    main()
