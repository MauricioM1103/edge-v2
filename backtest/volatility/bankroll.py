"""What a list of bets does to a bankroll, many times over.

Every path replays the same bets with fresh results. Stakes for a day are set from the bankroll that morning. `p` is what
the bettor believes, `p_true` what is so. `rho` ties results on the same day together through one shared shock.
"""
from __future__ import annotations

import numpy as np
from scipy.special import ndtri

PLANS = {"flat": None, "percent": None, "quarter": .25, "half": .5, "full": 1.0, "shrunk": .5}
DAY_LIMIT = 1.0                       # never more than the whole bankroll at risk in a day


def fraction(p, dec, plan, share=.01, doubt=.02):
    """Share of the bankroll to stake. `shrunk` is half Kelly after taking `doubt` off every chance."""
    p, dec = np.asarray(p, float), np.asarray(dec, float)
    if plan == "percent":
        return np.full(p.shape, share)
    q = p - doubt if plan == "shrunk" else p
    return np.clip((q * dec - 1) / (dec - 1), 0, None) * PLANS[plan]


def drawdown(path):
    """Biggest fall from a high point, as a share of that high point."""
    top = np.maximum.accumulate(path, axis=1)
    return ((top - path) / top).max(1)


def simulate(p, dec, day, plan, p_true=None, rho=0.0, paths=10000, seed=7, start=100.0, unit=1.0, share=.01, ruin=.1, keep=False, game=None, sign=None):
    """`game` and `sign`: bets on the same game share one result, so a moneyline and a spread on one team win and lose together."""
    p, dec = np.asarray(p, float), np.asarray(dec, float)
    true = p if p_true is None else np.asarray(p_true, float)
    line = ndtri(true)
    r = np.random.default_rng(seed)
    bank, top, worst = np.full(paths, start), np.full(paths, start), np.zeros(paths)
    dead, trail = np.zeros(paths, bool), [np.full(paths, start)]
    f = None if plan == "flat" else fraction(p, dec, plan, share)
    day = np.asarray(day)
    for d in dict.fromkeys(day.tolist()):
        k = np.nonzero(day == d)[0]
        if rho or game is not None:
            g = np.arange(len(k)) if game is None else np.unique(np.asarray(game)[k], return_inverse=True)[1]
            z = r.standard_normal((paths, 1)) * rho ** .5 + r.standard_normal((paths, g.max() + 1))[:, g] * (1 - rho) ** .5
            won = (z if sign is None else z * np.asarray(sign)[k]) < line[k]
        else:
            won = r.random((paths, len(k)), dtype=np.float32) < true[k]
        gain = np.where(won, dec[k] - 1, -1.0)
        if plan == "flat":
            stake = np.full((paths, len(k)), unit)
        else:
            stake = bank[:, None] * f[k]
        most = bank * DAY_LIMIT
        total = stake.sum(1)
        stake *= np.where(total > most, most / np.maximum(total, 1e-12), 1.0)[:, None]
        bank = np.where(dead, bank, np.maximum(bank + (stake * gain).sum(1), 0.0))
        top = np.maximum(top, bank)
        worst = np.maximum(worst, (top - bank) / top)
        dead |= bank <= start * ruin
        if keep:
            trail.append(bank)
    out = dict(end=bank, drawdown=worst, ruined=dead)
    if keep:
        out["path"] = np.stack(trail, 1)
    return out


def summary(r, start=100.0):
    e = np.sort(r["end"])
    return dict(median=float(np.median(e)), low=float(np.quantile(e, .05)), high=float(np.quantile(e, .95)), profit=float((e > start).mean()),
                ruin=float(r["ruined"].mean()), drawdown=float(np.median(r["drawdown"])), drawdown95=float(np.quantile(r["drawdown"], .95)),
                worst5=float(e[:max(len(e) // 20, 1)].mean()))
