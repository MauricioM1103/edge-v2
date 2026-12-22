"""Picks ledger: local JSON persistence with ESPN auto-settlement.

Picks live in `picks.json` next to app.py by default. A pick has:
  id, created_at, sport, event_id, event_name,
  selection (team name or 'Over'/'Under'/'Home +X.5'/etc),
  market ('h2h' / 'spreads' / 'totals'),
  price_american, implied_prob, projected_prob,
  risk_units, win_units, methodology, notes,
  closing_price_american (filled on auto-settle),
  status ('open' | 'win' | 'loss' | 'push' | 'void'),
  result_payload (ESPN final scores).

Agent-logged player props add market_family='prop', player, point and a
prop `market` key (player_points, batter_hits, ...). They grade from the
ESPN box score (apis.espn_boxscore) once the game is final; their
result_payload carries {stat, point, side, player, stat_label, settled_at}
so the Ledger can show the actual number against the line.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from apis import espn
from apis import espn_boxscore
from apis.team_mapping import same_team
from calc.odds import profit_on_win, implied_prob_american
from calc.clv import clv_percent

# Central US slate anchor. A pick's slate date is derived from the game's
# start time in CT so that late-night games (00:30 UTC on 10-26 = 19:30 CT on
# 10-25) correctly roll back to the Oct 25 slate, which is how sportsbooks
# and bettors talk about days.
try:
    from zoneinfo import ZoneInfo
    _CT = ZoneInfo("America/Chicago")
except Exception:
    _CT = timezone.utc


def _slate_date_from(pick: dict) -> Optional[str]:
    """Resolve the Central-US slate date for a pick as YYYY-MM-DD.

    Preference order:
      1. Pre-set `pick_date` (caller passed it).
      2. Game start (`start_utc` or `commence_time`): the slate the game
         actually belongs to — survives timezone math around midnight UTC.
      3. `created_at`: when the row was written. Fallback only; a pick logged
         late at night from a West-coast user could otherwise land on the
         wrong Central day.
    """
    for src in ("pick_date",):
        v = pick.get(src)
        if v:
            if isinstance(v, str) and len(v) >= 10:
                return v[:10]
    for src in ("start_utc", "commence_time"):
        v = pick.get(src)
        if v is None:
            continue
        try:
            if isinstance(v, datetime):
                dt = v
            else:
                dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return dt.astimezone(_CT).strftime("%Y-%m-%d")
        except (ValueError, TypeError, AttributeError):
            continue
    created = pick.get("created_at")
    if created:
        try:
            dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            return dt.astimezone(_CT).strftime("%Y-%m-%d")
        except (ValueError, TypeError):
            pass
    return None


def _default_path() -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "picks.json")


def _is_app_ledger(path) -> bool:
    try:
        return os.path.abspath(path) == os.path.abspath(_default_path())
    except (OSError, ValueError):
        return False


def _restore_from_remote(path) -> None:
    """On a fresh disk (hosted restart) bring the stored ledger back before
    anything reads or writes the local file. No-op unless the GitHub ledger
    secrets are set; runs at most once per process once it has an answer."""
    if not _is_app_ledger(path):
        return
    try:
        from storage import remote
        if remote._state.get("restored_for") == path:
            return
        local_rows = 0
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            data = json.loads(text) if text.strip() else []
            local_rows = len(data) if isinstance(data, list) else 0
        except FileNotFoundError:
            local_rows = 0
        except (OSError, ValueError):
            return  # local file exists but is unreadable right now: do not touch it
        rows = remote.restore_if_needed(path, local_rows)
        if rows:
            tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex[:8]}.restore.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(rows, f, indent=2, default=str)
            os.replace(tmp, path)
    except Exception as ex:  # never let storage sync break the app
        try:
            from storage import remote
            remote.STATUS["last_error"] = f"Restore failed ({type(ex).__name__})"
        except Exception:
            pass


def _push_to_remote(path, picks) -> None:
    if not _is_app_ledger(path):
        return
    try:
        from storage import remote
        remote.after_save(picks)
    except Exception as ex:
        try:
            from storage import remote
            remote.STATUS["last_error"] = f"Save to GitHub failed ({type(ex).__name__})"
        except Exception:
            pass


class LedgerUnavailable(OSError):
    """The ledger file exists but could not be read right now."""


def _read_ledger(path, attempts: int = 10, delay: float = 0.12) -> List[dict]:
    """Read the ledger, retrying through transient failures.

    Returns [] only when the file genuinely does not exist or is genuinely
    empty. Raises LedgerUnavailable when the file is there but cannot be
    read or parsed after several tries.

    This distinction is the whole point. The dashboard can run in several
    sessions at once (two tabs, a reload while a scan is in flight). On
    Windows a read that lands while another session is swapping the file in
    fails with a sharing violation. The old loader returned [] for ANY
    failure, so the caller believed the ledger was empty, appended its one
    new pick, and saved - wiping every other row.
    """
    import time as _time
    last_err = None
    _restore_from_remote(path)
    # "Missing" and "empty" are only believed after several looks in a row.
    # While another session swaps a new file in, Windows can briefly report
    # the ledger as absent (os.path.exists also returns False on ANY stat
    # error, including a sharing violation) or hand back zero bytes. Taking
    # one such glimpse at face value is what emptied the ledger on
    # 2026-11-19 even with the shrink guard in place: the load and the
    # guard's own re-read both landed inside the same swap.
    blank_streak = 0
    confirm = min(4, max(1, attempts))
    for _ in range(max(1, attempts)):
        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
        except FileNotFoundError:
            text = None
        except OSError as ex:
            last_err = ex
            blank_streak = 0
            _time.sleep(delay)
            continue
        if text is None or not text.strip():
            blank_streak += 1
            if blank_streak >= confirm:
                return []
            _time.sleep(delay)
            continue
        try:
            data = json.loads(text)
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, ValueError) as ex:
            last_err = ex
            blank_streak = 0
            _time.sleep(delay)
    if blank_streak:
        return []
    raise LedgerUnavailable(f"could not read ledger {path}: {last_err}")


def _load(path) -> List[dict]:
    """Read-only load for display code: an unreadable ledger shows as empty
    for this one render. Never use the result as the basis for a save."""
    try:
        return _read_ledger(path)
    except LedgerUnavailable:
        return []


def _load_for_write(path) -> List[dict]:
    """Load for a read-modify-write cycle. Raises LedgerUnavailable instead
    of returning an empty list, so a failed read can never be saved back."""
    return _read_ledger(path)


#: How many dated ledger backups to keep beside picks.json.
_BACKUP_KEEP = 7


def _daily_backup(path) -> None:
    """Copy the real ledger to picks.backup-YYYY-MM-DD.json once per day.

    Taken before the first save of each day, so there is always a copy of
    yesterday's closing ledger to fall back on. Only the app's own ledger
    is backed up (never a test's temp file), and only the newest
    _BACKUP_KEEP copies are kept.
    """
    try:
        if os.path.abspath(path) != os.path.abspath(_default_path()) or not os.path.exists(path):
            return
        if os.path.getsize(path) < 3:
            return  # nothing worth keeping ("[]")
        folder = os.path.dirname(os.path.abspath(path))
        target = os.path.join(folder, f"picks.backup-{datetime.now().strftime('%Y-%m-%d')}.json")
        if os.path.exists(target):
            return
        import shutil
        shutil.copyfile(path, target)
        old = sorted(f for f in os.listdir(folder) if f.startswith("picks.backup-") and f.endswith(".json"))
        for name in old[:-_BACKUP_KEEP]:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
    except OSError:
        pass


def _backup_row_count(path) -> int:
    """Rows in the newest dated backup of the app's own ledger (0 if none,
    or if `path` is not the app's ledger, e.g. a test's temp file)."""
    try:
        if os.path.abspath(path) != os.path.abspath(_default_path()):
            return 0
        folder = os.path.dirname(os.path.abspath(path))
        names = sorted(f for f in os.listdir(folder) if f.startswith("picks.backup-") and f.endswith(".json"))
        if not names:
            return 0
        with open(os.path.join(folder, names[-1]), "r", encoding="utf-8") as f:
            data = json.load(f)
        return len(data) if isinstance(data, list) else 0
    except (OSError, ValueError):
        return 0


def _rebase_backup(path) -> None:
    """After a deliberate large delete, point the newest backup at the new
    ledger so the half-of-backup guard does not block every later save."""
    try:
        folder = os.path.dirname(os.path.abspath(path))
        names = sorted(f for f in os.listdir(folder) if f.startswith("picks.backup-") and f.endswith(".json"))
        if names:
            import shutil
            shutil.copyfile(path, os.path.join(folder, names[-1]))
    except OSError:
        pass


def _save(path, picks, allow_shrink: bool = False) -> None:
    """Write the ledger atomically.

    The dashboard can be open in two tabs (phone and desktop) and each one
    rewrites this file on every scan. Writing in place let a second reader
    catch the file half-written, parse nothing, and treat the ledger as
    empty; its next save would then have wiped every pick. Writing to a
    temp file and swapping it in means a reader only ever sees a complete
    file.
    """
    # Second line of defence: a save may add rows or change them, but only
    # an explicit delete / collapse may make the ledger shorter. If the list
    # in hand has fewer rows than the file on disk, something upstream lost
    # rows; refuse to write rather than make the loss permanent.
    if not allow_shrink:
        try:
            on_disk = len(_read_ledger(path, attempts=4))
        except LedgerUnavailable:
            return  # cannot verify, so do not overwrite
        if len(picks) < on_disk:
            return
        # Third line: an ordinary save never takes the real ledger below
        # half of today's backup. Only delete / collapse may do that.
        if len(picks) * 2 < _backup_row_count(path):
            return
    import time as _time
    # One temp file per save, not per process: the hosted app runs every open tab as a thread of one
    # process, and two saves sharing a temp file wrote one copy over the other (a corrupt ledger).
    tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        _daily_backup(path)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(picks, f, indent=2, default=str)
        # Windows refuses the swap while another session has the file open
        # for reading; that clears in milliseconds, so retry briefly.
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                if allow_shrink and len(picks) * 2 < _backup_row_count(path):
                    _rebase_backup(path)  # a deliberate big delete; keep later saves unblocked
                _push_to_remote(path, picks)
                return
            except OSError:
                if attempt == 7:
                    raise
                _time.sleep(0.1)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass


def list_picks(path: Optional[str] = None) -> List[dict]:
    return _load(path or _default_path())


def add_pick(pick: dict, path: Optional[str] = None) -> dict:
    """Insert a new pick with an auto-generated id. Returns the stored row."""
    p = dict(pick or {})
    p.setdefault("id", uuid.uuid4().hex[:12])
    p.setdefault("created_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    p.setdefault("status", "open")
    # Fill implied prob if the caller didn't.
    if p.get("price_american") is not None and p.get("implied_prob") is None:
        p["implied_prob"] = implied_prob_american(p["price_american"])
    # Anchor the pick to a Central-US slate date so look-back by date works.
    if not p.get("pick_date"):
        sd = _slate_date_from(p)
        if sd:
            p["pick_date"] = sd
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    picks.append(p)
    _save(file_path, picks)
    return p


def backfill_pick_dates(path: Optional[str] = None) -> int:
    """One-shot migration: fill pick_date on any legacy row missing it.

    Returns the number of rows updated. Idempotent — rows that already have
    pick_date are untouched, so this is safe to call on every dashboard load.
    """
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    changed = 0
    for p in picks:
        if p.get("pick_date"):
            continue
        sd = _slate_date_from(p)
        if sd:
            p["pick_date"] = sd
            changed += 1
    if changed:
        _save(file_path, picks)
    return changed


def group_by_date(picks: Optional[List[dict]] = None, path: Optional[str] = None) -> List[dict]:
    """Return per-slate-date summaries, newest first.

    Each summary carries: date (YYYY-MM-DD), count, record (W-L-P), risk/net
    in units, roi, mean CLV%, and the raw picks list for drill-down. Pure
    aggregation — reads from the ledger, does not mutate it.
    """
    rows = picks if picks is not None else list_picks(path)
    buckets: dict = {}
    for p in rows:
        d = p.get("pick_date") or _slate_date_from(p)
        if not d:
            continue
        buckets.setdefault(d, []).append(p)
    summaries = []
    for date, items in buckets.items():
        wins = sum(1 for p in items if p.get("status") == "win")
        losses = sum(1 for p in items if p.get("status") == "loss")
        pushes = sum(1 for p in items if p.get("status") == "push")
        opens = sum(1 for p in items if (p.get("status") or "open") == "open")
        risked = 0.0
        net = 0.0
        for p in items:
            try:
                risk_u = float(p.get("risk_units") or 0)
                win_u = win_units_of(p)
            except (TypeError, ValueError):
                continue
            status = p.get("status") or "open"
            if status in ("win", "loss", "push"):
                risked += risk_u
            if status == "win":
                net += win_u
            elif status == "loss":
                net -= risk_u
        clv_vals = [float(p["clv_pct"]) for p in items if p.get("clv_pct") is not None]
        summaries.append({
            "date": date,
            "count": len(items),
            "wins": wins, "losses": losses, "pushes": pushes, "open": opens,
            "risked_units": round(risked, 2),
            "net_units": round(net, 2),
            "roi": (net / risked) if risked > 0 else None,
            "avg_clv_pct": (sum(clv_vals) / len(clv_vals)) if clv_vals else None,
            "picks": items,
        })
    summaries.sort(key=lambda s: s["date"], reverse=True)
    return summaries


def _dedup_key(p: dict) -> tuple:
    """Stable key for exact-match deduplication (same side, same price slot)."""
    return (
        (p.get("sport") or "").lower(),
        str(p.get("event_id") or ""),
        (p.get("market") or "h2h").lower(),
        (p.get("selection") or "").strip().lower(),
    )


def _market_slot(p: dict) -> tuple:
    """Group key for a single two-way market slot.

    Two picks that share this slot are opposite sides of the same market
    (e.g. "Lakers wins" vs "Celtics wins" on the same h2h, or "Over 45.5"
    vs "Under 45.5" on the same total). Point normalization:
     - h2h / h2h_h1: point ignored (always None).
     - spreads: home_pt = -away_pt, so key on abs(point) so "Lakers -3.5"
       and "Celtics +3.5" collapse. Different numbers (-3.5 vs -7.5) stay
       as distinct slots.
     - totals: Over/Under share the same point, so point is used as-is.
     - props: a "<market>_alternate" variant collapses to its primary key
       so the same player/line doesn't get logged twice when both the
       main and alt markets surface it.
    """
    sport = (p.get("sport") or "").lower()
    event = str(p.get("event_id") or "")
    market = (p.get("market") or "h2h").lower()
    if market.endswith("_alternate"):
        market = market[:-len("_alternate")]
    pt = p.get("point")
    if market in ("spreads", "spreads_h1") and pt is not None:
        try:
            pt = abs(float(pt))
        except (TypeError, ValueError):
            pass
    if market in ("h2h", "h2h_h1"):
        pt = None  # moneyline is always two-sided with no point
    # Player props: the slot is per player — "LeBron Over 24.5" and "Curry
    # Over 24.5" share event/market/point but are not opposing sides.
    player = (p.get("player") or "").strip().lower() or None
    return (sport, event, market, pt, player)


def upsert_agent_pick(pick: dict, path: Optional[str] = None) -> Optional[dict]:
    """Insert an agent pick, deduping against both exact and opposing-side matches.

    Returns the stored row on insert, None when skipped. Rules:
     - Exact-match (same side) refreshes `last_seen_on_board` so the Results
       tab can tell "still on the Board" from "dropped off"; no new row.
     - Opposing-side match (same market slot, other side) keeps whichever
       side has the higher Pinnacle fair prob. If the stored row is a loser,
       it gets replaced by the better side; otherwise the incoming pick is
       dropped. This prevents the ledger from ever carrying both sides of
       the same two-way market, which was a user-reported bug.
    """
    p = dict(pick or {})
    p.setdefault("source", "agent-auto")
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    p.setdefault("first_seen_on_board", now_iso)
    p.setdefault("last_seen_on_board", now_iso)
    file_path = path or _default_path()
    picks = _load_for_write(file_path)

    exact = _dedup_key(p)
    slot = _market_slot(p)
    if p.get("implied_prob") is None and p.get("price_american") is not None:
        p["implied_prob"] = implied_prob_american(p["price_american"])

    for i, existing in enumerate(picks):
        # Only compare against still-open or just-settled agent rows; manually
        # logged rows are the user's intentional decisions and we never touch them.
        if (existing.get("source") or "manual") != "agent-auto":
            continue
        if _dedup_key(existing) == exact:
            # Same side logged again this scan: treat it as "still on the
            # board" rather than a duplicate silently dropped. Refresh
            # last_seen so Results can flag picks that later drop off.
            existing["last_seen_on_board"] = p.get("last_seen_on_board") or now_iso
            if not existing.get("first_seen_on_board"):
                existing["first_seen_on_board"] = p.get("first_seen_on_board") or existing.get("created_at") or now_iso
            _save(file_path, picks)
            return None
        if _market_slot(existing) != slot:
            continue
        # Opposing-side hit on the same market slot. Keep the Pinnacle-favored
        # side; if it's already there, drop the incoming pick.
        # Keep the side with the bigger edge; a settled row is never replaced.
        if (existing.get("status") or "open") != "open":
            return None
        if _edge_from_pick(p) > _edge_from_pick(existing) + 1e-9:
            # Replace in place so dates/CLV history continue to live under one id.
            picks[i] = {**existing, **p, "id": existing.get("id") or p.get("id")}
            _save(file_path, picks)
            return picks[i]
        return None
    return add_pick(p, path=file_path)


def collapse_duplicate_sides(path: Optional[str] = None) -> int:
    """One-shot cleanup: fold opposing agent-logged sides into one row.

    Picks logged before the two-way collapse fix landed can still show both
    sides on the ledger. Group by market slot and keep the side with the
    higher Pinnacle fair prob (projected_prob); drop the rest. Only touches
    rows tagged source="agent-auto" — manual logs are left alone.
    Returns the number of rows removed.
    """
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    by_slot: dict = {}
    others: list = []
    for p in picks:
        if (p.get("source") or "manual") != "agent-auto":
            others.append(p)
            continue
        slot = _market_slot(p)
        prev = by_slot.get(slot)
        if prev is None:
            by_slot[slot] = p
            continue
        prev_fp = float(prev.get("projected_prob") or 0)
        cur_fp = float(p.get("projected_prob") or 0)
        if cur_fp > prev_fp + 1e-9:
            by_slot[slot] = p
        # else keep prev; cur is dropped
    kept_agent = list(by_slot.values())
    removed = len(picks) - len(others) - len(kept_agent)
    if removed > 0:
        _save(file_path, others + kept_agent, allow_shrink=True)
    return removed


#: Agent-pick tier cutoffs: edge in [0,1] space (not percent). A ≥ 2%, B ≥ 1%,
#: C > 0, else Watch. Only A-tier picks enter the ledger - everything below
#: that is still scanned, still shown on the Board, just not recorded, so the
#: ledger is a working record of the agent's strongest signals.
TIER_A_EDGE = 0.020


def win_units_of(pick: dict) -> float:
    """Units a pick pays if it wins.

    Uses the stored win_units when there is one; otherwise works it out from
    the stake and the price. Agent picks were logged with win_units empty,
    and every total read that blank as zero, so a winning agent pick added
    nothing to net units, ROI or the bankroll curve while a losing one still
    subtracted its full stake.
    """
    try:
        stored = float(pick.get("win_units") or 0)
    except (TypeError, ValueError):
        stored = 0.0
    if stored > 0:
        return stored
    try:
        risk = float(pick.get("risk_units") or 0)
    except (TypeError, ValueError):
        risk = 0.0
    if risk <= 0:
        return 0.0
    from calc.odds import american_to_decimal
    dec = american_to_decimal(pick.get("price_american"))
    if not dec or dec <= 1.0:
        return 0.0
    return risk * (dec - 1.0)


def net_units_of(pick: dict) -> float:
    """Profit or loss in units for a settled pick; 0 for open, push or void."""
    status = pick.get("status") or "open"
    if status == "win":
        return win_units_of(pick)
    if status == "loss":
        try:
            return -float(pick.get("risk_units") or 0)
        except (TypeError, ValueError):
            return 0.0
    return 0.0


def _edge_from_pick(pick: dict) -> float:
    """Edge (fair_prob - book_implied) reconstructed from a stored pick row.

    Agent rows carry both; a missing/zero field gives 0 so the pick is not
    counted toward tier A on incomplete data. Props store the same fields,
    so they tier the same way.
    """
    try:
        fair = float(pick.get("projected_prob") or 0)
        imp = float(pick.get("implied_prob") or 0)
    except (TypeError, ValueError):
        return 0.0
    return fair - imp


def is_tier_a(pick: dict) -> bool:
    """True when a stored agent pick would have been A-tier when logged."""
    return _edge_from_pick(pick) >= TIER_A_EDGE


#: How long an A-tier pick can go unseen on the Board before Results flags
#: it as "removed from board". Agent scans run every 30s by default, so a
#: 10-minute grace is well past any transient scan hiccup — a gap this big
#: means the pick really did drop off (line moved, odds pulled, or edge
#: collapsed below tier A).
BOARD_STALE_MINUTES = 10


def was_removed_from_board(pick: dict, now: Optional[datetime] = None,
                           grace_minutes: int = BOARD_STALE_MINUTES) -> bool:
    """True when an agent pick was logged, then dropped off the Board.

    Only meaningful for still-open rows — settled rows naturally fall out
    of the Board regardless of whether their line survived. Returns False
    when `last_seen_on_board` is missing (legacy rows logged before the
    timestamp existed) so we don't retroactively label every old pick.
    """
    status = (pick.get("status") or "open").lower()
    if status != "open":
        return False
    last_seen = pick.get("last_seen_on_board")
    if not last_seen:
        return False
    try:
        if isinstance(last_seen, str):
            last_seen = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, AttributeError):
        return False
    now = now or datetime.now(timezone.utc)
    return (now - last_seen).total_seconds() / 60.0 > grace_minutes


def auto_log_agent_edges(edges: list, settings: dict, path: Optional[str] = None) -> int:
    """Write every A-tier funded edge into the ledger, then settle.

    Returns the number of new rows inserted. Only tier A (edge >= 2%) is
    recorded so the ledger stays a high-signal record of the agent's best
    picks; B / C / Watch rows still show on the Board but aren't stored.
    Called from the dashboard every time the agent panel re-renders.

    Every A-tier row on the board also refreshes its stored
    `last_seen_on_board` timestamp (via upsert_agent_pick) so the Results
    tab can distinguish picks still live on the Board from ones that have
    since dropped off — the line moved, the game started, or the edge
    collapsed below tier A — regardless of whether the drop happened
    pre-game or in the run of play.
    """
    if not edges:
        return 0
    kalshi_cash = float(settings.get("kalshi_cash") or 0) or 1.0
    unit_pct = float(settings.get("unit_pct") or 0.01) or 0.01
    unit_dollars = kalshi_cash * unit_pct
    inserted = 0
    scan_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for e in edges:
        if (e.get("stake_dollars") or 0) <= 0:
            continue  # don't track cap-dropped / rounded-to-zero rows
        if float(e.get("edge") or 0) < TIER_A_EDGE:
            continue  # tier-B / C / Watch — kept on the Board, kept out of the ledger
        espn_eid = e.get("espn_event_id") or e.get("event_id")
        matchup = e.get("matchup") or ""
        best_book = e.get("book") or "?"
        edge_pct = (e.get("edge") or 0) * 100.0
        stake_dollars = float(e.get("stake_dollars") or 0)
        risk_units = round(stake_dollars / max(1e-6, unit_dollars), 2)
        # Pass start_utc / commence_time through so _slate_date_from can
        # anchor the pick to the correct Central-US slate even if the row is
        # written hours after kickoff.
        start_val = e.get("start_utc") or e.get("commence_time")
        if isinstance(start_val, datetime):
            start_val = start_val.isoformat()
        row = {
            "sport": (e.get("_sport") or "").lower(),
            "event_id": espn_eid,
            "kalshi_ticker": e.get("kalshi_ticker"),
            "event_name": matchup,
            "market": e.get("market") or "h2h",
            "selection": e.get("side_label") or "",
            "point": e.get("point"),
            "price_american": e.get("price"),
            "projected_prob": e.get("fair_prob"),
            "implied_prob": e.get("book_implied"),
            "risk_units": risk_units,
            "win_units": None,
            "methodology": "Agent · Pinnacle fair",
            "source": "agent-auto",
            "start_utc": start_val,
            # pick_type: "pre_game" when the agent surfaced it before kickoff,
            # "live_pick" when the game was already underway at scan time.
            # Results carries this forward so in-play agent decisions stay
            # visually distinct from pre-game ones in the audit trail.
            "pick_type": "live_pick" if (e.get("status_state") == "in") else "pre_game",
            # Three-way moneyline (soccer): tells the settler a level final
            # loses a team pick and wins the Draw.
            "three_way": bool(e.get("three_way")),
            # Board-presence timestamps: every scan that still finds this
            # pick in the A-tier set bumps last_seen_on_board. Results uses
            # a stale last_seen on an open row to flag "removed from board".
            "first_seen_on_board": scan_iso,  # kept only on first insert
            "last_seen_on_board": scan_iso,
            # Player props carry the player so the ledger's opposing-side
            # dedup keys per player, and so Results can label the row. The
            # scoreboard has no player stats, so auto_settle grades them from
            # the ESPN box score (apis.espn_boxscore) once the game is final.
            "market_family": "prop" if e.get("is_prop") else "game",
            "player": e.get("prop_player"),
            "notes": (
                f"{best_book} @ {e.get('price')} vs Pinnacle · "
                f"edge {edge_pct:+.2f}pts · "
                f"Kalshi {int(e.get('kalshi_price_cents') or 0)}¢"
                if e.get("kalshi_price_cents") is not None else
                f"{best_book} @ {e.get('price')} vs Pinnacle · edge {edge_pct:+.2f}pts"
            ),
        }
        # If the game is already final/live, carry the current grade across so
        # the Ledger shows a status without waiting for the next auto-settle.
        grade = e.get("grade")
        if grade in ("win", "loss", "push"):
            row["status"] = grade
        if upsert_agent_pick(row, path=path):
            inserted += 1
    # One auto-settle sweep — grabs any games finished since the last tick.
    try:
        auto_settle(path=path)
    except Exception:
        pass
    return inserted


def delete_pick(pick_id: str, path: Optional[str] = None) -> bool:
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    new = [p for p in picks if p.get("id") != pick_id]
    if len(new) == len(picks):
        return False
    _save(file_path, new, allow_shrink=True)
    return True


_H2H_LABEL_TAIL = re.compile(r"\s+(?:wins?|to win|ml|moneyline)\s*$", re.I)


def _h2h_team(selection) -> str:
    """Team named by a moneyline selection, without the label tail.

    Agent rows are logged as "Phoenix Suns wins" (Kalshi-style label); manual
    rows and the offshore scanner use the bare team name. Both must resolve
    to the team so the ESPN final can be matched against it.
    """
    return _H2H_LABEL_TAIL.sub("", (selection or "").strip()).strip()


def _match_side(team, home_name, away_name) -> Optional[str]:
    """Which side of an ESPN final a team label names: "home", "away" or None.

    Match order: exact name -> apis.team_mapping.same_team (tolerates Odds
    API vs ESPN naming, "LA Clippers" vs "Los Angeles Clippers") -> loose
    containment either direction. A tier only decides when exactly one side
    matches; a label that fits both is passed down and finally left
    unresolved rather than guessed.
    """
    team = (team or "").strip().lower()
    home_name = (home_name or "").strip().lower()
    away_name = (away_name or "").strip().lower()
    if not team:
        return None
    tiers = (
        (bool(home_name) and team == home_name,
         bool(away_name) and team == away_name),
        (bool(home_name) and same_team(team, home_name),
         bool(away_name) and same_team(team, away_name)),
        (bool(home_name) and (team in home_name or home_name in team),
         bool(away_name) and (team in away_name or away_name in team)),
    )
    for is_home, is_away in tiers:
        if is_home != is_away:
            return "home" if is_home else "away"
    return None


#: Sports whose moneyline is three-way: a draw is its own outcome, so a level
#: final LOSES a "Team wins" pick instead of leaving it open or pushing it.
_THREE_WAY_SPORTS = {
    "epl", "la_liga", "bundesliga", "serie_a", "ligue_1",
    "ucl", "uel", "mls", "nwsl", "liga_mx",
}
_DRAW_LABELS = {"draw", "tie", "the draw"}


def _settle_h2h(pick, final):
    """Set status on a moneyline pick given ESPN final scores.

    Two-way sports: a level final leaves the pick untouched (no winner).
    Three-way sports (soccer): "Draw" wins on a level final and loses
    otherwise; a team pick loses on a level final.
    """
    sel_team = _h2h_team(pick.get("selection"))
    three_way = bool(pick.get("three_way")) or (pick.get("sport") or "").lower() in _THREE_WAY_SPORTS
    hs, ascore = final.get("home_score"), final.get("away_score")
    if three_way and hs is not None and ascore is not None:
        level = hs == ascore
        if sel_team.strip().lower() in _DRAW_LABELS:
            pick["status"] = "win" if level else "loss"
            return
        if level:
            if _match_side(sel_team, final.get("home_name"), final.get("away_name")):
                pick["status"] = "loss"
            return
    home_won = final.get("home_won")
    if home_won is None:
        return
    side = _match_side(sel_team, final.get("home_name"), final.get("away_name"))
    if side == "home":
        pick["status"] = "win" if home_won else "loss"
    elif side == "away":
        pick["status"] = "win" if not home_won else "loss"


def _settle_from_kalshi(pick) -> bool:
    """Settle a "<name> wins" pick from the Kalshi market's own result.

    Tennis and combat sports have no match-by-match ESPN final to grade
    against, but every such pick was matched to a Kalshi yes/no market on
    that exact outcome, and Kalshi publishes the result once it resolves.
    Returns True when the pick left 'open'.
    """
    ticker = pick.get("kalshi_ticker")
    if not ticker:
        return False
    try:
        from apis import kalshi as kalshi_api
        result = kalshi_api.market_result(ticker)
    except Exception:
        return False
    if result not in ("yes", "no"):
        return False
    pick["status"] = "win" if result == "yes" else "loss"
    pick["result_payload"] = {
        "kalshi_ticker": ticker,
        "kalshi_result": result,
        "settled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return True


#: Sports graded from Kalshi's market result rather than an ESPN scoreboard.
_KALSHI_SETTLED_SPORTS = {"atp", "wta", "ufc", "boxing"}


def _settle_totals(pick, final):
    """Settle an over/under pick. pick['point'] must be set."""
    hs = final.get("home_score")
    ascore = final.get("away_score")
    if hs is None or ascore is None:
        return
    total = hs + ascore
    point = pick.get("point")
    if point is None:
        return
    try:
        p = float(point)
    except (TypeError, ValueError):
        return
    sel = (pick.get("selection") or "").strip().lower()
    if "over" in sel:
        if total > p:
            pick["status"] = "win"
        elif total < p:
            pick["status"] = "loss"
        else:
            pick["status"] = "push"
    elif "under" in sel:
        if total < p:
            pick["status"] = "win"
        elif total > p:
            pick["status"] = "loss"
        else:
            pick["status"] = "push"


_SPREAD_LABEL_TAIL = re.compile(r"\s*[+\-−]?\s*\d+(?:\.\d+)?\s*$")


def _spread_team(selection) -> str:
    """Team named by a spread selection, without the trailing line."""
    return _SPREAD_LABEL_TAIL.sub("", (selection or "").strip()).strip()


_DNB_LABEL_TAIL = re.compile(r"\s*\(\s*dnb\s*\)\s*$|\s+(?:dnb|draw\s*no\s*bet)\s*$", re.I)


def _dnb_team(selection) -> str:
    """Team named by a draw-no-bet selection, without the '(DNB)' marker.

    The scanner labels DNB rows as e.g. "Arsenal (DNB)" or "Arsenal" -
    strip that tail so the same team-matching ladder as moneylines decides
    which side of the ESPN final we're on.
    """
    sel = _DNB_LABEL_TAIL.sub("", (selection or "").strip()).strip()
    return sel


def _btts_side(selection) -> Optional[str]:
    """Which half of BTTS a selection names: "yes" | "no" | None.

    Tolerates the human labels ("Both to score: Yes", "BTTS No") and bare
    "Yes" / "No" rows. A selection that matches neither word returns None
    so the pick stays open rather than being guessed into a side.
    """
    sel = (selection or "").lower()
    has_yes = re.search(r"\byes\b", sel) is not None
    has_no = re.search(r"\bno\b", sel) is not None
    if has_yes and not has_no:
        return "yes"
    if has_no and not has_yes:
        return "no"
    return None


def _settle_btts(pick, final):
    """Settle a Both Teams To Score pick from a soccer final."""
    hs = final.get("home_score")
    ascore = final.get("away_score")
    if hs is None or ascore is None:
        return
    side = _btts_side(pick.get("selection"))
    if side is None:
        return
    try:
        both_scored = int(hs) > 0 and int(ascore) > 0
    except (TypeError, ValueError):
        return
    if side == "yes":
        pick["status"] = "win" if both_scored else "loss"
    else:  # "no"
        pick["status"] = "win" if not both_scored else "loss"


def _settle_dnb(pick, final):
    """Settle a Draw No Bet pick. Draws are a push (stake refunded)."""
    hs = final.get("home_score")
    ascore = final.get("away_score")
    if hs is None or ascore is None:
        return
    if hs == ascore:
        pick["status"] = "push"
        return
    home_won = final.get("home_won")
    if home_won is None:
        return
    side = _match_side(_dnb_team(pick.get("selection")),
                       final.get("home_name"), final.get("away_name"))
    if side == "home":
        pick["status"] = "win" if home_won else "loss"
    elif side == "away":
        pick["status"] = "win" if not home_won else "loss"


def _settle_spreads(pick, final):
    """Settle a point-spread pick. pick['point'] is the selected side's number."""
    hs = final.get("home_score")
    ascore = final.get("away_score")
    if hs is None or ascore is None:
        return
    point = pick.get("point")
    if point is None:
        return
    try:
        p = float(point)
    except (TypeError, ValueError):
        return
    # Selection carries the line ("Arizona Wildcats -31", "Celtics +3.5");
    # strip it and resolve the team the same way moneylines do, so Odds API
    # vs ESPN naming drift can't leave a spread open forever.
    side = _match_side(_spread_team(pick.get("selection")), final.get("home_name"), final.get("away_name"))
    if side == "home":
        margin = hs - ascore + p
    elif side == "away":
        margin = ascore - hs + p
    else:
        return
    if margin > 0:
        pick["status"] = "win"
    elif margin < 0:
        pick["status"] = "loss"
    else:
        pick["status"] = "push"


