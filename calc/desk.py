"""Numbers behind the v3 Desk: the decision funnel and an honest track record.

Everything here is pure. A "pick" is a plain dict in one shape, whether it
came from the paper ledger (storage/agent_ledger.py) or from the walk-forward
backtest (backtest/agent_walkforward.py):

    day         "YYYY-MM-DD" (Central slate date)
    sport, market, label, matchup, book
    dec         decimal price taken
    units       units staked
    status      "win" | "loss" | "push" | "open"
    pl          profit or loss in units (0 while open)
    confidence  1-5
    form        the form verdict
    reads       {check name: verdict}
    logged_at   ISO time the pick was recorded ("" for backtest rows)

The luck range
--------------
`record()` answers "could this result be luck?" the conservative way: it asks
how far a bettor with NO edge would drift over the same bets at the same
prices and stakes. With no edge a bet at decimal price d wins 1/d of the time,
so its profit has mean 0 and variance units^2 * (d - 1). Summed over the bets
that gives a standard deviation; 90% of no-edge bettors finish inside
+/- 1.645 of it. A result inside that band is not evidence of skill yet.

Two limits, stated on the page as well: bets are treated as independent
(same-day bets are a little correlated, so the true band is slightly wider),
and the per-check tables describe what happened, they do not show a check
caused it.
"""
from __future__ import annotations

import glob
import json
import math
import os
from typing import Callable, Dict, Iterable, List, Optional

Z90 = 1.645
#: Below this many settled bets the page says "too early" whatever the result.
MIN_SAMPLE = 30

#: Funnel stages in the order the agent applies them (handicapper.assess steps,
#: then the one-per-game / eight-a-day cap).
STAGES = [("price", "Price band"), ("sharp", "Sharp line"), ("gap", "Price vs sharp"),
          ("money", "Money"), ("form", "Recent form"), ("checks", "Other checks"), ("cap", "One per game, 8 a day")]


# ------------------------------------------------------------------ funnel
def funnel(rows: Iterable[dict]) -> List[dict]:
    """How many candidates are still alive after each stage.

    `rows` are the per-candidate results the Board stores as e["capper"]:
    {"steps": [...], "passes": bool, "taken": bool}. A candidate stops at its
    first failed step; one that passes every step but is not `taken` stopped
    at the cap.
    """
    rows = list(rows)
    alive = len(rows)
    out = [{"key": "seen", "label": "Looked at", "left": alive, "cut": 0}]
    stops: Dict[str, int] = {}
    for r in rows:
        stop = stopped_at(r)
        if stop:
            stops[stop] = stops.get(stop, 0) + 1
    for key, label in STAGES:
        cut = stops.get(key, 0)
        alive -= cut
        out.append({"key": key, "label": label, "left": alive, "cut": cut})
    return out


def stopped_at(row: dict) -> Optional[str]:
    """The stage that stopped a candidate, or None when it made the card."""
    for s in row.get("steps") or []:
        if s.get("state") == "fail":
            return s.get("key")
    if not row.get("passes"):
        return "checks"
    return None if row.get("taken") else "cap"


# ------------------------------------------------------------------ record
def _settled(picks: Iterable[dict]) -> List[dict]:
    return [p for p in picks if p.get("status") in ("win", "loss", "push")]


def luck_sd(picks: Iterable[dict]) -> float:
    """Standard deviation of total profit for a no-edge bettor on these bets."""
    var = 0.0
    for p in picks:
        if p.get("status") not in ("win", "loss"):
            continue
        d, u = float(p.get("dec") or 0), float(p.get("units") or 0)
        if d > 1.0 and u > 0:
            var += u * u * (d - 1.0)
    return math.sqrt(var)


def record(picks: Iterable[dict]) -> dict:
    done = _settled(picks)
    wins = sum(1 for p in done if p["status"] == "win")
    losses = sum(1 for p in done if p["status"] == "loss")
    pushes = len(done) - wins - losses
    staked = sum(float(p.get("units") or 0) for p in done)
    net = sum(float(p.get("pl") or 0) for p in done)
    decided = [p for p in done if p["status"] != "push"]
    avg_dec = (sum(float(p.get("dec") or 0) for p in decided) / len(decided)) if decided else None
    sd = luck_sd(done)
    band = Z90 * sd
    n = wins + losses
    if n < MIN_SAMPLE:
        verdict = "too early"
    elif net > band:
        verdict = "ahead of luck"
    elif net < -band:
        verdict = "behind"
    else:
        verdict = "inside luck range"
    # At the current profit per bet, how many bets until the result would sit
    # outside the luck band? net grows with n, the band with sqrt(n).
    to_prove = None
    if n and net > 0 and sd > 0:
        per_bet, sd_bet = net / n, sd / math.sqrt(n)
        need = (Z90 * sd_bet / per_bet) ** 2
        to_prove = max(0, int(math.ceil(need)) - n)
    return {
        "n": len(done), "wins": wins, "losses": losses, "pushes": pushes, "open": sum(1 for p in picks if p.get("status") == "open"),
        "staked": staked, "net": net, "roi": (net / staked * 100.0) if staked else None,
        "win_pct": (wins / n * 100.0) if n else None,
        "breakeven_pct": (100.0 / avg_dec) if avg_dec else None, "avg_dec": avg_dec,
        "luck_sd": sd, "luck_band": band, "verdict": verdict, "bets_to_prove": to_prove,
    }


