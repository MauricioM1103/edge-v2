"""v3 Desk: the Handicapper agent's card, its reasoning and its measured record.

The page draws three things from one scan (ui.pages.render_dashboard with
collect=True, which is the Board's own fetch and filter, so the two never
disagree):

  the card     what the agent takes today, each pick with its decision trail
  passed on    everything it looked at and turned down, grouped by the step
               that stopped it
  the record   every pick it has made, logged before the game with book and
               price (storage/agent_ledger.py), next to how far luck alone
               would drift over the same bets (calc/desk.py)

All markup is built here as strings and drawn with ui.components.html.
"""
from __future__ import annotations

import html as _h
from datetime import datetime, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

import streamlit as st

from calc import desk as D
from calc import live as V
from calc import reads as R
from storage import agent_ledger
from ui.components import html
from ui.motion import reel

CT = ZoneInfo("America/Chicago")
LIVE_EVERY = 30   # seconds between scoreboard reads while a ticket is in play
MARKET_NAME = {"h2h": "Moneyline", "spreads": "Spread", "totals": "Total", "btts": "Both teams score",
               "draw_no_bet": "Draw no bet"}
VERDICT_COPY = {
    "too early": ("early", "Too early to say", "Fewer than 30 settled picks. Any result this small is noise."),
    "inside luck range": ("luck", "Not proven", "A bettor with no edge lands here often. Keep recording."),
    "ahead of luck": ("ahead", "Ahead of luck", "Better than 95% of no-edge bettors on these same bets."),
    "behind": ("behind", "Behind", "Worse than luck alone explains. The rule needs another look."),
}


def esc(v) -> str:
    return _h.escape("" if v is None else str(v))


def _pts(x) -> str:
    x = round(float(x or 0), 1)
    return f"{x + 0.0:+.1f}"


def _u(x: float) -> str:
    return f"{x:+.2f}u".replace("+-", "-")


def _market(m: str) -> str:
    m = (m or "").lower()
    base = "spreads" if m.startswith("spreads") else "totals" if m.startswith("totals") else m
    name = MARKET_NAME.get(base) or m.replace("player_", "").replace("_", " ").title()
    if any(t in m for t in ("_h1", "1h")):
        name += " (1st half)"
    return name


def _start_label(e: dict) -> str:
    v = e.get("start_utc") or e.get("commence_time")
    try:
        d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        d = d.astimezone(CT)
        today = datetime.now(CT).date()
        day = "Today" if d.date() == today else d.strftime("%a %b ") + str(d.day)
        return f"{day} {d.hour % 12 or 12}:{d.strftime('%M %p')} CT"
    except (TypeError, ValueError, AttributeError):
        return ""


def _american(p) -> str:
    try:
        p = float(p)
        return f"{p:+.0f}"
    except (TypeError, ValueError):
        return ""


# ------------------------------------------------------------------ pieces
def trail_html(steps: List[dict], taken: Optional[bool] = None) -> str:
    """The decision trail: one node per step, joined by a line."""
    nodes = list(steps or [])
    if taken is not None:
        failed = any(s.get("state") == "fail" for s in nodes)
        nodes.append({"key": "cap", "label": "On the card", "state": "pass" if taken else ("skip" if failed else "fail"),
                      "detail": "one per game, eight a day" if taken else ("not reached" if failed else "another pick on this game, or the day was full")})
    cells = []
    for s in nodes:
        st_ = s.get("state") or "skip"
        mark = {"pass": "&#10003;", "fail": "&#10005;", "skip": ""}[st_]
        cells.append(
            f'<li class="tr-step tr-{st_}" title="{esc(s.get("detail"))}">'
            f'<span class="tr-node">{mark}</span>'
            f'<span class="tr-label">{esc(s.get("label"))}</span>'
            f'<span class="tr-detail">{esc(s.get("detail"))}</span></li>')
    return f'<ol class="trail">{"".join(cells)}</ol>'


def pips_html(conf) -> str:
    try:
        c = int(conf or 0)
    except (TypeError, ValueError):
        c = 0
    return ('<span class="pips" aria-label="confidence {0} of 5">'.format(c)
            + "".join(f'<i class="{"on" if i < c else ""}"></i>' for i in range(5)) + f'<b>{c}/5</b></span>')


