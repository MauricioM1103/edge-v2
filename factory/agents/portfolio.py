"""Phase 5: which accepted picks make the slate."""
from __future__ import annotations

from factory.agents import agent


@agent("portfolio_optimizer", 5, "Portfolio Optimizer", "Ranks the accepted picks, best price against the sharp line first.",
       "the gate report", required=True)
def portfolio_optimizer(env, ctx) -> dict:
    ok = [i for i in env["items"] if i["decision"] == "accepted"]
    ok.sort(key=lambda i: -float(i.get("edge_estimate") or 0))
    return {"order": [i["pick_key"] for i in ok]}
