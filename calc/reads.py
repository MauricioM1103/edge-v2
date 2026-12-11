"""Extra reads the Handicapper agent takes on a pick, beyond price and last-five form.

Every function here is pure: it is handed data and returns
{"verdict": "supports" | "contradicts" | "neutral" | "unknown", "text": ...}
for one pick. The fetching lives in apis/ (weather, injuries, openers).

The reads:

  rest        days since each team last played (back-to-backs, short weeks)
  venue       the home team's last five at home against the visitor's last five away
  h2h         earlier meetings this season
  rated       form adjusted for who it was against (a simple rating from margins)
  move        where the sharp line has gone since it was first seen
  exchange    a second sharp price (Betfair exchange, else Matchbook)
  weather     wind, rain and temperature, for totals played outdoors
  injuries    players listed out or doubtful (live only)
  starters    MLB probable pitchers (live only)

The thresholds are plain judgement calls, written down before the reads were
tested. tools/walkforward_agent.py prints the record for each read's verdict
so they can be judged on results; treat any read without a record as unproven.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

from apis import form as _form

#: Rough spread of the final margin by sport, used to turn a rating gap into a win chance.
MARGIN_SD = {"nfl": 13.5, "ncaaf": 16.0, "nba": 12.0, "ncaab": 11.0, "wnba": 11.0, "nhl": 2.4, "mlb": 4.3}
DAILY = ("nba", "nhl", "ncaab", "wnba")
#: How far back the season-long reads (venue, h2h, rated) look, in days.
SEASON_DAYS = {"nba": 60, "nhl": 60, "mlb": 60, "ncaab": 60, "wnba": 60}
DEFAULT_SEASON_DAYS = 120
EXCHANGES = ("betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "matchbook")
ORDER = ("rest", "venue", "h2h", "rated", "move", "exchange", "weather", "injuries", "starters")
LABEL = {"rest": "Rest", "venue": "Home/away", "h2h": "Head to head", "rated": "Rated form", "move": "Line move",
         "exchange": "Exchange", "weather": "Weather", "injuries": "Injuries", "starters": "Starters"}


def _v(verdict: str, text: str) -> dict:
    return {"verdict": verdict, "text": text}


def _unknown(text: str) -> dict:
    return _v("unknown", text)


def season_days(sport: str) -> int:
    return SEASON_DAYS.get((sport or "").lower(), DEFAULT_SEASON_DAYS)


def _short(team: str) -> str:
    return (team or "").split()[-1] if team else "?"


# ------------------------------------------------------------------ rest
def rest(games: List[dict], home: str, away: str, sport: str, day8: str, market: str, side: str) -> dict:
    """`games` are finals before the bet's day (YYYYMMDD `day8`), oldest first."""
    import datetime as dt

    def last(team):
        for g in reversed(games):
            if _form._same(g["home"], team) or _form._same(g["away"], team):
                return g["date"]
        return None
    lh, la = last(home), last(away)
    if not lh or not la:
        return _unknown("no earlier game to count rest from")
    d = dt.datetime.strptime(day8, "%Y%m%d").date()
    dh = (d - dt.datetime.strptime(lh, "%Y%m%d").date()).days
    da = (d - dt.datetime.strptime(la, "%Y%m%d").date()).days
    text = f"{_short(home)} {dh} day{'s' if dh != 1 else ''} since last game, {_short(away)} {da}"
    sport = (sport or "").lower()
    if side not in ("home", "away") or sport == "mlb":
        return _v("neutral", text)
    mine, theirs = (dh, da) if side == "home" else (da, dh)
    if sport in DAILY:
        if theirs == 1 and mine > 1:
            return _v("supports", text + " (opponent on a back-to-back)")
        if mine == 1 and theirs > 1:
            return _v("contradicts", text + " (on a back-to-back)")
        return _v("neutral", text)
    gap = min(mine, 14) - min(theirs, 14)
    if gap >= 3:
        return _v("supports", text)
    if gap <= -3:
        return _v("contradicts", text)
    return _v("neutral", text)


# ------------------------------------------------------------------ venue
def venue(games: List[dict], home: str, away: str, market: str, side: str, point=None) -> dict:
    r = _form.check_pick(games, home, away, market, side, point, venue=True)
    return r


