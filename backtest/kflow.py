"""Ten ways to look for sharp money in Kalshi's trade tape, tuned on early games and scored once on sealed ones.

Kalshi data only (kflow_data). A contest has two teams, A and B. Money for A is what buyers paid for Yes on A plus
No on B. In soccer the draw market is left out, each team is bet at its own price, and a draw loses either way. Only the side that took the price is visible,
so this measures aggressive money, not identified bettors. Rules: docs/superpowers/plans/2026-12-24-kalshi-sharp-money.md
"""
from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional

import numpy as np

from backtest import kflow_data as K

SEAL = K.ts("2026-07-01T00:00:00Z")
HALF = K.ts("2026-01-01T00:00:00Z")
TIMES = (60, 30, 10)
MIN_ORDER = (0, 5, 25)
LOOSE = {"atp", "wta", "ufc", "boxing"}          # start times are loose: always bet an hour early
SPORT = {"nfl": "Football", "ncaaf": "Football", "cfl": "Football", "nba": "Basketball", "ncaab": "Basketball", "ncaaw": "Basketball",
         "wnba": "Basketball", "mlb": "Baseball", "nhl": "Hockey", "atp": "Tennis", "wta": "Tennis", "ufc": "Fights", "boxing": "Fights"}
SHARED = {"usd": 500, "before": 10, "min_order": 0, "lo": .05, "hi": .95, "spread": .05}
NAMES = ["Most money", "More money than bets", "Bigger average bet", "Very large orders", "Price against the crowd",
         "Late money", "Sudden bursts", "Large orders that held", "Against small bets", "Combined score"]
#: (own settings, shared settings tried after them)
GRID = [
    ([{"x": x} for x in (.55, .65, .75, .85)], [{"usd": v} for v in (500, 2000, 10000)]),
    ([{"x": x} for x in (.05, .10, .20, .30)], [{"before": v} for v in (10, 30, 60)]),
    ([{"x": x} for x in (1.5, 2, 3, 5)], [{"min_order": v} for v in MIN_ORDER]),
    ([{"q": q} for q in (5, 2, 1)], [{"lo": .05, "hi": .95}, {"lo": .20, "hi": .80}]),
    ([{"x": x, "y": y} for x in (.55, .65) for y in (.01, .03)], [{"spread": v} for v in (.05, .02)]),
    ([{"L": L, "y": y} for L in (60, 180) for y in (.10, .20)], []),
    ([{"x": x} for x in (10, 30, 60)], []),
    ([{"h": h} for h in (15, 30, 60)], []),
    ([{"small": a, "y": y} for a in (25, 100) for y in (.65, .80)], []),
    ([{"x": x} for x in (0.0, .01, .02)], []),
]
MIN_BETS, MIN_SEALED = 300, 100
T0, T1, A, CON, USD, PX, MKT = range(7)          # columns of an order
FIELDS = ["bid", "ask", "bbid", "bask", "n", "usd", "money", "cons", "bets", "ratio", "big5", "big2", "big1", "move", "late60", "late180", "burst", "burst_side",
          "held15", "held30", "held60", "small25", "small100"]
BINS = 400


# --- one contest --------------------------------------------------------------
def merge_orders(t: np.ndarray, gap_ms: int = 50) -> np.ndarray:
    """Fills on one side of one market, each within gap_ms of the last, are one order. Block trades are dropped."""
    t = t[t[:, 4] == 0]
    if not len(t):
        return np.zeros((0, 7))
    out = []
    for yes in (1, 0):
        s = t[t[:, 3] == yes]
        if not len(s):
            continue
        con, px = s[:, 2] / 100.0, (s[:, 1] if yes else 10000 - s[:, 1]) / 1e4
        cut = np.flatnonzero(np.r_[True, np.diff(s[:, 0]) > gap_ms])
        last = np.r_[cut[1:], len(s)] - 1
        out.append(np.column_stack([s[cut, 0] / 1000.0, s[last, 0] / 1000.0, np.full(len(cut), yes), np.add.reduceat(con, cut),
                                    np.add.reduceat(con * px, cut), s[last, 1] / 1e4, np.zeros(len(cut))]))
    o = np.concatenate(out)
    return o[np.argsort(o[:, T0], kind="stable")]