def checks_html(c: dict) -> str:
    """Each extra check as a row: name, lean, the sentence behind it."""
    reads, lines = c.get("reads") or {}, c.get("read_lines") or {}
    rows = []
    for k in R.ORDER:
        v = reads.get(k)
        if v not in ("supports", "contradicts", "neutral"):
            continue
        lean = {"supports": "for", "contradicts": "against", "neutral": "no lean"}[v]
        rows.append(f'<li class="ck ck-{v}"><span class="ck-name">{esc(R.LABEL.get(k, k))}</span>'
                    f'<span class="ck-lean">{lean}</span><span class="ck-text">{esc(lines.get(k))}</span></li>')
    if not rows:
        return ""
    return f'<ul class="checks">{"".join(rows)}</ul>'


def _lg(e: dict) -> str:
    """League, market and start as one plain line: NHL total, Today 6:00 PM CT."""
    bits = [f'{(e.get("_sport") or "").upper()} {_market(e.get("market")).lower()}'.strip(), _start_label(e)]
    return ", ".join(b for b in bits if b)


def _stake(units: float, unit_dollars: float) -> str:
    return f'{units:g}u' + (f', ${units * unit_dollars:,.0f}' if unit_dollars > 0 else "")


def ticket_html(e: dict, unit_dollars: float, n: int) -> str:
    """A pick the agent took: paper, with the price and stake on a tear-off stub."""
    c = e.get("capper") or {}
    units = float(c.get("units") or 0)
    dec = float(c.get("dec") or 0)
    edge = float(c.get("edge_pp") or 0)
    edge_cls = "good" if edge > 0 else "dim"
    am = _american(e.get("price"))
    return (
        f'<article class="ticket">'
        f'<div class="tk-main"><div class="tk-lg">{esc(_lg(e))}</div>'
        f'<div class="tk-pick" role="heading" aria-level="3">{esc(e.get("side_label"))}</div>'
        f'<div class="tk-gm">{esc(e.get("matchup"))}</div>'
        f'<div class="tk-facts"><span>Sharp line <b>{float(c.get("fair") or 0) * 100:.0f}%</b></span>'
        f'<span>Price implies <b>{(100 / dec if dec else 0):.0f}%</b></span>'
        f'<span class="{edge_cls}">Gap <b>{_pts(edge)} pts</b></span>'
        f'<span>Checks <b>{int(c.get("checks_for") or 0)} for, {int(c.get("checks_against") or 0)} against</b></span></div></div>'
        f'<div class="tk-stub"><div class="tk-px">{dec:.2f}</div>'
        f'<div class="tk-bk">{esc(e.get("book"))}{(" " + esc(am)) if am else ""}</div>'
        f'<div class="tk-st">{esc(_stake(units, unit_dollars))}</div>{pips_html(c.get("confidence"))}</div>'
        f'<details class="tk-why"><summary>Why the agent took it</summary>'
        f'<p>{esc(e.get("capper_note"))}</p>{trail_html(c.get("steps"), taken=True)}{checks_html(c)}</details>'
        f'</article>')


STAND = {"winning": ("ahead", "Ahead"), "losing": ("behind", "Behind"), "tied": ("level", "Level"),
         "win": ("ahead", "Won"), "loss": ("behind", "Lost"), "push": ("level", "Push")}


def live_ticket_html(p: dict, s: dict, unit_dollars: float) -> str:
    """A logged pick whose game has started: the same paper ticket, with the game's clock and score on it."""
    from calc.odds import american_to_decimal
    dec = float(p.get("price_decimal") or american_to_decimal(p.get("price_american")) or 0)   # Board rows keep only the American price
    units = float(p.get("risk_units") or 0)
    cls, word = STAND.get(s.get("grade"), ("open", ""))
    lg = f'{(p.get("sport") or "").upper()} {_market(p.get("market")).lower()}'.strip()
    note = s.get("note") or ""
    word = f"{word}, {note}" if word and note else word or note.capitalize()
    stand = f'<em class="tk-stand">{esc(word)}</em>' if word else ""
    score = f'<span class="tk-score">{reel(s["score"])}</span>' if s.get("score") else ""
    return (
        f'<article class="ticket tk-live is-{cls} ph-{esc(s.get("phase") or "live")}">'
        f'<div class="tk-main"><div class="tk-lg">{esc(lg)}</div>'
        f'<div class="tk-pick" role="heading" aria-level="3">{esc(p.get("selection"))}</div>'
        f'<div class="tk-gm">{esc(p.get("event_name"))}</div>'
        f'<div class="tk-now"><i class="tk-lamp"></i><b>{esc(s.get("detail"))}</b>{score}{stand}</div></div>'
        f'<div class="tk-stub"><div class="tk-px">{dec:.2f}</div>'
        f'<div class="tk-bk">{esc(p.get("book"))}</div>'
        f'<div class="tk-st">{esc(_stake(units, unit_dollars))}</div></div>'
        f'</article>')


