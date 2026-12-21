"""Phase 2: what is known about each price, and how big the edge is."""
from __future__ import annotations

from factory.agents import agent


def entries(env: dict):
    """(game, key, odds entry) for every priced side in a signals envelope."""
    for g in env["items"]:
        for key, o in g["odds"].items():
            yield g, key, o


@agent("matchup_analyst", 2, "Historical Matchup Analyst", "Reads recent form, the money split and the other checks for each price.",
       "form, splits, rest, venue, head to head, ratings, weather, injuries")
def matchup_analyst(env, ctx) -> dict:
    from calc import filters, trial
    out = {}
    want = set(ctx.keys)
    for g, key, o in entries(env):
        if key not in want or ctx.sources is None:
            continue
        e = ctx.rows[o["row"]] if o["row"] < len(ctx.rows) else None
        b = filters.from_edge(e) if e is not None else None
        if b is None:
            continue
        sig, fm, reads = ctx.sources.facts(e, b, ctx.spec, trial.looks(b))
        out[key] = {"splits": sig, "form": fm, "reads": reads,
                    "status": "read" if ctx.sources.was_read(e) else "not read"}
    return {"context": out}


@agent("consensus_builder", 2, "Model Consensus Builder", "States the fair chance of each side and where it comes from.",
       "the sharp book's line with the margin removed", required=True)
def consensus_builder(env, ctx) -> dict:
    want = set(ctx.keys)
    return {"fair": {key: {"fair_prob": o["fair"], "fair_source": "sharp book, margin removed", "confidence": 1.0}
                     for g, key, o in entries(env) if key in want}}


@agent("inefficiency_detector", 2, "Market Inefficiency Detector", "Measures each price against the fair chance.",
       "the best price and the fair chance", required=True)
def inefficiency_detector(env, ctx) -> dict:
    want = set(ctx.keys)
    return {"edge": {key: {"edge_pct": (o["fair"] - 1.0 / o["dec"]) * 100.0, "ev_pct": (o["fair"] * o["dec"] - 1.0) * 100.0}
                     for g, key, o in entries(env) if key in want}}
