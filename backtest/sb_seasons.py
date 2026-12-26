"""The sportsbook approaches of backtest/sb15.py, judged a season at a time.

    python tools/sb_seasons_run.py      # the tables; saves .odds_cache/sb_seasons_results.json

Three steps.

1. Each sport on its own, one season at a time. A season runs from the first day of the
   regular season to the last day of the playoffs (ESPN's season calendar; preseason,
   spring training and anything outside a season is dropped). A season is bet with what
   was known from that sport's earlier seasons: thresholds, models and "which approach
   is leading" are chosen at the season boundary, never inside the season. The first
   season on disk has no earlier one, so it is history only (its bets at default
   settings are reported apart and are not ranked).

2. The best approach is the ranked one with the most net units over every tested
   sport-season.

3. The window: the stretch of the year in which MOST_OF (5) or more of the sports are
   in their regular season or playoffs. Each yearly cycle of that window is bet, all
   sports together, with what was known before the window opened.

SEASONS and CYCLES are how many seasons a sport and how many cycles are wanted; fewer are
used when fewer are on disk (the saved odds history decides). Same limits as sb15: one bet
a game and market, 5 units a bet, 25 units a day, $15 a unit.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from typing import Dict, List, Optional

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import lab as L      # noqa: E402
from backtest import sb15 as S     # noqa: E402
from backtest import window as Win  # noqa: E402

SEASONS = 5
CYCLES = 5
MOST_OF = 5
CAL_PATH = os.path.join(ROOT, ".odds_cache", "sb_season_calendar.json")
ESPN = {"nfl": "football/leagues/nfl", "ncaaf": "football/leagues/college-football", "nba": "basketball/leagues/nba",
        "nhl": "hockey/leagues/nhl", "mlb": "baseball/leagues/mlb", "epl": "soccer/leagues/eng.1"}
SPORTS = tuple(ESPN)
#: approaches of sb15 that cannot be run by season, and why
SKIPPED = {
    "12": "its rules are re-chosen by calendar month inside tools/lab_cells.py",
    "14": "the version-1 pick log covers October to December 2026 only, all inside the newest season, so no season has earlier picks",
    "2b": "the agent's monthly re-tuning lives in tools/lab_walk.py and works by calendar month",
}


# --------------------------------------------------------------------------
# season calendar
# --------------------------------------------------------------------------
def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def fetch_calendar(first: int = 2020, last: Optional[int] = None) -> Dict[str, List[dict]]:
    """Regular-season start and playoff end per sport and season, from ESPN's public season pages."""
    last = last or dt.date.today().year + 1
    out: Dict[str, List[dict]] = {}
    for sp, path in ESPN.items():
        rows = []
        for y in range(first, last + 1):
            base = f"https://sports.core.api.espn.com/v2/sports/{path}/seasons/{y}"
            try:
                if sp == "epl":                              # one league season; no preseason in this feed
                    d = _get(base + "/types/1")
                    start, end = d["startDate"][:10], d["endDate"][:10]
                    label = f"{y}-{str(y + 1)[2:]}"
                else:
                    reg, post = _get(base + "/types/2"), _get(base + "/types/3")
                    start, end = reg["startDate"][:10], post["endDate"][:10]
                    label = str(y) if start[:4] == end[:4] or sp in ("nfl", "ncaaf") else f"{y - 1}-{str(y)[2:]}"
            except Exception:                                # a season ESPN does not list yet
                continue
            rows.append({"label": label, "start": start, "end": end})
        out[sp] = sorted(rows, key=lambda r: r["start"])
    return out


def calendar(refresh: bool = False) -> Dict[str, List[dict]]:
    if not refresh and os.path.exists(CAL_PATH):
        with open(CAL_PATH, encoding="utf-8") as f:
            return json.load(f)
    cal = fetch_calendar()
    os.makedirs(os.path.dirname(CAL_PATH), exist_ok=True)
    with open(CAL_PATH, "w", encoding="utf-8") as f:
        json.dump(cal, f, indent=1)
    return cal


