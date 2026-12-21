"""Phase 3: which prices are worth proposing, what argues against them, and how much."""
from __future__ import annotations

import datetime as dt

from factory.agents import agent


def bet_of(it: dict) -> dict:
    """An EdgeReport item as the bet calc.handicapper.assess reads."""
    return {"game_id": it["game_id"], "day": it["day"], "sport": it["sport"], "market": it.get("base_market") or it["market"],
            "side": it["side"], "fair": it["fair_prob"], "dec": it["odds_decimal"], "implied": 1.0 / it["odds_decimal"],
            "edge_pp": it["edge_pct"], "ev_pct": it["ev_pct"], "is_fav": it.get("is_fav"),
            "_edge": {"is_prop": bool(it.get("is_prop"))}}


@agent("primary_handicapper", 3, "Primary Handicapper", "Runs each price through the checklist and says take or pass, with a confidence.",
       "the edge report", required=True)
def primary_handicapper(env, ctx) -> dict:
    from calc import handicapper as H
    out = {}
    for it in env["items"]:
        c = it.get("context") or {}
        out[it["pick_key"]] = H.assess(bet_of(it), splits=c.get("splits"), form=c.get("form"), reads=c.get("reads"))
    return {"assess": out}


@agent("contrarian", 3, "Contrarian Analyst", "Argues the other side: lists what could be wrong with each pick.",
       "the edge report")
def contrarian(env, ctx) -> dict:
    from calc import reads as R
    limit = float(ctx.config.get("quote_age_limit_s") or 0)
    out = {}
    for it in env["items"]:
        c = it.get("context") or {}
        rd = c.get("reads") or {}
        flags, why = [], []
        if (c.get("splits") or {}).get("read") == "public":
            flags.append("public_side"); why.append("most bets are on this side but the money is not")
        n_for, n_against = R.tally(rd)
        if n_against:
            flags.append("checks_against"); why.append(f"{n_against} of the other checks go against it")
        mv = it.get("movement") or {}
        if (mv.get("delta_pts") is not None and mv["delta_pts"] <= -1.0) or (rd.get("move") or {}).get("verdict") == "contradicts":
            flags.append("line_moving_away"); why.append("the sharp line has moved against it")
        if not it.get("is_prop") and ((rd.get("injuries") or {}).get("verdict") in (None, "unknown")):
            flags.append("injuries_unknown"); why.append("injuries were not checked")
        if it["edge_pct"] < 0.5:
            flags.append("thin_edge"); why.append("the price is barely better than fair")
        if it.get("quote_age_s") is not None and limit and float(it["quote_age_s"]) > limit:
            flags.append("stale_quote"); why.append("the price is old")
        try:
            start = dt.datetime.fromisoformat(it.get("start_utc") or "")
            if ctx.clock is not None and (start - ctx.clock).total_seconds() > 24 * 3600:
                flags.append("long_wait"); why.append("the game is more than a day away, so the line can still move")
        except (TypeError, ValueError):
            pass
        out[it["pick_key"]] = {"risk_flags": flags, "against": why[0] if why else ""}
    return {"flags": out}


@agent("bankroll_sizer", 3, "Bankroll-Aware Sizer", "Proposes a stake for each pick from its confidence.",
       "the handicapper's confidence and the stake ladder", required=True)
def bankroll_sizer(env, ctx) -> dict:
    ladder = ctx.config["stake_ladder"]
    verdicts = (ctx.fragments.get("primary_handicapper") or {}).get("assess") or {}
    out = {}
    for it in env["items"]:
        a = verdicts.get(it["pick_key"]) or {}
        conf = int(a.get("confidence") or 0)
        if a.get("passes") and str(conf) in ladder:
            out[it["pick_key"]] = {"stake_units": float(ladder[str(conf)]), "basis": f"{ladder[str(conf)]:g}u for confidence {conf} of 5"}
        else:
            out[it["pick_key"]] = {"stake_units": 0.0, "basis": "no stake: the handicapper passed"}
    return {"stakes": out}
