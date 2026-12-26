"""The stretch every backtest is scored on, and its seasons.

Three years, fall to spring: August 1, 2023 to now. A season is August 1 to July 31, so summer baseball and late
playoffs are inside one. Games from before START may be used to learn from, never to score.

US sportsbook prices are saved for October 10, 2023 to January 8, 2024 and from December 12, 2024 on. Nothing is saved in
between, so months without prices do not exist for a walk-forward: they are not months sat out and not months lost.
"""
from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

START = "2023-08-01"
#: lab dataset -> what backtest.sb_seasons.saved() needs to add the older stretch to it
PARTS = {"two_years": ("two_years", "win_"), "two_years_wide": ("two_years_wide", "win_", "_wide"), "books": ("books", "books_")}


def season(day: str) -> str:
    """'2023-08-01' to '2024-07-31' is '2023-24'."""
    y = int(day[:4]) - (int(day[5:7]) < 8)
    return f"{y}-{(y + 1) % 100:02d}"


def in_window(day: str) -> bool:
    return day[:10] >= START


def month_number(day: str) -> int:
    """Months counted from year 0, as in the strategy search."""
    return int(day[:4]) * 12 + int(day[5:7]) - 1


def by_season(day, pnl, stake) -> pd.DataFrame:
    """Bets, units and return (percent of what was staked) of each season that has a bet."""
    t = pd.DataFrame(dict(day=np.asarray(day, dtype="U10").astype(object), pnl=np.asarray(pnl, float)))
    t["stake"] = np.asarray(stake, float)
    out = [dict(season=s, bets=len(g), units=round(g.pnl.sum(), 2), roi=round(100 * g.pnl.sum() / g.stake.sum(), 2) if g.stake.sum() else 0.0,
                **{"first day": g.day.min(), "last day": g.day.max()}) for s, g in t.groupby(t.day.map(season) if len(t) else "day")]
    return pd.DataFrame(out, columns=["season", "bets", "units", "roi", "first day", "last day"])


def luck(dec, pnl, stake=1.0, runs: int = 4000, seed: int = 7) -> float:
    """Share of made-up results that did as well: the same bets, each winning exactly as often as its price needs.
    It knows nothing of how the bets were chosen: for the best of many methods the true share is higher."""
    dec, pnl = np.asarray(dec, float), np.asarray(pnl, float)
    stake = np.broadcast_to(np.asarray(stake, float), dec.shape)
    if not len(dec):
        return 1.0
    rng, made = np.random.default_rng(seed), []
    for _ in range(0, runs, 100):
        won = rng.random((100, len(dec)), dtype=np.float32) < 1 / dec
        made.append(won @ (stake * dec) - stake.sum())
    return float((np.concatenate(made)[:runs] >= pnl.sum() - 1e-9).mean())


def card(day, dec, pnl, stake=1.0) -> dict:
    """One line for a list of bets. The range is the middle 90% of the return when whole weeks are resampled."""
    from backtest.search import evaluate as V
    day, pnl = np.asarray(day, dtype="U10"), np.asarray(pnl, float)
    stake = np.broadcast_to(np.asarray(stake, float), pnl.shape)
    if not len(pnl):
        return dict(bets=0)
    lo, hi = V.roi_range(day, pnl, stake)
    return {"from": min(day.tolist()), "to": max(day.tolist()), "bets": len(pnl), "units": round(float(pnl.sum()), 2),
            "roi": round(100 * float(pnl.sum() / stake.sum()), 2), "low": round(100 * lo, 1), "high": round(100 * hi, 1),
            "luck": round(luck(dec, pnl, stake), 3)}


def show(name: str, day, dec, pnl, stake=1.0) -> dict:
    """Print the card and the by-season table; returns both for saving."""
    c = card(day, dec, pnl, stake)
    if not c["bets"]:
        print(f"\n{name}: no bets")
        return c
    t = by_season(day, pnl, stake)
    print(f"\n{name}: {c['from']} to {c['to']}, {c['bets']} bets, {c['units']:+.1f}u, {c['roi']:+.1f}% "
          f"(likely {c['low']:+.1f}% to {c['high']:+.1f}%), luck did as well in {c['luck']:.0%} (this list alone, not the choosing of it)")
    print(t.to_string(index=False))
    return dict(c, seasons=t.to_dict("records"))


def us_rows(name: str) -> List[dict]:
    """A lab dataset with every saved stretch joined, scored days only. Any other name is read as it is."""
    from backtest import lab as L, sb_seasons as Q
    rows = Q.saved(*PARTS[name]) if name in PARTS else L.load(name)
    return [r for r in rows if in_window(r["day"])]