def equity(picks: Iterable[dict]) -> dict:
    """Running profit by day with the no-edge band, plus the worst drawdown."""
    done = sorted(_settled(picks), key=lambda p: (p.get("day") or "", p.get("logged_at") or ""))
    days: List[dict] = []
    total = var = peak = dd = 0.0
    n = 0
    for p in done:
        total += float(p.get("pl") or 0)
        n += 1
        if p["status"] != "push":
            d, u = float(p.get("dec") or 0), float(p.get("units") or 0)
            if d > 1.0:
                var += u * u * (d - 1.0)
        peak = max(peak, total)
        dd = max(dd, peak - total)
        band = Z90 * math.sqrt(var)
        if days and days[-1]["day"] == p.get("day"):
            days[-1].update(net=total, band=band, n=n)
        else:
            days.append({"day": p.get("day") or "", "net": total, "band": band, "n": n})
    return {"days": days, "max_drawdown": dd, "final": total}


def breakdown(picks: Iterable[dict], key: Callable[[dict], Optional[str]]) -> List[dict]:
    """Record per group, biggest sample first. Groups keyed None are left out."""
    groups: Dict[str, List[dict]] = {}
    for p in _settled(picks):
        k = key(p)
        if k is not None and k != "":
            groups.setdefault(str(k), []).append(p)
    rows = [dict(record(ps), group=k) for k, ps in groups.items()]
    return sorted(rows, key=lambda r: -r["n"])


def checks_table(picks: Iterable[dict]) -> List[dict]:
    """Per check and verdict: how the picks carrying it did. Descriptive only."""
    done = _settled(picks)
    out = []
    names: List[str] = []
    for p in done:
        for k in (p.get("reads") or {}):
            if k not in names:
                names.append(k)
    for name in names:
        for verdict in ("supports", "neutral", "contradicts"):
            ps = [p for p in done if (p.get("reads") or {}).get(name) == verdict]
            if ps:
                out.append(dict(record(ps), check=name, lean=verdict))
    return out


# ------------------------------------------------------------------ sources
def from_backtest(b: dict) -> dict:
    pl = float(b.get("pl_units") if b.get("pl_units") is not None else (b.get("pl") or 0))
    units = float(b.get("units") or 1.0)
    status = "win" if pl > 0 else "loss" if pl < 0 else "push"
    side = (b.get("side") or "").lower()
    pt = b.get("point")
    if b.get("market") == "totals":
        label = f"{side.title()} {pt:g}" if pt is not None else side.title()
    else:
        team = b.get("team") or (b.get("home_team") if side == "home" else b.get("away_team")) or side
        label = f"{team} {pt:+g}" if (b.get("market") == "spreads" and pt is not None) else str(team)
    return {
        "day": b.get("day") or "", "sport": (b.get("sport") or "").lower(), "market": b.get("market") or "",
        "label": label, "matchup": f"{b.get('away_team', '')} @ {b.get('home_team', '')}", "book": b.get("book") or "",
        "dec": float(b.get("dec") or 0), "units": units, "status": status, "pl": pl,
        "confidence": b.get("confidence"), "form": b.get("form"), "reads": b.get("reads") or {},
        "logged_at": "", "score": b.get("score"),
    }


def backtest_picks(folder: Optional[str] = None) -> List[dict]:
    """Every graded pick from the saved walk-forward runs, oldest first."""
    if folder is None:
        # The runs are written to the local cache, which is not in the repo.
        # tools/export_agent_backtest.py saves a slim copy under data/ so the
        # hosted app has the same record; a fresh local run wins when present.
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        folder = os.path.join(here, ".odds_cache", "wf_agent")
        if not glob.glob(os.path.join(folder, "*.json")):
            folder = os.path.join(here, "data", "agent_backtest")
    out: List[dict] = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        out.extend(from_backtest(b) for b in (data.get("bets") or []))
    return sorted(out, key=lambda p: p["day"])


