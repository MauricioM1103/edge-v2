"""The Blacksmith five-check method, swept over many settings and judged on games it was not chosen on.

    python tools/blacksmith_run.py build    # offers with their five checks (no results used in the checks)
    python tools/blacksmith_run.py sweep    # every variation, on games before SEALED only
    python tools/blacksmith_run.py open     # the shortlist on the sealed games, once

Design: docs/superpowers/specs/2026-12-24-blacksmith-walkforward-design.md

What a check may use: games dated before the bet's day, and prices known when the
bet is priced. select() never reads a result, so which bets a variation makes is
fixed before anything is graded; that is also what lets null_results() replay the
same bets on made-up results.
"""
from __future__ import annotations

import bisect
import csv
import datetime as dt
import glob
import math
import os
from typing import Dict, List, Optional

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, ".odds_cache", "blacksmith")
SEALED = "2026-03-01"
SOCCER_START = "2020-09-01"      # the 2019/20 season is history only
DAY_BETS = 8
LONG, SHORT = 25, 5
MEET_DAYS = 730
SHRINK = 8.0                     # a team's average is pulled toward the league's by this many games
US = ("nfl", "ncaaf", "nba", "nhl", "mlb")
MARGIN_SD = {"nfl": 13.5, "ncaaf": 16.0, "nba": 12.0, "nhl": 2.4, "mlb": 4.3}
TOTAL_SD = {"nfl": 13.5, "ncaaf": 16.5, "nba": 19.0, "nhl": 2.4, "mlb": 4.4}
DEFAULT = dict(need=3, value=None, lo=1.5, hi=3.5, side="any", market="all", scope="all",
               window=LONG, line="steady", fallback=True)


# ------------------------------------------------------------------ grading
def _half(market, side, point, dec, hs, as_):
    if market == "h2h":
        won = {"home": hs > as_, "away": as_ > hs, "draw": hs == as_}[side]
        if hs == as_ and side != "draw":
            return -1.0
        return dec - 1 if won else -1.0
    if market == "totals":
        d = (hs + as_ - point) * (1 if side == "over" else -1)
    else:
        d = (hs - as_ if side == "home" else as_ - hs) + point
    return dec - 1 if d > 1e-9 else -1.0 if d < -1e-9 else 0.0


def profit(market, side, point, dec, hs, as_) -> float:
    """Profit per unit staked. A quarter line is half on each neighbouring line."""
    if point is not None and abs(point * 4 % 2) == 1:
        return (_half(market, side, point - 0.25, dec, hs, as_) + _half(market, side, point + 0.25, dec, hs, as_)) / 2
    return _half(market, side, point, dec, hs, as_)


#: One club or team under two names in the sources (renamed, or spelled two ways).
SAME_TEAM = {
    "Oakland Athletics": "Athletics",
    "Utah Hockey Club": "Utah Mammoth",
    "Los Angeles Clippers": "LA Clippers",
    "Montréal Canadiens": "Montreal Canadiens",
    "St Louis Blues": "St. Louis Blues",
    "Appalachian State Mountaineers": "App State Mountaineers",
    "Arkansas Pine Bluff Golden Lions": "Arkansas-Pine Bluff Golden Lions",
    "Gardner-Webb Runnin Bulldogs": "Gardner-Webb Runnin' Bulldogs",
    "Grambling State Tigers": "Grambling Tigers",
    "Hawaii Rainbow Warriors": "Hawai'i Rainbow Warriors",
    "Houston Baptist Huskies": "Houston Christian Huskies",
    "LIU Sharks": "Long Island University Sharks",
    "Louisiana Ragin Cajuns": "Louisiana Ragin' Cajuns",
    "McNeese State Cowboys": "McNeese Cowboys",
    "Nicholls State Colonels": "Nicholls Colonels",
    "Sam Houston State Bearkats": "Sam Houston Bearkats",
    "San Jose State Spartans": "San José State Spartans",
    "Southeastern Louisiana Lions": "SE Louisiana Lions",
    "Southern Mississippi Golden Eagles": "Southern Miss Golden Eagles",
    "Southern University Jaguars": "Southern Jaguars",
    "Tarleton Texans": "Tarleton State Texans",
    "William and Mary Tribe": "William & Mary Tribe",
    "Youngstown St Penguins": "Youngstown State Penguins",
}
#: Rough preseason windows (month-day). ESPN's day files do not say which games are preseason.
PRESEASON = {"nhl": ("09-01", "10-06"), "nba": ("09-25", "10-19"), "mlb": ("02-15", "03-24"), "nfl": ("07-25", "09-02")}


