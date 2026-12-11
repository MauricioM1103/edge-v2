"""Permanent store of pre-game odds snapshots, for backtesting.

The odds cache keeps one file per request and overwrites it on every refresh,
so a game's pre-game prices disappear as soon as the next fetch no longer
lists it. Two backtest runs an hour apart graded 341 and then 299 games for
that reason. This module keeps, for every game seen, the LAST snapshot taken
before it started, slimmed to what a backtest needs (Pinnacle plus the shop
books; moneyline, spread, total).

Files: .odds_cache/archive/<YYYY-MM-DD of start, UTC>.json -> {game_id: game}
"""
from __future__ import annotations

import datetime as dt
import json
import os
from typing import Dict, Iterable, List

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE_DIR = os.path.join(ROOT, ".odds_cache", "archive")
KEEP_BOOKS = {"pinnacle", "bovada", "lowvig.ag", "betonline.ag", "betus", "mybookie.ag"}
KEEP_MARKETS = {"h2h", "spreads", "totals"}


def _ts(s):
    return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def quote_time(game: dict):
    """Latest quote timestamp in a game snapshot, or None."""
    stamps = []
    for b in game.get("bookmakers") or []:
        for m in b.get("markets") or []:
            v = m.get("last_update") or b.get("last_update")
            if v:
                try:
                    stamps.append(_ts(v))
                except ValueError:
                    pass
    return max(stamps) if stamps else None


def slim(game: dict) -> dict:
    books = []
    for b in game.get("bookmakers") or []:
        if (b.get("title") or "").lower() not in KEEP_BOOKS:
            continue
        mk = [{"key": m.get("key"), "last_update": m.get("last_update") or b.get("last_update"),
               "outcomes": [{k: o.get(k) for k in ("name", "price", "point") if o.get(k) is not None}
                            for o in m.get("outcomes") or []]}
              for m in b.get("markets") or [] if m.get("key") in KEEP_MARKETS]
        if mk:
            books.append({"title": b.get("title"), "markets": mk})
    return {k: game.get(k) for k in ("id", "sport_key", "commence_time", "home_team", "away_team")} | {"bookmakers": books}


def _path(day: str) -> str:
    return os.path.join(ARCHIVE_DIR, f"{day}.json")


def store(games: Iterable[dict]) -> int:
    """Save pre-game snapshots. A game already stored is replaced only by a
    later snapshot that is still before its start. Returns games written."""
    by_day: Dict[str, List[tuple]] = {}
    for g in games or []:
        if not isinstance(g, dict) or not g.get("id") or not g.get("commence_time") or not g.get("bookmakers"):
            continue
        try:
            start = _ts(g["commence_time"])
        except ValueError:
            continue
        q = quote_time(g)
        if q is None or q >= start:
            continue  # no timestamp, or taken after kick-off
        if not any((b.get("title") or "").lower() == "pinnacle" for b in g["bookmakers"]):
            continue  # nothing can be priced without the sharp line
        by_day.setdefault(start.date().isoformat(), []).append((g, q))
    written = 0
    for day, items in by_day.items():
        path = _path(day)
        try:
            cur = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            cur = {}
        changed = False
        for g, q in items:
            old = cur.get(g["id"])
            if old is not None:
                oq = quote_time(old)
                if oq is not None and oq >= q:
                    continue
            s = slim(g)
            if not s["bookmakers"]:
                continue
            cur[g["id"]] = s
            changed = True
            written += 1
        if changed:
            os.makedirs(ARCHIVE_DIR, exist_ok=True)
            tmp = f"{path}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cur, f)
            os.replace(tmp, path)
    return written


def load_all() -> List[dict]:
    out = []
    try:
        names = sorted(os.listdir(ARCHIVE_DIR))
    except OSError:
        return out
    for n in names:
        if not n.endswith(".json"):
            continue
        try:
            out.extend(json.load(open(os.path.join(ARCHIVE_DIR, n), encoding="utf-8")).values())
        except (OSError, ValueError):
            continue
    return out
