"""The Trial tab: a different rule in each sport and market, tried on paper beside the Handicapper.

It shows the scan ui.desk.desk_state already made and the rows that scan recorded.
Nothing here decides a pick or changes the Handicapper's card.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

import streamlit as st

from calc import desk as D
from calc import live as V
from calc import trial as T
from ui import crew as W
from ui.components import html
from ui.desk import CT, _american, _market, _start_label, desk_state, draw_in_play, esc, in_play_now, log_html, ruler_html


def today(rows: Optional[List[dict]], ledger: List[dict], now: datetime) -> List[dict]:
    """Trial picks as ledger rows: recorded for games starting today or later, plus what this scan takes.
    One a game, and a recorded pick stands even if the scan would now take another side."""
    from storage.agent_ledger import row_from_edge
    day, out = now.astimezone(CT).date(), {}
    for p in ledger:
        start = V._start(p)
        if p.get("trial") == T.KEY and start and (start.astimezone(CT).date() == day or start > now):
            out[str(p.get("event_id"))] = p
    for e in rows or []:
        t = e.get("trial_pick")
        if not t:
            continue
        p = dict(row_from_edge(e, now.isoformat()), trial=T.KEY, trial_rule=t.get("rule"), risk_units=1.0, status="open")
        start = V._start(p)
        if start and start > now:
            out.setdefault(str(p["event_id"]), p)
    return sorted(out.values(), key=lambda p: str(p.get("start_utc") or ""))


def on_day(picks: List[dict], now: datetime) -> List[dict]:
    """Those whose game starts today in Chicago: late at night the board already lists tomorrow's."""
    return [p for p in picks if V._start(p).astimezone(CT).date() == now.astimezone(CT).date()]


def upcoming(picks: List[dict], now: datetime) -> List[dict]:
    return [p for p in picks if (p.get("status") or "open") == "open" and V._start(p) > now]


def ticket_html(p: dict) -> str:
    am = _american(p.get("price_american"))
    where = f'{(p.get("sport") or "").upper()} {_market(p.get("market")).lower()}, {_start_label(p)}'
    return (f'<article class="ticket"><div class="tk-main"><div class="tk-lg">{esc(where)}</div>'
            f'<div class="tk-pick" role="heading" aria-level="3">{esc(p.get("selection"))}</div><div class="tk-gm">{esc(p.get("event_name"))}</div>'
            f'<div class="tk-facts"><span>Rule: <b>{esc(p.get("trial_rule") or "not noted")}</b></span></div></div>'
            f'<div class="tk-stub"><div class="tk-px">{float(p.get("price_decimal") or 0):.2f}</div>'
            f'<div class="tk-bk">{esc(p.get("book"))}{(" " + esc(am)) if am else ""}</div><div class="tk-st">1u on paper</div></div></article>')


def _rules_table_html() -> str:
    from calc import trial as T
    names = {"nfl": "NFL", "ncaaf": "College football", "nba": "NBA", "nhl": "NHL", "mlb": "MLB", "epl": "Premier League"}
    cell = lambda t: f'<td class="tb-note">{"Sits out" if t == "sits out" else esc(t[0].upper() + t[1:])}</td>'
    body = "".join(f'<tr><th scope="row">{esc(names.get(r["sport"], r["sport"]))}</th>{cell(r["h2h"])}{cell(r["spreads"])}{cell(r["totals"])}</tr>'
                   for r in T.table())
    return ('<section class="dtable"><div class="dh4" role="heading" aria-level="4">The rule in each sport and market</div>'
            '<table><thead><tr><th scope="col">Sport</th><th scope="col">Moneyline</th>'
            f'<th scope="col">Handicap</th><th scope="col">Total</th></tr></thead><tbody>{body}</tbody></table></section>')


