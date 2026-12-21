"""Paper ledger for the Handicapper agent's picks (v3 Desk).

Every pick the agent puts on its card is written here once, at the moment it
is first seen, with the book, the price, the sharp fair value and the checks
behind it. Nothing in it is a bet the user placed: it exists so the agent's
record is measured rather than claimed.

It is a separate file (agent_picks.json, gitignored) and reuses the grading in
storage.picks by passing its own path.

On the hosted app the disk is wiped on every restart, so when the GitHub
ledger secrets are set a copy is kept beside the real ledger in the same
private repo (storage.remote, paper channel). It is merged with this file
on start and every couple of minutes, and pushed after a pick is added or
graded. More than one app may share it (see merge). Without the secrets, as on a local
machine, none of that runs.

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
#: Rows written for a version on trial (calc.trial). Same file, same grading,
#: but they are never part of the agent's own record and never take the place
#: of one of its picks: a trial row and an agent row may share a game market.
TRIAL_SOURCE = "handicapper-trial"


#: The trial key of rows the factory writes while it runs beside the agent (factory/shadow.py).
FACTORY_KEY = "factory"
#: The last sharp line seen for a pick before its game starts, for closing-line value.
CLOSING_FIELDS = ("last_fair", "last_price", "seen_at")


def is_trial(p: dict) -> bool:
    return (p.get("source") or "") == TRIAL_SOURCE


def _slot(p: dict) -> tuple:
    return (picks_store._market_slot(p), (p.get("trial") or "trial") if is_trial(p) else None)


def default_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "agent_picks.json")


def _synced(file_path: str) -> bool:
    try:
        return os.path.abspath(file_path) == os.path.abspath(default_path())
    except (OSError, ValueError):
        return False


#: How often a scan may re-read the stored copy. More than one app can write
#: the same record (the hosted app and a local one), so each keeps merging.
SYNC_EVERY_S = 120

_DONE = ("win", "loss", "push", "void")


def merge(local: List[dict], stored: List[dict]) -> List[dict]:
    """Combine two copies of the paper record. Nothing is ever dropped except
    a second row for a game market that already has one:
      - one row per game market; the pick that was logged first wins, so a
        later, better price from the other app cannot replace it;
      - between two copies of the same row, a graded one beats an open one.
    Order: oldest first."""
    best: dict = {}
    for p in list(stored or []) + list(local or []):
        if not isinstance(p, dict):
            continue
        slot = _slot(p)
        cur = best.get(slot)
        if cur is None:
            best[slot] = p
            continue
        same = cur.get("id") == p.get("id")
        cur_done = (cur.get("status") or "open").lower() in _DONE
        p_done = (p.get("status") or "open").lower() in _DONE
        if same:
            keep, drop = (p, cur) if (p_done and not cur_done) else (cur, p)
            # the closing reading (last sharp line seen before the game) is kept from whichever copy saw it later
            if (drop.get("seen_at") or "") > (keep.get("seen_at") or ""):
                keep = dict(keep, **{k: drop.get(k) for k in CLOSING_FIELDS})
            best[slot] = keep
        elif (p.get("created_at") or "~") < (cur.get("created_at") or "~"):
            best[slot] = p
    return sorted(best.values(), key=lambda p: (p.get("created_at") or "", str(p.get("id") or "")))


def _sync(file_path: str, force: bool = False) -> bool:
    """Bring this file and the stored copy into agreement. Returns False while
    the stored copy has never been read (sync is on but the read failed):
    nothing may be written then, or a later push could replace the stored
    record with a shorter one. Never raises."""
    if not _synced(file_path):
        return True
    try:
        import time
        from storage import remote
        if remote.config(paper=True) is None:
            return True
        state = remote._paper_state
        settled = remote.restore_settled(file_path, paper=True)
        if settled and not force and time.time() - (state.get("last_sync") or 0) < SYNC_EVERY_S:
            return True
        stored = remote.fetch_rows(paper=True)
        if stored is None:
            return settled
        repaired = 0
        try:
            local = picks_store._load_for_write(file_path)
        except picks_store.LedgerUnavailable:
            if not _repair(file_path, stored):
                remote.PAPER_STATUS["last_error"] = "The paper record file here cannot be read, so nothing is being recorded"
                return settled
            local, repaired = list(stored), len(stored)
        merged = merge(local, stored)
        if merged != local:
            picks_store._save(file_path, merged)
        if repaired or (not settled and stored and not local):
            remote.PAPER_STATUS["restored_rows"] = len(stored)
        remote.mark_settled(file_path, stored, paper=True)
        state["last_sync"] = time.time()
        if remote.material_fingerprint(merged) != remote.material_fingerprint(stored):
            remote.after_save(merged, force=True, paper=True)
        return True
    except Exception as ex:  # never let storage sync break the page
        try:
            from storage import remote
            remote.PAPER_STATUS["last_error"] = f"Sync failed ({type(ex).__name__})"
            return remote.restore_settled(file_path, paper=True)
        except Exception:
            return False


def _repair(file_path: str, stored: List[dict]) -> bool:
    """The file here is no longer JSON (two saves once shared a temp file). With a stored copy in hand, set the
    broken file aside untouched and write the stored rows in its place. False, and nothing changed, when there
    is nothing stored to restore from, the file cannot be opened at all, or it reads fine after all."""
    import json
    import uuid
    if not stored:
        return False
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return False            # locked or gone: not ours to judge
    try:
        json.loads(text)
        return False            # readable now; the next sync will carry on as usual
    except ValueError:
        pass
    stem = file_path[:-5] if file_path.endswith(".json") else file_path
    keep = f"{stem}.backup-corrupt-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
    tmp = f"{file_path}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(keep, "w", encoding="utf-8") as f:
            f.write(text)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(stored, f, indent=2, default=str)
        os.replace(tmp, file_path)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def list_picks(path: Optional[str] = None) -> List[dict]:
    file_path = path or default_path()
    _sync(file_path)
    return picks_store.list_picks(file_path)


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


def push(path: Optional[str] = None) -> None:
    """Send the record to its stored copy now. For callers that wrote with push=False."""
    _sync(path or default_path(), force=True)


def log_card(edges: list, path: Optional[str] = None, now: Optional[datetime] = None, push: bool = True) -> int:
    """Record the agent's picks among `edges`. Returns how many were new. `push` False leaves sending the
    stored copy to the caller (see push()), so two writes in one scan are sent once: two saves seconds apart
    can be refused as a conflict."""
    file_path = path or default_path()
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat(timespec="seconds")
    taken = [e for e in (edges or []) if e.get("agent_pick") and float((e.get("capper") or {}).get("units") or 0) > 0]
    if not taken or not _sync(file_path):
        return 0
    existing = picks_store.list_picks(file_path)
    slots = {_slot(p): p for p in existing if not is_trial(p)}
    new = 0
    touched = False
    for e in taken:
        row = row_from_edge(e, now_iso)
        if not row["event_id"] or not row["selection"]:
            continue
        slot = _slot(row)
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
    if new and push:
        _sync(file_path, force=True)
    return new


def log_trial(edges: list, path: Optional[str] = None, now: Optional[datetime] = None, push: bool = True) -> int:
    """Record the trial version's picks among `edges` (rows carrying `trial_pick`). One unit each, one row a
    game, first sight only, before the game starts. Returns how many were new. The agent's rows are not read
    or changed."""
    file_path = path or default_path()
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat(timespec="seconds")
    taken = [e for e in (edges or []) if e.get("trial_pick")]
    if not taken or not _sync(file_path):
        return 0
    games = {(p.get("trial"), str(p.get("event_id"))) for p in picks_store.list_picks(file_path) if is_trial(p)}
    new = 0
    for e in taken:
        t = e["trial_pick"]
        row = row_from_edge(e, now_iso)
        if not row["event_id"] or not row["selection"] or _started(e, now):
            continue
        game = (t.get("key"), str(row["event_id"]))
        if game in games:
            continue
        row.update(source=TRIAL_SOURCE, trial=t.get("key"), trial_rule=t.get("rule"), risk_units=1.0, confidence=None,
                   form=t.get("form"), reads=dict(t.get("reads") or {}), steps=[], capper_note=None, money=None,
                   methodology="Trial version (paper)")
        picks_store.add_pick(row, path=file_path)
        games.add(game)
        new += 1
    if new and push:
        _sync(file_path, force=True)
    return new


def log_factory(picks: list, path: Optional[str] = None, now: Optional[datetime] = None, push: bool = True) -> int:
    """Record the factory's slate while it runs in shadow. `picks` are dicts with the board row under "edge"
    and the factory's own units, confidence, form, reads, steps, note, pick_key and extra. One row per game
    market, first sight only, before the game starts. They are trial rows: never part of the agent's record."""
    file_path = path or default_path()
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat(timespec="seconds")
    taken = [p for p in (picks or []) if p.get("edge") is not None and float(p.get("units") or 0) > 0]
    if not taken or not _sync(file_path):
        return 0
    slots = {_slot(p) for p in picks_store.list_picks(file_path) if p.get("trial") == FACTORY_KEY}
    new = 0
    for t in taken:
        e = t["edge"]
        row = row_from_edge(e, now_iso)
        if not row["event_id"] or not row["selection"] or _started(e, now):
            continue
        row.update(source=TRIAL_SOURCE, trial=FACTORY_KEY, trial_rule="factory slate", risk_units=float(t["units"]),
                   confidence=t.get("confidence"), form=t.get("form"), money=t.get("money"), reads=dict(t.get("reads") or {}),
                   steps=[dict(x) for x in (t.get("steps") or [])], capper_note=t.get("note"),
                   methodology="Factory (paper, shadow)", pick_key=t.get("pick_key"), factory=dict(t.get("extra") or {}),
                   last_fair=e.get("fair_prob"), last_price=row.get("price_decimal"), seen_at=now_iso, logged_at=now_iso)
        slot = _slot(row)
        if slot in slots:
            continue
        picks_store.add_pick(row, path=file_path)
        slots.add(slot)
        new += 1
    if new and push:
        _sync(file_path, force=True)
    return new


