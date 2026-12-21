"""The merges: code that turns the agents' proposals into each phase's envelope.

An agent's fragment is only a proposal. Each merge checks it against what code
can work out for itself and raises PhaseError when the two disagree.
"""
from __future__ import annotations

from factory import gates as G
from factory.agents.discovery import entries
from factory.agents.picks import bet_of

KINDS = ("NormalizedGameSignals", "EdgeReport", "CandidatePicks", "GateReport", "FinalSlate", "LearningRecord")


class PhaseError(ValueError):
    pass


def weighed(signals: dict, spec: dict) -> list:
    """The priced sides the agent weighs at all: a positive edge, or inside the price rules."""
    from calc import filters
    out = []
    for g, key, o in entries(signals):
        b = {"market": o["base_market"], "side": o["side"], "fair": o["fair"], "dec": o["dec"], "edge_pp": o["edge_pp"],
             "ev_pct": o["ev_pct"], "is_fav": o["is_fav"]}
        if o["board_edge"] > 0 or filters.keeps(spec, b):
            out.append(key)
    return out


def merge_1(frags: dict, ctx) -> tuple:
    games = (frags.get("odds_monitor") or {}).get("games")
    if not isinstance(games, list):
        raise PhaseError("the odds monitor listed no games")
    news = (frags.get("news_scanner") or {}).get("news") or {}
    moves = (frags.get("line_movement") or {}).get("movement") or {}
    items = []
    for g in games:
        gid = g.get("game_id")
        items.append(dict(g, news=dict(news.get(gid) or {"status": "not read"}), movement=dict(moves.get(gid) or {})))
    skipped = int((frags.get("odds_monitor") or {}).get("skipped") or 0)
    return items, {}, ([f"{skipped} board rows had no price or no fair value"] if skipped else [])


def merge_2(frags: dict, ctx, signals: dict) -> tuple:
    fair = (frags.get("consensus_builder") or {}).get("fair") or {}
    edge = (frags.get("inefficiency_detector") or {}).get("edge") or {}
    facts = (frags.get("matchup_analyst") or {}).get("context") or {}
    want = set(ctx.keys)
    items, total = [], 0
    for g, key, o in entries(signals):
        total += 1
        if key not in want:
            continue
        f, e = fair.get(key), edge.get(key)
        if not isinstance(f, dict) or not isinstance(e, dict):
            raise PhaseError(f"no fair value or edge was proposed for {key}")
        try:
            p = float(f["fair_prob"])
            got = float(e["edge_pct"])
            ev = float(e["ev_pct"])
        except (KeyError, TypeError, ValueError):
            raise PhaseError(f"the fair value or edge for {key} is not a number")
        if not 0.0 < p < 1.0:
            raise PhaseError(f"the fair chance proposed for {key} is not between 0 and 1")
        # code works the edge out itself; an agent's arithmetic is never taken on trust
        if abs(got - (p - 1.0 / o["dec"]) * 100.0) > 1e-6 or abs(ev - (p * o["dec"] - 1.0) * 100.0) > 1e-6:
            raise PhaseError(f"the edge proposed for {key} does not match the price and the fair chance")
        c = facts.get(key) or {}
        items.append({
            "pick_key": key, "row": o["row"], "game_id": g["game_id"], "day": o["day"], "sport": g["sport"],
            "market": o["market"], "base_market": o["base_market"], "selection": o["selection"], "point": o["point"],
            "book": o["book"], "odds_decimal": o["dec"], "odds_american": o["price_american"], "fair_prob": p,
            "fair_source": str(f.get("fair_source") or ""), "edge_pct": got, "ev_pct": ev,
            "confidence": float(f.get("confidence") or 0), "is_prop": o["is_prop"], "side": o["side"], "is_fav": o["is_fav"],
            "game": f"{g['away']} @ {g['home']}", "home": g["home"], "away": g["away"], "start_utc": g["start_utc"],
            "started": g["started"], "quote_age_s": o.get("quote_age_s"), "player": o.get("player") or "",
            "movement": dict((g.get("movement") or {}).get(key) or {}),
            "context": {"splits": c.get("splits"), "form": c.get("form"), "reads": c.get("reads"),
                        "status": c.get("status") or "not read", "news": g.get("news") or {}}})
    if len(items) != len(want):
        raise PhaseError(f"{len(want)} prices were to be weighed but {len(items)} came back")
    items.sort(key=lambda i: i["row"])
    return items, {}, [f"{total - len(items)} prices were not weighed: no edge and outside the price rules"] if total > len(items) else []