def _trial_view(paper: List[dict], backtest: List[dict], key: str = "focus", everything: Optional[List[dict]] = None):
    """A version of the agent tested on new games only. `paper` is the agent's own record; `everything` also
    holds the rows a trial wrote for itself."""
    v = D.VARIANTS[key]
    own = bool(v.get("own"))
    start = datetime.strptime(v["since"], "%Y-%m-%d").strftime("%b %d, %Y").replace(" 0", " ")
    trial = D.variant_picks(everything if own and everything is not None else paper, key)
    whole = D.since(paper, v["since"])
    if own:
        from calc import trial as T
        bt = T.BACKTEST
        whole = [p for p in whole if (p.get("sport") or "").lower() in v["sports"]]
        html(f'<div class="hint"><strong>On trial: {esc(v["name"])}.</strong> Each sport and market gets the agent\'s rules loosened or '
             f'tightened a little, or is skipped. Tested month by month on two years of past games without seeing ahead, it made '
             f'{bt["net"]:+.1f}u on {bt["bets"]} one-unit bets ({bt["roi"]:+.1f}%), against {bt["agent_net"]:+.1f}u on {bt["agent_bets"]} '
             f'for the agent unchanged. That is no better, and both are within the {bt["luck"]:.0f}u that luck alone could produce. '
             f'It is here to be measured on new games from {esc(start)}: one unit a pick, recorded before the game, and the agent\'s own '
             f'card is not changed by it.</div>')
    else:
        html(f'<div class="hint"><strong>On trial: {esc(v["name"])}.</strong> Looking back over two years, most of the agent\'s profit came '
             f'from these sports. That was noticed after the fact, so it proves nothing yet. This page counts only games from {esc(start)} on, '
             f'and the agent itself still bets every sport.</div>')
    a, b = st.columns(2, gap="medium")
    with a:
        html(ruler_html(D.record(trial), "Trial version", f"its picks since {start}"))
    with b:
        html(ruler_html(D.record(whole), "The agent, same days", "the same six sports" if own else "every sport, for comparison"))
    rt, rw = D.record(trial), D.record(whole)
    if rt["n"] < D.MIN_SAMPLE:
        html(f'<p class="desk-note">Too early to compare: {rt["n"]} settled trial picks so far, and fewer than {D.MIN_SAMPLE} says nothing. '
             f'It earns a place only if it is still ahead of the full agent after a few hundred picks.</p>')
    elif rt["roi"] is not None and rw["roi"] is not None:
        html(f'<p class="desk-note">So far the trial version returns {rt["roi"]:+.1f}% on {rt["n"]} picks against {rw["roi"]:+.1f}% '
             f'on {rw["n"]} for the full agent. With these counts a gap of several points is still ordinary luck.</p>')
    if own:
        html(_rules_table_html())
    else:
        html(ruler_html(D.record(D.variant_picks(backtest, key, forward_only=False)), "What suggested it",
                        "the same sports in the backtest: hindsight, not evidence"))
    if trial:
        html(log_html(trial))


def render_trial(settings: dict):
    s = desk_state(settings)
    demo = st.query_params.get("demo") == "1"
    now = datetime.now(timezone.utc)
    ledger = [] if demo else s["ledger"]
    picks = today(s["data"].get("rows"), ledger, now)
    W.draw_ship("research", W.trial_crew(on_day(picks, now), bool(s["cands"])))
    if s["feed"]:
        html(f'<div class="hint err">{esc(s["feed"])}</div>')
    playing = [] if demo else in_play_now((), "trial")
    soon = upcoming(picks, now)
    done = [p for p in picks if (p.get("status") or "open") != "open"]
    said = [f"{len(soon)} still to start"] + ([f"{len(playing)} in play"] if playing else []) + ([f"{len(done)} finished today"] if done else [])
    html(f'<header class="desk-head"><div><div class="dh1" role="heading" aria-level="1">Trial picks<span class="dh-date">{esc(s["date_txt"])}</span></div>'
         f'<p class="desk-sub">{", ".join(said)}. One unit each, on paper only. The Handicapper\'s card is not changed by anything here.</p></div></header>')
    if playing:
        draw_in_play((), 0.0, "trial", picks=playing)
    if soon:
        html('<div class="tickets">' + "".join(ticket_html(p) for p in soon) + "</div>")
    elif not playing:
        html('<div class="desk-empty-card"><div class="dh3" role="heading" aria-level="3">No trial picks to come</div>'
             + ("<p>Nothing on this slate passes the rule for its sport and market.</p></div>" if s["cands"]
                else "<p>There are no prices to read right now, so the trial has not judged a slate.</p></div>" + "".join(m for m in s["data"].get("messages") or [] if "hint" in m and not (s["feed"] and "hint err" in m))))
    names = {v["name"]: k for k, v in reversed(list(D.VARIANTS.items()))}
    which = st.radio("Which trial's record", list(names), key="desk_trial_key", horizontal=True)
    _trial_view(s["paper"], s["backtest"], names.get(which) or T.KEY, s["everything"])
    html(W.panel_html("trial", W.load_results()))