def season_of(cal: Dict[str, List[dict]], sport: str, day: str) -> Optional[str]:
    """The season a game day belongs to, or None (preseason, off-season, a sport with no calendar)."""
    for s in cal.get(sport, ()):
        if s["start"] <= day <= s["end"]:
            return s["label"]
    return None


def in_season(cal, rows: List[dict]) -> List[dict]:
    return [r for r in rows if season_of(cal, r["sport"], r["day"]) is not None]


# --------------------------------------------------------------------------
# the approaches, on whatever periods the Data carries
# --------------------------------------------------------------------------
TWO = "saved offers, best price at the app's US books"
ALLB = "all-books rows, best price at any bookmaker (hockey totals at US-facing books only)"
USB = "all-books rows, best price at a US-facing bookmaker"


def settled(D: S.Data) -> Dict[str, dict]:
    """{id: {"name", "universe", "ranked", "bets" (Picks with .pnl)}} for every approach that runs by period.
    The first period is history only (warmup 1)."""
    out: Dict[str, dict] = {}
    base: Dict[str, S.Picks] = {}

    def add(key, name, picks, universe, ranked=True, in_base=False, **kw):
        bets = S.settle(picks, warmup=1, **kw)
        out[key] = {"name": name, "universe": universe, "ranked": ranked, "bets": bets}
        if in_base:
            base[key] = bets

    add("1", "Every offer, 1 unit (control; no limits applied)", S.a1_every_offer(D), TWO, ranked=False, raw=True)
    add("2", "The agent as it runs today, stake by confidence", S.a2_agent(D), TWO, in_base=True)
    p3 = S.a3_beats_sharp(D)
    add("3", "Price beats the sharp line, flat", p3, ALLB, in_base=True)
    add("3us", "Price beats the sharp line, US-facing books only, flat", S.a3_beats_sharp(D, us=True), USB, ranked=False)
    add("4", "Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked", p3, ALLB, kelly=True)
    add("5", "Consensus of all books as the fair price", S.a5_consensus(D)[0], ALLB, in_base=True)
    add("6", "Exchange agrees (rates the side above the sharp book)", S.a6_exchange(D)[0], TWO, in_base=True)
    add("7", "Follow the sharp move", S.a7_follow_move(D), TWO, in_base=True)
    add("8", "Fade the sharp move", S.a8_fade_move(D), TWO, in_base=True)
    add("9", "Lagging book (one price well above the others' middle)", S.a9_lagging_book(D)[0], ALLB, in_base=True)
    add("9us", "Lagging book, US-facing books only", S.a9_lagging_book(D, us=True)[0], USB, ranked=False)
    add("10", "Win model, simple (logistic)", S.a10_logit(D)[0], TWO, in_base=True)
    p, _ = S.a11_trees(D)
    if p is not None:
        add("11", "Win model, trees (gradient boosting)", p, TWO, in_base=True)
    add("13a", "Short-priced favourites 1.25-1.60, singles", S.a13_favourites(D), TWO, in_base=True)
    add("13b", "Short-priced favourites 1.25-1.60, two-leg parlays", S.a13_parlays(D), TWO)
    p, _ = S.a15_ensemble(D, base)
    add("15", "Ensemble: two or more leading approaches agree", p, "lowest price quoted by the agreeing approaches")
    return out


def by_period(bets: S.Picks, labels: List[str], boot: int = 2000, seed: int = 7) -> List[dict]:
    """One row per period: bets, units staked, net units, return, and the 5%-95% range of the net when
    the period's betting days are resampled."""
    rng = np.random.default_rng(seed)
    rows = []
    for i, lab in enumerate(labels):
        sel = bets.month == i
        n = int(sel.sum())
        row = {"period": lab, "bets": n, "staked": 0.0, "net": 0.0, "roi": 0.0, "p05": 0.0, "p95": 0.0, "days": 0}
        if n:
            pnl, day = bets.pnl[sel], bets.day[sel]
            days, inv = np.unique(day, return_inverse=True)
            daily = np.bincount(inv, weights=pnl, minlength=len(days))
            sims = daily[rng.integers(0, len(daily), size=(boot, len(daily)))].sum(axis=1)
            staked = float(bets.stake[sel].sum())
            row.update(staked=round(staked, 2), net=round(float(pnl.sum()), 2), roi=round(float(pnl.sum()) / staked * 100.0, 2),
                       p05=round(float(np.percentile(sims, 5)), 1), p95=round(float(np.percentile(sims, 95)), 1), days=len(days))
        rows.append(row)
    return rows