def canon(team: str) -> str:
    return SAME_TEAM.get(team, team)


def preseason(sport: str, day: str) -> bool:
    lo, hi = PRESEASON.get(sport, ("99", "00"))
    return lo <= day[5:] <= hi


def gives_goals(point: float, likelier: bool) -> bool:
    """Is this side of a handicap the favourite? At a level line: the likelier winner."""
    return point < 0 or (point == 0 and likelier)


# ------------------------------------------------------------------ what was known before a day
def _phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


class History:
    """Finished games of one sport or league. Every question takes a day and only sees games before it."""

    def __init__(self):
        self.t: Dict[str, list] = {}         # team -> [(day, mine, theirs, at home, opponent)], by day
        self.all: list = []                  # (day, home score, away score)
        self._avg: Dict[str, tuple] = {}

    def add(self, day, home, away, hs, as_):
        bisect.insort(self.t.setdefault(home, []), (day, hs, as_, True, away))
        bisect.insort(self.t.setdefault(away, []), (day, as_, hs, False, home))
        bisect.insort(self.all, (day, hs, as_))

    def last(self, team, day, n):
        g = self.t.get(team, [])
        k = bisect.bisect_left(g, (day,))
        return g[max(0, k - n):k]

    def meets(self, a, b, day):
        lo = (dt.date.fromisoformat(day) - dt.timedelta(days=MEET_DAYS)).isoformat()
        return [g for g in self.last(a, day, 400) if g[4] == b and g[0] >= lo]

    def rest(self, team, day) -> Optional[int]:
        g = self.last(team, day, 1)
        return min(14, (dt.date.fromisoformat(day) - dt.date.fromisoformat(g[0][0])).days - 1) if g else None

    def wins(self, team, day, n=SHORT) -> Optional[int]:
        g = self.last(team, day, n)
        return sum(x[1] > x[2] for x in g) if len(g) >= 3 else None

    @staticmethod
    def _rate(games, market, side, point, mine: bool):
        """How often these games (from one team's view) would have won the bet; a push counts half."""
        s = 0.0
        for _, f, a, _, _ in games:
            if market == "h2h":
                w = (f == a) if side == "draw" else (f > a) if mine else (a > f)
                s += 1.0 if w else 0.0
            elif market == "totals":
                s += (profit(market, side, point, 2.0, f, a) + 1) / 2
            else:
                s += (profit(market, "home", point, 2.0, *((f, a) if mine else (a, f))) + 1) / 2
        return s / len(games)

    def hit_rate(self, market, side, point, home, away, day, n) -> Optional[float]:
        me, op = (away, home) if side == "away" else (home, away)
        a, b = self.last(me, day, n), self.last(op, day, n)
        need = 3 if n <= SHORT else 8
        if len(a) < min(need, 6) or len(b) < min(need, 6):
            return None
        return (self._rate(a, market, side, point, True) + self._rate(b, market, side, point, False)) / 2

    def meet_rate(self, market, side, point, home, away, day) -> Optional[float]:
        g = self.meets(away if side == "away" else home, home if side == "away" else away, day)
        return self._rate(g, market, side, point, True) if len(g) >= 2 else None

    def _league(self, day):
        if day not in self._avg:
            k = bisect.bisect_left(self.all, (day,))
            g = self.all[max(0, k - 600):k]
            self._avg[day] = (sum(x[1] for x in g) / len(g), sum(x[2] for x in g) / len(g)) if g else None
        return self._avg[day]

    def expected(self, home, away, day):
        """(home score, away score) from each team's last 25, pulled toward the league average."""
        lg = self._league(day)
        h, a = self.last(home, day, LONG), self.last(away, day, LONG)
        if lg is None or len(h) < 5 or len(a) < 5:
            return None
        m = (lg[0] + lg[1]) / 2

        def avg(g, i):
            return (sum(x[i] for x in g) + SHRINK * m) / (len(g) + SHRINK)
        return (max(0.05, avg(h, 1) * avg(a, 2) / m * lg[0] / m), max(0.05, avg(a, 1) * avg(h, 2) / m * lg[1] / m))

    def estimate(self, sport, market, side, point, dec, home, away, day) -> Optional[float]:
        """Our own chance of this bet. With pushes possible: the chance that gives the same expected return."""
        e = self.expected(home, away, day)
        if e is None:
            return None
        eh, ea = e
        if sport in US:
            if market == "totals":
                p = _phi((eh + ea - point) / TOTAL_SD[sport])
                return p if side == "over" else 1 - p
            m = (eh - ea) * (1 if side == "home" else -1) + (point or 0.0)
            return _phi(m / MARGIN_SD[sport])
        ph = [math.exp(-eh) * eh ** k / math.factorial(k) for k in range(13)]
        pa = [math.exp(-ea) * ea ** k / math.factorial(k) for k in range(13)]
        tot = sum(ph) * sum(pa)
        ev = sum(ph[i] * pa[j] * profit(market, side, point, dec, i, j) for i in range(13) for j in range(13)) / tot
        return (1 + ev) / dec