# ------------------------------------------------------------------ head to head
def h2h(games: List[dict], home: str, away: str, market: str, side: str, point=None) -> dict:
    meets = _form.head_to_head(games, home, away)
    if len(meets) < 2:
        return _unknown("fewer than two earlier meetings")
    market = (market or "").lower()
    n = len(meets)
    if market.startswith("totals"):
        if point is None:
            return _unknown("no line to compare with")
        avg, line = sum(g["hs"] + g["as"] for g in meets) / n, float(point)
        band = max(0.5, line * 0.03)
        text = f"{n} earlier meetings averaged {avg:.1f} against a line of {line:g}"
        lean = "over" if avg > line + band else "under" if avg < line - band else None
        return _v("neutral" if lean is None else "supports" if lean == side else "contradicts", text)
    if side not in ("home", "away"):
        return _unknown("only read for a team or a total")
    team = home if side == "home" else away
    margins = [(g["hs"] - g["as"]) if _form._same(g["home"], team) else (g["as"] - g["hs"]) for g in meets]
    w, l, avg = sum(1 for m in margins if m > 0), sum(1 for m in margins if m < 0), sum(margins) / n
    text = f"{_short(team)} {w}-{l} in {n} earlier meetings (margin {avg:+.1f})"
    if market.startswith("spreads") and point is not None:
        need = -float(point)
        return _v("supports" if avg > need + 1.0 else "contradicts" if avg < need - 1.0 else "neutral", text)
    if w > l and avg > 0:
        return _v("supports", text)
    if l > w and avg < 0:
        return _v("contradicts", text)
    return _v("neutral", text)


# ------------------------------------------------------------------ rated form
def ratings(games: List[dict], min_games: int = 4) -> Optional[dict]:
    """A simple rating from margins: each team's average margin, corrected for
    the opponents it played and for home advantage. Team names are the ones in
    `games`. Returns {"r": {team: rating}, "hfa", "off", "def", "avg"}."""
    if len(games) < 12:
        return None
    teams: Dict[str, list] = {}
    for g in games:
        teams.setdefault(g["home"], []).append(g)
        teams.setdefault(g["away"], []).append(g)
    hfa = sum(g["hs"] - g["as"] for g in games) / len(games)
    r = {t: 0.0 for t in teams}
    for _ in range(25):
        nxt = {}
        for t, gs in teams.items():
            tot = 0.0
            for g in gs:
                if g["home"] == t:
                    tot += (g["hs"] - g["as"] - hfa) + r[g["away"]]
                else:
                    tot += (g["as"] - g["hs"] + hfa) + r[g["home"]]
            nxt[t] = tot / len(gs)
        mean = sum(nxt.values()) / len(nxt)
        r = {t: v - mean for t, v in nxt.items()}
    avg = sum(g["hs"] + g["as"] for g in games) / (2.0 * len(games))
    off = {t: sum((g["hs"] if g["home"] == t else g["as"]) for g in gs) / len(gs) for t, gs in teams.items()}
    dfn = {t: sum((g["as"] if g["home"] == t else g["hs"]) for g in gs) / len(gs) for t, gs in teams.items()}
    n = {t: len(gs) for t, gs in teams.items()}
    return {"r": r, "hfa": hfa, "off": off, "def": dfn, "avg": avg, "n": n, "min": min_games}


def _resolve(name: str, table: dict) -> Optional[str]:
    if name in table:
        return name
    hits = [t for t in table if _form._same(t, name)]
    return hits[0] if len(hits) == 1 else None


def rated(rt: Optional[dict], home: str, away: str, sport: str, market: str, side: str, point=None, dec: float = 0.0) -> dict:
    if not rt:
        return _unknown("too few games this season to rate teams")
    h, a = _resolve(home, rt["r"]), _resolve(away, rt["r"])
    if not h or not a or rt["n"][h] < rt["min"] or rt["n"][a] < rt["min"]:
        return _unknown("too few games this season to rate both teams")
    market, sport = (market or "").lower(), (sport or "").lower()
    if market.startswith("totals"):
        if point is None:
            return _unknown("no line to compare with")
        proj = (rt["off"][h] + rt["def"][a] - rt["avg"]) + (rt["off"][a] + rt["def"][h] - rt["avg"])
        line = float(point)
        band = max(0.5, line * 0.03)
        text = f"season scoring and defence project {proj:.1f} against a line of {line:g}"
        lean = "over" if proj > line + band else "under" if proj < line - band else None
        return _v("neutral" if lean is None else "supports" if lean == side else "contradicts", text)
    if side not in ("home", "away"):
        return _unknown("only read for a team or a total")
    exp_home = rt["r"][h] - rt["r"][a] + rt["hfa"]
    mine = exp_home if side == "home" else -exp_home
    sd = MARGIN_SD.get(sport)
    text = f"ratings make {_short(home if side == 'home' else away)} {mine:+.1f} on the day"
    if market.startswith("spreads") and point is not None:
        need = -float(point)
        band = (sd or 2.0) * 0.1
        return _v("supports" if mine > need + band else "contradicts" if mine < need - band else "neutral", text)
    if not sd or not dec or dec <= 1.0:
        return _unknown("no rating read for this market")
    p = 0.5 * (1.0 + math.erf(mine / (sd * math.sqrt(2.0))))
    text += f", about {p * 100:.0f}% against {100.0 / dec:.0f}% in the price"
    gap = p - 1.0 / dec
    return _v("supports" if gap >= 0.03 else "contradicts" if gap <= -0.03 else "neutral", text)


