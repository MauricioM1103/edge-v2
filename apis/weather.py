"""Game-time weather for outdoor football and baseball. Free, no key.

  * Where the game is: ESPN's scoreboard for that day gives the venue's
    city and whether it is indoors (so a neutral-site game is placed
    correctly).
  * City to coordinates, and the weather itself: Open-Meteo. The forecast
    endpoint for games from two days ago onward, the archive for older ones
    (which is what the backtest reads).

Only the city name and a date are sent. Everything is kept on disk: a past
day's venues and weather never change.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
from typing import List, Optional
from urllib.parse import urlencode

from apis import espn

SPORTS = ("nfl", "ncaaf", "mlb")
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DIR = os.path.join(_HERE, ".odds_cache", "weather")
_LOCK = threading.Lock()
_MEM: dict = globals().get("_MEM") or {}
GEO = "https://geocoding-api.open-meteo.com/v1/search?"
FORECAST = "https://api.open-meteo.com/v1/forecast?"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive?"
STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "ON": "Ontario",
}


def _load(name: str):
    try:
        return json.load(open(os.path.join(_DIR, name), encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(name: str, data) -> None:
    try:
        os.makedirs(_DIR, exist_ok=True)
        with open(os.path.join(_DIR, name), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


def venues(sport: str, day: dt.date, today: Optional[dt.date] = None) -> List[dict]:
    """[{home, city, state, indoor, venue}] for one day's games."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    d8 = day.strftime("%Y%m%d")
    name = f"venues_{sport}_{d8}.json"
    settled = (today - day).days >= 2
    key = ("v", sport, d8)
    if key in _MEM:
        return _MEM[key]
    out = _load(name) if settled else None
    if out is None:
        path = espn.SPORT_PATHS.get(sport)
        data = espn._fetch(espn.ESPN_SCOREBOARD_DATE.format(path=path, date=d8)) if path else None
        if data is None:
            return []
        out = []
        for ev in data.get("events") or []:
            comp = (ev.get("competitions") or [{}])[0]
            home = next((c for c in comp.get("competitors") or [] if c.get("homeAway") == "home"), None)
            v = comp.get("venue") or {}
            addr = v.get("address") or {}
            if home and addr.get("city"):
                out.append({"home": (home.get("team") or {}).get("displayName"), "city": addr.get("city"),
                            "state": addr.get("state"), "indoor": bool(v.get("indoor")), "venue": v.get("fullName")})
        if settled:
            _save(name, out)
    _MEM[key] = out
    return out


def geocode(city: str, state: Optional[str]) -> Optional[dict]:
    key = f"{city}|{state or ''}"
    with _LOCK:
        table = _MEM.get("geo")
        if table is None:
            table = _MEM["geo"] = _load("geocode.json") or {}
    if key in table:
        return table[key]
    data = espn._fetch(GEO + urlencode({"name": city, "count": 10}), timeout=15)
    if data is None:
        return None
    want = STATES.get((state or "").upper(), state or "")
    hits = data.get("results") or []
    pick = next((h for h in hits if want and (h.get("admin1") or "").lower() == want.lower()), None) or \
        next((h for h in hits if h.get("country_code") in ("US", "CA")), None) or (hits[0] if hits else None)
    val = {"lat": round(pick["latitude"], 3), "lon": round(pick["longitude"], 3)} if pick else None
    with _LOCK:
        table[key] = val
        _save("geocode.json", table)
    return val


def at(lat: float, lon: float, when: dt.datetime, today: Optional[dt.date] = None) -> Optional[dict]:
    """Average over the three hours from `when` (UTC): temperature (F), wind (mph), rain or snow (inches an hour)."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    when = when.astimezone(dt.timezone.utc)
    day = when.date()
    past = (today - day).days >= 3
    name = f"wx_{lat:.2f}_{lon:.2f}_{day.isoformat()}.json"
    hourly = _load(name) if past else _MEM.get(("wx", name, dt.datetime.now().hour))
    if hourly is None:
        q = {"latitude": lat, "longitude": lon, "start_date": day.isoformat(),
             "end_date": (day + dt.timedelta(days=1)).isoformat(),
             "hourly": "temperature_2m,precipitation,wind_speed_10m", "temperature_unit": "fahrenheit",
             "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "UTC"}
        data = espn._fetch((ARCHIVE if past else FORECAST) + urlencode(q), timeout=20)
        hourly = (data or {}).get("hourly")
        if not hourly or not hourly.get("time"):
            return None
        if past:
            _save(name, hourly)
        else:
            _MEM[("wx", name, dt.datetime.now().hour)] = hourly
    stamp = when.strftime("%Y-%m-%dT%H:00")
    try:
        i = hourly["time"].index(stamp)
    except ValueError:
        return None
    def avg(k):
        xs = [x for x in hourly[k][i:i + 3] if x is not None]
        return sum(xs) / len(xs) if xs else None
    t, w, p = avg("temperature_2m"), avg("wind_speed_10m"), avg("precipitation")
    if t is None or w is None:
        return None
    return {"temp_f": t, "wind_mph": w, "precip_in": p or 0.0}


def for_game(sport: str, home: str, start: dt.datetime, today: Optional[dt.date] = None) -> Optional[dict]:
    """{"indoor": True} or {"temp_f", "wind_mph", "precip_in", "city"}; None when unknown."""
    sport = (sport or "").lower()
    if sport not in SPORTS or not start:
        return None
    from apis.kalshi_match import names_team
    start = start.astimezone(dt.timezone.utc)
    v = None
    for off in (0, -1, 1):
        hits = [x for x in venues(sport, start.date() + dt.timedelta(days=off), today) if x.get("home") and names_team(x["home"], home)]
        if hits:
            v = hits[0]
            break
    if not v:
        return None
    if v.get("indoor"):
        return {"indoor": True, "city": v.get("city")}
    geo = geocode(v["city"], v.get("state"))
    if not geo:
        return None
    wx = at(geo["lat"], geo["lon"], start, today)
    return dict(wx, city=v.get("city")) if wx else None
