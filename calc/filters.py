"""Pick filters: one definition used by both the Board and the backtest.

A filter is a plain dict (a "spec"). `apply_strategy(spec, bets)` returns the
bets it keeps. A bet is a dict with at least:

    game_id, day, sport, market ("h2h" | "spreads" | "totals"), side
    ("home" | "away" | "draw" | "over" | "under"), fair (0-1), dec (decimal
    price), edge_pp (fair - implied, in points), ev_pct (fair * dec - 1, in %),
    is_fav (True / False / None)

`from_edge` turns one of the Board's edge rows into that shape.

Spec keys (all optional):
    min_edge_pp           keep bets with at least this many points of edge
    min_ev_pct            keep bets with at least this expected return on stake
    longshot_fair         below this fair probability a bet is a "longshot" ...
    min_ev_pct_longshot   ... and needs this much expected return instead
    min_fair / max_fair   keep bets whose fair probability is in this range
    min_dec / max_dec     keep bets whose decimal price is in this range
    markets               tuple of market keys to keep
    kind                  "fav" | "dog" | "home_dog" | "road_fav" | "over" |
                          "under" | "draw"
    one_per_game          keep only the best bet in each game
    max_per_day           keep only the best N bets each day
    rank_by               "ev_pct" (default) or "edge_pp", for the two above
"""
from __future__ import annotations

from collections import OrderedDict, defaultdict
from typing import Dict, Iterable, List, Optional

# --------------------------------------------------------------------------
# V1 (EdgeBoard) gates, as written in its ranker and config.yaml
# --------------------------------------------------------------------------
V1 = {
    "min_ev_pct": 2.0,            # edge_min: 0.02 of stake for the majors
    "longshot_fair": 0.20,        # "YES price under 20c uses the stricter gate"
    "min_ev_pct_longshot": 4.0,   # props_longshot_edge_min: 0.04
    "one_per_game": True,         # correlation: one pick per game
    "max_per_day": 10,            # caps.max_picks_per_day
    "rank_by": "ev_pct",
}

#: V1's gates plus a floor on the fair probability and on the raw edge. The
#: floor is the favourite-longshot bias written as a rule: longshots are the
#: bets books shade hardest, and a small pricing error on a 6% chance shows up
#: as a large percentage edge. It is NOT a proven winner; run
#: tools/backtest_filters.py for what the saved data does and does not show.
V1_STRICT = dict(V1, min_fair=0.25, min_edge_pp=1.0)

from calc import handicapper as _handicapper

#: Handicapper agent's rule, in the style of the Blacksmith Bets capper:
#: price 1.60-2.05, the sharp line at least agrees, one play per game.
HANDICAPPER = dict(_handicapper.SPEC)

#: Filters the Board offers, in menu order: key -> (label, spec or None).
#: "v1" / "v1_strict" are the EdgeBoard scaffold's gates, kept under those
#: keys so a saved setting still resolves.
BOARD_FILTERS: "OrderedDict[str, tuple]" = OrderedDict([
    ("standard", ("Filter: Standard (every positive edge)", None)),
    ("handicapper", ("Filter: Handicapper agent (price 1.60-2.05, form must back it, up to 1.5 pts off the sharp price; unproven)", HANDICAPPER)),
    ("v1", ("Filter: EdgeBoard gates (EV 2%+, 4% for longshots, one per game, 10 a day)", V1)),
    ("v1_strict", ("Filter: EdgeBoard strict (no longshots under 25%, edge 1 pt+)", V1_STRICT)),
])


def board_spec(key: str) -> Optional[dict]:
    return (BOARD_FILTERS.get(key) or BOARD_FILTERS["standard"])[1]

STRATEGIES: "OrderedDict[str, dict]" = OrderedDict([
    ("Every bet (baseline, pays the margin)", {}),
    # what the app does today
    ("V2 today: edge >= 2 pts (tier A)", {"min_edge_pp": 2.0}),
    ("V2 today: edge >= 1 pt (tier B and up)", {"min_edge_pp": 1.0}),
    # V1
    ("V1 filter (EV >= 2%, 4% longshots, 1/game, 10/day)", dict(V1)),
    # angles promoted by handicappers; no edge requirement, bet every one
    ("Moneyline favourites (fair >= 60%)", {"markets": ("h2h",), "kind": "fav", "min_fair": 0.60}),
    ("Moneyline underdogs", {"markets": ("h2h",), "kind": "dog"}),
    ("Moneyline longshots (fair < 25%)", {"markets": ("h2h",), "kind": "dog", "max_fair": 0.25}),
    ("Home underdogs, moneyline", {"markets": ("h2h",), "kind": "home_dog"}),
    ("Home underdogs, spread", {"markets": ("spreads",), "kind": "home_dog"}),
    ("Road favourites, spread", {"markets": ("spreads",), "kind": "road_fav"}),
    ("Unders", {"markets": ("totals",), "kind": "under"}),
    ("Overs", {"markets": ("totals",), "kind": "over"}),
    ("Soccer draws", {"markets": ("h2h",), "kind": "draw"}),
    # combinations
    ("Edge >= 1 pt, no longshots (fair >= 25%)", {"min_edge_pp": 1.0, "min_fair": 0.25}),
    ("Edge >= 2 pts, no longshots (fair >= 25%)", {"min_edge_pp": 2.0, "min_fair": 0.25}),
    ("V1 filter, no longshots (fair >= 25%)", dict(V1, min_fair=0.25)),
    ("V1 strict = V1 + fair >= 25% + edge >= 1 pt", dict(V1_STRICT)),
    ("Handicapper agent (price 1.60-2.05, sharp line agrees)", dict(HANDICAPPER, min_edge_pp=0.0)),
    ("Price band 1.60-2.05 only, no sharp check", {"min_dec": 1.60, "max_dec": 2.05}),
])

