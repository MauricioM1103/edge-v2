"""Expected score and how far off it may be, refitted at the start of every month on earlier games only.

The spread model is a log-linear variance fitted by likelihood on errors the mean model made on games it had not seen.
(Averaging log squared errors instead gives half the true spread.) `fixed` is the same mean with one spread for every
game, measured on the same errors: the difference between the two is what modelling volatility adds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import gammaln, ndtr

MIN_MEAN, MIN_SPREAD = 300, 300          # games needed before the first prediction, and before the first spread
L2_MEAN, L2_SPREAD = 20.0, 60.0


def _scaled(x, past):
    m, s = x[past].mean(0), x[past].std(0)
    return np.clip((x - m) / np.where(s > 1e-9, s, np.inf), -4, 4)


def ridge(x, y, l2=L2_MEAN):
    a = np.column_stack([np.ones(len(x)), x])
    p = np.eye(a.shape[1]) * l2
    p[0, 0] = 0
    return np.linalg.solve(a.T @ a + p, a.T @ y)


def spread(x, e, l2=L2_SPREAD, rounds=60):
    """Weights b so that the variance of e is exp(b0 + x b). Newton steps on the normal likelihood."""
    a = np.column_stack([np.ones(len(x)), x])
    b = np.zeros(a.shape[1])
    b[0] = np.log(np.mean(e ** 2))
    p = np.eye(len(b)) * l2
    p[0, 0] = 0
    for _ in range(rounds):
        r = e ** 2 / np.exp(a @ b)
        step = np.linalg.solve(a.T @ a / 2 + p, a.T @ (r - 1) / 2 - p @ b)            # Fisher scoring
        b += np.clip(step, -.5, .5)
        if np.abs(step).max() < 1e-7:
            break
    return b


def walk(df, target, mean_cols, spread_cols):
    """mean, sd and fixed for every game, each from games before that game's month. NaN until there is enough past."""
    y, month = df[target].to_numpy(float), df.day.str[:7].to_numpy()
    X, S = df[mean_cols].to_numpy(float), df[spread_cols].to_numpy(float)
    mean, sd, fixed = (np.full(len(df), np.nan) for _ in range(3))
    for m in np.unique(month):
        past, now = month < m, month == m
        if past.sum() < MIN_MEAN:
            continue
        x = _scaled(X, past)
        b = ridge(x[past], y[past])
        mean[now] = b[0] + x[now] @ b[1:]
        old = past & ~np.isnan(mean)
        if old.sum() < MIN_SPREAD:
            continue
        e, z = y[old] - mean[old], _scaled(S, old)
        c = spread(z[old], e)
        sd[now] = np.exp((c[0] + z[now] @ c[1:]) / 2)
        fixed[now] = np.sqrt(np.mean(e ** 2))
    return pd.DataFrame(dict(mean=np.where(np.isnan(sd), np.nan, mean), sd=sd, fixed=fixed), index=df.index)


def totals(mean, sd, top=None):
    """Chance of each whole-number total. Negative binomial, which leans to the high side as real totals do; a bell curve when
    the spread is too small for it."""
    mu, v = np.asarray(mean, float), np.asarray(sd, float) ** 2
    k = np.arange((int((mu + 8 * v ** .5).max()) + 2) if top is None else top + 1)
    r = mu ** 2 / np.maximum(v - mu, 1e-9)
    nb = np.exp(gammaln(k + r[:, None]) - gammaln(r)[:, None] - gammaln(k + 1) + r[:, None] * np.log(r / (r + mu))[:, None] + k * np.log(mu / (r + mu))[:, None])
    s = v[:, None] ** .5
    bell = ndtr((k + .5 - mu[:, None]) / s) - ndtr((k - .5 - mu[:, None]) / s)
    d = np.where((v > mu * 1.02)[:, None], nb, bell)
    return d / d.sum(1, keepdims=True)