# ------------------------------------------------------------------ sharp line, then and now
def _imp(american) -> float:
    a = float(american)
    return 100.0 / (a + 100.0) if a > 0 else abs(a) / (abs(a) + 100.0)


def book_line(game: dict, book_keys: Tuple[str, ...], market: str, outcome_name: str, point=None, same_point: bool = False) -> Optional[dict]:
    """One book's no-vig probability and number for an outcome of an Odds API game.

    `book_keys` are tried in order. With `same_point` the book must quote the
    same number; otherwise its own main number is returned.
    """
    for key in book_keys:
        bk = next((b for b in game.get("bookmakers") or [] if (b.get("key") or "").lower() == key
                   or (b.get("title") or "").lower() == key), None)
        m = next((x for x in (bk or {}).get("markets") or [] if x.get("key") == market), None)
        outs = (m or {}).get("outcomes") or []
        if len(outs) < 2:
            continue
        try:
            tot = sum(_imp(o["price"]) for o in outs)
            o = next((x for x in outs if x.get("name") == outcome_name), None)
            if o is None or not (0.9 <= tot <= 1.15):
                continue
            if same_point and market != "h2h" and (o.get("point") is None or point is None or float(o["point"]) != float(point)):
                continue
            return {"fair": _imp(o["price"]) / tot, "point": o.get("point"), "book": bk.get("title") or key}
        except (KeyError, TypeError, ValueError):
            continue
    return None


def outcome_name(game: dict, market: str, side: str) -> Optional[str]:
    if side == "home":
        return game.get("home_team")
    if side == "away":
        return game.get("away_team")
    return {"over": "Over", "under": "Under", "draw": "Draw", "yes": "Yes", "no": "No"}.get(side)


def move(then: Optional[dict], now: Optional[dict], market: str, side: str) -> dict:
    """`then` and `now` are {"fair", "point"} for the pick's side on the sharp book."""
    if not then or not now:
        return _unknown("no earlier sharp line to compare with")
    market = (market or "").lower()
    p0, p1 = then.get("point"), now.get("point")
    if not market.startswith("h2h") and p0 is not None and p1 is not None and abs(float(p1) - float(p0)) >= 0.5:
        d = float(p1) - float(p0)
        if market.startswith("totals"):
            toward = d > 0 if side == "over" else d < 0
            text = f"the total has moved from {float(p0):g} to {float(p1):g}"
        else:
            toward = d < 0          # my number got smaller: the market now rates my side higher
            text = f"the handicap has moved from {float(p0):+g} to {float(p1):+g}"
        return _v("supports" if toward else "contradicts", text)
    d = (float(now["fair"]) - float(then["fair"])) * 100.0
    text = f"the sharp line has moved {d:+.1f} pts on this side"
    return _v("supports" if d >= 1.5 else "contradicts" if d <= -1.5 else "neutral", text)


def exchange(sharp_fair: Optional[float], ex: Optional[dict]) -> dict:
    if not ex or sharp_fair is None:
        return _unknown("no exchange price for this market")
    d = (float(ex["fair"]) - float(sharp_fair)) * 100.0
    text = f"{ex.get('book') or 'the exchange'} makes it {float(ex['fair']) * 100:.0f}%, {d:+.1f} pts against Pinnacle"
    return _v("supports" if d >= 1.0 else "contradicts" if d <= -1.5 else "neutral", text)


