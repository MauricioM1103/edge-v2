"""Every saved price as one row a bet, joined to its game.

Columns: src, sport, day, home, away, kind (ml, spread, total), side, point, dec (what a winning unit returns, fees
included), fair (chance without the bookmaker's cut), plus stat, sign and line from normal().

    nfl close   the last sportsbook line for every NFL game since 2023 (nflverse). A forecast test: nobody can be sure of
                getting the very last price
    us          saved US sportsbook prices taken on game day, so nothing used to judge them came later than the price
    kalshi      spread and winner quotes five minutes before the start, buying at the asking price plus the fee
"""
from __future__ import annotations

import json
import os
from collections import defaultdict

import numpy as np
import pandas as pd

from backtest import blacksmith as B
from backtest.volatility import games as G
from backtest.volatility.implied import Q, Phi

import vol_fetch as F  # tools/ is put on the path by games

LAB = os.path.join(G.ROOT, ".odds_cache", "lab")
SAME_DAY_H = 11.0             # hours before the start: a price older than this may be from before midnight, when the features were not yet known
FRESH, WIDE = 600, .05        # a quote older than ten minutes, or with a wider gap, is not a price


def normal(b):
    """(stat, sign, line): the bet wins when sign * (stat - line) > 0. Margins are home minus away."""
    side, pt = b.side.to_numpy(), b.point.to_numpy(float)
    up = np.isin(side, ("home", "over"))
    line = np.where(b.kind == "ml", 0.0, np.where(b.kind == "total", pt, np.where(side == "home", -pt, pt)))
    return np.where(b.kind == "total", "total", "margin"), np.where(up, 1, -1), line + 0.0


def settle(sign, line, stat, dec):
    x = sign * (stat - line)
    return np.where(x > 0, dec - 1, np.where(x < 0, -1.0, 0.0))


def fair_pair(d1, d2):
    """Chances with the cut taken out evenly on the bell-curve scale, which treats long shots better than plain division."""
    a, b = 1 / np.asarray(d1, float), 1 / np.asarray(d2, float)
    c = (Q(np.clip(a, 1e-4, 1 - 1e-4)) + Q(np.clip(b, 1e-4, 1 - 1e-4))) / 2
    return Phi(Q(np.clip(a, 1e-4, 1 - 1e-4)) - c)


def american(x):
    x = np.asarray(x, float)
    return np.where(x > 0, 1 + x / 100, 1 + 100 / np.abs(x))


def nfl_close():
    g = G.nfl_file()
    g = g[(g.gameday >= "2023-08-01") & g.result.notna() & g.home_moneyline.notna()]
    out = []
    for kind, a, b, ca, cb, pt in (("ml", "home", "away", "home_moneyline", "away_moneyline", None), ("spread", "home", "away", "home_spread_odds", "away_spread_odds", "spread_line"),
                                   ("total", "over", "under", "over_odds", "under_odds", "total_line")):
        da, db = american(g[ca]), american(g[cb])
        p = fair_pair(da, db)
        x = g[pt].to_numpy(float) if pt else np.full(len(g), np.nan)
        for side, dec, f, point in ((a, da, p, -x if kind == "spread" else x), (b, db, 1 - p, x)):
            out.append(pd.DataFrame(dict(src="nfl close", sport="nfl", day=g.gameday.to_numpy(), home=g.home_team.map(G.NFL).to_numpy(), away=g.away_team.map(G.NFL).to_numpy(),
                                         kind=kind, side=side, point=point, dec=dec, fair=f)))
    return pd.concat(out, ignore_index=True)


def us():
    """One price a bet: the latest saved on game day."""
    rows = []
    for name in ("win_2023", "two_years"):
        d = json.load(open(os.path.join(LAB, name + ".json"), encoding="utf-8"))
        rows += [r for r in (d if isinstance(d, list) else d.get("rows") or d.get("data")) if r["sport"] in G.SPORTS and r["lead_h"] <= SAME_DAY_H and r["fair"]]
    b = pd.DataFrame(rows)
    b = b.sort_values("lead_h").drop_duplicates(["game_id", "market", "side"])
    k = dict(h2h="ml", spreads="spread", totals="total")
    return pd.DataFrame(dict(src="us", sport=b.sport, day=b.day, home=b.home_team.map(B.canon), away=b.away_team.map(B.canon), kind=b.market.map(k), side=b.side, point=b.point.astype(float),
                             dec=b.dec.astype(float), fair=b.fair.astype(float))).reset_index(drop=True)


