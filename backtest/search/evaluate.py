"""The scorecard."""
from __future__ import annotations

from typing import List, Optional

import numpy as np
import pandas as pd

from backtest import blacksmith as B
from backtest.search.config import Targets


def z_score(pnl: np.ndarray, week: Optional[np.ndarray] = None) -> float:
    """Units won over their own standard deviation. The search ranks on this: it rewards edge and sample size together.
    With `week`, bets of one week count as one result, since they are not independent."""
    if week is not None and len(pnl):
        pnl = np.bincount(week - week.min(), pnl)
    s = float((pnl * pnl).sum())
    return float(pnl.sum()) / s ** .5 if s > 0 else 0.0


def stats(pnl, stake, odds) -> dict:
    """pnl in units, in the order the bets were made."""
    pnl, stake, odds = (np.asarray(x, float) for x in (pnl, stake, odds))
    n = len(pnl)
    if not n:
        return dict(bets=0, won=0, lost=0, pushed=0, win_rate=0.0, staked=0.0, profit=0.0, roi=0.0, profit_factor=0.0, drawdown=0.0,
                    losing_streak=0, avg_odds=0.0, avg_stake=0.0, per_bet=0.0, z=0.0)
    won, lost = int((pnl > 0).sum()), int((pnl < 0).sum())
    cum = np.r_[0.0, np.cumsum(pnl)]
    run = worst = 0
    for x in pnl:
        run = run + 1 if x < 0 else run if x == 0 else 0
        worst = max(worst, run)
    loss = -pnl[pnl < 0].sum()
    return dict(bets=n, won=won, lost=lost, pushed=n - won - lost, win_rate=won / max(won + lost, 1), staked=float(stake.sum()),
                profit=float(pnl.sum()), roi=float(pnl.sum() / stake.sum()), profit_factor=float(pnl[pnl > 0].sum() / loss) if loss else float("inf"),
                drawdown=float((np.maximum.accumulate(cum) - cum).max()), losing_streak=worst, avg_odds=float(odds.mean()),
                avg_stake=float(stake.mean()), per_bet=float(pnl.mean()), z=z_score(pnl))


def misses(s: dict, t: Targets) -> List[str]:
    """Which targets a result fails. Empty means all met."""
    ok = dict(bets=s["bets"] >= t.bets, profit=s["profit"] > t.profit, roi=s["roi"] >= t.roi, profit_factor=s["profit_factor"] >= t.profit_factor,
              drawdown=s["drawdown"] < t.drawdown, losing_streak=s["losing_streak"] < t.streak, second_profit=s.get("second_profit", 1) > 0)
    return [k for k, v in ok.items() if not v]


def roi_range(day, pnl, stake, boot: int = 4000, seed: int = 7):
    """90% range of ROI from resampling whole weeks, so that a good weekend counts once."""
    _, w = np.unique(B.week(np.asarray(day, dtype="U10")), return_inverse=True)
    p, s = np.bincount(w, pnl), np.bincount(w, stake)
    k = np.random.default_rng(seed).integers(0, len(p), (boot, len(p)))
    r = p[k].sum(1) / s[k].sum(1)
    return float(np.percentile(r, 5)), float(np.percentile(r, 95))


def table(bets: pd.DataFrame, by) -> pd.DataFrame:
    """The main numbers for each value of `by`."""
    out = {k: stats(g.pnl, g.stake, g.odds) for k, g in bets.groupby(by, sort=True)}
    return pd.DataFrame(out).T[["bets", "win_rate", "avg_odds", "staked", "profit", "roi", "drawdown", "losing_streak"]]


def season(day: str) -> str:
    y, m = int(day[:4]), int(day[5:7])
    a = y if m >= 7 else y - 1
    return f"{a}/{(a + 1) % 100:02d}"
