"""Recent form from ESPN final scores: last-N record, scoring, head to head.

Built from ESPN's free daily scoreboards. A finished day never changes, so
each (sport, day) is fetched once and kept on disk; only today and yesterday
are refetched. The first call for a sport reads about five weeks of days.

`check_pick` turns form into a verdict on one pick: "supports",
"contradicts", "neutral" or "unknown", with a sentence saying why. It is a
plain last-five read, the kind a handicapper does by eye. It is not a model.
"""
from __future__ import annotations

import datetime as dt
import functools
import json
import os
from typing import Dict, List, Optional

from apis import espn

LOOKBACK_DAYS = {"nba": 16, "nhl": 16, "ncaab": 21, "wnba": 21, "mlb": 12}
DEFAULT_LOOKBACK = 38        # weekly sports and soccer need about five weeks for five games
LAST_N = 5
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE_DIR = os.path.join(_HERE, ".odds_cache", "form")
_MEM: dict = globals().get("_MEM") or {}


def _day_file(sport: str, d8: str) -> str:
    return os.path.join(_CACHE_DIR, f"{sport}_{d8}.json")


def _finals_for_day(sport: str, day: dt.date, today: dt.date) -> List[dict]:
    d8 = day.strftime("%Y%m%d")
    path = _day_file(sport, d8)
    settled = (today - day).days >= 2
    if settled:
        try:
            return json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            pass
    try:
        evs = espn.get_scoreboard(sport, date=d8) or []
    except Exception:
        evs = []
    out = []
    for ev in evs:
        if not ev.get("is_final"):
            continue
        h, a = ev.get("home") or {}, ev.get("away") or {}
        try:
            out.append({"date": d8, "home": h.get("name"), "away": a.get("name"),
                        "hs": int(h.get("score")), "as": int(a.get("score"))})
        except (TypeError, ValueError):
            continue
    if settled:
        try:
            os.makedirs(_CACHE_DIR, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(out, f)
        except OSError:
            pass
    return out


def results(sport: str, today: Optional[dt.date] = None, days: Optional[int] = None) -> List[dict]:
    """Finals for the lookback window (or the last `days` days), oldest first.
    Memoised for 15 minutes. A long window is slow only the first time: every
    settled day is read from disk after that."""
    sport = (sport or "").lower()
    if sport not in espn.SPORT_PATHS:
        return []
    today = today or dt.datetime.now(dt.timezone.utc).date()
    days = int(days or LOOKBACK_DAYS.get(sport, DEFAULT_LOOKBACK))
    key = (sport, today.isoformat(), days)
    hit = _MEM.get(key)
    now = dt.datetime.now().timestamp()
    if hit and now - hit[0] < 900:
        return hit[1]
    from concurrent.futures import ThreadPoolExecutor
    span = [today - dt.timedelta(days=back) for back in range(days, -1, -1)]
    with ThreadPoolExecutor(8) as ex:
        chunks = list(ex.map(lambda d: _finals_for_day(sport, d, today), span))
    out: List[dict] = [g for c in chunks for g in c]
    _MEM[key] = (now, out)
    return out


def recent(games: List[dict], sport: str, today: Optional[dt.date] = None) -> List[dict]:
    """The last-five window cut out of a longer list of finals."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    lo = (today - dt.timedelta(days=LOOKBACK_DAYS.get((sport or "").lower(), DEFAULT_LOOKBACK))).strftime("%Y%m%d")
    return [g for g in games if g["date"] >= lo]


@functools.lru_cache(maxsize=400000)
def _same(a: str, b: str) -> bool:
    from apis.kalshi_match import names_team
    return bool(a and b and names_team(a, b))


def team_form(games: List[dict], team: str, n: int = LAST_N, where: Optional[str] = None) -> Optional[dict]:
    """Last n finals for a team: record, points for/against, margin, totals.
    `where` = "home" or "away" keeps only games played there."""
    mine = []
    for g in games:
        if where != "away" and _same(g["home"], team):
            mine.append((g["hs"], g["as"], True))
        elif where != "home" and _same(g["away"], team):
            mine.append((g["as"], g["hs"], False))
    mine = mine[-n:]
    if len(mine) < 3:
        return None
    w = sum(1 for f, a, _ in mine if f > a)
    d = sum(1 for f, a, _ in mine if f == a)
    k = len(mine)
    return {"n": k, "w": w, "d": d, "l": k - w - d,
            "pf": sum(f for f, _, _ in mine) / k, "pa": sum(a for _, a, _ in mine) / k,
            "margin": sum(f - a for f, a, _ in mine) / k, "total": sum(f + a for f, a, _ in mine) / k,
            "seq": "".join("W" if f > a else "D" if f == a else "L" for f, a, _ in mine)}


def head_to_head(games: List[dict], a: str, b: str) -> List[dict]:
    return [g for g in games if (_same(g["home"], a) and _same(g["away"], b)) or (_same(g["home"], b) and _same(g["away"], a))]


def check_pick(games: List[dict], home: str, away: str, market: str, side: str, point=None, venue: bool = False) -> dict:
    """Does recent form back this pick? With `venue`, the home team is read
    on its home games only and the visitor on its away games only."""
    fh = team_form(games, home, where="home" if venue else None)
    fa = team_form(games, away, where="away" if venue else None)
    if not fh or not fa:
        return {"verdict": "unknown", "text": "not enough home and away games to read" if venue else "not enough recent games to read form"}
    market = (market or "").lower()
    rec = lambda f: f"{f['w']}-{f['l']}" + (f"-{f['d']}" if f["d"] else "")
    if market.startswith("totals"):
        if point is None:
            return {"verdict": "unknown", "text": "no line to compare form with"}
        avg = (fh["total"] + fa["total"]) / 2.0
        line = float(point)
        band = max(0.5, line * 0.03)     # within 3% of the line is no lean either way
        lean = "over" if avg > line + band else "under" if avg < line - band else None
        text = (f"last {fh['n']}{' at home' if venue else ''}: {home.split()[-1]} games average {fh['total']:.1f}, "
                f"{away.split()[-1]}{' away' if venue else ''} {fa['total']:.1f}, against a line of {line:g}")
        if lean is None:
            return {"verdict": "neutral", "text": text}
        return {"verdict": "supports" if lean == side else "contradicts", "text": text}
    if side not in ("home", "away"):
        return {"verdict": "unknown", "text": "form is only read for a team or a total"}
    mine, theirs, name = (fh, fa, home) if side == "home" else (fa, fh, away)
    where = (" at home" if side == "home" else " away") if venue else ""
    other = (" away" if side == "home" else " at home") if venue else ""
    text = (f"last {mine['n']}{where}: {name.split()[-1]} {rec(mine)} (margin {mine['margin']:+.1f}), "
            f"opponent{other} {rec(theirs)} ({theirs['margin']:+.1f})")
    diff = mine["margin"] - theirs["margin"]
    wins = (mine["w"] - theirs["w"])
    if market.startswith("spreads") and point is not None:
        # form margin gap against the handicap the pick has to cover
        need = -float(point)
        if diff / 2.0 > need + 1.0:
            return {"verdict": "supports", "text": text}
        if diff / 2.0 < need - 1.0:
            return {"verdict": "contradicts", "text": text}
        return {"verdict": "neutral", "text": text}
    if diff > 0 and wins >= 1:
        return {"verdict": "supports", "text": text}
    if diff < 0 and wins <= -1:
        return {"verdict": "contradicts", "text": text}
    return {"verdict": "neutral", "text": text}
