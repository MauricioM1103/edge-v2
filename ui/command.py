"""The Command page: the station map as the app's landing page, with today's card projected on the Bridge.

The station itself is command/index.html (one canvas page). Here it is inlined into a single document,
handed the Desk's own card and record, and embedded. Nothing on it places a bet.
"""
from __future__ import annotations

import json
import os
from typing import List

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "command")


def _dec(p: dict) -> float:
    d = p.get("price_decimal")
    if d:
        return round(float(d), 2)
    a = p.get("price_american")
    if not a:
        return 0.0
    a = float(a)
    return round(1 + (a / 100 if a > 0 else 100 / -a), 2)


def desk_payload(card: List[dict], playing: List[dict], live: dict, at_risk: float, date_txt: str, unit_dollars: float) -> dict:
    """What the station draws: picks already in play, then the card, plus the paper record."""
    rows = []
    for p in playing or []:
        rows.append({"label": p.get("selection") or "", "sport": p.get("sport") or "", "game": p.get("event_name") or "", "book": p.get("book") or "",
                     "price": _dec(p), "units": round(float(p.get("risk_units") or 0), 2), "edge": 0.0, "status": "open", "in_play": True})
    for e in card or []:
        c = e.get("capper") or {}
        rows.append({"label": e.get("side_label") or "", "sport": e.get("_sport") or "", "game": e.get("matchup") or "", "book": e.get("book") or "",
                     "price": round(float(c.get("dec") or 0), 2), "units": round(float(c.get("units") or 0), 2),
                     "edge": round(float(c.get("edge_pp") or 0), 1), "status": "open", "in_play": False})
    live = live or {}
    return {"date": date_txt or "", "card": rows, "board": [], "unit": round(float(unit_dollars or 0), 2), "at_risk": round(float(at_risk or 0), 2),
            "record": {"w": int(live.get("wins") or 0), "l": int(live.get("losses") or 0),
                       "units": round(float(live.get("net") or 0), 2), "risked": round(float(live.get("staked") or 0), 2)}}


def _js(v) -> str:
    """JSON that is safe inside a <script> block: no text in it can close the tag."""
    return json.dumps(v, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def station_html(desk: dict) -> str:
    """command/index.html as one self-contained document, with the roster data and this card inlined."""
    with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f:
        page = f.read()
    with open(os.path.join(HERE, "data.js"), encoding="utf-8") as f:
        data = f.read().replace("</", "<\\/")
    page = page.replace('<script src="desk.js"></script>', "<script>window.EMBED = true; window.DESK = " + _js(desk) + ";</script>")
    return page.replace('<script src="data.js"></script>', "<script>" + data + "</script>")


def render_command(settings: dict):
    import streamlit as st
    import streamlit.components.v1 as components
    from ui.desk import desk_state
    s = desk_state(settings)
    if s.get("feed"):
        import html as _h
        from ui.components import html
        html(f'<div class="hint err">{_h.escape(s["feed"])}</div>')
    d = desk_payload(s["card"], s["playing"], s["live"], s["at_risk"], s["date_txt"], s["unit_dollars"])
    # The page sets its own height once it has drawn; this is the height until then.
    components.html(station_html(d), height=900 + 150 * ((len(d["card"]) + 2) // 3), scrolling=False)
    st.caption("The station crew are research briefs, not running programs. The full card, with the reasons for each pick, is on the Handicapper tab.")
