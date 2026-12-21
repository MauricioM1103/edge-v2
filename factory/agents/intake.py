"""Phase 1: what is on the board right now."""
from __future__ import annotations

import datetime as dt

from factory.agents import agent
from factory.schema import pick_key


def start_of(e: dict):
    s = e.get("start_utc") or e.get("commence_time")
    if isinstance(s, dt.datetime):
        return s if s.tzinfo else s.replace(tzinfo=dt.timezone.utc)
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def key_for(e: dict, b: dict) -> str:
    return pick_key(b.get("sport"), b.get("game_id"), e.get("market") or "h2h", b.get("side"), e.get("point"),
                    e.get("prop_player") or e.get("player") or "")


@agent("odds_monitor", 1, "Odds Monitor", "Lists every priced side on the board, game by game.",
       "the board's rows", required=True)
def odds_monitor(env, ctx) -> dict:
    from calc import filters
    games, skipped = {}, 0
    for i, e in enumerate(ctx.rows):
        b = filters.from_edge(e)
        if b is None or not b.get("game_id"):
            skipped += 1
            continue
        start = start_of(e)
        g = games.setdefault(str(b["game_id"]), {
            "game_id": str(b["game_id"]), "sport": (e.get("_sport") or "").lower(), "home": e.get("home_team") or "",
            "away": e.get("away_team") or "", "start_utc": start.isoformat() if start else "",
            "started": bool((e.get("status_state") or "pre") in ("in", "post")
                            or (start is not None and ctx.clock is not None and start <= ctx.clock)),
            "odds": {}})
        key = key_for(e, b)
        if key in g["odds"]:          # the board listed the same side twice: keep the first
            skipped += 1
            continue
        g["odds"][key] = {
            "row": i, "market": (e.get("market") or "h2h").lower(), "base_market": b["market"], "side": b["side"],
            "selection": e.get("side_label") or "", "point": e.get("point"), "book": e.get("book") or "",
            "price_american": e.get("price"), "dec": b["dec"], "fair": b["fair"], "edge_pp": b["edge_pp"],
            "ev_pct": b["ev_pct"], "is_fav": b["is_fav"], "is_prop": bool(e.get("is_prop")),
            "player": e.get("prop_player") or e.get("player") or "", "board_edge": float(e.get("edge") or 0),
            "day": b["day"], "quote_age_s": e.get("quote_age_s")}
    return {"games": list(games.values()), "skipped": skipped}


@agent("news_scanner", 1, "News and Injury Scanner", "Says which games have an injury read and what it found.",
       "injury reports already fetched by the scan")
def news_scanner(env, ctx) -> dict:
    out = {}
    src = ctx.sources
    for e in ctx.rows:
        gid = str(e.get("event_id") or e.get("matchup") or "")
        if not gid or src is None or not src.was_read(e):
            continue
        reads = src._rows[id(e)][3] or {}
        inj = reads.get("injuries")
        if inj:
            out[gid] = {"status": "read", "injuries": inj.get("verdict") or "unknown", "text": inj.get("text") or ""}
    return {"news": out}


@agent("line_movement", 1, "Line Movement Detector", "Compares each sharp line with where it opened.",
       "the saved opening lines (read only)")
def line_movement(env, ctx) -> dict:
    from calc import filters
    out = {}
    if ctx.opener is None:
        return {"movement": out}
    for e in ctx.rows:
        b = filters.from_edge(e)
        if b is None or not b.get("game_id"):
            continue
        try:
            op = ctx.opener(b["game_id"], b["market"], b["side"])
        except Exception:
            op = None
        if op and op.get("fair") is not None:
            out.setdefault(str(b["game_id"]), {})[key_for(e, b)] = {
                "open_fair": float(op["fair"]), "delta_pts": (b["fair"] - float(op["fair"])) * 100.0,
                "age_h": op.get("age_h"), "status": "read"}
    return {"movement": out}