def _live_states(picks: List[dict]) -> List[tuple]:
    """Each in-play pick with how it stands now, from the scoreboard (cached for 20 seconds)."""
    from ui.pages import load_espn_scoreboard

    def find(p, date=None):
        try:
            evs = load_espn_scoreboard((p.get("sport") or "").lower(), date) or []
        except Exception:
            evs = []
        return next((x for x in evs if str(x.get("id")) == str(p.get("event_id"))), None)

    def stat(p, ev):
        """The player's number so far, for a prop whose game is on or over. One fetch per game per redraw."""
        if p.get("market_family") != "prop" or not ev or ev.get("status_state") not in ("in", "post"):
            return None
        from apis import espn_boxscore
        from storage.picks import _prop_player
        sport, eid = (p.get("sport") or "").lower(), str(p.get("event_id") or "")
        if (sport, eid) not in fetched:      # the box score cache never expires: drop the old copy first
            espn_boxscore.forget(sport, eid)
            fetched.add((sport, eid))
        try:
            return espn_boxscore.lookup_player_stat(sport, eid, _prop_player(p), (p.get("market") or "").lower())
        except Exception:
            return None

    out, fetched = [], set()
    for p in picks:
        ev = find(p)
        if ev is None:   # the undated scoreboard has moved on: ask for the day the game started
            start = V._start(p)
            ev = find(p, start.astimezone(CT).strftime("%Y%m%d")) if start else None
        out.append((p, V.state(p, ev, stat(p, ev))))
    if fetched:          # leave nothing mid-game behind for the grader to read as final
        from apis import espn_boxscore
        for sport, eid in fetched:
            espn_boxscore.forget(sport, eid)
    return out


def in_play_now(shown: tuple, source: str = "paper") -> List[dict]:
    """In-play picks from the Desk's paper record, or ("board") from the Board's own ledger."""
    try:
        if source == "board":
            from storage import picks as picks_store
            from storage import board_tickets
            rows = [p for p in picks_store.list_picks() if not p.get("legs")]   # a parlay is not one game
            have = {V.key(p.get("event_id"), p.get("market"), p.get("selection")) for p in rows}
            # tickets too small for the ledger, which the Board only remembers
            rows += [p for p in board_tickets.rows() if V.key(p.get("event_id"), p.get("market"), p.get("selection")) not in have]
        else:
            rows = [p for p in agent_ledger.list_picks() if not agent_ledger.is_trial(p)]
    except Exception:
        return []
    return V.in_play(rows, datetime.now(timezone.utc), shown=shown)


def live_block(ids: tuple, shown: tuple, unit_dollars: float, source: str = "paper") -> None:
    """Redrawn every LIVE_EVERY seconds on its own. It re-reads the ledger each
    time, and asks for a full redraw when the set of tickets has changed or a
    finished game is waiting to be graded (at most once in five minutes), so
    the page around it never trails it."""
    picks = in_play_now(shown, source)
    states = _live_states(picks)
    now_ts, asked = datetime.now(timezone.utc).timestamp(), f"_live_redraw_at_{source}"
    changed = tuple(p.get("id") for p in picks) != ids
    if changed or (any(s["phase"] == "final" for _, s in states) and now_ts - (st.session_state.get(asked) or 0.0) > 300):
        st.session_state[asked] = now_ts
        st.rerun()
    html(f'<div class="tk-livehead" role="heading" aria-level="3">In play <span>{len(picks)}</span></div>'
         '<div class="tickets tk-liveset">' + "".join(live_ticket_html(p, s, unit_dollars) for p, s in states) + "</div>")


def draw_in_play(shown: tuple, unit_dollars: float, source: str = "paper", picks: Optional[List[dict]] = None) -> int:
    """Draw the in-play tickets, if there are any, in their own refreshing block. Returns how many."""
    picks = in_play_now(shown, source) if picks is None else picks
    if picks:
        st.fragment(run_every=LIVE_EVERY)(live_block)(tuple(p.get("id") for p in picks), shown, unit_dollars, source)
    return len(picks)