# ------------------------------------------------------------------ weather
def weather(sport: str, wx: Optional[dict], market: str, side: str) -> dict:
    """`wx` is what apis.weather.for_game returns: {"indoor"} or {"temp_f", "wind_mph", "precip_in"}."""
    sport = (sport or "").lower()
    if sport not in ("nfl", "ncaaf", "mlb"):
        return _unknown("weather is not read for this sport")
    if not wx:
        return _unknown("no weather for this game")
    if wx.get("indoor"):
        return _v("neutral", "played indoors")
    try:
        t, w, p = float(wx["temp_f"]), float(wx["wind_mph"]), float(wx["precip_in"])
    except (KeyError, TypeError, ValueError):
        return _unknown("no weather for this game")
    text = f"{t:.0f}F, wind {w:.0f} mph" + (f", {p:.2f} in of rain or snow an hour" if p >= 0.01 else ", dry")
    if not (market or "").lower().startswith("totals"):
        return _v("neutral", text)
    if sport == "mlb":
        lean = "over" if t >= 85 else "under" if t <= 50 else None
    else:
        lean = "under" if (w >= 15 or p >= 0.10 or t <= 20) else None
    return _v("neutral" if lean is None else "supports" if lean == side else "contradicts", text)


# ------------------------------------------------------------------ injuries and starters (live only)
def injuries(home_out: Optional[List[dict]], away_out: Optional[List[dict]], sport: str, market: str, side: str,
             home: str = "", away: str = "") -> dict:
    """Each list holds {"name", "pos"} for players listed out or doubtful."""
    if home_out is None or away_out is None:
        return _unknown("no injury report")
    def names(xs):
        return ", ".join(f"{x.get('name')} ({x.get('pos') or '?'})" for x in xs[:3]) + (f" and {len(xs) - 3} more" if len(xs) > 3 else "")
    text = (f"{_short(home)} out: {names(home_out) or 'none'}; {_short(away)} out: {names(away_out) or 'none'}")
    if side not in ("home", "away"):
        return _v("neutral", text)
    mine, theirs = (home_out, away_out) if side == "home" else (away_out, home_out)
    if (sport or "").lower() in ("nfl", "ncaaf"):
        qb_mine = any((x.get("pos") or "").upper() == "QB" for x in mine)
        qb_theirs = any((x.get("pos") or "").upper() == "QB" for x in theirs)
        if qb_mine != qb_theirs:
            return _v("contradicts" if qb_mine else "supports", text)
    gap = len(theirs) - len(mine)
    return _v("supports" if gap >= 3 else "contradicts" if gap <= -3 else "neutral", text)


def starters(home_p: Optional[dict], away_p: Optional[dict], market: str, side: str, home: str = "", away: str = "") -> dict:
    """MLB probable pitchers: {"name", "era"} each."""
    try:
        eh, ea = float(home_p["era"]), float(away_p["era"])
    except (KeyError, TypeError, ValueError):
        return _unknown("no probable pitchers with an ERA")
    text = f"{home_p.get('name')} ({eh:.2f} ERA) for {_short(home)}, {away_p.get('name')} ({ea:.2f}) for {_short(away)}"
    if (market or "").lower().startswith("totals"):
        lean = "under" if (eh <= 3.2 and ea <= 3.2) else "over" if (eh >= 4.8 and ea >= 4.8) else None
        return _v("neutral" if lean is None else "supports" if lean == side else "contradicts", text)
    if side not in ("home", "away"):
        return _v("neutral", text)
    gap = (ea - eh) if side == "home" else (eh - ea)        # positive: my starter has the lower ERA
    return _v("supports" if gap >= 1.0 else "contradicts" if gap <= -1.0 else "neutral", text)


# ------------------------------------------------------------------ summing up
def tally(reads: Optional[dict]) -> Tuple[int, int]:
    """(how many reads back the pick, how many go against it)."""
    vs = [(r or {}).get("verdict") for r in (reads or {}).values()]
    return vs.count("supports"), vs.count("contradicts")


def lines(reads: Optional[dict]) -> List[str]:
    """One sentence per read that has something to say, in a fixed order."""
    out = []
    for k in ORDER:
        r = (reads or {}).get(k)
        if r and r.get("verdict") in ("supports", "contradicts", "neutral"):
            mark = {"supports": "for", "contradicts": "against", "neutral": "no lean"}[r["verdict"]]
            out.append(f"{LABEL[k]} ({mark}): {r.get('text')}.")
    return out
