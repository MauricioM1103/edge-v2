"""Paper ledger for the Handicapper agent's picks (v3 Desk).

Every pick the agent puts on its card is written here once, at the moment it
is first seen, with the book, the price, the sharp fair value and the checks
behind it. Nothing in it is a bet the user placed: it exists so the agent's
record is measured rather than claimed.

It is a separate file (agent_picks.json, gitignored) and reuses the grading in
storage.picks by passing its own path. It is never the app ledger, so
storage.picks does not sync it to the remote ledger repository.

Rules, chosen so the record cannot flatter the agent:
  - one row per game market (event, market, line, player): the first pick wins.
    A later scan that prefers the other side, or sees a better price, changes
    nothing. `last_seen` is the only field a repeat scan updates.
  - a pick is only written before the game starts.
  - rows are never deleted here.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import List, Optional

from storage import picks as picks_store

SOURCE = "handicapper-paper"


def default_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "agent_picks.json")


def list_picks(path: Optional[str] = None) -> List[dict]:
    return picks_store.list_picks(path or default_path())


def _started(e: dict, now: datetime) -> bool:
    if (e.get("status_state") or "pre") != "pre":
        return True
    start = e.get("start_utc") or e.get("commence_time")
    if isinstance(start, str):
        try:
            start = datetime.fromisoformat(start.replace("Z", "+00:00"))
        except ValueError:
            return False
    if isinstance(start, datetime):
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        return start <= now
    return False


def row_from_edge(e: dict, now_iso: str) -> dict:
    """Board row the agent took -> ledger row. `e["capper"]` is the structured
    result the Board stores (handicapper.assess plus units)."""
    c = e.get("capper") or {}
    start = e.get("start_utc") or e.get("commence_time")
    if isinstance(start, datetime):
        start = start.isoformat()
    price = e.get("price")
    try:
        p = float(price)
        dec = 1.0 + (p / 100.0 if p > 0 else 100.0 / abs(p))
    except (TypeError, ValueError, ZeroDivisionError):
        dec = None
    return {
        "sport": (e.get("_sport") or "").lower(),
        "event_id": e.get("espn_event_id") or e.get("event_id"),
        "event_name": e.get("matchup") or "",
        "market": e.get("market") or "h2h",
        "selection": e.get("side_label") or "",
        "point": e.get("point"),
        "price_american": price,
        "price_decimal": dec,
        "book": e.get("book") or "",
        "projected_prob": e.get("fair_prob"),
        "implied_prob": e.get("book_implied"),
        "risk_units": float(c.get("units") or 0),
        "win_units": None,
        "confidence": c.get("confidence"),
        "form": c.get("form"),
        "money": c.get("money"),
        "reads": dict(c.get("reads") or {}),
        "steps": [dict(s) for s in (c.get("steps") or [])],
        "capper_note": e.get("capper_note"),
        "methodology": "Handicapper agent (paper)",
        "source": SOURCE,
        "start_utc": start,
        "pick_type": "pre_game",
        "three_way": bool(e.get("three_way")),
        "market_family": "prop" if e.get("is_prop") else "game",
        "player": e.get("prop_player"),
        "kalshi_ticker": e.get("kalshi_ticker"),
        "last_seen": now_iso,
    }


def log_card(edges: list, path: Optional[str] = None, now: Optional[datetime] = None) -> int:
    """Record the agent's picks among `edges`. Returns how many were new."""
    file_path = path or default_path()
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat(timespec="seconds")
    taken = [e for e in (edges or []) if e.get("agent_pick") and float((e.get("capper") or {}).get("units") or 0) > 0]
    if not taken:
        return 0
    existing = picks_store.list_picks(file_path)
    slots = {picks_store._market_slot(p): p for p in existing}
    new = 0
    touched = False
    for e in taken:
        row = row_from_edge(e, now_iso)
        if not row["event_id"] or not row["selection"]:
            continue
        slot = picks_store._market_slot(row)
        prev = slots.get(slot)
        if prev is not None:
            prev["last_seen"] = now_iso
            touched = True
            continue
        if _started(e, now):
            continue
        slots[slot] = picks_store.add_pick(row, path=file_path)
        new += 1
    if touched and not new:
        # keep last_seen fresh without rewriting on every scan: once a minute is plenty
        _touch(file_path, {id_: now_iso for id_ in (p.get("id") for p in slots.values()) if id_}, existing)
    return new


def _touch(file_path: str, seen: dict, before: List[dict]) -> None:
    try:
        last = max((p.get("last_seen") or "" for p in before), default="")
        if last and (datetime.fromisoformat(max(seen.values())) - datetime.fromisoformat(last)).total_seconds() < 60:
            return
    except (ValueError, TypeError):
        pass
    rows = picks_store._load_for_write(file_path)
    for p in rows:
        if p.get("id") in seen:
            p["last_seen"] = seen[p["id"]]
    picks_store._save(file_path, rows)


def settle(path: Optional[str] = None) -> int:
    """Grade finished games. Returns how many rows were settled."""
    try:
        return picks_store.auto_settle(path=path or default_path())
    except Exception:
        return 0