def ruler_html(rec: dict, title: str, sub: str) -> str:
    """Result against the no-edge band: the page's one honest headline."""
    cls, word, line = VERDICT_COPY[rec["verdict"]]
    net, band = float(rec["net"]), float(rec["luck_band"])
    if rec["n"] == 0:
        return (f'<section class="proof proof-empty"><div class="pf-head"><span class="pf-title">{esc(title)}</span>'
                f'<span class="pf-sub">{esc(sub)}</span></div>'
                f'<p class="pf-none">No settled picks yet. Picks are recorded as the agent makes them and graded when games finish.'
                f'{(" " + str(rec["open"]) + " open.") if rec["open"] else ""}</p></section>')
    span = max(band * 1.5, abs(net) * 1.2, 1.0)
    pos = lambda x: max(0.0, min(100.0, 50.0 + x / span * 50.0))
    lo, hi, at = pos(-band), pos(band), pos(net)
    roi = f'{rec["roi"]:+.1f}%' if rec["roi"] is not None else "n/a"
    more = ""
    if rec["verdict"] in ("inside luck range", "too early") and rec["bets_to_prove"]:
        more = f' At this rate it would take about {rec["bets_to_prove"]:,} more picks to clear it.'
    return (
        f'<section class="proof proof-{cls}">'
        f'<div class="pf-head"><span class="pf-title">{esc(title)}</span><span class="pf-sub">{esc(sub)}</span>'
        f'<span class="pf-verdict">{word}</span></div>'
        f'<div class="pf-nums"><div><b>{rec["wins"]}-{rec["losses"]}{("-" + str(rec["pushes"])) if rec["pushes"] else ""}</b><span>record</span></div>'
        f'<div><b class="{"good" if net > 0 else "bad" if net < 0 else ""}">{_u(net)}</b><span>net units</span></div>'
        f'<div><b>{roi}</b><span>return on stakes</span></div>'
        f'<div><b>{(rec["win_pct"] or 0):.1f}%</b><span>wins &middot; needs {(rec["breakeven_pct"] or 0):.1f}%</span></div></div>'
        f'<div class="ruler" role="img" aria-label="Net {net:+.1f} units against a luck range of plus or minus {band:.1f} units">'
        f'<div class="rl-track"><div class="rl-band" style="left:{lo:.2f}%;width:{hi - lo:.2f}%"></div>'
        f'<div class="rl-zero"></div><div class="rl-mark" style="left:{at:.2f}%"><span>{_u(net)}</span></div></div>'
        f'<div class="rl-scale"><span style="left:{lo:.2f}%">-{band:.1f}u</span><span style="left:50%">0</span>'
        f'<span style="left:{hi:.2f}%">+{band:.1f}u</span></div></div>'
        f'<p class="pf-line">{line} The shaded span is where 9 in 10 bettors with no edge would finish on these same bets.{more}</p>'
        f'</section>')


def funnel_html(stages: List[dict]) -> str:
    top = max((s["left"] for s in stages), default=0) or 1
    rows = []
    for s in stages:
        w = s["left"] / top * 100.0
        cut = f'<span class="fn-cut">-{s["cut"]}</span>' if s["cut"] else '<span class="fn-cut"></span>'
        rows.append(f'<li><span class="fn-label">{esc(s["label"])}</span>'
                    f'<span class="fn-bar"><i style="width:{w:.1f}%"></i></span>'
                    f'<span class="fn-left">{s["left"]}</span>{cut}</li>')
    return f'<ol class="funnel">{"".join(rows)}</ol>'