def contest_orders(a: np.ndarray, b: np.ndarray, separate: bool = False) -> np.ndarray:
    """Orders for team A; b is team B's market, turned around, so a higher PX is always good for A. separate: in soccer
    the two prices do not add to $1, so each market's prices are only ever compared with its own."""
    oa, ob = merge_orders(a), merge_orders(b)
    ob[:, MKT] = float(separate)
    ob[:, A], ob[:, PX] = 1 - ob[:, A], 1 - ob[:, PX]
    o = np.concatenate([oa, ob])
    return o[np.argsort(o[:, T0], kind="stable")]


def quote_at(candles: list, t: float) -> Optional[tuple]:
    last = None
    for c in candles:
        if t - 1800 <= c[0] <= t:
            last = c
    if last is None or last[1] is None or last[2] is None or not 0 < last[1] < last[2] < 1:
        return None
    return last[1], last[2]


def fee_rate(league: str, start: float) -> float:
    """Kalshi's published taker rate: 0.07, halved for baseball winners from 2026-08-07 to 2026-12-14."""
    return .035 if league == "mlb" and K.ts("2026-08-07T04:59:45Z") <= start < K.ts("2026-12-14T01:16:00Z") else .07


def bin_of(usd: np.ndarray) -> np.ndarray:
    return np.clip((np.log10(np.maximum(usd, .01)) + 2) * 45, 0, BINS - 1).astype(int)


def large_cut(hist: np.ndarray, q: float) -> Optional[float]:
    """Dollars that only the top share q of these orders reach; None without 200 orders to judge by."""
    if hist.sum() < 200:
        return None
    above = np.cumsum(hist[::-1])[::-1]
    i = int(np.argmax(above <= hist.sum() * q))
    return 10 ** (i / 45 - 2)


def _net(o: np.ndarray) -> float:
    tot = o[:, USD].sum()
    return float((o[:, USD] * (2 * o[:, A] - 1)).sum() / tot) if tot > 0 else np.nan


def _price(o: np.ndarray, t: float) -> float:
    i = np.searchsorted(o[:, T0], t, side="left") - 1
    return float(o[i, PX]) if i >= 0 else np.nan


def _move(books: list, t0: float, t1: float) -> float:
    v = [_price(b, t1) - _price(b, t0) for b in books]
    v = [x for x in v if np.isfinite(x)]
    return float(np.mean(v)) if v else np.nan


