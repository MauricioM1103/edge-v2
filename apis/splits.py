"""Bets-versus-money splits from DraftKings' public betting-splits page.

For each game DraftKings publishes, per side of the moneyline, spread and
total, the share of BETS (number of wagers) and the share of HANDLE (money).
When a side has clearly more of the money than of the bets, the bets on it
are larger than average, which is how handicappers read "professional money".
A side with most of the bets but less of the money is the public side.

Source: https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/
(an official page; its robots.txt allows automated readers). It reflects one
sportsbook's customers only, and the numbers move until kick-off.

Nothing here raises: a failed fetch or a page-layout change yields no data
and `status()` says why.
"""
from __future__ import annotations

import hashlib
import html as _html
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

URL = "https://dknetwork.draftkings.com/draftkings-sportsbook-betting-splits/?tb_eg={league}&tb_edate={window}&tb_page={page}"
#: App sport key -> DraftKings event-group id (from the page's league menu).
LEAGUES = {
    "nfl": 88808, "nba": 42648, "nhl": 42133, "mlb": 84240, "wnba": 94682, "ufc": 9034,
    "ncaaf": 87637, "ncaab": 92483, "ncaaw": 36647, "epl": 40253, "ucl": 40685, "uel": 41410, "mls": 89345,
}
CACHE_TTL_S = 20 * 60
MAX_PAGES = 30         # the page lists ten games at a time
SHARP_GAP = 10       # handle% minus bets%, in points, to call a side "sharp money"
PUBLIC_BETS = 60     # bets% at or above this, with the money lagging, is the public side
_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE_DIR = os.path.join(_HERE, ".odds_cache", "splits")
_UA = "Mozilla/5.0 (compatible; edge-dashboard/2; personal betting-splits reader)"

#: sport -> {"at": epoch, "ok": bool, "games": n, "error": str}; survives app reloads.
STATUS: dict = globals().get("STATUS") or {}


def _cache_path(sport: str, window: str) -> str:
    return os.path.join(_CACHE_DIR, f"{sport}_{window}.json")


def _num(text: str) -> Optional[float]:
    m = re.search(r"-?\d+(?:\.\d+)?", (text or "").replace("−", "-"))
    return float(m.group(0)) if m else None


def parse(page: str) -> List[dict]:
    """Page HTML -> [{away, home, when, markets: {moneyline|spread|total: [rows]}}].

    A row is {"selection", "odds", "handle", "bets"} with percentages 0-100.
    """
    games = []
    for block in page.split('class="tb-se ')[1:]:
        text = _html.unescape(re.sub(r"<[^>]+>", "|", block))
        cells = [c.strip() for c in text.split("|")]
        cells = [c for c in cells if c]
        try:
            hdr = cells.index("Selection")
        except ValueError:
            continue
        title = " ".join(cells[1:hdr])  # cells[0] is leftover class text
        m = re.search(r"(.+?)\s+(@|vs)\s+(.+?)\s+((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b.*)$", title)
        if not m:
            continue
        first, sep, second, when = m.group(1).strip(), m.group(2), m.group(3).strip(), m.group(4).strip()
        away, home = (first, second) if sep == "@" else (second, first)
        markets: Dict[str, list] = {}
        cur = None
        i = hdr + 4  # skip the Selection / Odds / Handle / Bets header
        while i < len(cells):
            c = cells[i]
            low = c.lower()
            if low in ("moneyline", "spread", "total"):
                cur = low
                markets.setdefault(cur, [])
                i += 1
                continue
            if low.startswith(("line movement", "splits movement")) or c.startswith("<"):
                break
            if cur and i + 3 < len(cells) and cells[i + 2].endswith("%") and cells[i + 3].endswith("%"):
                markets[cur].append({"selection": c, "odds": _num(cells[i + 1]),
                                     "handle": _num(cells[i + 2]), "bets": _num(cells[i + 3])})
                i += 4
                continue
            i += 1
        if markets:
            games.append({"away": away, "home": home, "when": when, "markets": markets})
    return games


def _get(league: int, window: str, n: int) -> str:
    req = Request(URL.format(league=league, window=window, page=n), headers={"User-Agent": _UA})
    with urlopen(req, timeout=12) as resp:
        return resp.read().decode("utf-8", "replace")


def last_page(page: str) -> int:
    return min(MAX_PAGES, max([1] + [int(x) for x in re.findall(r"tb_page=(\d+)", page)]))


