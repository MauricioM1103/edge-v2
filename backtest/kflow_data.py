"""Kalshi's own trade tape for the sharp-money backtests. Public endpoints only: no key is read or sent.

Everything lands in one SQLite file (.odds_cache/kalshi_flow/flow.db) and each market is saved whole or not
at all, so a stopped download picks up where it left off.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import threading
import time
import zlib
from typing import Callable, Dict, List, Optional

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, ".odds_cache", "kalshi_flow", "flow.db")
HOST = "https://api.elections.kalshi.com/trade-api/v2"

SERIES: Dict[str, str] = {
    "KXNFLGAME": "nfl", "KXNBAGAME": "nba", "KXMLBGAME": "mlb", "KXNHLGAME": "nhl", "KXNCAAFGAME": "ncaaf",
    "KXNCAAMBGAME": "ncaab", "KXNCAAWBGAME": "ncaaw", "KXWNBAGAME": "wnba", "KXCFLGAME": "cfl",
    "KXATPMATCH": "atp", "KXWTAMATCH": "wta", "KXUFCFIGHT": "ufc", "KXBOXINGFIGHT": "boxing",
    "KXEPLGAME": "epl", "KXLALIGAGAME": "la_liga", "KXBUNDESLIGAGAME": "bundesliga", "KXSERIEAGAME": "serie_a",
    "KXLIGUE1GAME": "ligue_1", "KXUCLGAME": "ucl", "KXUELGAME": "uel", "KXMLSGAME": "mls", "KXNWSLGAME": "nwsl",
    "KXLIGAMXGAME": "liga_mx",
}
THREE_WAY = {"epl", "la_liga", "bundesliga", "serie_a", "ligue_1", "ucl", "uel", "mls", "nwsl", "liga_mx"}
#: least hours from listed start to close; less, and "pre-game" trades could be in-play. Tennis and fight starts are
#: loose, so those are bet an hour early (kflow.LOOSE) and only need the market open well past that bet.
SHORTEST = {"atp": -0.4, "wta": -0.4, "ufc": -0.5, "boxing": -0.5}
MILESTONES = ("football_game", "basketball_game", "baseball_game", "baseball_tournament", "hockey_tournament", "hockey_match",
              "tennis_tournament_singles", "mma_match", "soccer_tournament_multi_leg", "one_off_milestone")
TAPE_HOURS = 24
QUOTE_FROM, QUOTE_TO = 70 * 60, 5 * 60      # seconds before the start


def ts(iso: str) -> float:
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def start_ok(league: str, start: float, close: float) -> bool:
    return close - start >= SHORTEST.get(league, 1.5) * 3600


# --- the wire -----------------------------------------------------------------
class Client:
    """GET with one shared pace, so parallel workers stay under Kalshi's public limit."""

    def __init__(self, per_second: float = 19.0):
        import requests
        self.local, self.requests = threading.local(), requests
        self.gap, self.next, self.lock, self.n, self.slowed = 1.0 / per_second, 0.0, threading.Lock(), 0, 0

    def __call__(self, path: str, **q) -> Optional[dict]:
        if not hasattr(self.local, "s"):
            self.local.s = self.requests.Session()
        wait = 1.0
        cost = 5 if "candlesticks" in path else 1       # Kalshi charges quotes five times what it charges trades
        for _ in range(10):
            with self.lock:
                now = time.time()
                at = max(now, self.next)
                self.next = at + self.gap * cost
                self.n += 1
            time.sleep(max(0.0, at - now))
            try:
                r = self.local.s.get(HOST + path, params=q, timeout=40)
                if r.status_code == 200:
                    return r.json()
                if r.status_code not in (429, 500, 502, 503, 504):
                    return None
                self.slowed += r.status_code == 429
            except (self.requests.RequestException, ValueError):
                pass
            time.sleep(wait)
            wait = min(20.0, wait * 1.7)
        return None


# --- storage ------------------------------------------------------------------
def connect(path: str = PATH) -> sqlite3.Connection:
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""create table if not exists market(ticker text primary key, event text, league text, start real, close real, value real, volume real);
        create table if not exists tape(ticker text primary key, blob blob);
        create table if not exists quote(ticker text primary key, blob blob);
        create table if not exists note(k text primary key, v text);""")
    return db


def save_markets(db, rows: List[dict]) -> None:
    db.executemany("insert or replace into market values(:ticker,:event,:league,:start,:close,:value,:volume)", rows)
    db.commit()


def pack_trades(trades: List[dict]) -> bytes:
    """Rows of (time ms, Yes price in 1/10000 $, contracts in 1/100, taker bought Yes, block trade), oldest first."""
    a = np.array([(round(ts(t["created_time"]) * 1000), round(float(t["yes_price_dollars"]) * 1e4), round(float(t["count_fp"]) * 100),
                   t["taker_side"] == "yes", bool(t.get("is_block_trade"))) for t in trades], dtype=np.int64).reshape(-1, 5)
    return zlib.compress(a[np.argsort(a[:, 0], kind="stable")].tobytes(), 6)


def unpack_trades(blob: bytes) -> np.ndarray:
    return np.frombuffer(zlib.decompress(blob), dtype=np.int64).reshape(-1, 5)


def unpack_quotes(blob: bytes) -> list:
    return json.loads(zlib.decompress(blob))


def todo(db, table: str) -> List[str]:
    return [t for t, in db.execute(f"select ticker from market where ticker not in (select ticker from {table}) order by close desc, ticker")]


def quote_tickers(db) -> set:
    """Two-way games need one market's quotes (the other side is its mirror); soccer needs all three."""
    first = "select min(ticker) from market group by event"
    three = ",".join(f"'{x}'" for x in sorted(THREE_WAY))
    return {t for t, in db.execute(f"select ticker from market where league in ({three}) union {first}")}


