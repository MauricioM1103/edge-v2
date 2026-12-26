"""Injuries without the future.

Every fact has a `known_at`: the moment the public could have read it. A game's features use only facts known before
the cut, midnight New York time at the start of game day. Days are compared as New York days throughout.

    NFL   the weekly report's own time stamp; reports without one (2025 on) count from the last minute before game day
    MLB   injured-list moves, from the end of the day they were published. "Retroactive to" dates are never used
    NBA   regulars who missed the team's last game, from the end of that game's day
    NHL   the same, for skaters
"""
from __future__ import annotations

import bisect
import datetime as dt
import re
from collections import defaultdict
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd

NY = ZoneInfo("America/New_York")
ATTACK = {"QB", "RB", "FB", "HB", "WR", "TE", "T", "OT", "G", "OG", "C", "OL", "LT", "RT", "LG", "RG"}
KICKING = {"K", "P", "LS"}
LAST = 10                  # team games that decide who is a regular
REGULAR_MINUTES = 15.0


@lru_cache(maxsize=None)
def midnight(day: str) -> float:
    return dt.datetime.fromisoformat(day).replace(tzinfo=NY).timestamp()


def cut(day: str) -> float:
    """Only what is known before this moment may be used for a game on `day`."""
    return midnight(day)


def end_of(day: str) -> float:
    return midnight((dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()) - 60


def known_day_before(day: str) -> float:
    return midnight(day) - 60


class Mlb:
    """Players now on the injured list, pitchers and hitters."""

    def __init__(self, moves):
        self.by = defaultdict(list)
        for k, m in enumerate(moves):
            t = m["text"]
            on = " placed " in t or "transferred" in t
            if m["date"] and m["team"] and (on or re.search(r"activated|reinstated|returned", t)):
                self.by[m["team"]].append((end_of(m["date"][:10]), k, m["player"], on, bool(re.search(r"\b(RHP|LHP|SP|RP|P)\b", t))))
        for v in self.by.values():
            v.sort()

    def features(self, team, day):
        now, year = {}, midnight(day[:4] + "-01-01")
        for known, _, player, on, pitcher in self.by.get(team, ()):
            if known >= cut(day):
                break
            if known >= year:                                   # lists are cleared after each season
                now[player] = (on, pitcher)
        return dict(out_pitch=sum(on and p for on, p in now.values()), out_bat=sum(on and not p for on, p in now.values()))


class Nfl:
    """The game's own weekly report, and whether last game's starting quarterback is on it."""

    def __init__(self, reports: pd.DataFrame, games: pd.DataFrame):
        g = games.dropna(subset=["gameday"]).sort_values("gameday")
        self.game, self.starts = {}, defaultdict(list)
        for x in g.itertuples():
            for team, qb in ((x.home_team, x.home_qb_id), (x.away_team, x.away_qb_id)):
                self.game[x.season, x.week, team] = x.gameday
                if isinstance(qb, str):
                    self.starts[team].append((end_of(x.gameday), qb))
        self.by = defaultdict(list)
        stamp = pd.to_datetime(reports.date_modified, utc=True) if "date_modified" in reports else pd.Series(pd.NaT, index=reports.index)
        for x, s in zip(reports.itertuples(), stamp):
            day = self.game.get((x.season, x.week, x.team))
            if day and isinstance(x.report_status, str):
                self.by[x.team, day].append((known_day_before(day) if pd.isna(s) else s.timestamp(), x.gsis_id, x.position, x.report_status))

    def features(self, team, day):
        seen = [r for r in self.by.get((team, day), ()) if r[0] < cut(day)]
        qbs = [q for known, q in self.starts.get(team, ()) if known < cut(day)]
        out = [r for r in seen if r[3] in ("Out", "Doubtful")]
        return dict(qb_out=int(bool(qbs) and any(r[1] == qbs[-1] for r in out)),
                    out_attack=sum(r[2] in ATTACK for r in out), out_defence=sum(r[2] not in ATTACK and r[2] not in KICKING for r in out),
                    doubt=sum(r[3] == "Questionable" for r in seen))


class Absent:
    """How much the team was missing in its last game."""

    def __init__(self, rows):
        """rows: (day, team, amount missing that day)."""
        self.by = defaultdict(list)
        for day, team, x in sorted(rows):
            self.by[team].append((end_of(day), x))

    def features(self, team, day):
        v = self.by.get(team, ())
        k = bisect.bisect_left([known for known, _ in v], cut(day))
        return dict(missing=v[k - 1][1] if k else 0.0)

    @classmethod
    def box(cls, box, regular=REGULAR_MINUTES, whole=240):
        """box: (day, team, {player: minutes}). Missing: the usual minutes of regulars who did not play, as a share of the team's."""
        out, past = [], defaultdict(list)
        for day, team, m in sorted(box, key=lambda x: x[:2]):
            h, gone = past[team][-LAST:], 0.0
            for p in {p for g in h for p in g}:
                played = [g[p] for g in h if g.get(p, 0) > 0]
                if len(played) >= 5 and sum(played) / len(played) >= regular and not m.get(p, 0) > 0:
                    gone += sum(played) / len(played)
            out.append((day, team, gone / whole))
            past[team].append(m)
        return cls(out)


def minutes(who):
    """{player: minutes} from a saved box score. ESPN writes "COACH'S DECISION" beside everybody, so only a player listed as not
    playing for that reason counts as fit but unused, with a token amount."""
    return {p: m if m > 0 else (.5 if "COACH" in why.upper() else 0.0) for p, m, _, why in who}
