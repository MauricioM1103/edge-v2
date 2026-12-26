"""One row a game: the score and what was known at midnight before game day.

x_ features feed the expected margin, t_ the expected total, v_ how uncertain the score is. i_ marks an injury feature, so
the model can be run without them. Home minus away in x_; both teams added up in t_ and v_.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
from collections import defaultdict, deque

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (ROOT, os.path.join(ROOT, "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from backtest import blacksmith as B  # noqa: E402
from backtest.volatility import injuries as I  # noqa: E402

NFLVERSE = os.path.join(ROOT, ".odds_cache", "volatility", "nflverse")
SPORTS = ("nfl", "ncaaf", "nba", "nhl", "mlb")
FIRST = {"nfl": 2015}
RATES = {"nfl": (.10, .04), "ncaaf": (.16, .07), "nba": (.08, .03), "nhl": (.04, .015), "mlb": (.03, .01)}       # share of each surprise a rating moves by
HIGH = ("Denver", "Colorado Rockies", "Colorado Avalanche", "Utah", "Air Force", "Wyoming", "Colorado Buffaloes", "Colorado State", "New Mexico")
NFL = dict(ARI="Arizona Cardinals", ATL="Atlanta Falcons", BAL="Baltimore Ravens", BUF="Buffalo Bills", CAR="Carolina Panthers", CHI="Chicago Bears",
           CIN="Cincinnati Bengals", CLE="Cleveland Browns", DAL="Dallas Cowboys", DEN="Denver Broncos", DET="Detroit Lions", GB="Green Bay Packers",
           HOU="Houston Texans", IND="Indianapolis Colts", JAX="Jacksonville Jaguars", KC="Kansas City Chiefs", LA="Los Angeles Rams", LAC="Los Angeles Chargers",
           LV="Las Vegas Raiders", MIA="Miami Dolphins", MIN="Minnesota Vikings", NE="New England Patriots", NO="New Orleans Saints", NYG="New York Giants",
           NYJ="New York Jets", PHI="Philadelphia Eagles", PIT="Pittsburgh Steelers", SEA="Seattle Seahawks", SF="San Francisco 49ers", TB="Tampa Bay Buccaneers",
           TEN="Tennessee Titans", WAS="Washington Commanders", OAK="Las Vegas Raiders", SD="Los Angeles Chargers", STL="Los Angeles Rams")


def nfl_file():
    g = pd.read_csv(os.path.join(NFLVERSE, "games.csv"), low_memory=False)
    return g[g.season >= FIRST["nfl"]]


def finals(sport):
    """Regular season and playoffs only. Exhibitions, all-star games and postponed games listed as 0-0 are out."""
    if sport == "nfl":
        g = nfl_file().dropna(subset=["result"])
        return pd.DataFrame(dict(day=g.gameday, home=g.home_team.map(NFL), away=g.away_team.map(NFL), hs=g.home_score.astype(int), as_=g.away_score.astype(int),
                                 neutral=g.location.eq("Neutral")))
    from backtest import agent_walkforward as W
    import vol_fetch as F
    rows, real = [], None
    if sport in ("nba", "nhl"):                  # ESPN's own label says which games count; the preseason dates move from year to year
        real = {(day, B.canon(b["home"]), B.canon(b["away"])) for _, day, b in F.items("espn_" + sport)}
    counts = lambda d, h, a: (d, h, a) in real if real is not None and d >= "2021-10-01" else not B.preseason(sport, d)  # noqa: E731
    for g in W.finals(sport, dt.date(2021, 4, 1), dt.date(2026, 12, 24)):
        d = f"{g['date'][:4]}-{g['date'][4:6]}-{g['date'][6:]}"
        if g["hs"] + g["as"] > 0 and g["hs"] != g["as"] and counts(d, B.canon(g["home"]), B.canon(g["away"])):
            rows.append((d, B.canon(g["home"]), B.canon(g["away"]), g["hs"], g["as"]))
    if sport == "ncaaf":                         # days the score cache holds as empty after a failed download
        rows += [(d, B.canon(h), B.canon(a), hs, as_) for _, d, b in F.items("fill_ncaaf") for h, a, hs, as_ in b if hs != as_]
        rows = list({r[:3]: r for r in rows}.values())
    f = pd.DataFrame(rows, columns=["day", "home", "away", "hs", "as_"])
    n = pd.concat([f.home, f.away]).value_counts()
    real = set(n[n >= (15 if sport == "ncaaf" else 100)].index)
    return f[f.home.isin(real) & f.away.isin(real)].sort_values("day", kind="stable").reset_index(drop=True)


def features(f, sport, injury=None):
    """Adds the features to a table of day, home, away, hs, as_. Every game of a day is described before any of them is learned from."""
    f = f.sort_values("day", kind="stable").reset_index(drop=True)
    rates, avg, edge = RATES[sport], None, 0.0
    off, dfn = [[defaultdict(float) for _ in rates] for _ in range(2)]
    last, recent, played = {}, defaultdict(lambda: deque(maxlen=12)), defaultdict(int)
    start = float(f[["hs", "as_"]].iloc[:max(len(f) // 20, 1)].to_numpy().mean())        # only sets the scale before the first real predictions
    avg, out = start, []
    pairs = f.groupby(["day", "home", "away"]).day.transform("size").to_numpy() > 1
    neutral = f.neutral.to_numpy() if "neutral" in f else np.zeros(len(f), bool)
    names = sorted(injury.features(f.home.iloc[0], f.day.iloc[0])) if injury is not None else []
    for day, idx in f.groupby("day", sort=True).indices.items():
        o = dt.date.fromisoformat(day).toordinal()
        for i in idx:                                                       # a long break: ratings drift back to average
            for t in (f.home[i], f.away[i]):
                if t in last and o - last[t] > 60:
                    for r in (*off, *dfn):
                        r[t] *= .65
                    played[t], last[t] = 0, o - 10
        guess = []
        for i in idx:
            h, a = f.home[i], f.away[i]
            home = 0.0 if neutral[i] else edge
            g = [(avg + off[k][h] - dfn[k][a] + home / 2, avg + off[k][a] - dfn[k][h] - home / 2) for k in range(len(rates))]
            guess.append((i, h, a, g))
            rh, ra = (min(o - last[t], 14) if t in last else 14 for t in (h, a))
            bh, ba = (sum(o - z <= 7 for z in recent[t]) for t in (h, a))
            high = float(any(x in h for x in HIGH) and not any(x in a for x in HIGH))
            m, s = g[1][0] - g[1][1], g[1][0] + g[1][1]
            r = dict(x_fast=g[0][0] - g[0][1], x_slow=m, x_rest=np.clip(rh - ra, -4, 4), x_short=float(rh <= 1) - float(ra <= 1), x_busy=bh - ba, x_high=high,
                     t_fast=sum(g[0]), t_slow=s, t_short=float(rh <= 1) + float(ra <= 1), t_busy=bh + ba, t_high=high,
                     v_gap=abs(m), v_total=s, v_new=1 / (1 + min(played[h], played[a])), v_short=float(rh <= 1) + float(ra <= 1), v_long=float(rh >= 10) + float(ra >= 10), v_busy=bh + ba, v_high=high)
            if injury is not None:
                ih, ia = injury.features(h, day), injury.features(a, day)
                for n in names:
                    r["x_i_" + n], r["t_i_" + n], r["v_i_" + n] = ih[n] - ia[n], ih[n] + ia[n], ih[n] + ia[n]
            out.append((i, r))
        for i, h, a, g in guess:
            hs, as_ = f.hs[i], f.as_[i]
            for k, q in enumerate(rates):
                eh, ea = hs - g[k][0], as_ - g[k][1]
                off[k][h] += q * eh / 2; dfn[k][a] -= q * eh / 2; off[k][a] += q * ea / 2; dfn[k][h] -= q * ea / 2  # noqa: E702
            avg += .002 * ((hs + as_) / 2 - avg)
            if not neutral[i]:
                edge += .002 * ((hs - as_) - (g[1][0] - g[1][1]))
            for t in (h, a):
                last[t] = o
                recent[t].append(o)
                played[t] += 1
    x = pd.DataFrame([r for _, r in sorted(out, key=lambda z: z[0])], index=f.index)
    return pd.concat([f.assign(margin=f.hs - f.as_, total=f.hs + f.as_, double=pairs), x], axis=1)


class _Named:
    """An injury source that uses short team names."""

    def __init__(self, src, names):
        self.src, self.names = src, {}
        for k, v in names.items():
            if k not in ("OAK", "SD", "STL"):
                self.names[v] = k

    def features(self, team, day):
        return self.src.features(self.names.get(team, "?"), day)


def nfl_source(reports, games):
    """Teams that moved are filed under their new code in both tables."""
    moved = dict(OAK="LV", SD="LAC", STL="LA", LAR="LA")
    return _Named(I.Nfl(reports.assign(team=reports.team.replace(moved)), games.assign(home_team=games.home_team.replace(moved), away_team=games.away_team.replace(moved))), NFL)


def injury(sport, late=0):
    """The sport's injury source, or None. `late` adds days before a fact may be used (a check on the sources' dates)."""
    import vol_fetch as F
    push = lambda d: (dt.date.fromisoformat(d) + dt.timedelta(days=late)).isoformat()  # noqa: E731
    if sport == "nfl":
        r = pd.concat([pd.read_csv(os.path.join(NFLVERSE, f"injuries_{y}.csv")) for y in range(FIRST["nfl"], 2027)], ignore_index=True)
        return nfl_source(r, nfl_file())
    if sport == "mlb":
        return I.Mlb([dict(m, team=B.canon(m["team"] or ""), date=push(m["date"])) for _, _, b in F.items("mlb_il") for m in b if m["date"]])
    if sport in ("nba", "nhl"):
        rows = [(push(day), B.canon(t), I.minutes(who)) for _, day, b in F.items("espn_" + sport) for t, who in b["minutes"].items()]
        return I.Absent.box(rows) if sport == "nba" else I.Absent.box(rows, 12.0, 300)
    return None



def table(sport, injuries=True, late=0):
    return features(finals(sport), sport, injury(sport, late) if injuries else None)
