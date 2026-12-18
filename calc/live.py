"""In-play tickets: logged picks whose game has started and is not graded yet.

Pure: the caller hands in the ledger rows and the scoreboard entry.
"""
import math
from datetime import datetime, timedelta, timezone
from typing import Iterable, List, Optional

from calc.agent import _grade_offshore_pick
from storage import picks as P

#: A pick still open this long after its start is the grader's business, not a live ticket.
WINDOW = timedelta(hours=8)


def _start(p: dict) -> Optional[datetime]:
    s = p.get("start_utc")
    if isinstance(s, str):
        try:
            s = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(s, datetime):
        return None
    return s if s.tzinfo else s.replace(tzinfo=timezone.utc)


def key(event_id, market, selection) -> tuple:
    """What makes two rows the same ticket: the game, the market and the side."""
    return (str(event_id), (market or "h2h"), (selection or "").strip().lower())


def in_play(picks: Iterable[dict], now: datetime, shown: Iterable[tuple] = ()) -> List[dict]:
    """Open picks whose game started within WINDOW, soonest first.

    `shown` holds (event id, market, selection) of tickets already drawn.
    """
    seen = {key(*k) for k in shown}
    out = []
    for p in picks:
        st = _start(p)
        if (p.get("status") or "open").lower() != "open" or st is None or not (st <= now < st + WINDOW):
            continue
        if key(p.get("event_id"), p.get("market"), p.get("selection")) in seen:
            continue
        out.append((st, p))
    return [p for _, p in sorted(out, key=lambda t: t[0])]


def _int(x) -> Optional[int]:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _side(p: dict, home: str, away: str) -> Optional[str]:
    """The side key the grader wants: home/away, with Over as home and Under as away."""
    mk = (p.get("market") or "").lower()
    sel = p.get("selection") or ""
    if mk == "totals":
        low = sel.lower()
        return "home" if "over" in low else "away" if "under" in low else None
    if mk == "h2h":
        team = P._h2h_team(sel)
        if team.strip().lower() in P._DRAW_LABELS:
            return "draw"
        return P._match_side(team, home, away)
    if mk == "spreads":
        return P._match_side(P._spread_team(sel), home, away)
    return None


def state(p: dict, ev: Optional[dict], stat: Optional[dict] = None) -> dict:
    """How an in-play pick stands: phase (live / final / wait), clock, score, ahead or behind.

    `grade` is winning / losing / tied, or None when it cannot be said (a
    team the feed names differently, no score yet, a prop with no box score).
    `stat` is the box-score lookup for a player prop (apis.espn_boxscore.lookup_player_stat).
    """
    is_prop = p.get("market_family") == "prop"
    if not ev:
        # No feed for this game (a sport the scoreboard does not carry, or an id it does not know):
        # the ticket stays, but nothing claims to be live.
        return {"phase": "open", "detail": "Started, no live score", "score": "", "grade": None, "note": ""}
    home, away = ev.get("home") or {}, ev.get("away") or {}
    hs, as_ = _int(home.get("score")), _int(away.get("score"))
    score = ""
    if hs is not None and as_ is not None:
        score = f'{away.get("abbr") or away.get("name") or "Away"} {as_}, {home.get("abbr") or home.get("name") or "Home"} {hs}'
    st = ev.get("status_state")
    detail = (ev.get("status_detail") or "").strip()
    if st == "post":
        if p.get("kept") and "final" in detail.lower():
            # A ticket the Board only remembered: nothing else will grade it, so it shows its own result.
            if is_prop:
                grade, note = _prop_final(p, stat)
            else:
                grade, note = _grade(p, home, away, hs, as_, final=True), ""
            return {"phase": "done", "detail": detail, "score": score, "grade": grade, "note": note}
        if "final" in detail.lower() or not detail:
            return {"phase": "final", "detail": "Final, waiting to be graded", "score": score, "grade": None, "note": ""}
        # postponed, cancelled, suspended: the feed files these as over, with no result
        return {"phase": "wait", "detail": detail, "score": "", "grade": None, "note": ""}
    if st == "pre":
        return {"phase": "wait", "detail": "Start delayed", "score": "", "grade": None, "note": ""}
    grade, note = None, ""
    if is_prop:
        grade, note = _prop_live(p, stat)
    elif (p.get("market") or "").lower() == "totals":
        side = _side(p, home.get("name"), away.get("name"))
        if side:
            grade, note = _total(side == "home", p.get("point"), hs, as_)
    else:
        grade = _grade(p, home, away, hs, as_)
    return {"phase": "live", "detail": detail or "In progress", "score": score, "grade": grade, "note": note}


def _grade(p: dict, home: dict, away: dict, hs: Optional[int], as_: Optional[int], final: bool = False) -> Optional[str]:
    if p.get("market_family") == "prop":
        return None
    side = _side(p, home.get("name"), away.get("name"))
    if not side:
        return None
    three = bool(p.get("three_way")) or (p.get("sport") or "").lower() in P._THREE_WAY_SPORTS
    return _grade_offshore_pick(p.get("market"), side, p.get("point"), hs, as_, is_final=final, is_live=not final, three_way=three)


def _num(v: float) -> str:
    return str(int(v)) if float(v) == int(v) else f"{v:g}"


def _prop_value(p: dict, stat: Optional[dict]):
    """(over?, line, the player's number so far), or None when any of them is missing."""
    side = P._prop_side(p)
    if not stat or stat.get("status") != "ok" or side is None:
        return None
    try:
        return side == "over", float(p.get("point")), float(stat.get("value"))
    except (TypeError, ValueError):
        return None


def _prop_live(p: dict, stat: Optional[dict]) -> tuple:
    """A player's count only goes up, so a prop reads like a total: what he has, and what is needed or left."""
    got = _prop_value(p, stat)
    if got is None:
        return None, ""
    over, pt, v = got
    grade, rest = _count(over, pt, v)
    return grade, f"has {_num(v)}" + (f", {rest}" if rest else "")


def _prop_final(p: dict, stat: Optional[dict]) -> tuple:
    if stat and stat.get("status") in ("dnp", "not_found"):
        return None, "did not play"
    got = _prop_value(p, stat)
    if got is None:
        return None, ""
    over, pt, v = got
    return P.grade_prop(v, pt, "over" if over else "under"), f"had {_num(v)}"


def _total(over: bool, point, hs: Optional[int], as_: Optional[int]) -> tuple:
    """A total in play only moves one way, so it is not ahead or behind until
    the line is passed. Before that it says what is still needed, or left."""
    try:
        pt = float(point)
    except (TypeError, ValueError):
        return None, ""
    if hs is None or as_ is None:
        return None, ""
    return _count(over, pt, hs + as_)


def _count(over: bool, pt: float, total: float) -> tuple:
    if total > pt:
        return ("winning" if over else "losing"), ""
    if over:
        return None, f"needs {math.floor(pt - total) + 1} more"
    room = math.ceil(pt - total) - 1
    if room > 0:
        return None, f"room for {room} more"
    return None, ("on the number" if pt == int(pt) else "no room left")