def touch_closing(edges: list, path: Optional[str] = None, now: Optional[datetime] = None, every_s: float = 300.0) -> int:
    """Note the current sharp line on the factory's open picks whose games have not started, at most once every
    `every_s` seconds. The last reading before the start stands as the closing line. Returns how many rows changed."""
    file_path = path or default_path()
    now = now or datetime.now(timezone.utc)
    now_iso = now.isoformat(timespec="seconds")
    if not _sync(file_path):
        return 0
    try:
        rows = picks_store._load_for_write(file_path)
    except Exception:
        return 0
    mine = [p for p in rows if p.get("trial") == FACTORY_KEY and (p.get("status") or "open") == "open"]
    if not mine:
        return 0
    try:
        last = max((p.get("seen_at") or "" for p in mine), default="")
        if last and (now - datetime.fromisoformat(last)).total_seconds() < every_s:
            return 0
    except (ValueError, TypeError):
        pass
    board, slots = {}, {}
    for e in edges or []:
        r = row_from_edge(e, now_iso)
        if r["event_id"] and r["selection"] and e.get("fair_prob") is not None and not _started(e, now):
            slot = picks_store._market_slot(r)
            board[(slot, r["selection"])] = (float(e["fair_prob"]), r.get("price_decimal"))
            slots.setdefault(slot, []).append(float(e["fair_prob"]))
    n = 0
    for p in mine:
        if _started({"start_utc": p.get("start_utc")}, now):
            continue
        slot = picks_store._market_slot(p)
        hit = board.get((slot, p.get("selection")))
        if hit is None and len(slots.get(slot) or []) == 1 and _two_way(p):
            # The board keeps one side of each market. When it now shows the other side, this side's
            # chance is what is left over; skipping it would drop exactly the closes that went against the pick.
            hit = (1.0 - slots[slot][0], None)
        if hit is None or not 0.0 < hit[0] < 1.0:
            continue
        p.update(last_fair=hit[0], last_price=hit[1], seen_at=now_iso)
        n += 1
    if n:
        picks_store._save(file_path, rows)
        if _synced(file_path):
            try:   # readings alone go out on the quiet schedule (storage.remote.QUIET_PUSH_INTERVAL_S), not every scan
                from storage import remote
                remote.after_save(rows, paper=True)
            except Exception:
                pass
    return n


def _two_way(p: dict) -> bool:
    """False for a match-result market with a draw, where one side's chance does not fix the other's."""
    return not ("soccer" in str(p.get("sport") or "").lower() and str(p.get("market") or "").startswith("h2h"))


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
    file_path = path or default_path()
    if not _sync(file_path):
        return 0
    try:
        n = picks_store.auto_settle(path=file_path)
    except Exception:
        return 0
    if n:
        _sync(file_path, force=True)
    return n