def passed_html(rows: List[dict]) -> str:
    """Candidates the agent turned down, grouped by the stage that stopped them."""
    groups = {}
    for e in rows:
        groups.setdefault(D.stopped_at(e["capper"]) or "cap", []).append(e)
    labels = dict(D.STAGES)
    out = []
    for key, _label in D.STAGES:
        es = groups.get(key)
        if not es:
            continue
        items = []
        for e in sorted(es, key=lambda x: -float((x["capper"]).get("edge_pp") or 0))[:40]:
            c = e["capper"]
            why = next((s.get("detail") for s in c.get("steps") or [] if s.get("key") == key), None) \
                or (c.get("reasons") or ["another pick on this game, or the day was full"])[0]
            items.append(
                f'<li><div class="ps-pick"><span>{esc(_lg(e))}</span><b>{esc(e.get("side_label"))}</b>'
                f'<span>{esc(e.get("matchup"))}</span><span class="ps-why">{esc(why)}</span></div>'
                f'<div class="ps-odds"><b>{float(c.get("dec") or 0):.2f}</b>'
                f'<span>gap {_pts(c.get("edge_pp"))} pts</span></div></li>')
        extra = f'<li class="ps-more">and {len(es) - 40} more</li>' if len(es) > 40 else ""
        out.append(f'<section class="passed"><div class="dh4" role="heading" aria-level="4">Stopped at <b>{esc(labels[key])}</b><span>{len(es)}</span></div>'
                   f'<ul>{"".join(items)}{extra}</ul></section>')
    return "".join(out) or '<p class="desk-empty">Nothing was turned down: the agent had no candidates.</p>'


