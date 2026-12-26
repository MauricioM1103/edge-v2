"""The walk-forward: settings chosen on past months, bet on the next ones, rolled to the end of the data."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np
import pandas as pd

from backtest import blacksmith as B
from backtest import window as W
from backtest.search import data as D
from backtest.search import strategies as S
from backtest.search.config import Config

NUM = ("book", "shop", "second", "fair", "sharp", "ew", "el", "sw", "sl", "rate25", "rate5", "h2h", "move", "close_fair", "win", "lose", "slot")
US = S.SCOPES["us"][1:]


class Pool:
    """Offers as plain arrays, so that a family can be tested in a fraction of a second."""

    def __init__(self, t: pd.DataFrame):
        self.t = t = t.reset_index(drop=True)
        for c in NUM:
            setattr(self, c, t[c].to_numpy(float))
        self.crowd, self.rest, self.fav = t.crowd.to_numpy(float), t.rest.to_numpy(float), t.fav.to_numpy(bool)
        self.is_ = {(c, v): (t[c] == v).to_numpy() for c in ("sport", "market", "side", "when") for v in t[c].unique()}
        self.none = np.zeros(len(t), bool)
        self.game = pd.factorize(t.game)[0]
        self.day = pd.factorize(t.day, sort=True)[0]
        self.month = (t.day.str[:4].astype(int) * 12 + t.day.str[5:7].astype(int) - 1).to_numpy()
        self.side = pd.factorize(t.side, sort=True)[0]
        self.group = D.groups(t)
        self.week = B.week(t.day.to_numpy(dtype="U10"))

    def has(self, col, v):
        return self.is_.get((col, v), self.none)

    def pl(self, tier: str) -> np.ndarray:
        """Real profit per unit at a price tier."""
        return self.win * (getattr(self, tier) - 1) - self.lose

    def clv(self, tier: str) -> np.ndarray:
        """Expected return of the price taken if the closing fair price is right. Only for tuning and scoring, never a signal."""
        return getattr(self, tier) * self.close_fair - 1

    def rows(self, f: S.Family) -> np.ndarray:
        m = self.has("when", f.when)
        m = m & (~self.has("sport", "soccer") if f.scope == "us" else self.has("sport", f.scope))
        if f.market != "any":
            m = m & self.has("market", f.market)
        if f.side == "dog":
            m = m & ~self.fav & ~self.has("side", "draw")
        elif f.side == "fav":
            m = m & self.fav
        elif f.side != "any":
            m = m & self.has("side", f.side)
        return np.flatnonzero(m)


@dataclass
class Result:
    idx: np.ndarray                    # rows bet in the test periods
    stake: np.ndarray
    picks: List[int]                   # setting used in each test period, -1 = sat out
    periods: List[Tuple[int, int]]     # first and last+1 month of each test period
    latest: int = -1                   # setting training would pick for the period after the data


def train_months(window: str, train: int, first: int, at: int) -> Tuple[int, int]:
    """Training months for a test period starting at month `at`: up to it, never into it."""
    return (first if window == "expanding" else max(first, at - train)), at


def limit(game: np.ndarray, day: np.ndarray, per_day: int) -> np.ndarray:
    """Positions kept: the first bet of each game and `per_day` a day, from rows already in betting order."""
    n = len(game)
    if not n:
        return np.zeros(0, int)
    pos = np.arange(n)
    first = np.empty(game.max() + 1, int)
    first[game[::-1]] = pos[::-1]                       # the last write wins: each game's earliest row
    keep = pos[first[game] == pos]
    d = day[keep]
    start = np.searchsorted(d, d)                       # rows are in day order
    return keep[np.arange(len(keep)) - start < per_day]


class Prepared:
    """Every setting's bets for one family. Results are not read here, so the bets are fixed before anything is graded."""

    def __init__(self, P: Pool, f: S.Family, cfg: Config):
        r = P.rows(f)
        dec = getattr(P, f.price)[r]
        sub = _Rows(P, r)
        sig = [S.signal(sub, s, dec) for s in f.signals]
        first = np.nan_to_num(sig[0], nan=-9.0)
        o = np.lexsort((P.side[r], P.game[r], -first, P.slot[r], P.day[r]))
        r, dec, sig = r[o], dec[o], [x[o] for x in sig]
        self.f, self.rows, self.settings = f, r, S.grid(f)
        self.stake = S.stake(_Rows(P, r), f, dec, sig[0])
        game, day = P.game[r], P.day[r]
        with np.errstate(invalid="ignore"):
            ok = [{v: x >= v for v in S.SIGNALS[s]} for s, x in zip(f.signals, sig)]
        band = {b: (dec >= b[0]) & (dec <= b[1]) for b in S.BANDS}
        self.bets = []                                   # positions in self.rows, one array a setting
        for g in self.settings:
            m = band[g["band"]]
            for k, v in zip(ok, g["th"]):
                m = m & k[v]
            p = np.flatnonzero(m)
            self.bets.append(p[limit(game[p], day[p], cfg.day_bets)])