def grade_prop(stat, point, side: str) -> Optional[str]:
    """Over/Under rule for a player prop: 'win' | 'loss' | 'push' | None.

    Over wins when stat > point, Under wins when stat < point, equal is a
    push. None when any input is missing/unparseable (caller leaves it open).
    """
    if stat is None or point is None:
        return None
    try:
        s = float(stat)
        pt = float(point)
    except (TypeError, ValueError):
        return None
    side = (side or "").strip().lower()
    if side not in ("over", "under"):
        return None
    if abs(s - pt) < 1e-9:
        return "push"
    if side == "over":
        return "win" if s > pt else "loss"
    return "win" if s < pt else "loss"


_PROP_SIDE_RE = re.compile(r"\b(over|under)\b", re.I)
_PROP_SELECTION_RE = re.compile(r"^(?P<player>.+?)\s+(?P<side>over|under)\s+[-+]?\d+(?:\.\d+)?\s*$", re.I)


def _prop_side(pick: dict) -> Optional[str]:
    side = (pick.get("side") or "").strip().lower()
    if side in ("over", "under"):
        return side
    m = _PROP_SIDE_RE.search(pick.get("selection") or "")
    return m.group(1).lower() if m else None


def _prop_player(pick: dict) -> str:
    player = (pick.get("player") or "").strip()
    if player:
        return player
    m = _PROP_SELECTION_RE.match((pick.get("selection") or "").strip())
    return m.group("player").strip() if m else ""


