"""Tie the archived splits to the saved US offers, then take a first look at the crowd check.

    python tools/splits_archive_match.py        # no network, no Odds API credits (cached snapshots only)

Fixed before any result was seen:
  used       the last copy made before kickoff, at most 24 hours old
  public     a side with 60%+ of bets whose share of money is 10+ points lower (as in apis/splits.py)
  sharp      a side whose share of money is 10+ points above its share of bets
  tests      1 bet the side the public is not on; 2 bet the sharp side; 3 bet against 75%+ of bets;
             and how often the old stand-in (favourites and overs are public) names the side with most bets
These games were used in earlier tests, so nothing here can prove an edge. It can only rule ideas out
or mark them for a test on new games.
"""
from __future__ import annotations

import collections
import datetime as dt
import glob
import gzip
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import splits_archive as A  # noqa: E402

DIR = os.path.join(ROOT, ".odds_cache", "splits_archive")
MAX_AGE_H = 24
UTC, ET = dt.timezone.utc, ZoneInfo("America/New_York")


def captures():
    """(sport, day) -> [(time, game)] from every page on disk."""
    out, pages, empty = collections.defaultdict(list), 0, 0
    for f in sorted(glob.glob(os.path.join(DIR, "raw", "*.html.gz"))):
        t = dt.datetime.strptime(os.path.basename(f)[:14], "%Y%m%d%H%M%S").replace(tzinfo=UTC)
        page = gzip.decompress(open(f, "rb").read()).decode("utf-8", "replace")
        if "sp-source-circa" in page:
            continue
        games = A.parse(page)
        pages += 1
        empty += not games
        for g in games:
            out[g["sport"], g["day"]].append((t, g))
    print(f"{pages} pages read, {empty} listed no game we can use")
    return out


def kickoffs(rows):
    """game id -> kickoff, from the odds snapshots already on disk."""
    from backtest import agent_walkforward as W
    sports = [s for s in W.PLAN if s != "epl"]
    days = [dt.date.fromisoformat(r["day"]) for r in rows]
    plan = [x for x in W.snapshots(min(days) - dt.timedelta(days=2), max(days), sports, 1)
            if W._is_cached(W.espn.ODDS_API_SPORT_KEYS[x[0]], x[1])]
    games, spent, _ = W.fetch_games(plan, 0)
    assert spent == 0
    return {g["id"]: (g["_start"], W._ts(g["_snap"])) for g in games}


def match(rows, caps, starts):
    from apis import form
    from backtest.blacksmith import canon
    same = lambda a, b: canon(a) == canon(b) or form._same(a.replace("Trailblazers", "Trail Blazers"), b)  # noqa: E731
    hit, why = {}, collections.Counter()
    for gid, r in {r["game_id"]: r for r in rows}.items():
        if gid not in starts:
            why["no kickoff time"] += 1
            continue
        start = starts[gid][0]
        here = caps.get((r["sport"], start.astimezone(ET).date().isoformat()))
        if not here:
            why["no copy lists that day"] += 1
            continue
        mine = [(t, g) for t, g in here if same(g["home"], r["home_team"]) and same(g["away"], r["away_team"])]
        if not mine and r["sport"] != "mlb":
            # one team spelled another way: the other, matched exactly on its own side, plays once that day
            mine = [(t, g) for t, g in here if canon(g["home"]) == canon(r["home_team"]) or canon(g["away"]) == canon(r["away_team"])]
            if len({g["code"] for _, g in mine}) != 1:
                mine = []
        if not mine:
            why["team not on the copy"] += 1
            continue
        c = A.last_before(mine, start)
        if c is None:
            why["only copied after kickoff"] += 1
        elif (start - c[0]).total_seconds() > MAX_AGE_H * 3600:
            why["copy too old"] += 1
        else:
            hit[gid] = (c[0], c[1], start, starts[gid][1])
            why["matched"] += 1
    return hit, why