# ------------------------------------------------------------------ the offers
class Table:
    COLS = ("dec", "pl", "fair", "est", "h2h", "rate25", "rate5", "move")

    def __init__(self, rows: List[dict]):
        f = lambda k: np.array([np.nan if r[k] is None else r[k] for r in rows], dtype=float)  # noqa: E731
        for k in self.COLS:
            setattr(self, k, f(k))
        self.game = np.array([r["game"] for r in rows])
        self.sport = np.array([r["sport"] for r in rows])
        self.market = np.array([r["market"] for r in rows])
        self.side = np.array([r["side"] for r in rows])
        self.day = np.array([r["day"] for r in rows], dtype="U10")
        #: hour of kickoff for soccer, whose closing prices are only known then; the US prices of a day come together
        self.slot = np.array([r.get("slot", 24.0) for r in rows], dtype=float)
        for k in ("fav", "crowd_ok", "rest_ok"):
            setattr(self, k, np.array([bool(r[k]) for r in rows]))

    def __len__(self):
        return len(self.dec)

    def where(self, mask) -> "Table":
        t = object.__new__(Table)
        for k, v in self.__dict__.items():
            setattr(t, k, v[mask])
        return t


def _crowd_ok(market, side, fav, hot) -> bool:
    """The stand-in for betting splits: the public likes favourites, overs and hot underdogs."""
    return side == "under" if market == "totals" else not fav and not hot


def _rest_ok(market, side, rh, ra, sport) -> bool:
    if rh is None or ra is None:
        return False
    if market == "totals":
        tired = min(rh, ra) <= (0 if sport in US else 2)
        return tired if side == "under" else not tired
    if side == "draw":
        return rh == ra
    mine, theirs = (rh, ra) if side == "home" else (ra, rh)
    return mine > theirs or (mine == theirs and side == "home")


