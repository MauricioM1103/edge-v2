"""Example slate for the crew tabs (open the app with ?demo=1).

Made-up games run through the real agent (calc.handicapper.assess and cap),
so the layout can be looked at on a day with no games. Nothing here is
recorded, and the page says so in a banner.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List

from calc import filters as F
from calc import handicapper as H
from calc import trial as T


def _r(v, t):
    return {"verdict": v, "text": t}


_SUP = {"verdict": "supports"}
#: (sport, away, home, market, label, side key, point, price, fair, book, form, reads, splits)
_SLATE = [
    ("nhl", "Dallas Stars", "Colorado Avalanche", "totals", "Under 6.5", "", 6.5, -108, 0.545, "Bovada",
     dict(_SUP, text="the last five between them average 5.2 goals against a line of 6.5"),
     {"rest": _r("supports", "Colorado played last night; Dallas has had two days off"),
      "venue": _r("supports", "Colorado's last five at home average 5.4 total goals"),
      "h2h": _r("neutral", "one earlier meeting this season, 3-2"),
      "rated": _r("supports", "rated form makes this 5.7 goals"),
      "exchange": _r("neutral", "Betfair has the under at 54%, in line with Pinnacle"),
      "injuries": _r("neutral", "no first-line players listed out")},
     {"read": "sharp", "bets": 38.0, "handle": 61.0}),
    ("nba", "Orlando Magic", "Cleveland Cavaliers", "spreads", "Orlando Magic +5.5", "away", 5.5, -105, 0.512, "BetOnline.ag",
     dict(_SUP, text="Orlando has covered four of its last five; Cleveland one of five"),
     {"rest": _r("neutral", "both teams on one day of rest"),
      "venue": _r("supports", "Orlando's last five away: lost by 2.1 on average"),
      "rated": _r("neutral", "rated form makes Cleveland 5.1 better at home"),
      "injuries": _r("supports", "Cleveland lists a starting guard out")},
     None),
    ("nba", "Denver Nuggets", "Phoenix Suns", "h2h", "Denver Nuggets", "away", None, -122, 0.556, "Kalshi",
     dict(_SUP, text="Denver has won four of five, Phoenix two of five"),
     {"rest": _r("contradicts", "Denver is on the second night of a back-to-back"),
      "venue": _r("supports", "Denver's last five away: 4-1"),
      "h2h": _r("supports", "Denver won both earlier meetings")},
     {"read": None, "bets": 52.0, "handle": 55.0}),
    ("nhl", "Boston Bruins", "Florida Panthers", "h2h", "Florida Panthers", "home", None, -128, 0.57, "Bovada",
     {"verdict": "contradicts", "text": "Florida has lost four of five; Boston has won four of five"}, None, None),
    ("nba", "Miami Heat", "Boston Celtics", "h2h", "Boston Celtics", "home", None, -260, 0.73, "Bovada", None, None, None),
    ("nba", "Utah Jazz", "Oklahoma City Thunder", "h2h", "Utah Jazz", "away", None, 320, 0.25, "BetUS", None, None, None),
    ("nhl", "Seattle Kraken", "Vegas Golden Knights", "totals", "Over 5.5", "", 5.5, -118, 0.515, "LowVig.ag",
     dict(_SUP, text="the last five between them average 6.4 goals"), None, None),
    ("nba", "Chicago Bulls", "New York Knicks", "totals", "Over 224.5", "", 224.5, -110, 0.53, "Bovada",
     {"verdict": "neutral", "text": "the last five average 224.1 against a line of 224.5"}, None,
     {"read": "public", "bets": 71.0, "handle": 48.0}),
    ("nhl", "Dallas Stars", "Colorado Avalanche", "h2h", "Dallas Stars", "away", None, 102, 0.50, "BetOnline.ag",
     dict(_SUP, text="Dallas has won four of five"),
     {"rest": _r("supports", "Colorado played last night"), "venue": _r("neutral", "Dallas 3-2 in its last five away")}, None),
    ("nba", "Orlando Magic", "Cleveland Cavaliers", "totals", "Under 221.5", "", 221.5, -104, 0.505, "Bovada",
     dict(_SUP, text="the last five average 214.0 against a line of 221.5"),
     {"rest": _r("contradicts", "both teams rested, pace usually up"), "venue": _r("contradicts", "Cleveland's home games average 229"),
      "rated": _r("contradicts", "rated form makes this 226")}, None),
]


def demo_rows() -> List[dict]:
    now = datetime.now(timezone.utc)
    rows, passed, tried = [], [], []
    for i, (sport, away, home, market, label, side, point, price, fair, book, form, reads, splits) in enumerate(_SLATE):
        e = {"event_id": f"demo-{away}-{home}", "matchup": f"{away} @ {home}", "home_team": home, "away_team": away,
             "market": market, "side_label": label, "picked_side_key": side, "point": point, "price": price, "book": book,
             "fair_prob": fair, "_sport": sport, "status_state": "pre",
             "start_utc": (now + timedelta(hours=5 + i * 0.5)).isoformat()}
        b = F.from_edge(e)
        e["book_implied"] = b["implied"]
        e["edge"] = fair - b["implied"]
        a = H.assess(b, splits=splits, form=form, reads=reads)
        e["_demo_facts"] = (splits, form, reads)      # what the factory's example run reads for this row
        e["capper_note"], e["capper_short"] = a["note"], a["short"]
        e["capper"] = {k: a[k] for k in ("passes", "confidence", "reasons", "steps", "stopped_at", "checks_for",
                                          "checks_against", "reads", "read_lines", "form", "money")}
        e["capper"].update(units=0.0, taken=False, dec=b["dec"], fair=b["fair"], edge_pp=b["edge_pp"], market=b["market"], side=b["side"])
        if a["passes"]:
            passed.append(dict(b, _units=a["units"]))
        r = T.takes(b, (form or {}).get("verdict"), a["checks_for"] or 0, a["checks_against"] or 0)
        if r:
            tried.append(dict(b, _trial={"key": T.KEY, "rule": r["name"], "form": (form or {}).get("verdict"), "reads": a["reads"]}))
        rows.append(e)
    for b in H.cap(passed):
        b["_edge"]["agent_pick"] = True
        b["_edge"]["capper"].update(units=float(b["_units"]), taken=True)
    for b in T.one_per_game(tried):
        b["_edge"]["trial_pick"] = b["_trial"]
    return rows