def joined(rows, hit):
    out = []
    for r in rows:
        if r["game_id"] not in hit:
            continue
        t, g, start, snap = hit[r["game_id"]]
        m = g["markets"].get(r["market"])
        if not m or r["side"] not in m:
            continue
        me = m[r["side"]]
        op = next(v for k, v in m.items() if k != r["side"])
        if me["bets"] + op["bets"] < 95 or me["handle"] + op["handle"] < 95:
            continue                              # an empty market shown as zeros
        out.append(dict(r, bets=me["bets"], handle=me["handle"], split_line=me["line"], copied=t.isoformat(),
                        hours_before=round((start - t).total_seconds() / 3600, 1), known_at_price=t <= snap))
    return out


def score(rows):
    """Flat one-unit bets. The range resamples whole days."""
    if not rows:
        return "no bets"
    days = collections.defaultdict(list)
    for r in rows:
        days[r["day"]].append(r["pl"])
    a = [np.array(v) for v in days.values()]
    rng = np.random.default_rng(7)
    sims = []
    for _ in range(2000):
        k = rng.integers(0, len(a), len(a))
        sims.append(sum(a[i].sum() for i in k) / sum(len(a[i]) for i in k) * 100)
    p = np.array([r["pl"] for r in rows])
    return f"{len(p)} bets on {len(a)} days, {p.sum():+.1f}u, return {p.mean() * 100:+.1f}% (range {np.percentile(sims, 5):+.1f}% to {np.percentile(sims, 95):+.1f}%)"


def main():
    from backtest import lab as L
    rows = [r for r in L.load("two_years") if r["sport"] != "epl"]
    caps = captures()
    hit, why = match(rows, caps, kickoffs(rows))
    print(dict(why), "| by sport", dict(collections.Counter(h[1]["sport"] for h in hit.values())))
    J = joined(rows, hit)
    json.dump(J, open(os.path.join(DIR, "joined.json"), "w"))
    if not J:
        return
    print(f"{len(J)} offers in {len({r['game_id'] for r in J})} games on {len({r['day'] for r in J})} days;",
          f"splits already known when the price was taken: {np.mean([r['known_at_price'] for r in J]):.0%}; median {np.median([r['hours_before'] for r in J]):.0f} hours before kickoff")
    pub = lambda b, h: b >= 60 and h - b <= -10  # noqa: E731
    if "--rows" in sys.argv:                       # check the matching before looking at any result
        for r in J[::max(1, len(J) // 12)]:
            print(r["sport"], r["day"], r["away_team"], "@", r["home_team"], r["market"], r["side"], r.get("point"), round(r["dec"], 2),
                  "| page:", r["split_line"], f"bets {r['bets']:.0f}% money {r['handle']:.0f}%", r["copied"][:16], r["hours_before"], "h before")
        return
    print("every offer   ", score(J))
    print("1 fade public ", score([r for r in J if pub(100 - r["bets"], 100 - r["handle"])]))
    print("  the public  ", score([r for r in J if pub(r["bets"], r["handle"])]))
    print("2 sharp side  ", score([r for r in J if r["handle"] - r["bets"] >= 10]))
    print("3 fade 75%+   ", score([r for r in J if r["bets"] <= 25]))
    ok = [((r["side"] == "over") if r["market"] == "totals" else bool(r["is_fav"])) == (r["bets"] > 50) for r in J if r["bets"] != 50]
    print(f"stand-in names the side with most bets: {np.mean(ok):.0%} of {len(ok)}")
    for m in ("h2h", "spreads", "totals"):
        q = [((r["side"] == "over") if m == "totals" else bool(r["is_fav"])) == (r["bets"] > 50) for r in J if r["bets"] != 50 and r["market"] == m]
        print("  ", m, f"{np.mean(q):.0%} of {len(q)}" if q else "none")


if __name__ == "__main__":
    main()