#: Rows the app's own paper agents wrote (storage/agent_ledger.py): never the user's bets.
_PAPER_SOURCES = ("handicapper-paper", "handicapper-trial")
#: Leagues where a nickname names one team. Elsewhere (college, soccer) two "Tigers" or "Uniteds" can play the
#: same night, so only the full name counts.
_NICKNAME_IS_UNIQUE = {"nba", "nfl", "nhl", "mlb", "wnba"}


def _plain_name(s) -> str:
    text = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _find_by_teams(pick: dict) -> Optional[dict]:
    """The ESPN game a paper pick was made on, for a row saved without an ESPN id: same away and home team,
    started within three hours of the pick's start time. None unless exactly one game fits."""
    away, at, home = (pick.get("event_name") or "").partition(" @ ")
    try:
        start = datetime.fromisoformat(str(pick.get("start_utc") or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    if not at or not away.strip() or not home.strip():
        return None
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    sport = (pick.get("sport") or "").lower()

    def same(a, b):
        return _plain_name(a) == _plain_name(b) or (sport in _NICKNAME_IS_UNIQUE and same_team(a, b))

    # US game days run past midnight UTC; six hours back lands on the day the scoreboard files the game under
    fits = []
    for ev in espn.get_scoreboard(sport, date=(start - timedelta(hours=6)).strftime("%Y%m%d")):
        when = ev.get("start_utc")
        if (isinstance(when, datetime) and abs(when - start) <= timedelta(hours=3)
                and same(away, (ev.get("away") or {}).get("name")) and same(home, (ev.get("home") or {}).get("name"))):
            fits.append(ev)
    return fits[0] if len(fits) == 1 else None


def _settle_prop(pick: dict, final: dict, event_id: Optional[str] = None) -> bool:
    """Grade one agent-logged player prop from the ESPN box score.

    Called only once the game is final. Returns True when the row changed
    (win / loss / push / void). Leaves the row open — returning False — when
    the box score isn't readable yet so the next sweep retries. Void is
    reserved for cases where there is no number to grade against: the player
    did not play / is not on the box score, or ESPN has no column for the
    stat; the reason is kept in result_payload so the Ledger can show it.
    """
    sport = (pick.get("sport") or "").lower()
    event_id = str(event_id or pick.get("event_id") or "")
    market = (pick.get("market") or "").lower()
    side = _prop_side(pick)
    player = _prop_player(pick)
    point = pick.get("point")
    if not (sport and event_id and market and side and player) or point is None:
        return False
    try:
        res = espn_boxscore.lookup_player_stat(sport, event_id, player, market)
    except Exception:
        return False
    status = res.get("status")
    if status == "unavailable":
        return False
    payload = {
        "stat": res.get("value"),
        "point": point,
        "side": side,
        "player": res.get("player") or player,
        "stat_label": res.get("label") or "",
        "reason": res.get("detail") or "",
        "home_score": final.get("home_score"),
        "away_score": final.get("away_score"),
        "settled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if status == "ok":
        grade = grade_prop(res.get("value"), point, side)
        if grade is None:
            return False
        pick["status"] = grade
    elif status in ("dnp", "not_found", "unsupported"):
        pick["status"] = "void"
    else:
        return False
    pick["result_payload"] = payload
    return True


def log_capper_parlay(parlay: dict, bankroll: float, unit_dollars: float,
                      path: Optional[str] = None) -> Optional[dict]:
    """Write a capper-built parlay into the ledger as a single pick row.

    `parlay` is the dict returned by calc.capper.build_capper_parlay —
    legs, combined price, joint probs, Kelly stake, rationale. The
    stored row has market="parlay", source="capper", and a `legs` array
    that auto_settle walks to grade each leg's game independently.
    """
    legs = parlay.get("legs") or []
    if len(legs) < 2:
        return None
    stake_dollars = float(parlay.get("stake_dollars") or 0)
    risk_units = round(stake_dollars / max(1e-6, unit_dollars), 2) if unit_dollars else 0.0
    sports = sorted({(leg.get("sport") or "").lower() for leg in legs if leg.get("sport")})
    sport_mix = "/".join(s.upper() for s in sports) or "mixed"
    # Synthetic event id — parlay has no single event. Prefixed so it
    # can never collide with a real ESPN id.
    synth_eid = "parlay_" + uuid.uuid4().hex[:10]
    row = {
        "sport": "mixed",
        "event_id": synth_eid,
        "event_name": f"Capper's {len(legs)}-leg parlay ({sport_mix})",
        "market": "parlay",
        "market_family": "parlay",
        "selection": " + ".join(leg.get("selection") or "" for leg in legs),
        "price_american": parlay.get("combined_american"),
        "projected_prob": parlay.get("joint_fair_prob"),
        "implied_prob": parlay.get("joint_implied_prob"),
        "risk_units": risk_units,
        "win_units": None,
        "methodology": "Capper · tier-A parlay",
        "source": "capper",
        "legs": legs,
        "rationale": parlay.get("rationale"),
        "kelly_fraction": parlay.get("kelly_fraction"),
        "ev_dollars": parlay.get("ev_dollars"),
        "profit_on_win": parlay.get("profit_on_win"),
        "combined_decimal": parlay.get("combined_decimal"),
        "built_at": parlay.get("built_at"),
        "notes": (
            f"{len(legs)}-leg parlay @ {parlay.get('combined_american')} "
            f"· joint fair {(parlay.get('joint_fair_prob') or 0) * 100:.1f}% "
            f"vs market {(parlay.get('joint_implied_prob') or 0) * 100:.1f}% "
            f"· edge {(parlay.get('edge') or 0) * 100:+.2f}pts"
        ),
    }
    return add_pick(row, path=path)


def _settle_leg(leg: dict, final: dict) -> None:
    """Settle one parlay leg against its own game's ESPN final.

    Delegates to the same per-market helpers that grade standalone picks
    (h2h / totals / spreads / btts / draw_no_bet / prop), so parlay-leg
    grading tracks straight-pick grading exactly.
    """
    market = (leg.get("market") or "h2h").lower()
    # Normalise the alt-prop suffix so _settle_prop dispatches correctly.
    if market.endswith("_alternate"):
        market = market[:-len("_alternate")]
        leg["market"] = market  # update in-place so the ledger reads cleanly
    leg_pick = {
        "market": market,
        "selection": leg.get("selection"),
        "point": leg.get("point"),
        "player": leg.get("player"),
        "market_family": "prop" if leg.get("is_prop") else "game",
        "source": "agent-auto",  # so _settle_prop doesn't refuse a manual-row
        "sport": leg.get("sport"),
        "event_id": leg.get("event_id"),
        "status": "open",
    }
    if leg_pick["market_family"] == "prop":
        _settle_prop(leg_pick, final)
    elif market == "h2h":
        _settle_h2h(leg_pick, final)
    elif market == "totals":
        _settle_totals(leg_pick, final)
    elif market == "spreads":
        _settle_spreads(leg_pick, final)
    elif market == "btts":
        _settle_btts(leg_pick, final)
    elif market == "draw_no_bet":
        _settle_dnb(leg_pick, final)
    leg["status"] = leg_pick.get("status") or "open"
    leg["result_payload"] = {
        "home_score": final.get("home_score"),
        "away_score": final.get("away_score"),
        "home_won": final.get("home_won"),
        "settled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _settle_parlay(parlay_pick: dict, finals_memo: dict) -> bool:
    """Settle a parlay by grading each leg against its own ESPN final.

    Returns True when the overall parlay status has moved out of 'open'.
    Push/void legs drop without killing the parlay; a single loss wins
    the whole thing for the book; every surviving leg must win for the
    parlay to win. See calc.parlay.settle_parlay for the resolution.
    """
    legs = parlay_pick.get("legs") or []
    if not legs:
        return False
    date_hint = None
    created = parlay_pick.get("created_at") or ""
    if len(created) >= 10:
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            date_hint = dt.strftime("%Y%m%d")
        except ValueError:
            date_hint = None
    for leg in legs:
        leg_status = (leg.get("status") or "open").lower()
        if leg_status in ("win", "loss", "push", "void"):
            continue  # already graded in an earlier sweep
        sport = leg.get("sport")
        event_id = leg.get("event_id")
        if not sport or not event_id:
            continue
        memo_key = (str(sport).lower(), str(event_id), date_hint)
        if memo_key in finals_memo:
            final = finals_memo[memo_key]
        else:
            final = espn.is_event_final(sport, event_id, date=date_hint)
            if not final:
                final = espn.is_event_final(sport, event_id)
            finals_memo[memo_key] = final
        if not final or not final.get("is_final"):
            continue
        _settle_leg(leg, final)
    # Combine the leg statuses into the parlay's own status.
    from calc import parlay as parlay_math
    overall, effective_combined = parlay_math.settle_parlay(
        [leg.get("status") for leg in legs],
        [leg.get("price_american") for leg in legs],
    )
    parlay_pick["status"] = overall
    if effective_combined is not None:
        parlay_pick["effective_combined_american"] = effective_combined
        # Recompute win_units at the effective (post-push) combined price
        # so pushes correctly shrink the payout.
        risk_units = float(parlay_pick.get("risk_units") or 0)
        if overall == "win" and risk_units > 0 and effective_combined is not None:
            d = parlay_math.combined_decimal([effective_combined])
            if d is not None:
                parlay_pick["win_units"] = round(risk_units * (d - 1.0), 2)
    parlay_pick["result_payload"] = {
        "leg_statuses": [leg.get("status") for leg in legs],
        "effective_combined_american": effective_combined,
        "settled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return overall in ("win", "loss", "push")


def auto_settle(path: Optional[str] = None) -> int:
    """Grade finished games (see _auto_settle). Each scoreboard is read once for the whole sweep."""
    with espn.one_sweep():
        return _auto_settle(path)


def _auto_settle(path: Optional[str] = None) -> int:
    """Query ESPN for each open pick's event; settle finals. Returns # settled.

    Each pick's `created_at` provides a date hint we pass to is_event_final so
    historical events are looked up on the right dated scoreboard. The ESPN
    "today" endpoint rolls old games off, so without this hint anything older
    than the current day never settles.

    Game lines (h2h / spreads / totals) grade from the scoreboard. Agent-logged
    player props (market_family == "prop") and the paper agents' props grade from the ESPN box score via
    _settle_prop once the same final check passes; manually logged props are
    the user's own records and are never auto-graded. Parlays (market ==
    "parlay") grade each leg via its own game's final, then combine. Idempotent:
    only rows still 'open' are considered.
    """
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    settled = 0
    # One scoreboard lookup per (sport, event, date) per sweep — several props
    # on the same game would otherwise each re-fetch the same scoreboard.
    finals_memo: dict = {}
    for p in picks:
        if p.get("status") not in (None, "open"):
            continue
        # Parlay rows resolve by walking each leg's own game, so they
        # don't share the single-event lookup path below.
        if (p.get("market") or "").lower() == "parlay":
            if _settle_parlay(p, finals_memo):
                settled += 1
            continue
        is_prop = (p.get("market_family") or "game") == "prop"
        sport = p.get("sport")
        event_id = p.get("event_id")
        if not sport or not event_id:
            continue
        # Player / fighter sports: no ESPN final per match, grade off Kalshi.
        if (str(sport).lower() in _KALSHI_SETTLED_SPORTS
                and (p.get("market") or "h2h").lower() == "h2h"):
            if _settle_from_kalshi(p):
                settled += 1
            continue
        source = p.get("source") or "manual"
        matched = None
        if source in _PAPER_SOURCES and not str(event_id).isdigit():
            matched = _find_by_teams(p)  # saved with an odds-feed or Kalshi id
            if not matched:
                continue
            event_id = matched.get("id")  # for this lookup only: the saved row keeps its own id
        if is_prop:
            if source != "agent-auto" and source not in _PAPER_SOURCES:
                continue  # manual prop rows are the user's own decisions
            if not str(event_id).isdigit():
                continue  # Odds API id (no ESPN match at scan time) — can't look it up
        # Hint ESPN with the pick's date (Central-time YYYYMMDD) so dated
        # historical scoreboards are hit without the 7-day fallback sweep.
        date_hint = None
        created = p.get("created_at") or ""
        if len(created) >= 10:
            try:
                dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                date_hint = dt.strftime("%Y%m%d")
            except ValueError:
                date_hint = None
        memo_key = (str(sport).lower(), str(event_id), date_hint)
        if matched:  # its scoreboard entry is already in hand
            final = {"is_final": bool(matched.get("is_final")), **espn._ev_scores(matched)}
        elif memo_key in finals_memo:
            final = finals_memo[memo_key]
        else:
            final = espn.is_event_final(sport, event_id, date=date_hint)
            if not final:
                # Fall back to the no-date lookup so games on the current scoreboard
                # (or in the 7-day sweep) still resolve when the hint missed.
                final = espn.is_event_final(sport, event_id)
            finals_memo[memo_key] = final
        if not final or not final.get("is_final"):
            continue
        if is_prop:
            if _settle_prop(p, final, event_id) and p.get("status") in ("win", "loss", "push"):
                settled += 1
            continue
        market = (p.get("market") or "h2h").lower()
        if market == "h2h":
            _settle_h2h(p, final)
        elif market == "totals":
            _settle_totals(p, final)
        elif market == "spreads":
            _settle_spreads(p, final)
        elif market == "btts":
            _settle_btts(p, final)
        elif market == "draw_no_bet":
            _settle_dnb(p, final)
        p["result_payload"] = {
            "home_score": final.get("home_score"),
            "away_score": final.get("away_score"),
            "home_won": final.get("home_won"),
            "settled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if p.get("status") in ("win", "loss", "push"):
            settled += 1
    _save(file_path, picks)
    return settled


def set_status(pick_id: str, status: str, path: Optional[str] = None) -> bool:
    """Set one pick's status in place (used by the Ledger's "Mark void")."""
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    for p in picks:
        if p.get("id") == pick_id:
            p["status"] = status
            _save(file_path, picks)
            return True
    return False


def update_closing_price(pick_id: str, closing_american, path: Optional[str] = None) -> bool:
    """Record a closing American price on an existing pick for CLV tracking."""
    file_path = path or _default_path()
    picks = _load_for_write(file_path)
    changed = False
    for p in picks:
        if p.get("id") == pick_id:
            p["closing_price_american"] = closing_american
            p["clv_pct"] = clv_percent(p.get("price_american"), closing_american)
            changed = True
            break
    if changed:
        _save(file_path, picks)
    return changed


def summarize(picks) -> dict:
    """Record and ROI summary across settled picks (in units, not dollars)."""
    wins = losses = pushes = voids = 0
    net_units = 0.0
    risked_units = 0.0
    clv_sum = 0.0
    clv_count = 0
    open_count = 0
    for p in picks or []:
        status = p.get("status") or "open"
        risk = float(p.get("risk_units") or 0)
        win_u = win_units_of(p)
        if status == "open":
            open_count += 1
            continue
        risked_units += risk
        if status == "win":
            wins += 1
            net_units += win_u
        elif status == "loss":
            losses += 1
            net_units -= risk
        elif status == "push":
            pushes += 1
        elif status == "void":
            voids += 1
        clv = p.get("clv_pct")
        if clv is not None:
            try:
                clv_sum += float(clv)
                clv_count += 1
            except (TypeError, ValueError):
                pass
    total = wins + losses + pushes
    roi = (net_units / risked_units) if risked_units else None
    return {
        "open": open_count,
        "wins": wins,
        "losses": losses,
        "pushes": pushes,
        "voids": voids,
        "total_settled": total,
        "risked_units": risked_units,
        "net_units": net_units,
        "roi": roi,
        "win_pct": (wins / (wins + losses)) if (wins + losses) else None,
        "avg_clv_pct": (clv_sum / clv_count) if clv_count else None,
    }
