"""One new backtest for each of the three crews, over the same games and dates.

The version 1 app kept a win probability for every game, worked out in date
order from earlier games only. Nothing else in this dashboard uses them. Here
they are joined to the lab's saved prices and each crew is asked one question:

  handicapper   do its picks do better when the old model agrees?
  trial         in which sport is the old model a better check than form?
  factory       which gate could the old model replace?

The comparisons and the verdict were written down before any result was seen:
docs/superpowers/specs/2026-12-22-three-crews-design.md. Moneylines only (the
old model rates winners), one unit a bet, no network, no credits.
"""
from __future__ import annotations

import collections
import json
import os
from typing import Callable, Dict, List, Optional

import numpy as np

from backtest import lab as L
from calc import handicapper as H
from calc import trial as T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "crew_backtest.json")
SPORTS = ("mlb", "nhl", "epl", "nfl")
START, END = "2024-12-12", "2026-09-27"
PER_DAY = 8
MIN_BETS = 50
#: What the design says each side of each comparison holds. The tool will not write a file that differs.
EXPECTED = {
    "handicapper": {"agrees": 210, "disagrees": 237},
    "trial": {"mlb": (362, 403, 187), "nhl": (108, 90, 40), "epl": (14, 20, 7), "nfl": (11, 10, 5)},
    "factory": {"as_is": 447, "price": 285, "sharp": 375, "form": 454, "checks": 214},
}


# ------------------------------------------------------------------ the join
def join(offers: List[dict], predictions: Dict[str, List[dict]], same: Callable[[str, str], bool]) -> List[dict]:
    """Moneyline offers with `old`, the old model's chance of that side. A game needs exactly one prediction for
    the same teams on the same day; anything else is dropped, never guessed."""
    by = {sp: collections.defaultdict(list) for sp in predictions}
    for sp, ps in predictions.items():
        for p in ps:
            by[sp][str(p["date"])[:10]].append(p)
    found: Dict[str, Optional[dict]] = {}
    out = []
    for o in offers:
        if o.get("market") != "h2h" or o.get("sport") not in by:
            continue
        gid = o["game_id"]
        if gid not in found:
            hits = [p for p in by[o["sport"]].get(o["day"], []) if same(p["home"], o["home_team"]) and same(p["away"], o["away_team"])]
            found[gid] = hits[0] if len(hits) == 1 else None
        p = found[gid]
        if p is None:
            continue
        old = {"home": p["p_home"], "away": p.get("p_away", 1.0 - p["p_home"]), "draw": p.get("p_draw")}.get(o["side"])
        if old is not None:
            out.append(dict(o, old=float(old)))
    return out


# ------------------------------------------------------------------ who bets what
def agrees(o: dict) -> bool:
    """The old model gives this side at least the chance its price needs to break even."""
    return o["old"] >= 1.0 / o["dec"]


def gates(o: dict, r: dict) -> Dict[str, bool]:
    return {"price": r["lo"] <= o["dec"] <= r["hi"], "fair": o["fair"] >= H.MIN_FAIR, "sharp": o["edge_pp"] >= -r["gap"] - 1e-9,
            "form": o["form"] in r["form"], "checks": L.net_checks(o) > -H.CHECKS_AGAINST}


def _pick(rows: List[dict], r: dict, without: str = "", model: bool = False, per_day: Optional[int] = PER_DAY) -> List[dict]:
    take = [o for o in rows if all(ok for g, ok in gates(o, r).items() if g != without) and (not model or agrees(o))]
    return L.one_per_game(take, lambda o: o["edge_pp"], per_day)


def handicapper_arms(rows: List[dict]) -> Dict[str, List[dict]]:
    picks = _pick(rows, T.AGENT)
    return {"agrees": [o for o in picks if agrees(o)], "disagrees": [o for o in picks if not agrees(o)]}


def trial_arms(rows: List[dict]) -> Dict[str, Dict[str, List[dict]]]:
    out = {}
    for sp in SPORTS:
        r, mine = T.rule(sp, "h2h"), [o for o in rows if o["sport"] == sp]
        if r is None:
            continue
        out[sp] = {"form": _pick(mine, r, per_day=None), "model": _pick(mine, r, without="form", model=True, per_day=None),
                   "both": _pick(mine, r, model=True, per_day=None)}
    return out