def merge_3(frags: dict, ctx, edges: dict) -> tuple:
    verdicts = (frags.get("primary_handicapper") or {}).get("assess")
    stakes = (frags.get("bankroll_sizer") or {}).get("stakes")
    flags = (frags.get("contrarian") or {}).get("flags") or {}
    if not isinstance(verdicts, dict) or not isinstance(stakes, dict):
        raise PhaseError("the handicapper or the sizer proposed nothing")
    items = []
    for it in edges["items"]:
        key = it["pick_key"]
        a, s = verdicts.get(key), stakes.get(key)
        if not isinstance(a, dict) or not isinstance(s, dict):
            raise PhaseError(f"no verdict or no stake was proposed for {key}")
        try:
            stake = float(s.get("stake_units") or 0)
            conf = int(a.get("confidence") or 0)
        except (TypeError, ValueError):
            raise PhaseError(f"the stake or confidence for {key} is not a number")
        proposes = bool(a.get("passes"))
        fl = flags.get(key) or {}
        items.append({
            "pick_key": key, "row": it["row"], "game_id": it["game_id"], "day": it["day"], "sport": it["sport"],
            "game": it["game"], "market": it["market"], "base_market": it["base_market"], "side": it["side"],
            "selection": it["selection"], "odds": it["odds_decimal"], "stake_units": stake if proposes else 0.0,
            "edge_estimate": it["edge_pct"], "ev_pct": it["ev_pct"], "rationale": str(a.get("note") or ""),
            "short": str(a.get("short") or ""), "risk_flags": [str(x) for x in (fl.get("risk_flags") or [])],
            "book": it["book"], "fair_prob": it["fair_prob"], "confidence_1_5": conf,
            "steps": list(a.get("steps") or []), "reasons": list(a.get("reasons") or []),
            "against": str(fl.get("against") or ""), "stake_basis": str(s.get("basis") or ""), "proposes": proposes,
            "movement": it.get("movement") or {}, "start_utc": it["start_utc"], "point": it["point"],
            "form": a.get("form"), "money": a.get("money"), "reads": dict(a.get("reads") or {})})
    return items, {}, []


def merge_4(frags: dict, ctx, cands: dict, edges: dict, approvals=None) -> tuple:
    results = G.apply(edges["items"], cands["items"], ctx.config, {"now": ctx.clock, "approvals": approvals or {}})
    risk = (frags.get("risk_reviewer") or {}).get("risk") or {}
    clv = (frags.get("clv_predictor") or {}).get("clv") or {}
    pairs = (frags.get("contradiction_checker") or {}).get("pairs") or []
    by = {c["pick_key"]: c for c in cands["items"]}
    items = []
    for r in results:
        key = r["pick_key"]
        c = by[key]
        reviews = []
        if isinstance(risk.get(key), dict):
            reviews.append({"agent": "risk_reviewer", "text": str(risk[key].get("text") or ""), "level": risk[key].get("level")})
        if any(key in p for p in pairs if isinstance(p, list)):
            reviews.append({"agent": "contradiction_checker", "text": "another proposed pick bets against this one"})
        f = clv.get(key)
        items.append(dict(r, reviews=reviews, clv_forecast=f if f in ("better", "flat", "worse") else "unknown",
                          row=c["row"], selection=c["selection"], edge_estimate=c["edge_estimate"]))
    return items, {}, []


