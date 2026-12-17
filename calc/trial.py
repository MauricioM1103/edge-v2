"""A version of the agent on trial: its own rule for each sport and market.

Where it comes from: tools/lab_cells.py walked two years a month at a time and,
in each sport and market, let the agent's rules be loosened or tightened a
little, or the market be skipped, using earlier games only. Over the 19 months
it could be scored on, that made +33.5u on 875 one-unit bets (+3.8%), against
+35.1u on 901 for the agent's rules unchanged: no better, and both inside the
luck range (about 45u). The table below is what that method would use from
its last month. It is on trial to find out on new games, not because the
backtest showed an edge.

The trial is recorded on paper beside the agent's own picks and never changes
what the agent takes. It differs from the agent in three ways only: the table,
flat one-unit stakes, and no bets-versus-money check (the backtest had none).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from calc import handicapper as H

KEY = "cells"
NAME = "A rule for each sport and market"
SINCE = "2026-12-17"
SPORTS = ("nfl", "ncaaf", "nba", "nhl", "mlb", "epl")
MARKETS = ("h2h", "spreads", "totals")
#: What the backtest said, shown beside the trial so nobody has to take it on trust.
BACKTEST = {"months": 19, "bets": 875, "net": 33.5, "roi": 3.8, "luck": 45.3, "agent_bets": 901, "agent_net": 35.1}

AGENT = {"name": "the agent's rules", "lo": H.PRICE_MIN, "hi": H.PRICE_MAX, "gap": H.MAX_PRICE_GAP_PP, "form": ("supports",)}
_LOOSE_FORM = dict(AGENT, name="form only has to be not against", form=("supports", "neutral"))
_LONGER = dict(AGENT, name="prices up to 2.25", hi=2.25)
_SHORTER = dict(AGENT, name="prices from 1.50", lo=1.50)

#: (sport, market) -> the rule used there, or None to sit that market out.
RULES: Dict[Tuple[str, str], Optional[dict]] = {
    ("nfl", "h2h"): AGENT, ("nfl", "spreads"): None, ("nfl", "totals"): AGENT,
    ("ncaaf", "h2h"): AGENT, ("ncaaf", "spreads"): _LOOSE_FORM, ("ncaaf", "totals"): None,
    ("nba", "h2h"): _LOOSE_FORM, ("nba", "spreads"): None, ("nba", "totals"): _LOOSE_FORM,
    ("nhl", "h2h"): _LONGER, ("nhl", "spreads"): None, ("nhl", "totals"): _LOOSE_FORM,
    ("mlb", "h2h"): _LONGER, ("mlb", "spreads"): _SHORTER, ("mlb", "totals"): AGENT,
    ("epl", "h2h"): AGENT, ("epl", "spreads"): None, ("epl", "totals"): AGENT,
}


def rule(sport: Optional[str], market: Optional[str]) -> Optional[dict]:
    return RULES.get(((sport or "").lower(), (market or "").lower()))


def looks(b: dict) -> bool:
    """Is this bet one the trial would weigh at all: a full-game moneyline, handicap or total in a market it
    plays, at a price in that market's band that the sharp line rates well enough."""
    e = b.get("_edge") or {}
    raw = (e.get("market") or b.get("market") or "").lower()
    if e.get("is_prop") or any(t in raw for t in ("_h1", "1h", "_q1")):
        return False
    r = rule(b.get("sport"), b.get("market"))
    if r is None:
        return False
    dec, fair, edge = float(b.get("dec") or 0), float(b.get("fair") or 0), float(b.get("edge_pp") or 0)
    return r["lo"] <= dec <= r["hi"] and fair >= H.MIN_FAIR and edge >= -r["gap"] - 1e-9


def wants_reads(b: dict, form: Optional[str]) -> bool:
    """The other checks can veto a trial pick, so they must be run for every bet it might take."""
    r = rule(b.get("sport"), b.get("market"))
    return bool(r) and looks(b) and form in r["form"]


def takes(b: dict, form: Optional[str], n_for: int = 0, n_against: int = 0) -> Optional[dict]:
    """The trial's verdict on one bet: the rule that took it, or None."""
    if not looks(b):
        return None
    r = rule(b.get("sport"), b.get("market"))
    if form not in r["form"] or n_against - n_for >= H.CHECKS_AGAINST:
        return None
    return r


def one_per_game(cands: List[dict]) -> List[dict]:
    """Best price against the sharp line in each game. `cands` are bets (calc.filters.from_edge)."""
    best: Dict[object, dict] = {}
    for b in cands:
        cur = best.get(b.get("game_id"))
        if cur is None or float(b.get("edge_pp") or 0) > float(cur.get("edge_pp") or 0):
            best[b.get("game_id")] = b
    return list(best.values())


def table() -> List[dict]:
    """The rules as rows for the Desk: one per sport, a short phrase per market."""
    out = []
    for sp in SPORTS:
        out.append({"sport": sp, **{mk: (RULES[(sp, mk)] or {}).get("name", "sits out") for mk in MARKETS}})
    return out
