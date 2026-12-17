"""Kalshi history for the market-making backtest (free: public endpoints, no sign-in).

One file per market in .odds_cache/kalshi_mm/, written once and reused:

    {"ticker", "series", "event", "result" (1 yes won, 0 no won, None void),
     "start" (estimated game start, epoch s), "close" (epoch s),
     "volume", "bars": [[ts, yes_bid, yes_ask, volume], ...],     one per minute, cents, quotes carried forward
     "buys":  {minute_ts: {price_cents: contracts}},              takers buying Yes (they lift asks)
     "sells": {minute_ts: {price_cents: contracts}}}              takers selling Yes (they hit bids)

Bars are keyed by the END of their minute. Trades are bucketed by the minute
they END in too, so "the trades of bar i" happened inside bar i.

The trade tape is the expensive part (up to a few hundred requests for one
busy game), which is why it is boiled down to volume per price per minute and
saved. Nothing here needs or sends credentials.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
from typing import Dict, List, Optional

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, ".odds_cache", "kalshi_mm")
HOST = "https://api.elections.kalshi.com/trade-api/v2"

#: series -> hours from game start to Kalshi's "expected expiration". Kalshi
#: does not publish the start time; expected expiration is start + this.
SERIES = {
    "KXNBAGAME": 3.0,
    "KXNFLGAME": 3.0,
    "KXNHLGAME": 3.0,
    "KXNCAAFGAME": 3.0,
    "KXNCAAMBGAME": 3.0,
    "KXEPLGAME": 3.0,
}
#: longest a game of each kind runs, hours. The start is never taken to be later than
#: close - this, so a late or wrong "expected expiration" cannot put in-play minutes
#: into the pre-game window (it can only cut the window short).
LONGEST = {"KXNBAGAME": 3.0, "KXNFLGAME": 3.7, "KXNHLGAME": 3.2, "KXNCAAFGAME": 4.3, "KXNCAAMBGAME": 2.7, "KXEPLGAME": 2.2}
SHORTEST = 1.5          # no game of these kinds closes sooner than this after it starts
VERSION = 3
STARTS_PATH = os.path.join(os.path.dirname(DIR), "kalshi_mm_starts.json")
_STARTS: Dict[str, dict] = {}
PRE_HOURS = 12          # hours of quotes kept before the estimated start
REQUESTS = {"n": 0}     # running count, so a run can say what it cost in calls

_session = requests.Session()


def _get(path: str, params: Optional[dict] = None, tries: int = 9):
    wait = 1.0
    for _ in range(tries):
        REQUESTS["n"] += 1
        try:
            r = _session.get(HOST + path, params=params, timeout=20)
        except requests.RequestException:
            time.sleep(wait)
            wait = min(wait * 2, 30)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(wait)
            wait = min(wait * 2, 30)
            continue
        if r.status_code != 200:
            return None
        return r.json()
    return None


def est_start(series: str, expected: Optional[int], close: int) -> Optional[int]:
    """Estimated game start, or None when it cannot be placed.

    Kalshi's expected expiration is start + 3h for most games, but for some (college football
    above all) it is a day-level placeholder hours or a day off. The close is known exactly and
    a game lasts between SHORTEST and LONGEST hours, so: use expected - 3h when that leaves a
    game of believable length; otherwise fall back to close - LONGEST, the earliest the game
    can have started. Either way the start is never placed later than the real one by more
    than the gap between the longest and the actual game, so in-play minutes do not leak into
    the pre-game window; the window can only be cut short."""
    longest = int(LONGEST.get(series, 3.0) * 3600)
    if close is None:
        return None
    if expected is not None:
        s0 = expected - int(SERIES.get(series, 3.0) * 3600)
        if SHORTEST * 3600 <= close - s0 <= longest + 1800:
            return min(s0, close - int(SHORTEST * 3600))
    return close - longest


def _starts() -> Dict[str, dict]:
    if not _STARTS:
        try:
            with open(STARTS_PATH, "r", encoding="utf-8") as f:
                _STARTS.update(json.load(f))
        except (OSError, ValueError):
            pass
    return _STARTS


def real_start(event: str, fetch_missing: bool = True) -> Optional[int]:
    """The game's scheduled start from Kalshi's own milestone for the event (saved once).
    None when Kalshi has none."""
    st = _starts()
    if event in st:
        return st[event]["start"]
    if not fetch_missing:
        return None
    j = _get("/milestones", {"related_event_ticker": event, "limit": 10})
    for ms in (j or {}).get("milestones") or []:
        if ms.get("start_date") and event in (ms.get("primary_event_tickers") or []):
            st[event] = {"start": _epoch(ms["start_date"]), "end": _epoch(ms["end_date"]) if ms.get("end_date") else None}
            with open(STARTS_PATH, "w", encoding="utf-8") as f:
                json.dump(st, f)
            return st[event]["start"]
    return None


def covered(m: dict, start: int) -> bool:
    """Does the saved tape reach this start? (Pre-game files stop five minutes after the start
    they were saved with.)"""
    return bool(m.get("full")) or start <= m.get("tape_to", m["start"] + 300) - 240


def _epoch(iso: str) -> int:
    return int(dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def _cents(v) -> Optional[int]:
    try:
        return int(round(float(v) * 100))
    except (TypeError, ValueError):
        return None


def settled_markets(series: str, max_pages: int = 6) -> List[dict]:
    """Settled markets of a series, newest first."""
    out, cursor = [], None
    for _ in range(max_pages):
        p = {"status": "settled", "limit": 1000, "series_ticker": series}
        if cursor:
            p["cursor"] = cursor
        j = _get("/markets", p)
        if not j:
            break
        out.extend(j.get("markets") or [])
        cursor = j.get("cursor")
        if not cursor:
            break
    out.sort(key=lambda m: m.get("close_time") or "", reverse=True)
    return out


def one_per_event(markets: List[dict]) -> List[dict]:
    """The two (or three) markets of a game mirror each other; keep one, never the draw."""
    seen, out = set(), []
    for m in sorted(markets, key=lambda m: (m.get("close_time") or "", m.get("ticker") or ""), reverse=True):
        ev = m.get("event_ticker")
        if ev in seen or str(m.get("ticker", "")).endswith("-TIE"):
            continue
        seen.add(ev)
        out.append(m)
    return out


def path(ticker: str) -> str:
    return os.path.join(DIR, ticker.replace("/", "_") + ".json")


def load(ticker: str) -> Optional[dict]:
    try:
        with open(path(ticker), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def load_all() -> List[dict]:
    """Every saved market of the current file version."""
    out = []
    if not os.path.isdir(DIR):
        return out
    for name in sorted(os.listdir(DIR)):
        if name.endswith(".json"):
            try:
                with open(os.path.join(DIR, name), "r", encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            if d.get("v") != VERSION:
                continue
            rs = real_start(d["event"], fetch_missing=False)
            if rs is not None and rs != d["start"]:
                if not covered(d, rs) or rs >= d["close"]:
                    continue                    # tape stops before the real start: fetch again first
                d["start"], d["start_real"] = rs, True
            elif rs is not None:
                d["start_real"] = True
            out.append(d)
    return out


def by_event(markets: List[dict]) -> Dict[str, List[dict]]:
    """Saved markets grouped by game, draws left out, each game's markets in ticker order."""
    out: Dict[str, List[dict]] = {}
    for m in sorted(markets, key=lambda m: m["ticker"]):
        if not m["ticker"].endswith("-TIE"):
            out.setdefault(m["event"], []).append(m)
    return out


