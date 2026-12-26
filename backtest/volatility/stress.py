"""The bankroll side: the model's own bets replayed 10,000 times under different truths and staking plans.

    python -m backtest.volatility.stress      # after backtest.volatility.run
"""
from __future__ import annotations

import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from backtest.volatility import bankroll as R, games as G
from backtest.volatility.implied import Phi, Q

DIR = os.path.join(G.ROOT, ".odds_cache", "volatility")
OUT = os.path.join(DIR, "bankroll.json")
NAMES = ("flat", "percent", "quarter", "shrunk", "half", "full")


def the_bets(method="model injuries changing", edge=.05):
    """One method's bets on the saved US prices, all sports, in order. College football has no injury source, so its plain version is the same."""
    cells = [c for r in pd.read_pickle(os.path.join(DIR, "results.pkl"))["res"] for c in r["cells"]]
    x = pd.concat([c["rows"] for c in cells if c["src"] == "us" and c["edge"] == edge and c["method"] == (method if c["sport"] != "ncaaf" else method.replace("injuries ", ""))])
    x["gid"] = pd.factorize(x.sport + x.game.astype(str) + x.stat)[0]
    x["claim"] = x.p / (x.p + x.lose)
    return x.sort_values("day", kind="stable").reset_index(drop=True)


def real_path(x, plan, start=100.0):
    """What the plan would have done to the bankroll with the results that happened."""
    f, bank, path = (None if plan == "flat" else R.fraction(x.claim, x.dec, plan)), start, [start]
    for _, i in x.groupby("day", sort=True).indices.items():
        s = np.ones(len(i)) if plan == "flat" else bank * f[i]
        s *= min(1.0, bank / max(s.sum(), 1e-9))
        bank = max(bank + float((s * x.pl.to_numpy()[i]).sum()), 0.0) if bank > start * .1 else bank
        path.append(bank)
    return np.array(path)


def _one(job):
    where, row, args, kw = job
    return where, dict(row, **R.summary(R.simulate(*args, **kw)))


def main():
    x = the_bets()
    p, dec, day = x.claim.to_numpy(), x.dec.to_numpy(), pd.factorize(x.day, sort=True)[0]
    fair = x.fair.to_numpy()
    truths = {"the model is right": p, "halfway to the market": Phi((Q(p) + Q(fair)) / 2), "the market is right": fair}
    out = dict(bets=len(x), days=int(day.max() + 1), first=x.day.min(), last=x.day.max(), claimed_edge=float((p * dec - 1).mean()), real_roi=float(x.pl.mean()), real_units=float(x.pl.sum()), by_claim=[], runs=[], real={}, stress=[], known=[])
    ev = p * dec - 1
    for part in np.array_split(np.argsort(ev), 6):
        y = x.pl.to_numpy()[part]
        half = 1.645 * y.std() / len(y) ** .5
        out["by_claim"].append(dict(claim=float(ev[part].mean()), roi=float(y.mean()), low=float(y.mean() - half), high=float(y.mean() + half), bets=len(y)))
    for plan in NAMES:
        w = real_path(x, plan)
        out["real"][plan] = dict(end=float(w[-1]), drawdown=float(R.drawdown(w[None])[0]), path=[float(v) for v in w])
    same = dict(game=x.gid.to_numpy(), sign=x.sign.to_numpy())
    jobs = [("runs", dict(truth=name, plan=plan), (p, dec, day, plan), dict(same, p_true=t)) for name, t in truths.items() for plan in NAMES]
    # a bettor with a real, known 3% edge at -110: 1,000 bets, five a day
    n, d = 1000, np.full(1000, 1 + 100 / 110)
    q, dd = np.full(n, 1.03 / d[0]), np.arange(n) // 5
    for label, kw in (("nothing wrong", {}), ("same-day results linked (0.2)", dict(rho=.2)), ("chances 2 points too high", dict(p_true=q - .02)), ("chances 4 points too high", dict(p_true=q - .04))):
        jobs += [("known", dict(case=label, plan=plan), (q, d, dd, plan), kw) for plan in NAMES]
    for label, t in (("scores 15% more spread out", Phi(Q(p) / 1.15)), ("scores 15% less spread out", Phi(Q(p) / .85))):
        jobs += [("stress", dict(case=label, plan=plan), (p, dec, day, plan), dict(same, p_true=t)) for plan in ("flat", "quarter", "full")]
    for rho in (0, .1, .3):
        jobs += [("stress", dict(case=f"same-day link {rho}", plan=plan), (p, dec, day, plan), dict(same, p_true=truths["halfway to the market"], rho=rho)) for plan in ("flat", "quarter", "full")]
    with ProcessPoolExecutor(5) as ex:
        for where, row in ex.map(_one, jobs):
            out[where].append(row)
    json.dump(out, open(OUT, "w"), default=float)
    print(out["bets"], "bets", out["first"], out["last"], "claimed", round(out["claimed_edge"], 3), "real", round(out["real_roi"], 3), {k: (round(v["end"], 1), round(v["drawdown"], 2)) for k, v in out["real"].items()})
    for k, a in (("known", "case"), ("runs", "truth"), ("stress", "case")):
        print(pd.DataFrame(out[k]).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
