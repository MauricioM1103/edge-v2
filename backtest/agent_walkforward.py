"""Walk-forward test of the Handicapper agent on historical odds and real results.

Nothing here reads a pick anyone made: not the ledger, not the V1 logs, not
a capper's posts, not the Board. For each test day it takes the prices that
were on offer that day, lets the agent choose, and grades the choice against
the final score.

  * Prices: The Odds API historical snapshots (region "eu", which carries
    Pinnacle for the fair value plus BetOnline.ag and MyBookie.ag to bet at).
    A snapshot costs 10 credits per market; every one is kept on disk, so a
    re-run is free.
  * Results and form: ESPN final scores. The form check for a day only sees
    games that finished before that day.
  * The agent: calc.handicapper, as the Board runs it: price band, the
    price rule, the form check and the extra checks, then one bet per game,
    at most eight a day, and units by confidence.
  * Extra checks that can be rebuilt for a past day (calc/reads.py): rest,
    home and away form, earlier meetings and rated form from the same ESPN
    finals; the sharp line's move from an earlier snapshot of the same game
    where one was bought; the Betfair or Matchbook price in the same
    snapshot; game-time weather from Open-Meteo's archive.

Not available for past dates, so not used: bets-versus-money splits, Kalshi
prices and depth, injuries, probable pitchers. The agent decides without
them, as it does on the Board when they are missing.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from apis import espn, form, odds_history, weather  # noqa: E402
from apis.kalshi_match import names_team  # noqa: E402
from backtest import filter_backtest as FB  # noqa: E402
from calc import filters as F  # noqa: E402
from calc import handicapper as H  # noqa: E402
from calc import reads as R  # noqa: E402

REGIONS, MARKETS = "eu", "h2h,spreads,totals"
COST = 30                                  # credits per snapshot
CT = dt.timezone(dt.timedelta(hours=-6))
OUT_DIR = os.path.join(ROOT, ".odds_cache", "wf_agent")

#: sport -> (weekdays to snapshot or None for the daily step, UTC hour, hours of games covered)
PLAN = {
    "nfl": ((3, 6), {3: 22, 6: 15}, {3: 8, 6: 40}),      # Thursday night; Sunday through Monday night
    "ncaaf": ((5,), {5: 15}, {5: 24}),                   # Saturday
    "epl": ((5,), {5: 10}, {5: 36}),                     # Saturday and Sunday
    "nba": (None, 17, 24),
    "nhl": (None, 17, 24),
    "mlb": (None, 15, 24),
}


def snapshots(start: dt.date, end: dt.date, sports, step: int = 2, active: Optional[dict] = None) -> List[Tuple[str, str, int]]:
    """[(sport, snapshot ISO time, window hours)] for the period.

    `active` is {sport: {YYYYMMDD with at least one final}}; a day on which a
    sport played nothing (off-season, an idle night) is not bought.
    """
    out = []
    for sp in sports:
        days, hour, window = PLAN[sp]
        played = (active or {}).get(sp)
        d, i = start, 0
        while d <= end:
            if played is not None and d.strftime("%Y%m%d") not in played:
                pass
            elif days is None:
                if i % step == 0:
                    out.append((sp, f"{d.isoformat()}T{hour:02d}:00:00Z", window))
            elif d.weekday() in days:
                out.append((sp, f"{d.isoformat()}T{hour[d.weekday()]:02d}:00:00Z", window[d.weekday()]))
            d += dt.timedelta(days=1)
            i += 1
    return out


def _ts(s):
    return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def fetch_games(plan, max_credits: int, log=print) -> Tuple[List[dict], int, int]:
    """Games from each snapshot that start inside its window. Returns (games, spent, missing)."""
    games: Dict[str, dict] = {}
    first_seen: Dict[str, tuple] = {}       # game id -> (snapshot time, game) the first time it was listed
    spent = missing = 0
    for sp, iso, window in plan:
        key = espn.ODDS_API_SPORT_KEYS[sp]
        cached = _is_cached(key, iso)
        if not cached and spent + COST > max_credits:
            missing += 1
            continue
        r = odds_history.historical_odds(key, iso, regions=REGIONS, markets=MARKETS)
        if not cached:
            spent += COST
        if r.get("status") != "ok":
            log(f"  {sp} {iso}: {r.get('status')}")
            missing += 1
            continue
        snap = _ts(r.get("snapshot_time") or iso)
        for g in r.get("data") or []:
            try:
                start = _ts(g["commence_time"])
            except (KeyError, ValueError):
                continue
            lead = (start - snap).total_seconds() / 3600.0
            if g.get("bookmakers"):
                first_seen.setdefault(g["id"], (snap, dict(g, _snap=snap.isoformat())))
            if not (0.25 <= lead <= window) or not g.get("bookmakers") or g["id"] in games:
                continue
            seen_at, earlier = first_seen[g["id"]]
            prev = earlier if (snap - seen_at).total_seconds() >= 3 * 3600 else None
            games[g["id"]] = dict(g, _sport=sp, _start=start, _lead_h=lead, _prev=prev, _snap=snap.isoformat())
    return list(games.values()), spent, missing


def _is_cached(sport_key: str, iso: str) -> bool:
    from urllib.parse import urlencode
    from apis import odds as O
    params = {"regions": REGIONS, "markets": MARKETS, "oddsFormat": "american", "dateFormat": "iso", "date": iso}
    url = f"{odds_history.ODDS_BASE}/historical/sports/{sport_key}/odds?{urlencode(params)}"
    try:
        return O._cache_read(url, ttl=-1) is not None
    except Exception:
        return False


# ---------------------------------------------------------------- results
def finals(sport: str, start: dt.date, end: dt.date) -> List[dict]:
    """ESPN finals for every day in [start, end], oldest first (cached per day by apis.form)."""
    today = dt.datetime.now(dt.timezone.utc).date()
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    with ThreadPoolExecutor(8) as ex:
        chunks = list(ex.map(lambda d: form._finals_for_day(sport, d, today), days))
    return [g for c in chunks for g in c]


def active_days(fin: Dict[str, List[dict]]) -> Dict[str, set]:
    return {sp: {g["date"] for g in gs} for sp, gs in fin.items()}


def result_for(c: dict, by_day: Dict[str, List[dict]]) -> Optional[dict]:
    """The one final that matches this game, or None (also None when two match: a doubleheader)."""
    day = c["start"].astimezone(CT).date()
    hits = []
    for off in (0, -1, 1):
        for g in by_day.get((day + dt.timedelta(days=off)).strftime("%Y%m%d"), []):
            if names_team(g["home"], c["home_team"]) and names_team(g["away"], c["away_team"]):
                hits.append(g)
        if hits:
            break
    if len(hits) != 1:
        return None
    if hits[0]["hs"] == 0 and hits[0]["as"] == 0 and (c.get("sport") or c.get("_sport")) != "epl":
        return None            # 0-0 outside soccer is a postponed game listed as final, not a result
    return {"home": hits[0]["hs"], "away": hits[0]["as"]}


# ---------------------------------------------------------------- the agent
def past_reads(b: dict, game: Optional[dict], season: List[dict], rt: Optional[dict], day8: str, today: dt.date) -> dict:
    """The extra checks for one past bet, from what was known before its day."""
    sp, home, away, mk, side, pt = b["sport"], b["home_team"], b["away_team"], b["market"], b["side"], b.get("point")
    out = {
        "rest": R.rest(season, home, away, sp, day8, mk, side),
        "venue": R.venue(season, home, away, mk, side, pt),
        "h2h": R.h2h(season, home, away, mk, side, pt),
        "rated": R.rated(rt, home, away, sp, mk, side, pt, b.get("dec") or 0.0),
    }
    name = R.outcome_name(game or {}, mk, side)
    if game and name:
        prev = game.get("_prev")
        then = R.book_line(prev, ("pinnacle",), mk, name) if prev else None
        out["move"] = R.move(then, {"fair": b["fair"], "point": pt}, mk, side)
        out["exchange"] = R.exchange(b["fair"], R.book_line(game, R.EXCHANGES, mk, name, pt, same_point=True))
    if mk == "totals" and sp in weather.SPORTS:
        try:
            wx = weather.for_game(sp, home, b["start"], today)
        except Exception:
            wx = None
        out["weather"] = R.weather(sp, wx, mk, side)
    return out


def agent_picks(cands: List[dict], finals_by_sport: Dict[str, List[dict]], games: Optional[Dict[str, dict]] = None,
                use_reads: bool = True) -> List[dict]:
    """What the Handicapper would have bet: per-bet rules, the form check and
    (with `use_reads`) the extra checks, then one per game and the daily cap.
    Every pick carries the extra checks' verdicts either way, for the report."""
    out = []
    today = dt.datetime.now(dt.timezone.utc).date()
    rated_memo: Dict[tuple, Optional[dict]] = {}
    for b in (c for c in cands if F.keeps(F.HANDICAPPER, c)):
        sp = b["sport"]
        day = b["start"].astimezone(CT).date()
        day8 = day.strftime("%Y%m%d")
        look = form.LOOKBACK_DAYS.get(sp, form.DEFAULT_LOOKBACK)
        lo = (day - dt.timedelta(days=look)).strftime("%Y%m%d")
        seen = [g for g in finals_by_sport.get(sp, []) if lo <= g["date"] < day8]   # strictly before the bet's day
        fm = form.check_pick(seen, b["home_team"], b["away_team"], b["market"], b["side"], b.get("point"))
        if fm["verdict"] != "supports":
            continue                        # the form gate fails it whatever else is true
        slo = (day - dt.timedelta(days=R.season_days(sp))).strftime("%Y%m%d")
        season = [g for g in finals_by_sport.get(sp, []) if slo <= g["date"] < day8]
        if (sp, day8) not in rated_memo:
            rated_memo[(sp, day8)] = R.ratings(season)
        rd = past_reads(b, (games or {}).get(b["game_id"]), season, rated_memo[(sp, day8)], day8, today)
        a = H.assess(b, splits=None, form=fm, reads=rd if use_reads else None)
        if a["passes"]:
            out.append(dict(b, units=a["units"], confidence=a["confidence"], form=fm["verdict"],
                            reads={k: v["verdict"] for k, v in rd.items()}))
    return H.cap(out)