def factory_arms(rows: List[dict]) -> Dict[str, List[dict]]:
    out = {"as_is": _pick(rows, T.AGENT)}
    for g in ("price", "sharp", "form", "checks"):
        out[g] = _pick(rows, T.AGENT, without=g, model=True)
    return out


# ------------------------------------------------------------------ the judging
def summary(bets: List[dict]) -> dict:
    n, net = len(bets), sum(b["pl"] for b in bets)
    days = collections.defaultdict(float)
    for b in bets:
        days[b["day"]] += b["pl"]
    run, curve = 0.0, []
    for d in sorted(days):
        run += days[d]
        curve.append([d, round(run, 2)])
    return {"n": n, "wins": sum(b["pl"] > 0 for b in bets), "losses": sum(b["pl"] < 0 for b in bets), "pushes": sum(b["pl"] == 0 for b in bets),
            "net": round(net, 2), "roi": round(net / n * 100, 2) if n else None, "curve": curve}


def compare(a: List[dict], b: List[dict], draws: int = 4000, seed: int = 7) -> dict:
    """Return per bet of `a` minus `b`, in points, with the middle 90% of what resampling whole days gives.
    Both sides are drawn on the same days, so bets they share cancel out."""
    if min(len(a), len(b)) < MIN_BETS:
        return {"diff": None, "lo": None, "hi": None, "verdict": "too few to say"}
    days = sorted({x["day"] for x in a} | {x["day"] for x in b})
    at = {d: i for i, d in enumerate(days)}
    t = np.zeros((4, len(days)))               # units and bets of a, then of b, on each day
    for k, side in ((0, a), (2, b)):
        for x in side:
            t[k, at[x["day"]]] += x["pl"]
            t[k + 1, at[x["day"]]] += 1
    diff = float(t[0].sum() / t[1].sum() - t[2].sum() / t[3].sum()) * 100
    rng = np.random.default_rng(seed)
    w = rng.multinomial(len(days), np.full(len(days), 1.0 / len(days)), size=draws)
    s = w @ t.T
    ok = (s[:, 1] > 0) & (s[:, 3] > 0)
    gaps = (s[ok, 0] / s[ok, 1] - s[ok, 2] / s[ok, 3]) * 100
    lo, hi = (float(v) for v in np.percentile(gaps, [5, 95]))
    return {"diff": round(diff, 2), "lo": round(lo, 2), "hi": round(hi, 2), "verdict": "clear" if lo > 0 or hi < 0 else "could be luck"}


def run(rows: List[dict], start: str = START, end: str = END) -> dict:
    h, t, f = handicapper_arms(rows), trial_arms(rows), factory_arms(rows)
    spans = {}
    for sp in SPORTS:
        mine = [o for o in rows if o["sport"] == sp]
        if mine:
            spans[sp] = {"games": len({o["game_id"] for o in mine}), "first": min(o["day"] for o in mine), "last": max(o["day"] for o in mine)}
    return {
        "start": start, "end": end, "sports": spans,
        "tests": {
            "handicapper": {"arms": {k: summary(v) for k, v in h.items()}, "result": compare(h["agrees"], h["disagrees"])},
            "trial": {sp: {"arms": {k: summary(v) for k, v in arms.items()}, "result": compare(arms["model"], arms["form"])} for sp, arms in t.items()},
            "factory": {"arms": {k: summary(v) for k, v in f.items()}, "mlb_bets": sum(o["sport"] == "mlb" for o in f["as_is"]),
                        "results": {k: compare(v, f["as_is"]) for k, v in f.items() if k != "as_is"}},
        },
    }


def count_problems(out: dict) -> List[str]:
    """Where the number of bets differs from the design."""
    t, bad = out["tests"], []
    for who in ("handicapper", "factory"):
        for k, n in EXPECTED[who].items():
            got = t[who]["arms"][k]["n"]
            if got != n:
                bad.append(f"{who} {k}: {got} bets, the design says {n}")
    for sp, want in EXPECTED["trial"].items():
        got = tuple(((t["trial"].get(sp) or {}).get("arms") or {}).get(k, {}).get("n", 0) for k in ("form", "model", "both"))
        if got != want:
            bad.append(f"trial {sp}: {got} bets, the design says {want}")
    return bad


def save(out: dict, path: str = OUT) -> str:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(tmp, path)
    return path