def fetch(market: dict, series: str, log=print, full: bool = False) -> Optional[dict]:
    """Bars and trade volume for one settled market; cached. None if it has no usable quotes.
    Most of a game's trading is during play and that tape is most of the download, so unless
    `full` is set the tape stops five minutes after the estimated start ("full": false in the
    file). Methods that quote during play are only run on games saved with the whole tape."""
    ticker = market["ticker"]
    hit = load(ticker)
    known = real_start(market.get("event_ticker"))
    if hit is not None and hit.get("v") == VERSION and (hit.get("full") or not full) and (known is None or covered(hit, known)):
        return hit
    close = _epoch(market["close_time"])
    exp = market.get("expected_expiration_time") or market.get("occurrence_datetime")
    start = known if known is not None and known < close else est_start(series, _epoch(exp) if exp else None, close)
    first = max(start - PRE_HOURS * 3600, _epoch(market["open_time"]))

    bars: List[List[int]] = []
    lo = first
    while lo < close:
        hi = min(lo + 4000 * 60, close + 60)
        j = _get(f"/series/{series}/markets/{ticker}/candlesticks",
                 {"start_ts": lo, "end_ts": hi, "period_interval": 1})
        if j is None:
            log(f"  {ticker}: quote request failed, not saved")
            return None
        for c in j.get("candlesticks") or []:
            b = _cents((c.get("yes_bid") or {}).get("close_dollars"))
            a = _cents((c.get("yes_ask") or {}).get("close_dollars"))
            try:
                v = float(c.get("volume_fp") or 0)
            except (TypeError, ValueError):
                v = 0.0
            bars.append([int(c["end_period_ts"]), b, a, v])
        lo = hi
    bars.sort()
    # carry the last quote forward across minutes with nothing new
    lb = la = None
    clean = []
    for ts, b, a, v in bars:
        lb = b if b is not None else lb
        la = a if a is not None else la
        if lb is None or la is None:
            continue
        clean.append([ts, lb, la, round(v, 2)])
    if len(clean) < 30:
        return None

    buys: Dict[str, Dict[str, float]] = {}
    sells: Dict[str, Dict[str, float]] = {}
    pages, seen = 0, set()
    last_ts = close + 60 if full else start + 300
    # Kalshi keeps recent trades on one endpoint and older ones on another; ask both.
    for ep in ("/markets/trades", "/historical/trades"):
        cursor = None
        while True:
            p = {"ticker": ticker, "limit": 1000, "min_ts": first, "max_ts": last_ts}
            if cursor:
                p["cursor"] = cursor
            j = _get(ep, p)
            if j is None:
                log(f"  {ticker}: trade tape request failed, not saved")
                return None                      # never save half a tape
            pages += 1
            for t in j.get("trades") or []:
                tid = t.get("trade_id")
                if tid in seen:
                    continue
                seen.add(tid)
                try:
                    ts = _epoch(t["created_time"])
                    px = _cents(t.get("yes_price_dollars"))
                    n = float(t.get("count_fp") or 0)
                except (KeyError, TypeError, ValueError):
                    continue
                if px is None or n <= 0:
                    continue
                minute = str((ts // 60 + 1) * 60)
                side = buys if t.get("taker_side") == "yes" else sells
                d = side.setdefault(minute, {})
                d[str(px)] = round(d.get(str(px), 0.0) + n, 2)
            cursor = j.get("cursor")
            if not cursor:
                break
    res = market.get("result")
    try:
        vol = float(market.get("volume_fp") or 0)
    except (TypeError, ValueError):
        vol = 0.0
    out = {"ticker": ticker, "series": series, "event": market.get("event_ticker"),
           "result": 1 if res == "yes" else 0 if res == "no" else None,
           "start": start, "close": close, "volume": vol,
           "bars": clean, "buys": buys, "sells": sells, "trade_pages": pages, "full": bool(full), "v": VERSION, "tape_to": last_ts, "start_real": known is not None,
           "sub": market.get("yes_sub_title")}
    # the tape must account for the bars' volume, or fills would be missing: do not keep a short one
    lim = close + 60 if full else start
    bar_v = sum(b[3] for b in clean if b[0] <= lim)
    tape_v = sum(sum(d.values()) for side in (buys, sells) for k, d in side.items() if int(k) <= lim)
    if abs(bar_v - tape_v) > max(5.0, 0.02 * bar_v):
        log(f"  {ticker}: tape {tape_v:.0f} does not match bars {bar_v:.0f}, not saved")
        return None
    os.makedirs(DIR, exist_ok=True)
    with open(path(ticker), "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    log(f"  {ticker}: {len(clean)} minutes, {pages} trade pages")
    return out


def both_sides(markets: List[dict], events: List[str]) -> List[dict]:
    """The two team markets (never the draw) of each named game."""
    keep = set(events)
    return [m for m in markets if m.get("event_ticker") in keep and not str(m.get("ticker", "")).endswith("-TIE")]


# --------------------------------------------------------------------------
# the sharp book's fair price for a Kalshi game (from the saved two-year set)
# --------------------------------------------------------------------------
FAIR_PATH = os.path.join(ROOT, ".odds_cache", "kalshi_mm_fair.json")
SPORT = {"KXNBAGAME": "nba", "KXNFLGAME": "nfl", "KXNHLGAME": "nhl", "KXNCAAFGAME": "ncaaf", "KXEPLGAME": "epl"}
_MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def _norm(s: str) -> str:
    import re
    return re.sub(r"[^a-z ]", "", (s or "").lower()).strip()


def team_match(sub: str, name: str) -> bool:
    """Kalshi names a side by city ("Minnesota", "Los Angeles L"); the odds feed by full name."""
    s, n = _norm(sub), _norm(name)
    if not s or not n:
        return False
    t = s.split()
    if len(t) > 1 and len(t[-1]) == 1:
        city = " ".join(t[:-1])
        return n.startswith(city) and n[len(city):].strip()[:1] == t[-1]
    return n.startswith(s) or s in n


def event_date(event_ticker: str) -> Optional[dt.date]:
    import re
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", event_ticker or "")
    if not m or m.group(2) not in _MON:
        return None
    try:
        return dt.date(2000 + int(m.group(1)), _MON[m.group(2)], int(m.group(3)))
    except ValueError:
        return None


def match_fair(markets_by_series: Dict[str, List[dict]], rows: List[dict]) -> Dict[str, dict]:
    """{ticker: {"fair", "lead_h"}} for every Kalshi game market that is exactly one game in `rows`
    (moneyline offers of the lab dataset: sport, day, home_team, away_team, side, fair, lead_h).
    Both teams and the date (within a day) must agree."""
    games: Dict[tuple, Dict[str, dict]] = {}
    for r in rows:
        if r.get("market") == "h2h" and r.get("side") in ("home", "away"):
            games.setdefault((r["sport"], r["game_id"]), {})[r["side"]] = r
    out: Dict[str, dict] = {}
    for series, ms in markets_by_series.items():
        sp = SPORT.get(series)
        by_ev: Dict[str, List[dict]] = {}
        for m in ms:
            if not str(m.get("ticker", "")).endswith("-TIE"):
                by_ev.setdefault(m.get("event_ticker"), []).append(m)
        for ev, mm in by_ev.items():
            d = event_date(ev)
            if d is None or len(mm) != 2:
                continue
            subs = [m.get("yes_sub_title") or "" for m in mm]
            found = []
            for (s, _), sides in games.items():
                if s != sp:
                    continue
                any_r = next(iter(sides.values()))
                if abs((dt.date.fromisoformat(any_r["day"]) - d).days) > 1:
                    continue
                h, a = any_r["home_team"], any_r["away_team"]
                straight = team_match(subs[0], h) and team_match(subs[1], a)
                swapped = team_match(subs[0], a) and team_match(subs[1], h)
                if straight != swapped:            # "Louisiana" also matches "Louisiana Tech": if both ways fit, skip
                    found.append((sides, ("home", "away") if straight else ("away", "home")))
            if len(found) != 1:
                continue
            sides, order = found[0]
            for m, side in zip(mm, order):
                r = sides.get(side)
                if r:
                    out[m["ticker"]] = {"fair": r["fair"], "lead_h": r["lead_h"]}
    return out


def load_fair() -> Dict[str, dict]:
    try:
        with open(FAIR_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}