def run(start: dt.date, end: dt.date, sports=tuple(PLAN), step: int = 2, max_credits: int = 0, log=print) -> dict:
    look = dt.timedelta(days=R.DEFAULT_SEASON_DAYS + 2)        # far enough back for the season-long checks
    fin = {sp: finals(sp, start - look, end + dt.timedelta(days=2)) for sp in sports}
    plan = snapshots(start, end, sports, step, active_days(fin))
    games, spent, missing = fetch_games(plan, max_credits, log)
    by_day = {sp: {} for sp in sports}
    for sp, gs in fin.items():
        for g in gs:
            by_day[sp].setdefault(g["date"], []).append(g)
    cands = [c for g in games for c in FB.candidates(g)]
    by_id = {g["id"]: g for g in games}

    def graded_picks(use_reads):
        picks = agent_picks(cands, fin, by_id, use_reads)
        graded, ungraded = [], 0
        for p in picks:
            res = result_for(p, by_day[p["sport"]])
            if res is None:
                ungraded += 1
                continue
            pl = FB.grade(p, res)
            graded.append(dict(p, pl=pl, pl_units=pl * p["units"], score=f"{res['away']}-{res['home']}"))
        return picks, graded, ungraded
    picks, graded, ungraded = graded_picks(True)
    _, base, _ = graded_picks(False)        # price and form only: what the agent did before the extra checks
    return {"start": start.isoformat(), "end": end.isoformat(), "snapshots": len(plan), "missing": missing, "spent": spent,
            "games": len(games), "candidates": len(cands), "picks": len(picks), "ungraded": ungraded, "bets": graded,
            "base_bets": base}


def summarize(bets: List[dict]) -> Optional[dict]:
    s = FB.score(bets)
    if not s:
        return None
    staked = sum(b["units"] for b in bets)
    s["pushes"] = s["n"] - s["wins"] - s["losses"]
    s["staked_units"] = staked
    s["agent_units"] = sum(b["pl_units"] for b in bets)
    s["agent_roi"] = s["agent_units"] / staked * 100 if staked else 0.0
    return s


def save(tag: str, result: dict) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{tag}.json")
    thin = lambda bs: [{k: (v.isoformat() if isinstance(v, dt.datetime) else v) for k, v in b.items()} for b in bs]
    slim = dict(result, bets=thin(result["bets"]), base_bets=thin(result.get("base_bets") or []))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(slim, f, indent=1)
    return path