#: Popular angles that need data this app has never stored.
NOT_TESTABLE = OrderedDict([
    ("Fade the public / bet against the popular side", "needs the share of bets on each side, which no feed here provides"),
    ("Reverse line movement, steam chasing", "needs the line's history; only one snapshot per game was saved"),
    ("Closing line value", "needs the closing price for each pick; it is only recorded when entered by hand"),
    ("Rest, travel and back-to-back spots", "needs team schedules joined to each game"),
    ("Weather unders", "needs forecast data per venue"),
    ("Kalshi versus the sharp line", "Kalshi prices were never saved alongside the odds"),
    ("Player props", "prop results were not saved with their odds"),
])


def _kind_ok(kind: Optional[str], b: dict) -> bool:
    if not kind:
        return True
    side, fav, market = b.get("side"), b.get("is_fav"), b.get("market")
    if kind == "fav":
        return fav is True
    if kind == "dog":
        return fav is False
    if kind == "home_dog":
        return fav is False and side == "home"
    if kind == "road_fav":
        return fav is True and side == "away"
    if kind in ("over", "under", "draw"):
        return side == kind
    return False


def keeps(spec: dict, b: dict) -> bool:
    """Does this single bet pass the spec's per-bet rules?"""
    fair = float(b.get("fair") or 0.0)
    if spec.get("markets") and b.get("market") not in spec["markets"]:
        return False
    if not _kind_ok(spec.get("kind"), b):
        return False
    if spec.get("min_fair") is not None and fair < spec["min_fair"]:
        return False
    if spec.get("max_fair") is not None and fair >= spec["max_fair"]:
        return False
    if spec.get("min_edge_pp") is not None and float(b.get("edge_pp") or 0.0) < spec["min_edge_pp"]:
        return False
    dec = float(b.get("dec") or 0.0)
    if spec.get("min_dec") is not None and dec < spec["min_dec"]:
        return False
    if spec.get("max_dec") is not None and dec > spec["max_dec"]:
        return False
    if spec.get("min_ev_pct") is not None:
        need = spec["min_ev_pct"]
        if spec.get("longshot_fair") is not None and fair < spec["longshot_fair"]:
            need = spec.get("min_ev_pct_longshot", need)
        if float(b.get("ev_pct") or 0.0) < need:
            return False
    return True


def apply_strategy(spec: dict, bets: Iterable[dict]) -> List[dict]:
    """Per-bet rules, then one-per-game, then the daily cap."""
    kept = [b for b in bets if keeps(spec, b)]
    rank = spec.get("rank_by") or "ev_pct"
    if spec.get("one_per_game"):
        best: Dict[object, dict] = {}
        for b in kept:
            k = b.get("game_id")
            if k not in best or float(b.get(rank) or 0) > float(best[k].get(rank) or 0):
                best[k] = b
        kept = list(best.values())
    if spec.get("max_per_day"):
        by_day = defaultdict(list)
        for b in kept:
            by_day[b.get("day")].append(b)
        kept = []
        for day in sorted(by_day, key=lambda d: str(d)):
            kept.extend(sorted(by_day[day], key=lambda b: -float(b.get(rank) or 0))[: int(spec["max_per_day"])])
    return kept


def from_edge(e: dict) -> Optional[dict]:
    """Board edge row -> bet dict, or None when it lacks a price or fair value."""
    try:
        fair = float(e.get("fair_prob"))
        price = float(e.get("price"))
    except (TypeError, ValueError):
        return None
    if not (0.0 < fair < 1.0) or price == 0:
        return None
    dec = 1.0 + (price / 100.0 if price > 0 else 100.0 / abs(price))
    market = (e.get("market") or "h2h").lower()
    base = "spreads" if market.startswith("spreads") else "totals" if market.startswith("totals") else market
    side = (e.get("picked_side_key") or "").lower()
    label = (e.get("side_label") or "").lower()
    if base == "totals" or e.get("is_prop"):
        side = "over" if " over " in f" {label} " or label.startswith("over") else "under" if "under" in label else side
    is_fav = None
    if base == "h2h" and side in ("home", "away"):
        is_fav = fair > 0.5
    elif base == "spreads" and e.get("point") is not None:
        try:
            is_fav = float(e["point"]) < 0
        except (TypeError, ValueError):
            is_fav = None
    start = str(e.get("start_utc") or e.get("commence_time") or "")
    return {
        "game_id": e.get("event_id") or e.get("matchup"), "day": start[:10], "sport": e.get("_sport"),
        "market": base, "side": side, "fair": fair, "dec": dec, "implied": 1.0 / dec,
        "edge_pp": (fair - 1.0 / dec) * 100.0, "ev_pct": (fair * dec - 1.0) * 100.0, "is_fav": is_fav,
        "_edge": e,
    }


def filter_edges(spec: dict, edges: List[dict]) -> List[dict]:
    """Apply a spec to Board edge rows and return the rows that pass, in the
    order the Board gave them."""
    bets = [b for b in (from_edge(e) for e in edges) if b is not None]
    keep_ids = {id(b["_edge"]) for b in apply_strategy(spec, bets)}
    return [e for e in edges if id(e) in keep_ids]