def merge_5(frags: dict, ctx, gate_report: dict, cands: dict, edges: dict) -> tuple:
    """Accepted picks -> the slate. The rule is the scan's own (calc.filters.apply_strategy), on the same rows in the same order."""
    from calc import filters
    from factory import config as C
    spec = C.spec(ctx.config)
    by = {c["pick_key"]: c for c in cands["items"]}
    eby = {e["pick_key"]: e for e in edges["items"]}
    ok = sorted((by[g["pick_key"]] for g in gate_report["items"] if g["decision"] == "accepted"), key=lambda c: c["row"])
    bets = [dict(bet_of(eby[c["pick_key"]]), _key=c["pick_key"]) for c in ok]
    kept = filters.apply_strategy(spec, bets)
    keep = {b["_key"] for b in kept}
    dropped = []
    if len(keep) < len(ok):
        in_rule = {b["_key"] for b in bets if filters.keeps(spec, b)}
        games = {b["game_id"] for b in kept}
        for c in ok:
            if c["pick_key"] in keep:
                continue
            why = ("failed the price rules when the slate was built" if c["pick_key"] not in in_rule else
                   "a better price in the same game is on the slate" if c["game_id"] in games else
                   f"over the cap of {spec['max_per_day']} picks a day")
            dropped.append({"pick_key": c["pick_key"], "selection": c["selection"], "reason": why})
    limit = ctx.config.get("daily_exposure_units")
    slate = [c for c in ok if c["pick_key"] in keep]
    if limit is not None:
        slate.sort(key=lambda c: -c["edge_estimate"])
        while slate and sum(c["stake_units"] for c in slate) > float(limit) + 1e-9:
            c = slate.pop()
            dropped.append({"pick_key": c["pick_key"], "selection": c["selection"],
                            "reason": f"would take the day over {float(limit):g}u at risk"})
        slate.sort(key=lambda c: c["row"])
    proposed = (frags.get("portfolio_optimizer") or {}).get("order")
    notes = []
    if not isinstance(proposed, list):
        raise PhaseError("the portfolio optimizer proposed no order")
    if not {c["pick_key"] for c in slate} <= set(proposed):
        notes.append("the optimizer's list left out a pick the rules keep; the rules decided")
    problem = portfolio_ok(slate, ctx.config)
    if problem:
        raise PhaseError(problem)
    extra = {"total_exposure_units": float(sum(c["stake_units"] for c in slate)),
             "projected_units": float(sum(c["stake_units"] * c["ev_pct"] / 100.0 for c in slate)), "dropped": dropped}
    return slate, extra, notes


def portfolio_ok(slate: list, cfg: dict) -> str:
    """Empty when the slate keeps every portfolio rule, else what it breaks."""
    if cfg.get("one_per_game") and len({c["game_id"] for c in slate}) != len(slate):
        return "the slate has two picks in one game"
    days = {}
    for c in slate:
        days[c["day"]] = days.get(c["day"], 0) + 1
    if any(n > int(cfg["picks_per_day"]) for n in days.values()):
        return "the slate has more picks in a day than the cap allows"
    if any(c["stake_units"] <= 0 or c["stake_units"] > float(cfg["max_stake_units"]) for c in slate):
        return "a stake on the slate is outside the limits"
    return ""


def merge_6(frags: dict, ctx, slate: dict, scorecards=None) -> tuple:
    why = (frags.get("rationale_writer") or {}).get("rationale") or {}
    track = set((frags.get("post_pick_tracker") or {}).get("track") or [])
    items = [{"pick_key": p["pick_key"], "rationale": str(why.get(p["pick_key"]) or p["rationale"]),
              "recorded": False, "shadow": ctx.config["mode"] == "shadow", "tracked": p["pick_key"] in track}
             for p in slate["items"]]
    return items, {"settled": [], "scorecards": scorecards or {}}, []