def daily_pnl(bets: S.Picks, periods) -> np.ndarray:
    """Net units per betting day over the given period indexes."""
    sel = np.isin(bets.month, list(periods))
    if not sel.any():
        return np.zeros(0)
    _, inv = np.unique(bets.day[sel], return_inverse=True)
    return np.bincount(inv, weights=bets.pnl[sel])


def luck_range(daily: np.ndarray, boot: int = 4000, seed: int = 7):
    if not len(daily):
        return 0.0, 0.0
    rng = np.random.default_rng(seed)
    sims = daily[rng.integers(0, len(daily), size=(boot, len(daily)))].sum(axis=1)
    return round(float(np.percentile(sims, 5)), 1), round(float(np.percentile(sims, 95)), 1)


# --------------------------------------------------------------------------
# step 1: each sport, season by season
# --------------------------------------------------------------------------
def sport_data(cal, sport: str, two, books, wide, seasons: int = SEASONS) -> Optional[S.Data]:
    keep = [s["label"] for s in cal.get(sport, ())]
    have = sorted({season_of(cal, sport, r["day"]) for r in two if r["sport"] == sport} - {None}, key=keep.index)
    use = set(have[-(seasons + 1):])                     # `seasons` to test plus the one before them as history
    per = lambda r: season_of(cal, r["sport"], r["day"])
    f = lambda rows: [r for r in rows if r["sport"] == sport and per(r) in use]
    t, b = f(two), f(books)
    if not t or not b:
        return None
    return S.Data(two=t, wide=f(wide), books=b, v1=[], load_v1=False, period=per, model_start=1)


def run_sports(cal, two, books, wide, log=print) -> dict:
    out, bets = {}, {}
    spans_h = stretches(two)                              # a season is whole when one unbroken stretch of history holds it
    for sp in SPORTS:
        D = sport_data(cal, sp, two, books, wide)
        if D is None:
            continue
        res = settled(D)
        spans = {s["label"]: s for s in cal[sp]}
        first, last = min(r["day"] for r in D.T), max(r["day"] for r in D.T)
        seasons = []
        for lab in D.months:
            days = [r["day"] for r in D.T if D.per(r) == lab]
            s = spans[lab]
            seasons.append({"label": lab, "start": s["start"], "end": s["end"], "first_game": min(days), "last_game": max(days),
                            "offers": len(days), "whole": any(a <= s["start"] and s["end"] <= b for a, b in spans_h)})
        out[sp] = {"seasons": seasons, "first_day": first, "last_day": last,
                   "approaches": {k: {"name": v["name"], "ranked": v["ranked"], "universe": v["universe"],
                                      "periods": by_period(v["bets"], D.months),
                                      "daily_tested": [round(float(x), 4) for x in daily_pnl(v["bets"], range(1, len(D.months)))]}
                                  for k, v in res.items()}}
        for k, v in res.items():
            bets.setdefault(k, []).append(v["bets"])
        log(f"  {sp}: seasons {', '.join(D.months)}")
    return out, {k: by_window(v) for k, v in bets.items()}


def by_window(parts: List[S.Picks]) -> dict:
    """All sports together, cut at August 1 (backtest/window.py). The first season on disk counts here: it was bet
    at preset settings, before anything could be learned."""
    a = {f: np.concatenate([getattr(b, f) for b in parts]) for f in ("day", "dec", "pnl", "stake")}
    a = {f: v[a["day"] >= Win.START] for f, v in a.items()}
    return dict(Win.card(a["day"], a["dec"], a["pnl"], a["stake"]), seasons=Win.by_season(a["day"], a["pnl"], a["stake"]).to_dict("records"))


