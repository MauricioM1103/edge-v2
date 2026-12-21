"""The sharp line as it was when a game was first seen, kept on disk.

Each Board scan hands the current sharp probability and number for a pick's
side to `note`; the first one seen for a game is kept and returned from then
on, so the agent can say which way the line has gone. Nothing is fetched.
An opener younger than MIN_AGE_H tells nothing and is not returned.

Local only: on the hosted app the disk is wiped on restart, so line history
there starts again each time.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
from typing import Optional

_HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(_HERE, ".odds_cache", "openers.json")
MIN_AGE_H = 3.0
KEEP_DAYS = 12
_LOCK = threading.Lock()
_STATE: dict = globals().get("_STATE") or {}


def _table(path: str) -> dict:
    if _STATE.get("path") != path:
        try:
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        _STATE.update(path=path, data=data if isinstance(data, dict) else {}, dirty=False)
    return _STATE["data"]


def note(event_id, market: str, side: str, fair: float, point=None, now: Optional[dt.datetime] = None,
         path: str = PATH) -> Optional[dict]:
    """Record this line if it is the first seen; return the opener ({"fair", "point"}) once it is old enough."""
    if not event_id or not side or fair is None:
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    key = f"{event_id}|{market}|{side}"
    with _LOCK:
        t = _table(path)
        row = t.get(key)
        if row is None:
            t[key] = {"fair": float(fair), "point": point, "ts": now.isoformat(timespec="seconds")}
            _STATE["dirty"] = True
            return None
    try:
        age_h = (now - dt.datetime.fromisoformat(row["ts"])).total_seconds() / 3600.0
    except (KeyError, ValueError, TypeError):
        return None
    return {"fair": row["fair"], "point": row.get("point"), "age_h": age_h} if age_h >= MIN_AGE_H else None


def peek(event_id, market: str, side: str, now: Optional[dt.datetime] = None, path: str = PATH) -> Optional[dict]:
    """The opener for this line once it is old enough, without recording anything."""
    if not event_id or not side:
        return None
    now = now or dt.datetime.now(dt.timezone.utc)
    with _LOCK:
        row = _table(path).get(f"{event_id}|{market}|{side}")
    if row is None:
        return None
    try:
        age_h = (now - dt.datetime.fromisoformat(row["ts"])).total_seconds() / 3600.0
    except (KeyError, ValueError, TypeError):
        return None
    return {"fair": row["fair"], "point": row.get("point"), "age_h": age_h} if age_h >= MIN_AGE_H else None


def flush(now: Optional[dt.datetime] = None, path: str = PATH) -> None:
    """Write new openers to disk and drop ones older than KEEP_DAYS. Call once per scan."""
    now = now or dt.datetime.now(dt.timezone.utc)
    with _LOCK:
        if not _STATE.get("dirty") or _STATE.get("path") != path:
            return
        cut = (now - dt.timedelta(days=KEEP_DAYS)).isoformat(timespec="seconds")
        data = {k: v for k, v in _STATE["data"].items() if str(v.get("ts") or "") >= cut}
        _STATE["data"] = data
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, path)
            _STATE["dirty"] = False
        except OSError:
            pass
