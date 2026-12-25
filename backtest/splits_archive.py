"""Read betting splits out of the Internet Archive's copies of VSiN's splits pages, and tie each
to a saved game using only copies made before that game started.

Pages come from tools/splits_archive_fetch.py. The game code on every row gives the date and league;
the road team is listed first. The page is DraftKings' splits unless its address asks for Circa.
"""
from __future__ import annotations

import datetime as dt
import html
import re
from typing import List, Optional

MARKET = {"spread": "spreads", "run line": "spreads", "puck line": "spreads", "goal": "spreads", "run": "spreads", "puck": "spreads", "total": "totals", "money": "h2h", "moneyline": "h2h"}
SPORT = {"NBA": "nba", "NFL": "nfl", "NHL": "nhl", "MLB": "mlb", "CFB": "ncaaf", "CBB": "ncaab"}
CODE = re.compile(r'(?:data-param2="|data-gamecode="|gameid=)(\d{8})([A-Z]+)(\d+)')
TEAM = re.compile(r'<a[^>]*href="/([a-z-]+)/teams/([^"]*)"[^>]*>([^<]+)</a>')


def _teams(row: str) -> List[str]:
    """Team names as shown; for colleges the full name from the link, as the page shows "Ohio ST"."""
    out = []
    for league, slug, shown in TEAM.findall(row):
        if league.startswith("college"):
            w = slug.strip("/").split("-")
            shown = " ".join("State" if x == "st" and i else x.capitalize() for i, x in enumerate(w))
        out.append(shown)
    return out


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _num(s: str) -> Optional[float]:
    s = _text(s).replace("−", "-")
    if s.lower().startswith(("pk", "even")):
        return 0.0 if s[0] in "pP" else 100.0
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def _pct(s: str) -> Optional[float]:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", _text(s))
    return float(m.group(1)) if m else None


def _game(code, teams, away, home, cols) -> Optional[dict]:
    d, lg, _ = code
    if lg not in SPORT or len(teams) != 2:
        return None
    mk = {}
    for i, name in enumerate(cols):
        if name not in MARKET or i + 2 >= len(away) or i + 2 >= len(home):
            continue
        m = MARKET[name]
        sides = ("over", "under") if m == "totals" else ("away", "home")
        got = {s: {"line": _num(c[i]), "handle": _pct(c[i + 1]), "bets": _pct(c[i + 2])} for s, c in zip(sides, (away, home))}
        if all(v is not None for x in got.values() for v in x.values()):
            mk[m] = got
    return {"sport": SPORT[lg], "day": f"{d[:4]}-{d[4:6]}-{d[6:]}", "code": "".join(code),
            "away": _text(teams[0]), "home": _text(teams[1]), "markets": mk}


def parse(page: str) -> List[dict]:
    page = re.sub(r"<(script|style|svg)\b.*?</\1>", "", page, flags=re.S)
    out, cols, road = [], [], None
    for row in re.split(r"<tr\b", page)[1:]:
        heads = [_text(re.sub(r'<span class="sp-short">.*?</span>', "", h, flags=re.S)).lower()
                 for h in re.findall(r"<th\b[^>]*>(.*?)</th>", row, flags=re.S)]
        if any(h.split(" s")[0] in MARKET or h in MARKET for h in heads):
            cols = [h if h in MARKET else h.split(" s")[0] for h in heads[1:]]
            road = None
            continue
        code, teams = CODE.search(row), _teams(row)
        cells = re.findall(r"<td\b[^>]*>(.*?)(?=<td\b|</tr>|$)", row, flags=re.S)
        if not code or not teams or not cols:
            continue
        code = code.groups()
        if len(teams) >= 2:                       # both teams in one row, split by a rule
            two = [re.split(r"<hr\b[^>]*>", re.split(r'<div class="collapse"', c)[0]) for c in cells[1:]]
            two = [c for c in two if len(c) >= 2]
            g = _game(code, teams[:2], [c[0] for c in two], [c[1] for c in two], cols)
        elif road and road[0] == code:            # the second of two rows
            g, road = _game(code, [road[1], teams[0]], road[2], cells[2:], cols), None
        else:
            road = (code, teams[0], cells[2:])
            continue
        if g and g["markets"]:
            out.append(g)
    return out


def last_before(captures, start: dt.datetime):
    """The latest (time, anything) copy made before `start`, or None."""
    got = [c for c in captures if c[0] < start]
    return max(got, key=lambda c: c[0]) if got else None