def stretches(rows: List[dict], gap: int = 45) -> List[tuple]:
    """Unbroken stretches of saved history as (first day, last day); a hole of more than `gap` days splits them."""
    days = sorted({r["day"] for r in rows})
    out, a, prev = [], days[0], days[0]
    for d in days[1:]:
        if (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days > gap:
            out.append((a, prev))
            a = d
        prev = d
    return out + [(a, prev)]


def rank(sports: dict) -> List[dict]:
    """Approaches over every tested sport-season (a sport's first season on disk is history, not tested)."""
    ids: Dict[str, dict] = {}
    for sp, d in sports.items():
        for k, a in d["approaches"].items():
            r = ids.setdefault(k, {"id": k, "name": a["name"], "ranked": a["ranked"], "net": 0.0, "bets": 0, "staked": 0.0,
                                   "seasons": 0, "seasons_bet": 0, "seasons_up": 0, "by_sport": {}, "daily": [],
                                   "untested_first_seasons": 0.0})
            tested = a["periods"][1:]
            r["net"] += sum(p["net"] for p in tested)
            r["bets"] += sum(p["bets"] for p in tested)
            r["staked"] += sum(p["staked"] for p in tested)
            r["seasons"] += len(tested)
            r["seasons_bet"] += sum(1 for p in tested if p["bets"])
            r["seasons_up"] += sum(1 for p in tested if p["net"] > 0)
            r["by_sport"][sp] = round(sum(p["net"] for p in tested), 2)
            r["daily"] += a["daily_tested"]
            r["untested_first_seasons"] += a["periods"][0]["net"]
    rows = []
    for r in ids.values():
        lo, hi = luck_range(np.array(r.pop("daily")))
        r.update(net=round(r["net"], 2), staked=round(r["staked"], 2), roi=round(r["net"] / r["staked"] * 100.0, 2) if r["staked"] else 0.0,
                 p05=lo, p95=hi, untested_first_seasons=round(r["untested_first_seasons"], 2))
        rows.append(r)
    rows.sort(key=lambda r: (r["ranked"], r["net"]), reverse=True)
    for i, r in enumerate(x for x in rows if x["ranked"]):
        r["rank"] = i + 1
    return rows


# --------------------------------------------------------------------------
# step 3: the window with most sports in season
# --------------------------------------------------------------------------
def active(cal, day: str) -> List[str]:
    return [sp for sp in SPORTS if season_of(cal, sp, day) is not None]


def window(cal, year: int, most_of: int = MOST_OF) -> Optional[dict]:
    """The longest run of days between 1 July of `year` and 30 June of the next with `most_of`+ sports in season."""
    d, end = dt.date(year, 7, 1), dt.date(year + 1, 6, 30)
    best, cur = None, None
    while d <= end:
        if len(active(cal, d.isoformat())) >= most_of:
            cur = [d, d] if cur is None else [cur[0], d]
            if best is None or (cur[1] - cur[0]) > (best[1] - best[0]):
                best = list(cur)
        else:
            cur = None
        d += dt.timedelta(days=1)
    if best is None:
        return None
    return {"cycle": f"{year}-{str(year + 1)[2:]}", "start": best[0].isoformat(), "end": best[1].isoformat(),
            "days": (best[1] - best[0]).days + 1}


def windows(cal, first_day: str, last_day: str, cycles: int = CYCLES) -> List[dict]:
    """The last `cycles` windows that overlap the saved history."""
    out = []
    for y in range(int(first_day[:4]) - 1, int(last_day[:4]) + 1):
        w = window(cal, y)
        if w and w["end"] >= first_day and w["start"] <= last_day:
            out.append(w)
    return out[-cycles:]


def cycle_period(wins: List[dict]):
    """row -> period label: 'NNb cycle' inside window NN, 'NNa before' for the days leading up to it."""
    def per(r):
        day = r["day"]
        for i, w in enumerate(wins):
            if day < w["start"]:
                return f"{i:02d}a before {w['cycle']}"
            if day <= w["end"]:
                return f"{i:02d}b {w['cycle']}"
        return f"{len(wins):02d}a after"
    return per


def run_cycles(cal, two, books, wide, log=print) -> dict:
    two, books, wide = in_season(cal, two), in_season(cal, books), in_season(cal, wide)
    first, last = min(r["day"] for r in two), max(r["day"] for r in two)
    wins = windows(cal, first, last)
    D = S.Data(two=two, wide=wide, books=books, v1=[], load_v1=False, period=cycle_period(wins), model_start=1)
    res = settled(D)
    info = []
    for i, w in enumerate(wins):
        lab = f"{i:02d}b {w['cycle']}"
        days = [r["day"] for r in D.T if D.per(r) == lab]
        seen = sorted({r["sport"] for r in D.T if D.per(r) == lab})
        info.append(dict(w, label=lab, first_game=min(days, default=None), last_game=max(days, default=None), offers=len(days),
                         sports=seen, has_history=bool(days) and D.mi.get(lab, 0) > 0,
                         whole=any(a <= w["start"] and w["end"] <= b for a, b in stretches(two)),
                         in_season={sp: sum(1 for d in _span(w) if season_of(cal, sp, d)) for sp in SPORTS}))
    out = {"windows": info, "periods": D.months, "approaches": {}}
    for k, v in res.items():
        rows = by_period(v["bets"], D.months)
        cyc = [r for r in rows if r["period"][2] == "b"]
        tested = [D.mi[r["period"]] for r in cyc if D.mi[r["period"]] > 0]
        lo, hi = luck_range(daily_pnl(v["bets"], tested))
        out["approaches"][k] = {"name": v["name"], "ranked": v["ranked"], "cycles": cyc,
                                "net_tested": round(sum(r["net"] for r in cyc if D.mi[r["period"]] > 0), 2),
                                "bets_tested": sum(r["bets"] for r in cyc if D.mi[r["period"]] > 0), "p05": lo, "p95": hi,
                                "outside_window": round(sum(r["net"] for r in rows if r["period"][2] == "a" and D.mi[r["period"]] > 0), 2)}
    log(f"  windows: {', '.join(w['cycle'] + ' ' + w['start'] + ' to ' + w['end'] for w in wins)}")
    return out


def _span(w: dict) -> List[str]:
    a, b = dt.date.fromisoformat(w["start"]), dt.date.fromisoformat(w["end"])
    return [(a + dt.timedelta(days=i)).isoformat() for i in range((b - a).days + 1)]


# --------------------------------------------------------------------------
def saved(main: str, prefix: str, suffix: str = "") -> List[dict]:
    """A lab dataset plus every older stretch bought later (win_2023.json, books_2023.json, ...), in day
    order, a bet that appears twice kept once."""
    names = [main]
    for f in sorted(os.listdir(L.LAB_DIR)):
        n = f[:-5]
        if f.endswith(".json") and n.startswith(prefix) and n[len(prefix):len(prefix) + 4].isdigit() \
                and n[len(prefix) + 4:] == suffix:
            names.append(n)
    seen, rows = set(), []
    for n in names:
        for r in L.load(n):
            k = (r["game_id"], r["market"], r["side"], r.get("point"))
            if k not in seen:
                seen.add(k)
                rows.append(r)
    return sorted(rows, key=lambda r: r["day"])


def run(two=None, books=None, wide=None, cal=None, log=print) -> dict:
    cal = cal or calendar()
    two = saved("two_years", "win_") if two is None else two
    books = saved("books", "books_") if books is None else books
    wide = saved("two_years_wide", "win_", "_wide") if wide is None else wide
    dropped = {sp: sum(1 for r in two if r["sport"] == sp and season_of(cal, sp, r["day"]) is None) for sp in SPORTS}
    sports, three = run_sports(cal, two, books, wide, log)
    table = rank(sports)
    best = next((r for r in table if r["ranked"]), None)
    cycles = run_cycles(cal, two, books, wide, log)
    return {"wanted": {"seasons": SEASONS, "cycles": CYCLES, "most_of": MOST_OF},
            "history": {"first_day": min(r["day"] for r in two), "last_day": max(r["day"] for r in two), "offers": len(two),
                        "outside_a_season": dropped},
            "calendar": {sp: cal[sp] for sp in SPORTS}, "sports": sports, "ranking": table, "window": three,
            "best": best and best["id"], "cycles": cycles, "skipped": SKIPPED}
