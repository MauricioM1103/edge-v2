"""The Kalshi sharp-money results at the top of the Backtest tab.

Draws data/kalshi_flow.json (written by tools/kflow_run.py) with command/sharp.html.
Reads no prices, spends no credits and changes no pick.
"""
from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from typing import Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "data", "kalshi_flow.json")
HOW = {
    1: "Back the side with most of the money.",
    2: "Back the side with a bigger share of money than of bets.",
    3: "Back the side whose average bet is larger.",
    4: "Back the side the biggest orders bought.",
    5: "Back the side whose price rose while most bets went the other way.",
    6: "Back the side that gained money in the last hour before the bet.",
    7: "Back the side behind the busiest five minutes.",
    8: "Back big orders whose price held for 15 minutes afterward.",
    9: "Bet against the side most small bets chose.",
    10: "Back the side a blend of all nine signals liked.",
}


def load(path: Optional[str] = None):
    try:
        with open(path or RESULTS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _day(ts: float) -> str:
    d = datetime.fromtimestamp(ts, timezone.utc)
    return f"{d:%B} {d.day}, {d.year}"


def _num(*v) -> bool:
    return all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)


def payload(d) -> Optional[dict]:
    """What the page draws, or None when the file is missing, old or cut short."""
    try:
        tests = []
        for t in d["tests"]:
            s = t["sealed"]
            lo, hi = s["range"]
            call = "unclear" if lo is None or lo <= 0 <= hi else "loss" if hi < 0 else "gain"
            tests.append({"k": t["test"], "name": t["name"], "how": HOW[t["test"]], "n": s["n"], "win": s["win"], "need": s["breakeven"],
                          "pays": s["pays"], "lo": lo, "hi": hi, "call": call})
        gap = [{k: g[k] for k in ("lo", "hi", "n", "win", "said", "need", "luck", "money", "bets")} for g in d["gap"] if g["n"]]
        if [t["k"] for t in tests] != list(range(1, 11)) or not gap:
            return None
        if not all(t["n"] and _num(t["win"], t["need"], t["pays"], *[v for v in (t["lo"], t["hi"]) if v is not None]) for t in tests):
            return None
        if not all(_num(*[v for k, v in g.items() if k != "luck"]) for g in gap):
            return None
        paid = sum(t["verdict"] == "Pays" for t in d["tests"])
        i = d["info"]
        title = (f"{paid} of 10 sharp-money rules made money" if paid else "No sharp-money rule proved it makes money" if any(t["pays"] > 0 for t in tests)
                 else "No sharp-money rule made money")
        return {"title": title, "unproven": sum(not t["qualified"] for t in d["tests"]), "most": max(t["n"] for t in tests),
                "games": i["sealed_games"], "tuned": i["games"] - i["sealed_games"], "since": _day(i["seal"]), "tests": tests, "gap": gap}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError, OSError):
        return None


def page_html(p: dict) -> str:
    """command/sharp.html as one self-contained document with the results inlined."""
    from ui.command import _js
    with open(os.path.join(ROOT, "command", "sharp.html"), encoding="utf-8") as f:
        page = f.read()
    return page.replace('<script src="flow.js"></script>', "<script>window.EMBED = true; window.FLOW = " + _js(p) + ";</script>")


def render(path: Optional[str] = None) -> None:
    p = payload(load(path))
    if p is None:
        from ui.components import html
        html('<div class="hint">No complete results for the Kalshi sharp-money backtest on this copy of the app.</div>')
        return
    import streamlit.components.v1 as components
    components.html(page_html(p), height=1240, scrolling=False)      # the page sets its own height once drawn