def equity_svg(eq: dict) -> str:
    days = eq["days"]
    if len(days) < 2:
        return '<p class="desk-empty">The curve appears once picks have settled on two or more days.</p>'
    W, Hh, L, Rr, T, B = 880, 260, 46, 14, 14, 26
    lo = min(min(d["net"] for d in days), -max(d["band"] for d in days))
    hi = max(max(d["net"] for d in days), max(d["band"] for d in days))
    pad = (hi - lo) * 0.06 or 1
    lo, hi = lo - pad, hi + pad
    x = lambda i: L + (W - L - Rr) * i / (len(days) - 1)
    y = lambda v: T + (Hh - T - B) * (hi - v) / (hi - lo)
    upper = " ".join(f"{x(i):.1f},{y(d['band']):.1f}" for i, d in enumerate(days))
    lower = " ".join(f"{x(i):.1f},{y(-d['band']):.1f}" for i, d in reversed(list(enumerate(days))))
    line = " ".join(f"{x(i):.1f},{y(d['net']):.1f}" for i, d in enumerate(days))
    ticks = []
    step = max(1.0, round((hi - lo) / 5 / 5) * 5 or 1)
    v = (int(lo // step) + 1) * step
    while v < hi:
        ticks.append(f'<line x1="{L}" x2="{W - Rr}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="eq-grid{" eq-zero" if abs(v) < 1e-9 else ""}"/>'
                     f'<text x="{L - 8}" y="{y(v) + 4:.1f}" class="eq-tick" text-anchor="end">{v:+.0f}u</text>')
        v += step
    last = days[-1]
    return (
        f'<svg class="equity" viewBox="0 0 {W} {Hh}" role="img" '
        f'aria-label="Running profit in units by day, ending at {last["net"]:+.1f} units, with the no-edge luck range shaded">'
        f'{"".join(ticks)}<polygon points="{upper} {lower}" class="eq-band"/>'
        f'<polyline points="{line}" class="eq-line"/>'
        f'<circle cx="{x(len(days) - 1):.1f}" cy="{y(last["net"]):.1f}" r="4" class="eq-dot"/>'
        f'<text x="{L}" y="{Hh - 6}" class="eq-tick">{esc(days[0]["day"])}</text>'
        f'<text x="{W - Rr}" y="{Hh - 6}" class="eq-tick" text-anchor="end">{esc(last["day"])}</text>'
        f'</svg><p class="eq-key"><i class="k-line"></i>Running profit<i class="k-band"></i>Where luck alone would be (9 in 10)</p>')


def table_html(title: str, rows: List[dict], first: str, name=lambda r: r["group"]) -> str:
    if not rows:
        return ""
    body = "".join(
        f'<tr><th scope="row">{esc(name(r))}</th><td>{r["wins"]}-{r["losses"]}{("-" + str(r["pushes"])) if r["pushes"] else ""}</td>'
        f'<td class="{"good" if r["net"] > 0 else "bad" if r["net"] < 0 else ""}">{_u(r["net"])}</td>'
        f'<td>{(format(round(r["roi"], 1) + 0.0, "+.1f") + "%") if r["roi"] is not None else ""}</td>'
        f'<td class="tb-note">{"small sample" if r["n"] < D.MIN_SAMPLE else esc(r["verdict"])}</td></tr>'
        for r in rows)
    return (f'<section class="dtable"><div class="dh4" role="heading" aria-level="4">{esc(title)}</div><table><thead><tr><th scope="col">{esc(first)}</th>'
            f'<th scope="col">Record</th><th scope="col">Net</th><th scope="col">Return</th><th scope="col">Read</th></tr></thead>'
            f'<tbody>{body}</tbody></table></section>')


def log_html(picks: List[dict], limit: int = 60) -> str:
    rows = sorted(picks, key=lambda p: (p.get("day") or "", p.get("logged_at") or ""), reverse=True)[:limit]
    if not rows:
        return ""
    def when(p):
        if not p.get("logged_at"):
            return "backtest"
        try:
            d = datetime.fromisoformat(p["logged_at"]).astimezone(CT)
            return f'{d.strftime("%b")} {d.day} {d.hour % 12 or 12}:{d.strftime("%M %p")}'
        except ValueError:
            return p["logged_at"][:16]
    body = "".join(
        f'<tr class="lg-{p["status"]}"><td>{esc(p.get("day"))}</td>'
        f'<th scope="row">{esc(p.get("label"))}<span>{esc((p.get("sport") or "").upper())} &middot; {esc(p.get("matchup"))}</span></th>'
        f'<td>{float(p.get("dec") or 0):.2f}</td><td>{esc(p.get("book"))}</td><td>{float(p.get("units") or 0):g}u</td>'
        f'<td>{esc(when(p))}</td><td class="lg-res">{esc(p["status"])}</td>'
        f'<td class="{"good" if p["pl"] > 0 else "bad" if p["pl"] < 0 else ""}">{_u(p["pl"]) if p["status"] != "open" else ""}</td></tr>'
        for p in rows)
    more = f'<p class="tb-more">Showing the latest {limit} of {len(picks)}.</p>' if len(picks) > limit else ""
    return (f'<section class="dtable dlog"><div class="dh4" role="heading" aria-level="4">Pick log</div><table><thead><tr><th scope="col">Day</th><th scope="col">Pick</th>'
            f'<th scope="col">Price</th><th scope="col">Book</th><th scope="col">Stake</th><th scope="col">Recorded</th>'
            f'<th scope="col">Result</th><th scope="col">Net</th></tr></thead><tbody>{body}</tbody></table>{more}</section>')


# ------------------------------------------------------------------ page
@st.cache_data(ttl=600, show_spinner=False)
def _backtest() -> List[dict]:
    return D.backtest_picks()


def _record_view(picks: List[dict], title: str, sub: str):
    rec = D.record(picks)
    html(ruler_html(rec, title, sub))
    if not rec["n"]:
        return
    eq = D.equity(picks)
    html(f'<section class="dcard"><div class="dh4" role="heading" aria-level="4">Running profit <span>worst drop from a high: {eq["max_drawdown"]:.1f}u '
         f'&middot; average price {rec["avg_dec"]:.2f}</span></div>{equity_svg(eq)}</section>')
    a, b = st.columns(2, gap="medium")
    with a:
        html(table_html("By sport", D.breakdown(picks, lambda p: (p.get("sport") or "").upper()), "Sport"))
        html(table_html("By confidence", sorted(D.breakdown(picks, lambda p: f'{p.get("confidence")}/5' if p.get("confidence") else None),
                                                key=lambda r: r["group"]), "Confidence"))
    with b:
        html(table_html("By market", D.breakdown(picks, lambda p: _market(p.get("market"))), "Market"))
        ct = D.checks_table(picks)
        lean = {"supports": "for", "contradicts": "against", "neutral": "no lean"}
        html(table_html("Which checks earn their keep", ct, "Check",
                        name=lambda r: f'{R.LABEL.get(r["check"], r["check"])}: {lean[r["lean"]]}'))
    html('<p class="desk-note">The tables describe what happened. A check that sits next to a good record did not necessarily cause it, '
         'and any row under 30 picks is too small to read. Bets are treated as independent; same-day bets are slightly linked, '
         'so the true luck range is a little wider than drawn.</p>')
    html(log_html(picks))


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


def desk_state(settings: dict) -> dict:
    """Read the slate, record the card and grade finished games: everything the Desk and the Command page both show."""
    from ui.pages import render_dashboard
    demo = st.query_params.get("demo") == "1"
    if demo:
        from ui.desk_demo import demo_rows
        rows = demo_rows()
        data = {"rows": rows, "date": datetime.now(CT).date(), "games": len({e["event_id"] for e in rows}), "messages": []}
        html('<div class="hint warn"><strong>Example slate.</strong> These games are made up to show the layout. '
             'They are run through the real agent but nothing here is recorded. Remove <code>?demo=1</code> from the address for the live Desk.</div>')
    else:
        st.session_state.pop("_factory_in", None)      # only a scan made in this run may feed the factory
        data = render_dashboard(settings, collect=True) or {}
        rows = data.get("rows") or []
    cands = [e for e in rows if e.get("capper")]
    card = sorted((e for e in cands if e["capper"].get("taken")), key=lambda e: str(e.get("start_utc") or e.get("commence_time") or ""))
    passed = [e for e in cands if not e["capper"].get("taken")]

    # Record the card (first sight only, pre-game only) and grade finished games.
    new = 0
    try:
        if not demo:
            new = agent_ledger.log_card(rows, push=False)
            added = new + agent_ledger.log_trial(rows, push=False)
            # The factory runs beside the card on the same rows and records its own slate as a trial.
            fin = st.session_state.get("_factory_in")
            if fin:
                try:   # on its own: a broken factory must not stop the card's record being sent or graded
                    from factory import shadow as _shadow
                    fac = _shadow.shadow(fin["edges"], fin["src"].freeze(), store=st.session_state.setdefault("_factory_store", {}))
                    st.session_state["_factory_last"] = fac
                    added += int(fac.get("new") or 0)
                except Exception as ex:
                    st.session_state["_factory_last"] = {"run": None, "compare": None, "new": 0, "config": None,
                                                         "error": f"The factory could not start ({type(ex).__name__})"}
            if added:
                agent_ledger.push()          # one save for all three, not seconds apart
        last = st.session_state.get("_desk_settled_at") or 0.0
        now_ts = datetime.now(timezone.utc).timestamp()
        if now_ts - last > 300:
            agent_ledger.settle()
            st.session_state["_desk_settled_at"] = now_ts
    except Exception as ex:  # the page still draws if the ledger cannot be written
        html(f'<div class="hint warn">The paper record could not be updated: {esc(ex)}</div>')
    try:
        ledger = agent_ledger.list_picks()
    except Exception:
        ledger = []
    everything = [D.from_ledger(p) for p in ledger]
    paper = D.agent_picks(everything)       # rows a trial version wrote for itself are not the agent's record
    backtest = _backtest()

    unit_dollars = float(settings.get("kalshi_cash") or 0) * float(settings.get("unit_pct") or 0.01)
    # Picks logged before the game stay on the card as tickets once it starts.
    shown = tuple((e.get("espn_event_id") or e.get("event_id"), e.get("market"), e.get("side_label")) for e in card)
    playing = [] if demo else V.in_play((p for p in ledger if not agent_ledger.is_trial(p)), datetime.now(timezone.utc), shown=shown)
    on_card = len(card) + len(playing)
    at_risk = sum(float(e["capper"].get("units") or 0) for e in card) + sum(float(p.get("risk_units") or 0) for p in playing)
    d = data.get("date")
    date_txt = (d.strftime("%A, %b ") + str(d.day)) if d else ""
    live = D.record(paper)
    feed = ""
    if not demo:
        try:
            from apis import odds as _odds
            feed = D.feed_note(_odds.describe_fetch_problems(), int(data.get("games") or 0), int(data.get("sharp") or 0), len(cands))
        except Exception:
            feed = ""
    return {"feed": feed, "data": data, "cands": cands, "card": card, "passed": passed, "new": new, "everything": everything, "paper": paper,
            "backtest": backtest, "unit_dollars": unit_dollars, "shown": shown, "playing": playing, "on_card": on_card,
            "at_risk": at_risk, "date_txt": date_txt, "live": live}


def render_desk(settings: dict):
    s = desk_state(settings)
    data, cands, card, passed, new, everything, paper = (s[k] for k in ("data", "cands", "card", "passed", "new", "everything", "paper"))
    backtest, unit_dollars, shown, playing, on_card = (s[k] for k in ("backtest", "unit_dollars", "shown", "playing", "on_card"))
    at_risk, live = s["at_risk"], s["live"]
    date_txt = s["date_txt"]
    won = float(live["net"])
    html(
        f'<header class="desk-head"><div>'
        f'<div class="dh1" role="heading" aria-level="1">{reel(on_card)} on the card<span class="dh-date">{esc(date_txt)}</span></div>'
        f'<p class="desk-sub">The agent looked at {len(cands)} prices across {int(data.get("games") or 0)} games, '
        f'took {len(card)} and passed on {len(passed)}.'
        f'{(" " + str(len(playing)) + " in play now.") if playing else ""}'
        f'{(" " + str(new) + " newly recorded.") if new else ""}</p></div>'
        f'<dl class="desk-stats">'
        f'<div><dt>paper record</dt><dd>{reel(str(live["wins"]) + "-" + str(live["losses"]) + (("-" + str(live["pushes"])) if live["pushes"] else ""))}</dd></div>'
        f'<div><dt>units won</dt><dd class="{"good" if won > 0 else "bad" if won < 0 else ""}">{reel(f"{won:+.2f}")}</dd></div>'
        f'<div><dt>units at risk today</dt><dd>{reel(f"{at_risk:g}")}</dd></div>'
        f'<div><dt>one unit</dt><dd>{reel(("$" + format(unit_dollars, ",.0f")) if unit_dollars > 0 else "not set")}</dd></div></dl></header>')
    if s["feed"] and (on_card or "hint err" not in "".join(data.get("messages") or [])):
        # With no picks showing, the empty card below repeats a feed error itself.
        html(f'<div class="hint err">{esc(s["feed"])}</div>')
    if on_card:
        money = f' &middot; ${at_risk * unit_dollars:,.2f}' if unit_dollars > 0 else ""
        html(f'<div class="slipbar" role="status"><span>On the card</span>'
             f'<b>{on_card} &middot; {at_risk:g}u{money}</b></div>')

    left, right = st.columns(2, gap="medium")
    with left:
        html(ruler_html(live, "Live paper record", "every pick, logged before the game"))
    with right:
        html(ruler_html(D.record(backtest), "Backtest", "walk-forward, Sep to Dec, two seasons"))
    try:
        from storage import remote as _remote
        _rs = _remote.describe_status(paper=True)
    except Exception:
        _rs = ""
    if _rs:
        html(f'<div class="hint{" err" if "PROBLEM" in _rs else ""}">{esc(_rs)}</div>')

    tab_card, tab_passed, tab_record = st.tabs([f"Today's card ({on_card})", f"Passed on ({len(passed)})", "Record"])
    with tab_card:
        if playing:
            # Its own fragment: the clock and score refresh without redrawing the page or re-reading odds.
            draw_in_play(shown, unit_dollars, picks=playing)
        if card:
            html('<div class="tickets">' + "".join(ticket_html(e, unit_dollars, i + 1) for i, e in enumerate(card)) + "</div>")
        elif not playing:
            all_msgs = [m for m in (data.get("messages") or []) if "hint" in m]
            errs = "".join(m for m in all_msgs if "hint err" in m)
            msgs = "".join(m for m in all_msgs if "hint err" not in m)
            if errs:
                html('<div class="desk-empty-card"><div class="dh3" role="heading" aria-level="3">No odds to read</div>'
                     '<p>The agent could not look at any prices, so this is not a no-pick day: it has not judged the slate at all.</p></div>' + errs)
            else:
              html('<div class="desk-empty-card"><div class="dh3" role="heading" aria-level="3">No picks right now</div>'
                 '<p>The agent only takes a price between 1.60 and 2.05 that the sharp line gives 46% or better, '
                 'within 1.5 points of the sharp price, with recent form behind it. Nothing on this slate passes all of that. '
                 'A day with no picks is the rule working, not a fault.</p></div>' + msgs)
        html(f'<section class="dcard"><div class="dh4" role="heading" aria-level="4">How today\'s slate was cut down <span>each row is what is left after that step</span></div>'
             f'{funnel_html(D.funnel(e["capper"] for e in cands))}</section>')
    with tab_passed:
        html(passed_html(passed))
    with tab_record:
        src = st.segmented_control("Record source", ["Live paper record", "Backtest", "On trial"], default="Live paper record",
                                   key="desk_record_src", label_visibility="collapsed") or "Live paper record"
        if src == "On trial":
            names = {v["name"]: k for k, v in reversed(list(D.VARIANTS.items()))}
            which = st.radio("Which trial", list(names), key="desk_trial_key", horizontal=True)
            _trial_view(paper, backtest, names.get(which) or "cells", everything)
        elif src == "Backtest":
            _record_view(backtest, "Backtest", "walk-forward on stored prices, not live picks")
        else:
            _record_view(paper, "Live paper record", "every pick, logged before the game")