# --- one market ---------------------------------------------------------------
def get_tape(m: dict, get: Callable, old: bool = True) -> Optional[bytes]:
    """Every trade in the day before the start, or None if any page is missing."""
    out, cursor = [], ""
    for _ in range(400):
        q = {"ticker": m["ticker"], "limit": 1000, "min_ts": int(m["start"] - TAPE_HOURS * 3600), "max_ts": int(m["start"])}
        d = get("/historical/trades" if old else "/markets/trades", **q, **({"cursor": cursor} if cursor else {}))
        if d is None or "trades" not in d:
            return None
        out += d["trades"] or []
        cursor = d.get("cursor") or ""
        if not cursor or not d["trades"]:
            return pack_trades(out)
    return None


def fetch_tape(db, m: dict, get: Callable, old: bool = True) -> bool:
    blob = get_tape(m, get, old)
    if blob is not None:
        db.execute("insert or replace into tape values(?,?)", (m["ticker"], blob))
        db.commit()
    return blob is not None


def get_quotes(m: dict, get: Callable, old: bool = True) -> Optional[bytes]:
    """[[candle end, yes bid, yes ask], ...] per minute; a side with no offer is None."""
    q = {"start_ts": int(m["start"] - QUOTE_FROM), "end_ts": int(m["start"] - QUOTE_TO), "period_interval": 1}
    series = m["ticker"].split("-")[0]
    d = get(f"/historical/markets/{m['ticker']}/candlesticks" if old else f"/series/{series}/markets/{m['ticker']}/candlesticks", **q)
    if d is None or "candlesticks" not in d:
        return None

    return pack_quotes(d["candlesticks"] or [])


def pack_quotes(candles: list, lo: float = 0, hi: float = 9e18) -> bytes:
    def px(c, k):
        v = (c.get(k) or {}).get("close", (c.get(k) or {}).get("close_dollars"))
        return None if v is None else float(v)
    return zlib.compress(json.dumps([[c["end_period_ts"], px(c, "yes_bid"), px(c, "yes_ask")] for c in candles if lo <= c["end_period_ts"] <= hi]).encode())


def get_quotes_many(ms: List[dict], get: Callable) -> Dict[str, bytes]:
    """Recent markets with nearby starts, in one request. A market Kalshi leaves out is left out here too."""
    d = get("/markets/candlesticks", market_tickers=",".join(m["ticker"] for m in ms), start_ts=int(min(m["start"] for m in ms) - QUOTE_FROM),
            end_ts=int(max(m["start"] for m in ms) - QUOTE_TO), period_interval=1)
    got = {x["market_ticker"]: x.get("candlesticks") or [] for x in (d or {}).get("markets") or []}
    return {m["ticker"]: pack_quotes(got[m["ticker"]], m["start"] - QUOTE_FROM, m["start"] - QUOTE_TO) for m in ms if got.get(m["ticker"])}


# --- the list of games --------------------------------------------------------
def list_series(series: str, get: Callable) -> List[dict]:
    out: Dict[str, dict] = {}
    for path, q in (("/historical/markets", {}), ("/markets", {"status": "settled"})):
        cursor = ""
        while True:
            d = get(path, series_ticker=series, limit=1000, **q, **({"cursor": cursor} if cursor else {}))
            if d is None:
                raise RuntimeError(f"{series}: the market list did not load")
            out.update({m["ticker"]: m for m in d.get("markets") or []})
            cursor = d.get("cursor") or ""
            if not cursor or not d.get("markets"):
                break
    return list(out.values())


def list_starts(get: Callable, kind: str, since: str = "2025-04-01T00:00:00Z") -> Dict[str, float]:
    """event ticker -> scheduled start, from Kalshi's milestones. Two starts for one event: the earlier, which is the safe one."""
    out: Dict[str, float] = {}
    cursor = ""
    while True:
        d = get("/milestones", limit=500, type=kind, minimum_start_date=since, **({"cursor": cursor} if cursor else {}))
        if d is None:
            raise RuntimeError(f"{kind}: the start times did not load")
        for x in d.get("milestones") or []:
            for e in x.get("primary_event_tickers") or []:
                if e.split("-")[0] in SERIES:
                    out[e] = min(ts(x["start_date"]), out.get(e, 9e18))
        cursor = d.get("cursor") or ""
        if not cursor or not d.get("milestones"):
            return out