def describe(H: History, r: dict, home: str, away: str) -> dict:
    """Add the five checks' raw numbers to an offer."""
    q = (r["market"], r["side"], r["point"], home, away, r["day"])
    wh, wa = H.wins(home, r["day"]), H.wins(away, r["day"])
    hot = False
    if r["side"] in ("home", "away") and not r["fav"] and wh is not None and wa is not None:
        hot = (wh - wa if r["side"] == "home" else wa - wh) >= 2
    r.update(h2h=H.meet_rate(*q), rate25=H.hit_rate(*q, LONG), rate5=H.hit_rate(*q, SHORT),
             est=H.estimate(r["sport"], r["market"], r["side"], r["point"], r["dec"], home, away, r["day"]),
             crowd_ok=_crowd_ok(r["market"], r["side"], r["fav"], hot),
             rest_ok=_rest_ok(r["market"], r["side"], H.rest(home, r["day"]), H.rest(away, r["day"]), r["sport"]))
    return r


def _num(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _fair(prices):
    if any(p is None or p <= 1 for p in prices):
        return None
    inv = [1 / p for p in prices]
    return [x / sum(inv) for x in inv]


def soccer_rows(folder: Optional[str] = None) -> List[dict]:
    """bet365's closing price, the average closing price as the fair one, and the move from the
    first saved average price to the closing one. All of it was known at kick-off."""
    out = []
    by: Dict[str, list] = {}
    for f in sorted(glob.glob(os.path.join(folder or os.path.join(DIR, "csv"), "*.csv"))):
        lg = os.path.basename(f).split("_")[0]
        for x in csv.DictReader(open(f, encoding="utf-8-sig", errors="replace")):
            if not x.get("HomeTeam") or _num(x.get("FTHG")) is None:
                continue
            p = x["Date"].split("/")
            x["_day"] = f"{p[2] if len(p[2]) == 4 else '20' + p[2]}-{p[1]}-{p[0]}"
            by.setdefault(lg, []).append(x)
    for lg, games in by.items():
        games.sort(key=lambda x: x["_day"])
        H = History()
        # second tiers share teams with the first, so records are kept per league; a promoted team starts short
        for x in games:
            H.add(x["_day"], x["HomeTeam"], x["AwayTeam"], int(float(x["FTHG"])), int(float(x["FTAG"])))
        for x in games:
            if x["_day"] < SOCCER_START:
                continue
            hs, as_ = int(float(x["FTHG"])), int(float(x["FTAG"]))
            hour = (x.get("Time") or "12:00").split(":")
            slot = int(hour[0]) + int(hour[1]) / 60
            one = _fair([_num(x.get("AvgC" + k)) for k in "HDA"])
            line, line0 = _num(x.get("AHCh")), _num(x.get("AHh"))
            sets = [("h2h", (("home", None, "B365CH", "H"), ("draw", None, "B365CD", "D"), ("away", None, "B365CA", "A")), True),
                    ("totals", (("over", 2.5, "B365C>2.5", ">2.5"), ("under", 2.5, "B365C<2.5", "<2.5")), True)]
            if line is not None:
                sets.append(("spreads", (("home", line, "B365CAHH", "AHH"), ("away", -line, "B365CAHA", "AHA")), line == line0))
            for market, legs, same in sets:
                now = _fair([_num(x.get("AvgC" + k[3])) for k in legs])
                then = _fair([_num(x.get("Avg" + k[3])) for k in legs])
                decs = [_num(x.get(k[2])) for k in legs]
                if now is None or any(d is None or d <= 1 for d in decs):
                    continue
                if not 0.99 <= sum(1 / d for d in decs) <= 1.2 or any(not 0.75 <= d * p <= 1.25 for d, p in zip(decs, now)):
                    continue              # a mistyped price
                for i, (side, pt, _c, _s) in enumerate(legs):
                    r = dict(game=f"{lg}|{x['_day']}|{x['HomeTeam']}", sport="soccer", market=market, side=side, point=pt,
                             day=x["_day"], dec=decs[i], pl=profit(market, side, pt, decs[i], hs, as_), fair=now[i],
                             slot=slot,
                             fav=(gives_goals(pt, one is not None and one[0 if side == "home" else 2] >= max(one[0], one[2]))
                                  if market == "spreads" else side in ("home", "away") and now[i] == max(now[0], now[-1])),
                             move=(now[i] - then[i]) * 100 if then and same else None)
                    out.append(describe(H, r, x["HomeTeam"], x["AwayTeam"]))
    return out


def us_rows() -> List[dict]:
    from backtest import agent_walkforward as W
    from backtest import lab as L
    raw = [r for n in ("win_2023", "two_years") for r in L.load(n) if r["sport"] in US]
    out = []
    for sp in US:
        mine = [r for r in raw if r["sport"] == sp]
        H = History()
        lo = dt.date.fromisoformat(min(r["day"] for r in mine)) - dt.timedelta(days=MEET_DAYS)
        for g in W.finals(sp, lo, dt.date(2026, 12, 20)):
            d = f"{g['date'][:4]}-{g['date'][4:6]}-{g['date'][6:]}"
            if not (g["hs"] == 0 and g["as"] == 0) and not preseason(sp, d):
                H.add(d, canon(g["home"]), canon(g["away"]), g["hs"], g["as"])
        # exact names only: a loose match can hand a team another team's record
        names = {n: canon(n) for n in {r[k] for r in mine for k in ("home_team", "away_team")} if canon(n) in H.t}
        for r in mine:
            if r["home_team"] not in names or r["away_team"] not in names:
                continue
            mp, mv = r.get("move_pt"), r.get("move_pp")
            out.append(describe(H, dict(
                game=r["game_id"], sport=sp, market=r["market"], side=r["side"], point=r.get("point"), day=r["day"],
                dec=r["dec"], pl=r["pl"], fair=r["fair"], fav=r["market"] != "totals" and bool(r["is_fav"]),
                move=mp * 10 if mp else mv), names[r["home_team"]], names[r["away_team"]]))
    return out


# ------------------------------------------------------------------ one variation
def checks(T: Table, v: dict) -> np.ndarray:
    be = 1.0 / T.dec
    with np.errstate(invalid="ignore"):
        meet = T.h2h > be
        if v["fallback"]:
            meet = np.where(np.isnan(T.h2h), T.est > be, meet)
        trend = (T.rate25 if v["window"] == LONG else T.rate5) > be
        line = {"steady": T.move >= -0.25, "toward": T.move >= 1.0, "away": T.move <= -1.0}[v["line"]]
    return meet.astype(int) + trend + line + T.crowd_ok + T.rest_ok


def order(T: Table, c: np.ndarray) -> np.ndarray:
    """Within a day: earlier kickoffs first (soccer), then more checks, then the bigger gap between our
    chance and the price's. Offers of one game share a kickoff, so its best bet still comes first."""
    val = np.nan_to_num(T.est - 1.0 / T.dec, nan=-9.0)
    return np.lexsort((T.side, T.game, -val, -c, T.slot, T.day))


def mask(T: Table, v: dict, c: np.ndarray) -> np.ndarray:
    m = (c >= v["need"]) & (T.dec >= v["lo"]) & (T.dec <= v["hi"])
    if v["value"] is not None:
        with np.errstate(invalid="ignore"):
            m &= T.est - 1.0 / T.dec >= v["value"]
    if v["side"] == "dog":
        m &= (T.market != "totals") & ~T.fav
    elif v["side"] == "fav":
        m &= T.fav
    if v["market"] != "all":
        m &= (T.market == "totals") == (v["market"] == "totals")
    s = v["scope"]
    if s == "us":
        m &= T.sport != "soccer"
    elif s != "all":
        m &= T.sport == s
    return m


def limit(T: Table, idx: np.ndarray) -> np.ndarray:
    """One bet a game and DAY_BETS a day from offers already in order()."""
    if not len(idx):
        return idx
    _, first = np.unique(T.game[idx], return_index=True)
    idx = idx[np.sort(first)]
    _, start, inv = np.unique(T.day[idx], return_index=True, return_inverse=True)
    return idx[np.arange(len(idx)) - start[inv] < DAY_BETS]


def select(T: Table, v: dict):
    """(rows to bet, checks passed). Never looks at a result."""
    c = checks(T, v)
    o = order(T, c)
    idx = limit(T, o[mask(T, v, c)[o]])
    return idx, c[idx]


def stakes(c: np.ndarray, how: str) -> np.ndarray:
    return np.ones(len(c)) if how == "flat" else np.clip(c - 2, 1, 3).astype(float)


def variations() -> List[dict]:
    import itertools
    out = []
    for w, fb, line, need, val, (lo, hi), side, mk, sc in itertools.product(
            (LONG, SHORT), (True, False), ("steady", "toward", "away"), (2, 3, 4, 5), (None, 0.0, 0.02, 0.05),
            ((1.5, 2.05), (1.5, 3.5), (2.05, 3.5), (1.5, 6.0)), ("any", "dog", "fav"), ("all", "sides", "totals"),
            ("all", "us", "soccer") + US):
        if mk == "totals" and side != "any":
            continue                    # a total has no favourite
        if line != "steady" and sc in US + ("us",):
            continue                    # the saved US prices rarely show a move, so this is a four-check test there
        out.append(dict(window=w, fallback=fb, line=line, need=need, value=val, lo=lo, hi=hi, side=side, market=mk, scope=sc))
    return out


# ------------------------------------------------------------------ judging
def week(days: np.ndarray) -> np.ndarray:
    return (days.astype("datetime64[D]").astype(int) + 3) // 7


def in_scope(T: Table, scope: str) -> np.ndarray:
    return np.ones(len(T), bool) if scope == "all" else T.sport != "soccer" if scope == "us" else T.sport == scope


def week_list(T: Table, scope: str) -> np.ndarray:
    """Every week a scope is charged for, quiet ones included. One US sport is charged for all US weeks;
    the US list skips the months of 2024 for which no prices were saved."""
    if scope in US + ("us",):
        return np.unique(week(T.day[T.sport != "soccer"]))
    w = week(T.day)
    return np.arange(w.min(), w.max() + 1)


def null_results(T: Table, sims: int, seed: int = 7) -> np.ndarray:
    """Made-up results: in each game and market one side wins, with the market's own chances."""
    rng = np.random.default_rng(seed)
    _, g = np.unique(np.char.add(np.char.add(T.game.astype(str), "|"), T.market.astype(str)), return_inverse=True)
    o = np.argsort(g, kind="stable")
    cs = np.cumsum(T.fair[o])
    start = np.r_[True, g[o][1:] != g[o][:-1]]
    base = np.maximum.accumulate(np.where(start, np.r_[0.0, cs[:-1]], 0.0))
    lo = np.empty(len(T))
    lo[o] = np.r_[0.0, cs[:-1]] - base
    u = rng.random((g.max() + 1, sims), dtype=np.float32)[g]
    won = (u >= lo[:, None]) & (u < (lo + T.fair)[:, None])
    return np.where(won, (T.dec - 1)[:, None], -1.0).astype(np.float32)


def week_range(net_by_week: np.ndarray, boot: int = 4000, seed: int = 7):
    """90% range of the average week, from resampling whole weeks."""
    rng = np.random.default_rng(seed)
    m = net_by_week[rng.integers(0, len(net_by_week), (boot, len(net_by_week)))].mean(1)
    return float(np.percentile(m, 5)), float(np.percentile(m, 95))


def walk_choice(net: np.ndarray, n: np.ndarray, first: int, min_past: int, weeks: Optional[np.ndarray] = None) -> List[int]:
    """For each month from `first`: the variation with the best past profit (per week when `weeks` is given)
    among those with `min_past` past bets; -1 while none has."""
    past, cnt = np.cumsum(net, 1), np.cumsum(n, 1)
    w = np.cumsum(weeks, 1) if weeks is not None else np.ones_like(past)
    out = []
    for m in range(first, net.shape[1]):
        s = np.where(cnt[:, m - 1] >= min_past, past[:, m - 1] / np.maximum(w[:, m - 1], 1), -np.inf)
        out.append(int(np.argmax(s)) if np.isfinite(s).any() else -1)
    return out