class _Rows:
    """A view of the pool's columns at some rows."""

    def __init__(self, P, r):
        self._P, self._r = P, r

    def __getattr__(self, k):
        return getattr(self._P, k)[self._r]


def walk(P: Pool, f: S.Family, pl: np.ndarray, cfg: Config, clv: Optional[np.ndarray] = None) -> Result:
    """Walk one family forward. `pl` is profit per unit for every row of the pool and `clv` the price taken
    against the closing fair price (both real unless made-up ones are passed)."""
    q = Prepared(P, f, cfg)
    if not len(q.rows):
        return Result(np.zeros(0, int), np.zeros(0), [], [])
    m0, m1 = int(P.month[q.rows].min()), int(P.month[q.rows].max()) + 1
    n = m1 - m0
    mon = P.month[q.rows] - m0
    if f.tune == "clv":
        x = np.nan_to_num((P.clv(f.price) if clv is None else clv)[q.rows])
    else:
        x = pl[q.rows]
    x = x * q.stake
    A = np.zeros((3, len(q.bets), n + 1))                # running totals: sum, sum of squares, bets
    for i, b in enumerate(q.bets):
        mb, xb = mon[b], x[b]
        for j, w in enumerate((xb, xb * xb, None)):
            A[j, i, 1:] = np.cumsum(np.bincount(mb, w, n))

    def choose(at):
        lo, hi = train_months(f.window, f.train, 0, at)
        s, sq, c = A[:, :, hi] - A[:, :, lo]
        z = np.where((c >= cfg.min_train_bets) & (s > 0), s / np.sqrt(np.maximum(sq, 1e-12)), -np.inf)
        k = int(np.argmax(z))
        return k if np.isfinite(z[k]) else -1

    picks, periods, out = [], [], []
    first = max(cfg.first_train, W.month_number(cfg.score_from) - m0) if cfg.score_from else cfg.first_train
    for at in range(first, n, cfg.test_months):
        k, end = choose(at), min(at + cfg.test_months, n)
        picks.append(k)
        periods.append((m0 + at, m0 + end))
        if k >= 0:
            b = q.bets[k]
            out.append(b[(mon[b] >= at) & (mon[b] < end)])
    b = np.concatenate(out) if out else np.zeros(0, int)
    return Result(q.rows[b], q.stake[b], picks, periods, choose(n))


def replay(P: Pool, f: S.Family, picks: List[int], periods, cfg: Config) -> Result:
    """The same settings in the same periods on other games. Nothing is chosen here."""
    q = Prepared(P, f, cfg)
    out = []
    for k, (a, z) in zip(picks, periods):
        if k >= 0:
            m = P.month[q.rows[q.bets[k]]]
            out.append(q.bets[k][(m >= a) & (m < z)])
    b = np.concatenate(out) if out else np.zeros(0, int)
    return Result(q.rows[b], q.stake[b], list(picks), list(periods))
