"""During the game: does the volatility formula know anything Kalshi's price does not? NFL and NBA.

Chance = Phi((lead + expected margin x share left) / (volatility x sqrt(share left))). The expected margin comes from
Kalshi's own price at the start, the volatility from earlier games. The score used is always at least a minute old, and a
bet is filled at the asking price a minute after the price that triggered it, plus the fee.

    python -m backtest.volatility.inplay
"""
from __future__ import annotations

import bisect
import json
import os

import numpy as np
import pandas as pd

from backtest.volatility import games as G, prices as X
from backtest.volatility.implied import Q, Phi, live_win

import vol_fetch as F  # tools/ is put on the path by games

QUARTER = {"nfl": 900, "nba": 720}
EXTRA = {"nfl": 600, "nba": 300}
WIDE, EDGES = .04, (.03, .05, .08, .12)
OUT = os.path.join(G.ROOT, ".odds_cache", "volatility", "inplay.json")


def left(sport, period, clock):
    q = QUARTER[sport]
    return ((4 - period) * q + clock) / (4 * q) if period <= 4 else clock / (4 * q)


def rows(sport, plays, quotes, delay=60):
    """One row a minute with a usable price: the last score that was at least `delay` seconds old."""
    at = [p[0] for p in plays]
    out = []
    for t, bid, ask, *_ in quotes:
        if t > at[-1] + 120:                                              # the game is over
            break
        k = bisect.bisect_right(at, t - delay) - 1
        if k < 0 or bid is None or ask is None or not 0 < ask - bid <= WIDE:
            if not (k < 0 and plays and t < at[0] + delay and bid and ask):
                continue
        p = plays[max(k, 0)]
        if p[2] is None:
            continue
        out.append(dict(t=t, bid=bid, ask=ask, lead=p[3] - p[4] if k >= 0 else 0, left=left(sport, p[1], p[2]) if k >= 0 else 1.0))
    return out


def first_bet(q, edge, wait=1, fee=.07):
    """The first time the formula beats the asking price by `edge` twice running, filled `wait` prices later whatever the price
    is then. Once is not enough: right after a score the price has moved and the formula has not heard yet."""
    def gap(x, side):
        ask, p = (x["ask"], x["p"]) if side == 1 else (1 - x["bid"], 1 - x["p"])
        return p - ask - fee * ask * (1 - ask) > edge
    for i in range(1, len(q) - wait):
        for side in (1, -1):
            if gap(q[i], side) and gap(q[i - 1], side):
                y = q[i + wait]
                c = y["ask"] if side == 1 else 1 - y["bid"]
                return dict(side=side, cost=c + fee * c * (1 - c), t=y["t"]) if 0 < c < 1 else None
    return None


def games(sport):
    f = G.finals(sport)
    f["margin"] = f.hs - f.as_
    name = X.learn(X.results(sport), f)
    play = {(d, G.B.canon(b["home"]), G.B.canon(b["away"])): b for _, d, b in F.items("espn_" + sport)}
    res = {(a, b, c): m for a, b, c, m in f[["day", "home", "away", "margin"]].itertuples(index=False)}
    past = f.sort_values("day")
    for tail, day, b in F.items("live_" + sport):
        both = [c for c in name if tail.endswith(c)]
        home = next((c for c in both for a in name if tail.endswith(a + c) and (day, name[c], name[a]) in play), None)
        if home is None:
            continue
        away = next(a for a in name if tail.endswith(a + home) and (day, name[home], name[a]) in play)
        key = (day, name[home], name[away])
        if key in res and play[key]["plays"]:
            quotes = [[t, x, y] if b["side"] == home else [t, None if y is None else 1 - y, None if x is None else 1 - x] for t, x, y, *_ in b["quotes"]]
            yield dict(day=day, key=key, start=b["start"], quotes=quotes, plays=play[key]["plays"], margin=res[key], sigma=float(past.margin[past.day < day].tail(1500).std()))


def table(sport, delay=60):
    out = []
    for n, g in enumerate(games(sport)):
        pre = [q for q in g["quotes"] if q[0] <= g["plays"][0][0] and q[1] is not None and q[2] is not None and 0 < q[2] - q[1] <= .05]
        if not pre:
            continue
        p0 = (pre[-1][1] + pre[-1][2]) / 2
        sig = g["sigma"] * .93                                         # the market's margin errors are about 7% smaller than the raw spread of margins
        mu = float(Q(np.clip(p0, .01, .99))) * sig
        for r in rows(sport, g["plays"], [q for q in g["quotes"] if q[0] >= g["plays"][0][0]], delay):
            if r["left"] > 0:
                out.append(dict(r, game=n, day=g["day"], won=int(g["margin"] > 0), p=float(np.clip(live_win(r["lead"], mu, sig, r["left"]), .001, .999)), mid=(r["bid"] + r["ask"]) / 2))
    return pd.DataFrame(out)


def test(sport, delay=60):
    d = table(sport, delay)
    if not len(d):
        return None
    y, ll = d.won.to_numpy(), lambda p: -np.log(np.where(d.won == 1, p, 1 - p).clip(1e-3))  # noqa: E731
    a, b = ll(d["mid"]), ll(d.p)
    g = pd.Series(a - b).groupby(d.game).mean()                        # one number a game: minutes of a game are not separate evidence
    mix = {w: float(pd.Series(a - ll(Phi(w * Q(d.p) + (1 - w) * Q(d["mid"].clip(.002, .998))))).groupby(d.game).mean().mean()) for w in (.1, .25, .5)}
    out = dict(sport=sport, games=int(d.game.nunique()), minutes=len(d), first=d.day.min(), last=d.day.max(), brier_kalshi=float(np.mean((d["mid"] - y) ** 2)), brier_formula=float(np.mean((d.p - y) ** 2)),
               loss_kalshi=float(a.mean()), loss_formula=float(b.mean()), formula_better_t=float(g.mean() / g.std() * len(g) ** .5), mix=mix, bets=[])
    for wait in (1, 2):
        for e in EDGES:
            pl = []
            for _, x in d.groupby("game"):
                z = first_bet(x.to_dict("records"), e, wait)
                if z:
                    pl.append((1 if (z["side"] == 1) == bool(x.won.iloc[0]) else 0) / z["cost"] - 1)
            pl = np.array(pl) if pl else np.zeros(0)
            se = pl.std() / max(len(pl), 1) ** .5 if len(pl) else 0
            out["bets"].append(dict(wait=wait, edge=e, bets=len(pl), units=float(pl.sum()), roi=float(pl.mean()) if len(pl) else 0.0, low=float(pl.mean() - 1.645 * se) if len(pl) else 0.0, high=float(pl.mean() + 1.645 * se) if len(pl) else 0.0))
    d["bin"] = (d["mid"] * 10).astype(int).clip(0, 9)
    out["calibration"] = d.groupby("bin").agg(kalshi=("mid", "mean"), won=("won", "mean"), n=("won", "size")).round(4).to_dict("index")
    return out


if __name__ == "__main__":
    r = [x for x in (test("nfl"), test("nba")) if x]
    json.dump(r, open(OUT, "w"), default=float)
    for x in r:
        print({k: v for k, v in x.items() if k not in ("bets", "calibration")})
        print(pd.DataFrame(x["bets"]).round(3).to_string(index=False))