def _all_pages(league: int, window: str) -> tuple:
    """(games from every page, how many pages failed). Raises when the first page does."""
    first = _get(league, window, 1)

    def rest(n):
        try:
            return _get(league, window, n)
        except (OSError, ValueError):            # URLError and timeouts are OSErrors
            return None
    more = range(2, last_page(first) + 1)
    with ThreadPoolExecutor(4) as ex:
        pages = [first] + (list(ex.map(rest, more)) if more else [])
    games, seen = [], set()
    for p in pages:
        for g in parse(p) if p else []:
            k = (g["away"], g["home"], g["when"])
            if k not in seen:
                seen.add(k)
                games.append(g)
    return games, sum(p is None for p in pages)


def fetch(sport: str, window: str = "n7days", max_age_s: int = CACHE_TTL_S) -> List[dict]:
    """Splits for one sport, cached on disk for 20 minutes. [] when unavailable."""
    league = LEAGUES.get((sport or "").lower())
    if not league:
        return []
    path = _cache_path(sport, window)
    try:
        if time.time() - os.path.getmtime(path) <= max_age_s:
            return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        games, missed = _all_pages(league, window)
        STATUS[sport] = {"at": time.time(), "ok": not missed, "games": len(games),
                         "error": f"{missed} page{'s' if missed != 1 else ''} did not load" if missed else None}
        os.makedirs(_CACHE_DIR, exist_ok=True)
        tmp = f"{path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(games, f)
        os.replace(tmp, path)
        return games
    except (URLError, TimeoutError, ConnectionError, OSError, ValueError) as ex:
        STATUS[sport] = {"at": time.time(), "ok": False, "games": 0, "error": type(ex).__name__}
        try:  # an older copy is still better than nothing for a slow-moving split
            if time.time() - os.path.getmtime(path) <= 6 * 3600:
                return json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            pass
        return []


def _names(dk_name: str) -> List[str]:
    """DraftKings writes "DET Lions"; return the forms worth matching."""
    out = [dk_name]
    toks = dk_name.split()
    if len(toks) > 1 and toks[0].isupper() and len(toks[0]) <= 5:
        out.append(" ".join(toks[1:]))
    return out


def _is_team(dk_name: str, team: str) -> bool:
    from apis.kalshi_match import names_team
    return any(names_team(n, team) for n in _names(dk_name))


def find_game(games: List[dict], home: str, away: str) -> Optional[dict]:
    hits = [g for g in games if _is_team(g["home"], home) and _is_team(g["away"], away)]
    if not hits:  # some feeds list a neutral-site game the other way round
        hits = [g for g in games if _is_team(g["home"], away) and _is_team(g["away"], home)]
    return hits[0] if len(hits) == 1 else None


def for_pick(games: List[dict], home: str, away: str, market: str, side: str, point=None) -> Optional[dict]:
    """Splits for one side of one market, or None when it is not listed.

    market: "h2h" | "spreads" | "totals"; side: "home" | "away" | "over" | "under".
    Returns {"handle", "bets", "gap", "read"} where read is "sharp", "public" or "neutral".
    """
    g = find_game(games or [], home, away)
    if not g:
        return None
    key = {"h2h": "moneyline", "spreads": "spread", "totals": "total"}.get((market or "").lower())
    rows = (g["markets"].get(key) or []) if key else []
    row = None
    for r in rows:
        sel = r["selection"]
        if key == "total":
            if sel.lower().startswith(side) and (point is None or _num(sel) is None or abs(_num(sel) - float(point)) < 1.01):
                row = r
        else:
            team = home if side == "home" else away if side == "away" else None
            name = re.sub(r"\s*[+\-−]?\d+(?:\.\d+)?\s*$", "", sel) if key == "spread" else sel
            if team and _is_team(name, team):
                row = r
    if row is None or row.get("handle") is None or row.get("bets") is None:
        return None
    gap = row["handle"] - row["bets"]
    read = "sharp" if gap >= SHARP_GAP else ("public" if (row["bets"] >= PUBLIC_BETS and gap <= -SHARP_GAP) else "neutral")
    return {"handle": row["handle"], "bets": row["bets"], "gap": gap, "read": read, "selection": row["selection"]}


def status_line() -> str:
    bad = [f"{k} ({v.get('error')})" for k, v in sorted(STATUS.items()) if not v.get("ok")]
    return ("Betting splits unavailable for: " + ", ".join(bad)) if bad else ""
