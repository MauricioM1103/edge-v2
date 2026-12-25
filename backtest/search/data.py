"""Offers: one row for each side of a market at the moment it could be bet.

Columns: game, league, sport, market, side, point, when (early | close), day, slot (kick-off hour),
book (bet365 when another named bookmaker is near it, else the average; or the one saved US price), shop (best named bookmaker's price that another one backs, soccer only),
second (the second-best named price), fair and sharp (average and Pinnacle at that same moment, cut removed by the power method), close_fair (only for tuning and
reporting on early bets), win / lose (share of the stake won or lost), and the signals of features.py.
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import os
import pickle
from concurrent.futures import ProcessPoolExecutor
from typing import List, Optional

import numpy as np
import pandas as pd

from backtest import blacksmith as B
from backtest.search import features as F

DEV_CSV = os.path.join(B.DIR, "csv")
#: bookmakers named in the files. Max, Avg and the Betfair Exchange are not bookmakers you can bet at a fixed price.
NAMED = ("B365", "BW", "IW", "PS", "WH", "VC", "BF", "1XB", "BFD", "BMGM", "BV", "CL", "LB", "PP", "SKB")
TOO_GOOD = 1.15                  # a price this far above the fair one is treated as a typing mistake
BACKED = 0.97                    # the best price counts only if another bookmaker is within 3% of it
EARLY_DAYS = 3                   # first prices are saved up to three days before the game
SUMS = (0.97, 1.20)              # sane totals of 1/price for one bookmaker's market
_num = B._num


def no_vig(prices) -> Optional[List[float]]:
    """Fair chances from one market's prices, by the power method: (1/price)^k with k set so they add to 1.
    Dividing by the total instead leaves longshots looking better than they are."""
    if any(p is None or p <= 1 for p in prices):
        return None
    q = np.log(1 / np.array(prices, float))
    lo, hi = 0.2, 5.0
    for _ in range(50):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if np.exp(k * q).sum() > 1 else (lo, k)
    p = np.exp(k * q)
    return (p / p.sum()).tolist()


def _day(s):
    d, m, y = s.split("/")
    return f"{y if len(y) == 4 else '20' + y}-{m}-{d}"


def _legs(x, c):
    """The three markets at one moment. c is "" for the first saved prices and "C" for the closing ones."""
    line = _num(x.get("AHh" if c == "" else "AHCh"))
    out = [("h2h", (("home", None, "H"), ("draw", None, "D"), ("away", None, "A")), NAMED, "PS"),
           ("totals", (("over", 2.5, ">2.5"), ("under", 2.5, "<2.5")), ("B365", "P"), "P")]
    if line is not None:
        out.append(("spreads", (("home", line, "AHH"), ("away", -line, "AHA")), ("B365", "P"), "P"))
    return out


def _market(x, c, market, legs, books, pin):
    avg = [_num(x.get("Avg" + c + k)) for _, _, k in legs]
    fair = no_vig(avg)
    book = [_num(x.get("B365" + c + k)) for _, _, k in legs]
    if fair is None or any(b is None or b <= 1 for b in book) or not SUMS[0] <= sum(1 / b for b in book) <= SUMS[1]:
        return None
    if any(not 0.75 <= b * f <= TOO_GOOD for b, f in zip(book, fair)):
        return None
    sharp = no_vig([_num(x.get(pin + c + k)) for _, _, k in legs]) or [np.nan] * len(legs)
    shop, second, seen = [], [], []
    for (_, _, k), b, f, a in zip(legs, book, fair, avg):
        p = [_num(x.get(n + c + k)) for n in books]
        p = sorted((q for q in p if q is not None and 0.75 <= q * f <= TOO_GOOD), reverse=True)
        low = min(a, b)                                 # what is left when nobody backs a price: the average, or less
        backed = [hi for hi, lo in zip(p, p[1:]) if lo >= BACKED * hi]
        seen.append(b if sum(q >= BACKED * b for q in p) >= 2 else low)
        shop.append(max(backed + [low]))
        second.append(min(shop[-1], p[1] if len(p) > 1 else low))
    return seen, shop, second, fair, sharp


def _league(args) -> List[dict]:
    lg, files, start = args
    games = []
    for f in files:
        with open(f, encoding="utf-8-sig", errors="replace") as fh:
            for x in csv.DictReader(fh):
                if x.get("HomeTeam") and x.get("Date") and _num(x.get("FTHG")) is not None and _num(x.get("FTAG")) is not None:
                    x["_day"] = _day(x["Date"])
                    games.append(x)
    games.sort(key=lambda x: x["_day"])
    H, S = B.History(), F.Shots()
    for x in games:
        H.add(x["_day"], x["HomeTeam"], x["AwayTeam"], int(float(x["FTHG"])), int(float(x["FTAG"])))
        a, b = _num(x.get("HST")), _num(x.get("AST"))
        if a is not None and b is not None:
            S.add(x["_day"], x["HomeTeam"], x["AwayTeam"], a, b)
    out = []
    for x in games:
        day = x["_day"]
        if day < start:
            continue
        hs, as_ = int(float(x["FTHG"])), int(float(x["FTAG"]))
        hour = (x.get("Time") or "12:00").split(":")
        head = dict(game=f"{lg}|{day}|{x['HomeTeam']}", league=lg, sport="soccer", day=day, slot=int(hour[0]) + int(hour[1]) / 60)
        kept = {}
        for c in ("", "C"):
            for market, legs, books, pin in _legs(x, c):
                m = _market(x, c, market, legs, books, pin)
                if m:
                    kept[c, market] = (legs, *m)
        for c, when in (("", "early"), ("C", "close")):
            rows = []
            one = kept.get((c, "h2h"))
            for market in ("h2h", "totals", "spreads"):
                if (c, market) not in kept:
                    continue
                legs, book, shop, second, fair, sharp = kept[c, market]
                other = kept.get(("" if c else "C", market))
                same = other is not None and [q[1] for q in other[0]] == [q[1] for q in legs]
                for i, (side, pt, _k) in enumerate(legs):
                    if market == "spreads":
                        fav = B.gives_goals(pt, one is not None and one[4][0 if side == "home" else 2] >= max(one[4][0], one[4][2]))
                    else:
                        fav = side in ("home", "away") and fair[i] == max(fair[0], fair[-1])
                    w, l = F.shares(market, side, pt, hs, as_)
                    rows.append(dict(head, when=when, market=market, side=side, point=pt, book=book[i], shop=shop[i], second=second[i], fair=fair[i],
                                     sharp=sharp[i], fav=fav, win=w, lose=l,
                                     move=(fair[i] - other[4][i]) * 100 if c and same else np.nan,
                                     close_fair=other[4][i] if not c and same else np.nan))
            cut = day if c else (dt.date.fromisoformat(day) - dt.timedelta(days=EARLY_DAYS)).isoformat()
            out += F.describe(H, S, x["HomeTeam"], x["AwayTeam"], day, cut, rows)
    return out


def _frame(rows) -> pd.DataFrame:
    t = pd.DataFrame(rows)
    for c in ("point", "move", "close_fair", "h2h", "rate25", "rate5", "ew", "el", "sw", "sl", "shop"):
        t[c] = t[c].astype(float)
    return t.sort_values(["day", "game", "when", "market", "side"], kind="stable").reset_index(drop=True)


def soccer_offers(folder: str = DEV_CSV, start: str = B.SOCCER_START, jobs: int = 1) -> pd.DataFrame:
    by: dict = {}
    for f in sorted(glob.glob(os.path.join(folder, "*.csv"))):
        by.setdefault(os.path.basename(f).split("_")[0], []).append(f)
    todo = [(lg, fs, start) for lg, fs in by.items()]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as ex:
            parts = list(ex.map(_league, todo))
    else:
        parts = [_league(a) for a in todo]
    return _frame([r for p in parts for r in p])


def us_offers(rows: Optional[List[dict]] = None) -> pd.DataFrame:
    """The saved US prices (backtest/blacksmith.py build). One price a game, close to game time."""
    if rows is None:
        with open(os.path.join(B.DIR, "rows.pkl"), "rb") as f:
            rows = [r for r in pickle.load(f) if r["sport"] != "soccer"]
    n = pd.DataFrame([(r["game"], r["market"], 1 / r["dec"]) for r in rows], columns=["g", "m", "s"]).groupby(["g", "m"]).s.agg(["size", "sum"])
    ok = set(n[(n["size"] == 2) & n["sum"].between(*SUMS)].index)
    nan = lambda v: np.nan if v is None else v  # noqa: E731
    out = []
    for r in rows:
        if (r["game"], r["market"]) not in ok:
            continue
        e = nan(r["est"])
        out.append(dict(game=r["game"], league=r["sport"], sport=r["sport"], day=r["day"], slot=24.0, when="close", market=r["market"],
                        side=r["side"], point=nan(r["point"]), book=r["dec"], shop=np.nan, second=r["dec"], fair=r["fair"], sharp=np.nan, fav=bool(r["fav"]),
                        win=max(r["pl"], 0) / (r["dec"] - 1), lose=max(-r["pl"], 0.0), move=nan(r["move"]), close_fair=np.nan,
                        ew=e, el=1 - e, sw=np.nan, sl=np.nan, rate25=nan(r["rate25"]), rate5=nan(r["rate5"]), h2h=nan(r["h2h"]),
                        crowd=bool(r["crowd_ok"]), rest=bool(r["rest_ok"])))
    return _frame(out)


# ------------------------------------------------------------------ made-up results
def groups(t):
    """A number for each market of each game at each moment."""
    return t.groupby(["game", "market", "when"], sort=False).ngroup().to_numpy()


def null_pl(t: pd.DataFrame, tier: str, seed: int, g: Optional[np.ndarray] = None) -> np.ndarray:
    """Profit per unit in a made-up break-even game: one side of each market wins, in step with 1/price,
    and winners are paid so that every bet is worth exactly zero."""
    g = groups(t) if g is None else g
    dec = t[tier].to_numpy(float)
    total = np.bincount(g, 1 / dec)[g]
    p = 1 / dec / total
    o = np.argsort(g, kind="stable")
    cs = np.cumsum(p[o])
    lo = np.empty(len(t))
    lo[o] = cs - p[o]                                   # each market's chances add to 1, so its first side starts at g
    u = np.random.default_rng(seed).random(g.max() + 1)[g]
    x = lo - np.floor(lo + 1e-7)
    x = np.where(x < 1e-6, 0.0, x)
    last = np.empty(len(t), bool)
    last[o] = np.r_[g[o][1:] != g[o][:-1], True]
    won = (u >= x) & ((u < x + p) | last)
    return np.where(won, dec * total - 1, -1.0)


def null_clv(t: pd.DataFrame, tier: str, seed: int, g: Optional[np.ndarray] = None) -> np.ndarray:
    """Price taken against a made-up closing price that no side is better placed for: the break-even chance
    plus the line move of another game with similar odds, paid so that the average is zero. NaN where a real one is missing."""
    g = groups(t) if g is None else g
    dec = t[tier].to_numpy(float)
    total = np.bincount(g, 1 / dec)[g]
    base = 1 / dec / total
    move = (t.close_fair - t.fair).to_numpy(float)
    fair, mk = t.fair.to_numpy(float), t.market.to_numpy()
    out, rng = np.full(len(t), np.nan), np.random.default_rng(seed)
    have = np.flatnonzero(~np.isnan(move))
    have = have[np.argsort(g[have], kind="stable")]         # sides of a market sit together, in the same order
    for m in np.unique(mk[have]):
        k = 3 if m == "h2h" else 2
        r = have[mk[have] == m].reshape(-1, k)
        r = r[np.argsort(fair[r[:, 0]], kind="stable")]
        for a in range(0, len(r), 200):
            b = r[a:a + 200]
            d = move[b] - move[b].mean(0)
            out[b] = dec[b] * total[b] * (base[b] + d[rng.permutation(len(b))]) - 1
    return out
