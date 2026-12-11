"""Who is out, and who is pitching. ESPN's free pages; live only.

  * fetch(sport)       players listed Out or Doubtful, by team
  * probables(sport)   MLB probable pitchers and their ERA for today's games

Neither exists for past dates in a form that was true on the day (a past
game's pitcher line shows his season-end ERA), so the backtest does not use
them. Both are memoised for 20 minutes.
"""
from __future__ import annotations

import datetime as dt
from typing import Dict, List, Optional

from apis import espn

URL = "https://site.api.espn.com/apis/site/v2/sports/{path}/injuries"
OUT = ("out", "doubtful")
TTL_S = 20 * 60
_MEM: dict = globals().get("_MEM") or {}


def _memo(key, build):
    now = dt.datetime.now().timestamp()
    hit = _MEM.get(key)
    if hit and now - hit[0] < TTL_S:
        return hit[1]
    val = build()
    if val is not None:
        _MEM[key] = (now, val)
    return val


def parse(data: dict) -> Dict[str, List[dict]]:
    out: Dict[str, List[dict]] = {}
    for team in (data or {}).get("injuries") or []:
        rows = []
        for i in team.get("injuries") or []:
            if (i.get("status") or "").strip().lower() not in OUT:
                continue
            ath = i.get("athlete") or {}
            rows.append({"name": ath.get("displayName"), "pos": (ath.get("position") or {}).get("abbreviation"),
                         "status": i.get("status")})
        if team.get("displayName"):
            out[team["displayName"]] = rows
    return out


def fetch(sport: str) -> Optional[Dict[str, List[dict]]]:
    """{team name: [{name, pos, status}]}, or None when ESPN has no report for the sport."""
    sport = (sport or "").lower()
    path = espn.SPORT_PATHS.get(sport)
    if not path:
        return None
    def build():
        data = espn._fetch(URL.format(path=path))
        table = parse(data) if data else None
        return table or None
    return _memo(("inj", sport), build)


def for_team(table: Optional[dict], team: str) -> Optional[List[dict]]:
    """The team's out list ([] when it has none); None when there is no report or the name is ambiguous."""
    if not table:
        return None
    from apis.kalshi_match import names_team
    hits = [k for k in table if names_team(k, team)]
    return table[hits[0]] if len(hits) == 1 else None


def parse_probables(data: dict) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for ev in (data or {}).get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        for c in comp.get("competitors") or []:
            p = (c.get("probables") or [None])[0]
            if not p:
                continue
            era = next((s.get("displayValue") for s in p.get("statistics") or [] if s.get("name") == "ERA"), None)
            try:
                era = float(era)
            except (TypeError, ValueError):
                continue
            name = (c.get("team") or {}).get("displayName")
            if name and name not in out:            # a doubleheader's second game is left unread
                out[name] = {"name": (p.get("athlete") or {}).get("displayName"), "era": era}
    return out


def probables(sport: str) -> Optional[Dict[str, dict]]:
    """{team name: {name, era}} for today's MLB games."""
    if (sport or "").lower() != "mlb":
        return None
    def build():
        data = espn._fetch(espn.ESPN_SCOREBOARD.format(path=espn.SPORT_PATHS["mlb"]))
        return parse_probables(data) if data else None
    return _memo(("prob", "mlb"), build)


def probable_for(table: Optional[dict], team: str) -> Optional[dict]:
    if not table:
        return None
    from apis.kalshi_match import names_team
    hits = [k for k in table if names_team(k, team)]
    return table[hits[0]] if len(hits) == 1 else None
