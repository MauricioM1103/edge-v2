"""Phase 4's reviewers. Their words are recorded beside the gates; they decide nothing."""
from __future__ import annotations

from factory.agents import agent


@agent("risk_reviewer", 4, "Risk Reviewer", "Sums up the risk on each proposed pick in a line.", "the candidate picks")
def risk_reviewer(env, ctx) -> dict:
    out = {}
    for c in env["items"]:
        if not c.get("proposes"):
            continue
        n = len(c.get("risk_flags") or [])
        out[c["pick_key"]] = {"level": "caution" if n >= 2 else "ok",
                              "text": (f"{n} risk flags: " + ", ".join(f.replace("_", " ") for f in c["risk_flags"])) if n else "no risk flags"}
    return {"risk": out}


@agent("clv_predictor", 4, "CLV Predictor", "Forecasts whether the price taken will beat the closing price.",
       "how the sharp line has moved since it opened")
def clv_predictor(env, ctx) -> dict:
    out = {}
    for c in env["items"]:
        d = (c.get("movement") or {}).get("delta_pts")
        out[c["pick_key"]] = "unknown" if d is None else "better" if d >= 0.5 else "worse" if d <= -0.5 else "flat"
    return {"clv": out}


@agent("contradiction_checker", 4, "Contradiction Checker", "Looks for two proposed picks that bet against each other.",
       "the candidate picks")
def contradiction_checker(env, ctx) -> dict:
    seen, pairs = {}, []
    for c in env["items"]:
        if not c.get("proposes"):
            continue
        k = (c["game_id"], c.get("base_market") or c["market"])
        for other in seen.get(k, []):
            if other["side"] != c.get("side"):
                pairs.append([other["pick_key"], c["pick_key"]])
        seen.setdefault(k, []).append({"pick_key": c["pick_key"], "side": c.get("side")})
    return {"pairs": pairs}
