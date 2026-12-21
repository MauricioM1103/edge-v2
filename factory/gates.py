"""The gates: plain code that alone decides whether a pick is accepted.

Every gate recomputes from the numbers in the edge report and the config. No
gate reads an agent's verdict. A gate that raises, or returns anything but
(True, reason), has failed. Gates named in the config's `binding_gates` can
stop a pick; the others are recorded as "would have failed".
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from factory.config import GATE_NAMES

LABELS = {
    "price_band": "Price in range", "min_fair": "Sharp line rates it", "min_edge": "Price against the sharp line",
    "form": "Recent form behind it", "checks": "Other checks", "public_side": "Not the public side",
    "stake_rules": "Stake follows the rules", "not_started": "Game not started", "price_available": "Price on offer",
    "quote_fresh": "Price still fresh", "no_same_team_twice": "No team twice", "no_contradiction": "No pick against it",
    "human_review": "Your approval",
}


def _ctx_of(it: dict) -> dict:
    return it.get("context") or {}


def price_band(it, c, cfg, ctx):
    dec, lo, hi = float(it["odds_decimal"]), float(cfg["price_min"]), float(cfg["price_max"])
    if dec < lo:
        return False, f"price {dec:.2f} is shorter than {lo:.2f}"
    if dec > hi:
        return False, f"price {dec:.2f} is longer than {hi:.2f}"
    return True, f"{dec:.2f} is between {lo:.2f} and {hi:.2f}"


def min_fair(it, c, cfg, ctx):
    fair, need = float(it["fair_prob"]), float(cfg["min_fair"])
    return (True, f"{fair * 100:.0f}% to win") if fair >= need else (False, f"sharp line gives it only {fair * 100:.0f}%")


def min_edge(it, c, cfg, ctx):
    gap = 0.0 if it.get("is_prop") else float(cfg["max_price_gap_points"])
    edge = float(it["edge_pct"])
    if edge < -gap - 1e-9:
        return False, f"the price is {-edge:.1f} pts worse than the sharp line, more than the {gap:g} allowed"
    return True, f"{edge:+.1f} pts against the price"


def form(it, c, cfg, ctx):
    if it.get("is_prop"):
        return True, "not used for player props"
    v = (_ctx_of(it).get("form") or {}).get("verdict")
    if v == "supports":
        return True, "recent form backs it"
    return False, {"contradicts": "recent form points the other way",
                   "neutral": "recent form does not lean either way"}.get(v, "no recent form to back it")


def checks(it, c, cfg, ctx):
    from calc import handicapper as H, reads as R
    if it.get("is_prop"):
        return True, "not used for player props"
    n_for, n_against = R.tally(_ctx_of(it).get("reads"))
    if n_against - n_for >= H.CHECKS_AGAINST:
        return False, f"{n_against} of the other checks go against it and {n_for} for"
    return True, f"{n_for} for, {n_against} against" if (n_for or n_against) else "none lean either way"


def public_side(it, c, cfg, ctx):
    s = _ctx_of(it).get("splits") or {}
    if s.get("read") == "public":
        return False, f"public side: {float(s.get('bets') or 0):.0f}% of bets but {float(s.get('handle') or 0):.0f}% of the money"
    return True, "not the public side"


def stake_rules(it, c, cfg, ctx):
    stake = float(c.get("stake_units") or 0)
    if stake <= 0:
        return False, "no stake proposed"
    want = cfg["stake_ladder"].get(str(c.get("confidence_1_5")))
    if want is None or abs(stake - float(want)) > 1e-9:
        return False, f"{stake:g}u is not the stake the ladder gives for confidence {c.get('confidence_1_5')}"
    if stake > float(cfg["max_stake_units"]):
        return False, f"{stake:g}u is over the {float(cfg['max_stake_units']):g}u limit"
    return True, f"{stake:g}u, as the ladder sets"


def not_started(it, c, cfg, ctx):
    # Record-only by default: the scan's card has no start check of its own, so
    # making this binding can change the card (it frees a slot under the cap).
    if it.get("started"):
        return False, "the game has started"
    now = ctx.get("now")
    try:
        start = dt.datetime.fromisoformat(str(it.get("start_utc") or "").replace("Z", "+00:00"))
    except ValueError:
        return True, "start time not known"
    if now is not None and start <= now:
        return False, "the game has started"
    return True, "not started"


def price_available(it, c, cfg, ctx):
    if float(it.get("odds_decimal") or 0) > 1.0 and it.get("book"):
        return True, f"on offer at {it['book']}"
    return False, "no book is offering this price now"


def quote_fresh(it, c, cfg, ctx):
    age = it.get("quote_age_s")
    if age is None:
        return True, "age of the price not known"
    limit = float(cfg["quote_age_limit_s"])
    if float(age) > limit:
        return False, f"the price is {float(age) / 60:.0f} min old (limit {limit / 60:.0f})"
    return True, f"{float(age) / 60:.0f} min old"


def _proposing(ctx):
    return [x for x in ctx.get("candidates") or [] if x.get("proposes")]


def no_same_team_twice(it, c, cfg, ctx):
    if not c.get("proposes"):
        return True, "not proposed"
    edges = ctx.get("edges") or {}
    mine = {t for t in (it.get("home"), it.get("away")) if t}
    for o in _proposing(ctx):
        oe = edges.get(o.get("pick_key")) or {}
        if o.get("pick_key") == c.get("pick_key") or oe.get("game_id") == it.get("game_id") or oe.get("day") != it.get("day"):
            continue
        both = mine & {t for t in (oe.get("home"), oe.get("away")) if t}
        if both:
            return False, f"{sorted(both)[0]} is in another proposed pick the same day"
    return True, "no team in two picks"


def no_contradiction(it, c, cfg, ctx):
    if not c.get("proposes"):
        return True, "not proposed"
    edges = ctx.get("edges") or {}
    for o in _proposing(ctx):
        oe = edges.get(o.get("pick_key")) or {}
        if (o.get("pick_key") != c.get("pick_key") and oe.get("game_id") == it.get("game_id")
                and (oe.get("base_market") or oe.get("market")) == (it.get("base_market") or it.get("market"))
                and oe.get("side") != it.get("side")):
            return False, "another proposed pick takes the other side of this market"
    return True, "nothing proposed against it"


def human_review(it, c, cfg, ctx):
    hr = cfg["human_review"]
    if not hr.get("enabled"):
        return True, "review is off"
    stake, flags = float(c.get("stake_units") or 0), len(c.get("risk_flags") or [])
    if stake < float(hr["stake_units_at_least"]) and flags < int(hr["risk_flags_at_least"]):
        return True, "below the review limits"
    verdict = (ctx.get("approvals") or {}).get(c.get("pick_key"))
    if verdict == "approved":
        return True, "approved by you"
    if verdict == "rejected":
        return False, "rejected by you"
    return False, f"waiting for your approval ({stake:g}u, {flags} risk flags)"


GATES = {"price_band": price_band, "min_fair": min_fair, "min_edge": min_edge, "form": form, "checks": checks,
         "public_side": public_side, "stake_rules": stake_rules, "not_started": not_started,
         "price_available": price_available, "quote_fresh": quote_fresh, "no_same_team_twice": no_same_team_twice,
         "no_contradiction": no_contradiction, "human_review": human_review}
assert tuple(GATES) == GATE_NAMES, "factory/gates.py must implement exactly config.GATE_NAMES"


def apply(edges: list, cands: list, cfg: dict, ctx: dict, gates: Optional[dict] = None, binding: Optional[list] = None) -> list:
    """Every gate on every candidate. Returns one {pick_key, gates, decision} per candidate."""
    gates = GATES if gates is None else gates
    binding = list(cfg["binding_gates"]) if binding is None else list(binding)
    by_key = {e["pick_key"]: e for e in edges}
    ctx = dict(ctx or {}, candidates=cands, edges=by_key)
    out = []
    for c in cands:
        it = by_key.get(c.get("pick_key")) or {}
        results = []
        if (cfg.get("human_review") or {}).get("enabled"):
            binding = set(binding) | {"human_review"}     # switched on, it holds picks; no second setting needed
        for name, fn in gates.items():
            try:
                r = fn(it, c, cfg, ctx)
                ok, why = (r[0] is True, str(r[1] or "")) if isinstance(r, tuple) and len(r) == 2 else (False, "the gate gave no answer")
            except Exception as ex:
                ok, why = False, f"the gate could not run ({type(ex).__name__})"
            results.append({"gate": name, "passed": ok, "reason": why, "binding": name in binding})
        failed = [g for g in results if g["binding"] and not g["passed"]]
        waiting = [g for g in failed if g["gate"] == "human_review" and g["reason"].startswith("waiting")]
        if [g for g in failed if g not in waiting]:
            decision = "rejected"
        elif waiting:
            decision = "held"
        elif not c.get("proposes", True):
            decision = "not_proposed"
        else:
            decision = "accepted"
        out.append({"pick_key": c.get("pick_key"), "gates": results, "decision": decision})
    return out
