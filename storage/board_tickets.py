"""The Board's memory of the tickets it has shown.

The ledger (storage/picks.py) only records picks with an edge of 2% or more,
so a smaller ticket used to vanish from the Board the moment its game started:
started games are no longer priced. This file remembers every ticket the Board
draws, for a few hours, so it can stay on the Board in play. It is not a
record: nothing here is graded, counted in results or copied to GitHub, and a
hosted app loses it on restart.
"""
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from calc import live
from storage.agent_ledger import _started

#: How long after its start a ticket is remembered.
KEEP = timedelta(hours=12)


def default_path() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "board_tickets.json")


def _read(path: str) -> List[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def _write(path: str, rows: List[dict]) -> None:
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f)
    os.replace(tmp, path)


def _fresh(r: dict, now: datetime) -> bool:
    start = live._start(r)
    return start is not None and now < start + KEEP


def _key(r: dict) -> tuple:
    return live.key(r.get("event_id"), r.get("market"), r.get("selection"))


def _row(e: dict, unit_dollars: float) -> Optional[dict]:
    start = e.get("start_utc") or e.get("commence_time")
    if isinstance(start, datetime):
        start = start.isoformat()
    stake = float(e.get("stake_dollars") or 0)
    if not start or (stake <= 0 and not e.get("agent_pick")):
        return None
    r = {
        "sport": (e.get("_sport") or "").lower(), "event_id": str(e.get("espn_event_id") or e.get("event_id") or ""),
        "event_name": e.get("matchup") or "", "market": e.get("market") or "h2h", "selection": e.get("side_label") or "",
        "point": e.get("point"), "price_american": e.get("price"), "book": e.get("book") or "",
        "risk_units": round(stake / unit_dollars, 2) if unit_dollars > 0 else 0.0, "start_utc": start,
        "three_way": bool(e.get("three_way")), "market_family": "prop" if e.get("is_prop") else "game",
        "status": "open", "kept": True,
    }
    r["id"] = "bt" + hashlib.sha1(repr(_key(r)).encode()).hexdigest()[:10]
    return r


def remember(tickets: List[dict], unit_dollars: float, now: Optional[datetime] = None, path: Optional[str] = None) -> int:
    """Remember the tickets the Board is showing. Returns how many are new.

    A ticket is only taken on, and only updated, before its game starts: what
    is kept is the last price and stake shown pre-game.
    """
    now = now or datetime.now(timezone.utc)
    path = path or default_path()
    stored = _read(path)
    rows = {_key(r): r for r in stored if _fresh(r, now)}
    before = json.dumps(sorted(rows.values(), key=lambda r: r.get("id") or ""), sort_keys=True)
    new = 0
    for e in tickets:
        if _started(e, now):
            continue
        r = _row(e, unit_dollars)
        if r is None or live._start(r) is None:
            continue
        new += _key(r) not in rows
        rows[_key(r)] = r
    out = sorted(rows.values(), key=lambda r: r.get("id") or "")
    if len(out) != len(stored) or json.dumps(out, sort_keys=True) != before:
        try:
            _write(path, out)
        except OSError:
            return 0
    return new


def rows(now: Optional[datetime] = None, path: Optional[str] = None) -> List[dict]:
    now = now or datetime.now(timezone.utc)
    return [r for r in _read(path or default_path()) if _fresh(r, now)]
