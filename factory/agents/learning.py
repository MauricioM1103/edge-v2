"""Phase 6: write it down so it can be judged later."""
from __future__ import annotations

from factory.agents import agent


@agent("rationale_writer", 6, "Rationale Writer", "Writes one plain line on why each slate pick was taken.", "the final slate")
def rationale_writer(env, ctx) -> dict:
    out = {}
    for p in env["items"]:
        flags = ", ".join(f.replace("_", " ") for f in p.get("risk_flags") or [])
        out[p["pick_key"]] = (f"{p['selection']} at {p['odds']:.2f}: the sharp line gives it {p['fair_prob'] * 100:.0f}%, "
                              f"{p['edge_estimate']:+.1f} pts against the price. Confidence {p['confidence_1_5']} of 5, "
                              f"{p['stake_units']:g}u." + (f" Watch: {flags}." if flags else ""))
    return {"rationale": out}


@agent("post_pick_tracker", 6, "Post-Pick Tracker", "Lists the slate picks to record and follow to the closing price.",
       "the final slate")
def post_pick_tracker(env, ctx) -> dict:
    return {"track": [p["pick_key"] for p in env["items"]]}