#: Versions of the agent on trial beside the real one. Each is a narrower
#: slice of the agent's own picks, judged only on games played after `since`:
#: the day the idea was written down. Results from before that date are what
#: suggested the idea, so they cannot also be the evidence for it.
#:
#: "focus": in the two-year lab (tools/lab_sweep.py) the agent's profit sat in
#: NHL, NBA and college football (about +12% in both the first 18 months and
#: the last 6; 297 and 117 bets), while MLB, NFL and EPL added bets and little
#: else. Seen only after every period had been looked at: hindsight.
VARIANTS = {
    "focus": {"name": "NHL, NBA and college football only", "sports": ("nhl", "nba", "ncaaf"), "since": "2026-12-11"},
    # Its own rule in each sport and market (calc/trial.py). It takes some
    # prices the agent passes on, so it keeps its own rows in the paper record.
    "cells": {"name": "A rule for each sport and market", "sports": ("nfl", "ncaaf", "nba", "nhl", "mlb", "epl"),
              "since": "2026-12-17", "own": True},
}


def _own_record(key: str) -> bool:
    """A trial that makes picks the agent does not is recorded as its own rows, not sliced from the agent's."""
    return bool(VARIANTS[key].get("own"))


def variant_picks(picks: List[dict], key: str, forward_only: bool = True) -> List[dict]:
    """The picks a trial version would also have made. `forward_only` keeps
    games on or after the trial's start (use False for a backtest, which is
    hindsight by nature and labelled so). Because it is a slice of the
    agent's picks, a day on which the agent hit its eight-a-day cap can be
    one pick short of what the version alone would have taken."""
    v = VARIANTS[key]
    if _own_record(key):
        return [p for p in picks if p.get("trial") == key and (not forward_only or (p.get("day") or "") >= v["since"])]
    return [p for p in picks if not p.get("trial") and (p.get("sport") or "").lower() in v["sports"]
            and (not forward_only or (p.get("day") or "") >= v["since"])]


def agent_picks(picks: List[dict]) -> List[dict]:
    """The agent's own record: everything except rows written for a trial."""
    return [p for p in picks if not p.get("trial")]


def since(picks: List[dict], day: str) -> List[dict]:
    return [p for p in picks if (p.get("day") or "") >= day]


def from_ledger(p: dict) -> dict:
    """Paper-ledger row (storage/agent_ledger.py) -> pick."""
    from calc.odds import american_to_decimal
    from storage.picks import net_units_of
    status = (p.get("status") or "open").lower()
    if status not in ("win", "loss", "push"):
        status = "open"
    dec = p.get("price_decimal") or american_to_decimal(p.get("price_american")) or 0.0
    return {
        "day": p.get("pick_date") or str(p.get("start_utc") or p.get("created_at") or "")[:10],
        "sport": (p.get("sport") or "").lower(), "market": p.get("market") or "", "label": p.get("selection") or "",
        "matchup": p.get("event_name") or "", "book": p.get("book") or "", "dec": float(dec or 0),
        "units": float(p.get("risk_units") or 0), "status": status,
        "pl": net_units_of(p) if status in ("win", "loss") else 0.0,
        "confidence": p.get("confidence"), "form": p.get("form"), "reads": p.get("reads") or {},
        "logged_at": p.get("created_at") or "", "id": p.get("id"), "start_utc": p.get("start_utc"),
        "fair": p.get("projected_prob"), "note": p.get("capper_note"), "steps": p.get("steps") or [],
        "trial": p.get("trial") if (p.get("source") or "") == "handicapper-trial" else None, "rule": p.get("trial_rule"),
    }


def feed_note(problem: str, games: int, sharp: int, prices: int) -> str:
    """One plain line for a slate that may be thin for the wrong reason, or "".

    problem   what the odds feed reported (apis.odds.describe_fetch_problems)
    games     games on the slate
    sharp     how many of them carry a sharp line to judge prices against
    prices    prices the agent could actually look at

    A failed request for one sport used to look exactly like a quiet day:
    fewer games, no picks, nothing said."""
    parts = []
    if problem:
        parts.append(problem.strip())
    if games and not prices:
        if sharp:
            parts.append(f"No prices could be judged: {sharp} of {games} games have a sharp line, and none of their "
                         f"prices are in the agent's range yet. This is not a verdict on the slate.")
        else:
            parts.append(f"No prices could be judged: none of the {games} games has a sharp line yet, "
                         f"so this is not a verdict on the slate.")
    return " ".join(parts)