def signals(o: np.ndarray, t: float, min_order: float, cuts: Dict[int, Optional[float]]) -> dict:
    """Every rule's number for side A, from orders finished before t. n and usd count all orders; the rest skip small ones."""
    s = {k: np.nan for k in FIELDS}
    o = o[o[:, T1] < t]
    s["n"], s["usd"] = len(o), float(o[:, USD].sum())
    books = [o[o[:, MKT] == 0], o[o[:, MKT] == 1]]
    o = o[o[:, USD] >= min_order]
    if not len(o):
        return s
    a = o[:, A] == 1
    s["money"], s["cons"], s["bets"] = o[a, USD].sum() / o[:, USD].sum(), o[a, CON].sum() / o[:, CON].sum(), a.mean()
    if a.sum() >= 5 and (~a).sum() >= 5:
        s["ratio"] = o[a, USD].mean() / o[~a, USD].mean()
    for q in (5, 2, 1):
        if cuts.get(q):
            s[f"big{q}"] = _net(o[o[:, USD] >= cuts[q]])
    s["move"] = _move(books, t - 6 * 3600, t)
    for L in (60, 180):
        late = o[:, T0] >= t - L * 60
        if late.sum() >= 10 and (~late).sum() >= 10:
            s[f"late{L}"] = o[late & a, USD].sum() / o[late, USD].sum() - o[~late & a, USD].sum() / o[~late, USD].sum()
    span = 24 * 3600 // 300
    k = ((t - o[:, T0]) // 300).astype(int)
    w = np.bincount(k[k < span], weights=o[k < span, USD], minlength=span)
    if w.sum() > 0:
        j = int(np.argmax(w))
        s["burst"], s["burst_side"] = w[j] / w.mean(), _net(o[k == j])
    if cuts.get(2):
        big = o[o[:, USD] >= cuts[2]]
        for h in (15, 30, 60):
            keep = [r for r in big if r[T1] + h * 60 < t and (_price(books[int(r[MKT])], r[T1] + h * 60) - r[PX]) * (2 * r[A] - 1) >= -1e-9]
            if keep:
                s[f"held{h}"] = _net(np.array(keep))
    for x in (25, 100):
        sm = o[:, USD] < x
        if sm.sum() >= 50:
            s[f"small{x}"] = a[sm].mean()
    return s


# --- the table of games -------------------------------------------------------
def empty(n: int) -> dict:
    return {"league": np.empty(n, dtype="U12"), "event": np.zeros(n, dtype=np.int64), "start": np.zeros(n), "value": np.full(n, np.nan), "value_b": np.full(n, np.nan),
            "at": {(t, m): {k: np.full(n, np.nan) for k in FIELDS} for t in TIMES for m in MIN_ORDER}}


def take(X: dict, mask: np.ndarray) -> dict:
    return {**{k: X[k][mask] for k in ("league", "event", "start", "value", "value_b")}, "at": {c: {k: v[mask] for k, v in d.items()} for c, d in X["at"].items()}}


def day_of(start: np.ndarray) -> np.ndarray:
    return ((np.asarray(start) - 8 * 3600) // 86400).astype(int)


def _col(X: dict, k: str, sh: dict) -> np.ndarray:
    """One signal at the bet time in force: tennis and fights an hour before, the rest as set."""
    loose = np.isin(X["league"], list(LOOSE))
    return np.where(loose, X["at"][60, sh["min_order"]][k], X["at"][sh["before"], sh["min_order"]][k])


# --- the ten rules ------------------------------------------------------------
def _rule(X: dict, test: int, own: dict, sh: dict, model=None):
    """(side: 1 = A, -1 = B, 0 = no bet; strength of the signal)."""
    c = lambda k: _col(X, k, sh)
    with np.errstate(invalid="ignore", divide="ignore"):
        if test in (1, 11):
            v = c("money" if test == 1 else "cons") - .5
            hit, x = v, own["x"] - .5
        elif test in (2, 12):
            hit, x = c("money" if test == 2 else "cons") - c("bets"), own["x"]
        elif test in (3, 13):
            r = c("ratio") if test == 3 else (c("cons") / (1 - c("cons"))) / (c("bets") / (1 - c("bets")))
            r = np.where(np.isfinite(c("ratio")), r, np.nan)
            hit, x = np.log(r), math.log(own["x"])
        elif test == 4:
            hit, x = c(f"big{own['q']}"), .5
        elif test == 5:
            crowd, mv = c("bets"), c("move")
            side = np.where((crowd >= own["x"]) & (mv <= -own["y"] + 1e-9), -1, np.where((1 - crowd >= own["x"]) & (mv >= own["y"] - 1e-9), 1, 0))
            return side, np.nan_to_num(abs(mv))
        elif test == 6:
            hit, x = c(f"late{own['L']}"), own["y"]
        elif test == 7:
            d, b = c("burst_side"), c("burst")
            return np.where((b >= own["x"]) & (abs(d) >= .2 - 1e-9), np.sign(np.nan_to_num(d)), 0).astype(int), np.nan_to_num(b)
        elif test == 8:
            hit, x = c(f"held{own['h']}"), .5
        elif test == 9:
            hit, x = -(c(f"small{own['small']}") - .5), own["y"] - .5
        else:
            a, b = c("ask"), c("bask")
            (pa, pb), rate = predict(X, sh, model), _fees(X)
            ea, eb = pa - a - rate * a * (1 - a), pb - b - rate * b * (1 - b)
            side = np.where(np.maximum(ea, eb) >= own["x"], np.where(ea >= eb, 1, -1), 0)
            return side, np.nan_to_num(np.maximum(ea, eb), nan=-9)
        return np.where(abs(hit) >= x - 1e-9, np.sign(np.nan_to_num(hit)), 0).astype(int), np.nan_to_num(abs(hit))


def _fees(X: dict) -> np.ndarray:
    return np.array([fee_rate(l, s) for l, s in zip(X["league"], X["start"])]) if len(X["start"]) else np.zeros(0)


def eligible(X: dict, side: np.ndarray, sh: dict) -> np.ndarray:
    bid, pay = np.where(side > 0, _col(X, "bid", sh), _col(X, "bbid", sh)), np.where(side > 0, _col(X, "ask", sh), _col(X, "bask", sh))
    with np.errstate(invalid="ignore"):
        return ((side != 0) & (_col(X, "n", sh) >= 20) & (_col(X, "usd", sh) >= sh["usd"]) & (pay - bid <= sh["spread"] + 1e-9)
                & (pay >= sh["lo"] - 1e-9) & (pay <= sh["hi"] + 1e-9))


def _result(X: dict, i: np.ndarray, side: np.ndarray, sh: dict) -> dict:
    side = side[i]
    bid = np.where(side > 0, _col(X, "bid", sh)[i], _col(X, "bbid", sh)[i])
    pay = np.where(side > 0, _col(X, "ask", sh)[i], _col(X, "bask", sh)[i])
    won, mid = np.where(side > 0, X["value"][i], X["value_b"][i]), (bid + pay) / 2
    cost = pay + _fees(X)[i] * pay * (1 - pay)
    return {"i": i, "side": side, "ask": pay, "won": won, "gross": won - mid, "net": won - cost, "cost": cost, "day": day_of(X["start"][i]),
            "sport": np.array([SPORT.get(l, "Soccer") for l in X["league"][i]]), "start": X["start"][i],
            "before": np.where(np.isin(X["league"][i], list(LOOSE)), 60, sh["before"])}


def pick(X: dict, test: int, own: dict, sh: dict, model=None) -> dict:
    """The bets one rule makes: at most one per game."""
    side, strength = _rule(X, test, own, sh, model)
    i = np.flatnonzero(eligible(X, side, sh))
    i = i[np.lexsort((-strength[i], X["event"][i]))]
    i = np.sort(i[np.r_[True, np.diff(X["event"][i]) != 0]]) if len(i) else i
    return _result(X, i, side, sh)


# --- scoring ------------------------------------------------------------------
def _mean_se(v: np.ndarray, day: np.ndarray):
    """Mean and its error with whole days as the unit."""
    n = len(v)
    if n < 2:
        return (float(v.mean()) if n else 0.0), float("inf")
    m = v.mean()
    _, k = np.unique(day, return_inverse=True)
    g = np.bincount(k, weights=v - m)
    d = len(g)
    return float(m), float(math.sqrt((g ** 2).sum() * d / max(d - 1, 1)) / n) if d > 1 else float("inf")


def _p(t: float) -> float:
    return .5 * math.erfc(t / math.sqrt(2))


def price_control(X: dict, sh: dict) -> dict:
    """What an ordinary eligible side returned, by sport and 5c price band, on the games given."""
    out: Dict[tuple, list] = {}
    for s in (1, -1):
        side = np.full(len(X["start"]), s)
        b = _result(X, np.flatnonzero(eligible(X, side, sh)), side, sh)
        for key in {(a, int(k)) for a, k in zip(b["sport"], b["ask"] * 100 // 5)}:
            m = (b["sport"] == key[0]) & (b["ask"] * 100 // 5 == key[1])
            v = out.setdefault(key, [0, 0.0])
            v[0] += int(m.sum())
            v[1] += float(b["gross"][m].sum())
    return {f"{a}|{k}": v[1] / v[0] for (a, k), v in out.items() if v[0] >= 30}


def score(b: dict, control: Optional[dict] = None) -> dict:
    n = len(b["i"])
    if not n:
        return {"n": 0, "days": 0, "win": None, "breakeven": None, "predicts": 0.0, "pays": 0.0, "roi": 0.0, "range": [0, 0], "t": 0.0, "p": None, "beyond": 0.0, "beyond_p": None}
    pays, se = _mean_se(b["net"], b["day"])
    out = {"n": n, "days": len(set(b["day"].tolist())), "win": round(100 * float(b["won"].mean()), 1), "breakeven": round(100 * float(b["cost"].mean()), 1),
           "predicts": round(100 * float(b["gross"].mean()), 2), "pays": round(100 * pays, 2), "roi": round(100 * float((b["net"] / b["cost"]).mean()), 1),
           "range": [round(100 * (pays - 1.645 * se), 2), round(100 * (pays + 1.645 * se), 2)] if se < 9 else [None, None],
           "t": round(pays / se, 2), "p": _p(pays / se), "detect": round(100 * (2.576 + .842) * se, 1) if se < 9 else None}
    if control is not None:
        base = np.array([control.get(f"{s}|{int(a)}", 0.0) for s, a in zip(b["sport"], b["ask"] * 100 // 5)])
        m, e = _mean_se(b["gross"] - base, b["day"])
        out.update(beyond=round(100 * m, 2), beyond_t=round(m / e, 2), beyond_p=_p(m / e))
    return out


def holm(ps: List[Optional[float]], m: int) -> List[float]:
    v = [1.0 if p is None else p for p in ps]
    out, top = [1.0] * len(v), 0.0
    for r, i in enumerate(sorted(range(len(v)), key=v.__getitem__)):
        top = max(top, min(1.0, (m - r) * v[i]))
        out[i] = top
    return out


# --- test 10: one score from the nine -----------------------------------------
def _features(X: dict, sh: dict) -> np.ndarray:
    c = lambda k: _col(X, k, sh)
    with np.errstate(invalid="ignore", divide="ignore"):
        f = [c("money") - .5, c("money") - c("bets"), np.log(c("ratio")), c("big2"), c("move") * (abs(c("bets") - .5) >= .05) * (np.sign(c("move")) != np.sign(c("bets") - .5)),
             c("late60"), c("burst_side") * np.log10(np.maximum(c("burst"), 1)), c("held30"), .5 - c("small100")]
    return np.clip(np.nan_to_num(np.column_stack(f), nan=0.0, posinf=0, neginf=0), -5, 5)


def _logit(X: dict, sh: dict, b: str = "") -> np.ndarray:
    mid = np.clip((_col(X, b + "bid", sh) + _col(X, b + "ask", sh)) / 2, .01, .99)
    return np.log(mid / (1 - mid))


def fit(X: dict, sh: dict, l2: float = 25.0) -> dict:
    """Logistic regression that starts from the market's own price, so it can only learn what the price misses."""
    ok = eligible(X, np.ones(len(X["start"]), int), dict(sh, lo=0, hi=1)) & np.isfinite(X["value"])
    f, z, y = _features(X, sh)[ok], _logit(X, sh)[ok], X["value"][ok]
    sd = np.where(f.std(0) > 1e-9, f.std(0), 1.0) if len(f) else np.ones(9)
    f, w = f / sd, np.zeros(9)
    for _ in range(25 if len(f) else 0):
        p = 1 / (1 + np.exp(-(z + f @ w)))
        step = np.linalg.solve((f * (p * (1 - p))[:, None]).T @ f + l2 * np.eye(9), f.T @ (y - p) - l2 * w)
        w = w + step
        if abs(step).max() < 1e-8:
            break
    return {"w": w.tolist(), "sd": sd.tolist()}


def predict(X: dict, sh: dict, model) -> np.ndarray:
    """Each team's chance, as two rows: A then B. What helps A hurts B by the same amount."""
    if isinstance(model, np.ndarray):
        return model
    push = _features(X, sh) / np.array(model["sd"]) @ np.array(model["w"])
    return 1 / (1 + np.exp(-np.stack([_logit(X, sh) + push, _logit(X, sh, "b") - push])))


def _forward(X: dict, sh: dict) -> np.ndarray:
    """Each month predicted by a score fitted on earlier months only; the first four months are not bet."""
    month = np.array([int(np.datetime64(int(s), "s").astype("datetime64[M]").astype(int)) for s in X["start"]])
    p = np.full((2, len(month)), np.nan)
    for m in sorted(set(month))[4:]:
        now = month == m
        part = take(X, now)
        p[:, now] = predict(part, sh, fit(take(X, month < m), sh))
    return p


GAPS = ((0, .05), (.05, .1), (.1, .2), (.2, .3), (.3, .5), (.5, 1.01))


def gap_table(X: dict) -> List[dict]:
    """How often the side with a bigger share of money than of bets won, by the size of that gap (it can still hold under half the money).
    A description of the opened games, not an eleventh test: every step is listed and none was chosen for its result."""
    sh = dict(SHARED)
    money, bets = _col(X, "money", sh), _col(X, "bets", sh)
    gap = money - bets
    side = np.where(np.nan_to_num(gap) >= 0, 1, -1)
    ok, size, out = eligible(X, side, sh) & np.isfinite(gap), np.abs(np.nan_to_num(gap)), []
    for lo, hi in GAPS:
        i = np.flatnonzero(ok & (size >= lo) & (size < hi))
        row = {"lo": round(100 * lo), "hi": min(100, round(100 * hi)), "n": len(i)}
        if len(i):
            b = _result(X, i, side, sh)
            s, (_, se) = score(b), _mean_se(b["gross"], b["day"])
            share = lambda v: round(100 * float(np.where(side > 0, v, 1 - v)[i].mean()))
            row.update(win=s["win"], said=round(100 * float((b["won"] - b["gross"]).mean()), 1), need=s["breakeven"],
                       luck=round(100 * 1.645 * se, 1) if se < 9 else None, money=share(money), bets=share(bets))
        else:
            row.update(win=None, said=None, need=None, luck=None, money=None, bets=None)
        out.append(row)
    return out


# --- the ladder ---------------------------------------------------------------
def _best(X: dict, test: int, tries: List[tuple], model=None):
    """The highest t among settings with 300+ bets that also beat the midpoint in both halves; else None."""
    got = []
    for own, sh in tries:
        b = pick(X, test, own, sh, model)
        early = b["start"] < HALF
        both = len(b["i"]) >= MIN_BETS and early.any() and (~early).any() and b["gross"][early].mean() > 0 and b["gross"][~early].mean() > 0
        got.append((score(b), both, own, sh))
    good = [g for g in got if g[1]]
    return (max(good, key=lambda g: g[0]["t"]) if good else None), got


def ladder(X: dict) -> dict:
    """Tune the ten tests in order, each starting from the shared settings the last one left behind."""
    if len(X["start"]) and X["start"].max() >= SEAL:
        raise ValueError("a sealed game reached the tuning step")
    sh, tests, final = dict(SHARED), [], None
    for k, (own, shared) in enumerate(GRID, 1):
        model = _forward(X, sh) if k == 10 else None
        best, got = _best(X, k, [(o, sh) for o in own], model)
        s, _, o, _ = best or got[0]
        tried = [{"own": g[2], "n": g[0]["n"], "pays": g[0]["pays"], "t": g[0]["t"], "held_up": bool(g[1])} for g in got]
        changed = None
        if shared:
            b2, g2 = _best(X, k, [(o, dict(sh, **v)) for v in shared])
            tried += [{"shared": v, "n": g[0]["n"], "pays": g[0]["pays"], "t": g[0]["t"], "held_up": bool(g[1])} for v, g in zip(shared, g2)]
            if b2 and b2[3] != sh and b2[0]["t"] >= s["t"] + .25:
                changed = {a: v for a, v in b2[3].items() if sh[a] != v}
                sh = b2[3]
        if k == 10:
            final = fit(X, sh)
        ctl = price_control(X, sh)
        b = pick(X, k, o, sh, model)
        t = {"test": k, "name": NAMES[k - 1], "own": o, "shared": dict(sh), "changed": changed, "qualified": bool(best), "tuning": score(b, ctl), "control": ctl, "tried": tried}
        if k <= 3:
            t["contracts"] = score(pick(X, 10 + k, o, sh), ctl)
        tests.append(t)
    return {"tests": tests, "model": final}


def freeze(L: dict, path: str) -> None:
    with open(path, "x", encoding="utf-8") as f:
        json.dump(L, f, indent=1)


def open_seal(X: dict, path: str) -> dict:
    """Score the frozen tests on the sealed games. Works once per frozen file."""
    with open(path, encoding="utf-8") as f:
        L = json.load(f)
    if L.get("opened"):
        raise RuntimeError("the sealed games were already opened with these settings")
    if len(X["start"]) and X["start"].min() < SEAL:
        raise ValueError("a tuning game is among the sealed ones")
    L["opened"] = True
    with open(path, "w", encoding="utf-8") as f:
        json.dump(L, f, indent=1)
    out = []
    for t in L["tests"]:
        k, sh, ctl = t["test"], t["shared"], t["control"]
        go = lambda Y, s=sh: pick(Y, k, t["own"], s, L["model"] if k == 10 else None)
        b = go(X)
        part = lambda m: {a: v[m] for a, v in b.items()}
        sports = sorted(set(b["sport"].tolist()))
        curve = np.cumsum((b["net"] / b["cost"])[np.argsort(b["start"], kind="stable")]) if len(b["i"]) else np.zeros(0)
        t = dict(t, n=len(b["i"]), sealed=score(b, ctl), hour=score(go(X, dict(sh, before=60)), ctl), no_loose=score(part(~np.isin(b["sport"], ["Tennis", "Fights"])), ctl),
                 by_sport={s: score(part(b["sport"] == s), ctl) for s in sports}, without={s: score(part(b["sport"] != s), ctl)["pays"] for s in sports},
                 curve=[round(float(v), 1) for v in curve[np.linspace(0, len(curve) - 1, min(60, len(curve))).astype(int)]] if len(curve) else [])
        if k <= 3:
            t["contracts_sealed"] = score(pick(X, 10 + k, t["own"], sh), ctl)
        out.append(t)
    few = [t["n"] < MIN_SEALED for t in out]
    pay = holm([None if f else t["sealed"]["p"] for t, f in zip(out, few)], 10)
    bey = holm([None if f else t["sealed"]["beyond_p"] for t, f in zip(out, few)], 10)
    for t, f, a, b in zip(out, few, pay, bey):
        s = t["sealed"]
        t["adjusted"] = {"pays": round(a, 4), "beyond": round(b, 4)}
        flips = t["hour"]["pays"] <= 0 or t["no_loose"]["pays"] <= 0
        t["fragile"] = [x for x, v in t["without"].items() if (v > 0) != (s["pays"] > 0)]
        t["verdict"] = ("Too few" if f else "Pays" if a < .05 and s["beyond"] > 0 and not flips
                        else "Predicts, but not enough to pay" if b < .05 else "Not shown")
        t.pop("control")
    return {"tests": out, "model": L["model"]}