def learn(events, finals):
    """{code: team} from [(day, away code, home code, home won)]. A code is the team that played the same days, at the same
    venue, with the same results. Exhibitions are not in `finals`, so 60% is enough, but it must be well clear of the next team."""
    plays = defaultdict(set)
    for d, h, a, m in finals[["day", "home", "away", "margin"]].itertuples(index=False):
        plays[d, True, m > 0].add(h)
        plays[d, False, m < 0].add(a)
    seen, n = defaultdict(lambda: defaultdict(int)), defaultdict(int)
    for d, a, h, won in events:
        for code, home, w in ((h, True, won), (a, False, not won)):
            n[code] += 1
            for t in plays.get((d, home, w), ()):
                seen[code][t] += 1
    out = {}
    for code, c in seen.items():
        (t, k), *rest = sorted(c.items(), key=lambda x: -x[1])
        if k >= 5 and k >= .6 * n[code] and (not rest or rest[0][1] <= .75 * k):
            out[code] = t
    return out


def kalshi_odds(ask, rate):
    return 1 / (ask + rate * ask * (1 - ask))


def last_quote(quotes, start):
    """(bid, ask) five minutes before the start, if fresh and tight."""
    q = [x for x in quotes if x[0] <= start - 300]
    if not q or q[-1][1] is None or q[-1][2] is None:
        return None
    t, bid, ask = q[-1][:3]
    return (bid, ask) if start - t <= FRESH and 0 < ask - bid <= WIDE else None


def codes(tail, sides):
    """(away code, home code) from a Kalshi event name: the away team is written first."""
    a, b = sides
    return (a, b) if tail.endswith(a + b) else (b, a) if tail.endswith(b + a) else (None, None)


def kalshi(sport, finals):
    """(bets, how many games were dropped and why). finals: day, home, away, margin."""
    ladders = [(k, d, b) for k, d, b in F.items("lines_" + sport)]
    ev = []
    for tail, day, b in ladders:
        a, h = codes(tail, list(b["winner"]))
        if h:
            ev.append((tail, day, a, h, b))
    name, last = learn(results(sport), finals), F.winners()
    real = set(map(tuple, finals[["day", "home", "away"]].to_numpy()))
    out, lost = [], defaultdict(int)
    for tail, day, a, h, b in ev:
        key = (day, name.get(h), name.get(a))
        if key not in real:
            lost["no matching game"] += 1
            continue
        rate, n = .07, 0                                        # the half fee was for baseball winners only
        base = dict(src="kalshi", sport=sport, day=day, home=key[1], away=key[2])
        for m in b["lines"]:
            q = last_quote(m["quotes"], b["start"])
            if q is None:
                continue
            n += 1
            mid, home = sum(q) / 2, m["side"] == h
            me, other = ("home", "away") if home else ("away", "home")
            out += [dict(base, kind="spread", side=me, point=-m["line"], dec=kalshi_odds(q[1], rate), fair=mid),
                    dict(base, kind="spread", side=other, point=m["line"], dec=kalshi_odds(1 - q[0], rate), fair=1 - mid)]
        w = last.get(tail + sport, (0, 0, {}))[2]
        p = w[h] / (w[h] + w[a]) if len(w) == 2 else np.nan
        for side, x in (("home", p), ("away", 1 - p)) if p == p else ():          # the winner's last traded price, if recent: the market's opinion, never bought
            out.append(dict(base, kind="ml", side=side, point=np.nan, dec=np.nan, fair=x))
        lost["no usable spread" if n == 0 else "used"] += 1
    return pd.DataFrame(out), dict(lost)


def results(sport):
    """Every settled Kalshi winner market: (day, away code, home code, home won)."""
    import sqlite3
    db = sqlite3.connect(f"file:{F.K.PATH}?mode=ro", uri=True)
    ev = defaultdict(dict)
    for tk, start, value in db.execute("select ticker, start, value from market where league=?", (sport,)):
        _, tail, code = tk.split("-", 2)
        ev[tail][code] = (start, value)
    out = []
    for tail, s in ev.items():
        if len(s) == 2:
            a, h = codes(tail, list(s))
            if h and {s[a][1], s[h][1]} == {0.0, 1.0}:
                out.append((F.ny_day(s[h][0]), a, h, s[h][1] == 1.0))
    return out


def close(sport, finals):
    """{(day, home, away): Kalshi's chance for the home team five minutes before the start}, since April 2025."""
    name, out = learn(results(sport), finals), {}
    for key, (lg, start, win, ev) in F.winners().items():
        if lg == sport and len(win) == 2:
            a, h = codes(key[:-len(sport)], list(win))
            if h in name and a in name:
                out[F.ny_day(start), name[h], name[a]] = win[h] / (win[h] + win[a])
    return out
