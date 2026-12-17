"""Season-by-season sportsbook backtest (backtest/sb_seasons.py): seasons and windows are cut where the
calendar says, and no choice inside a season or a window can see a result from it. No network."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backtest import sb_seasons as Q  # noqa: E402
from test_sb15 import synthetic       # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


SEASONS = [{"label": "s1", "start": "2030-01-01", "end": "2030-08-31"},
           {"label": "s2", "start": "2030-10-01", "end": "2031-06-30"},
           {"label": "s3", "start": "2031-08-01", "end": "2032-06-28"}]
CAL = {sp: SEASONS for sp in ("nhl", "nba", "mlb")}
LAST = 19          # month index of 2031-08, the first month of s3


def bets_of(res, period):
    """{approach: sorted (key, game, day, stake)} of the bets placed in one period."""
    out = {}
    for k, v in res.items():
        b = v["bets"]
        sel = b.month == period
        out[k] = sorted(zip(b.key[sel].tolist(), b.gm[sel].tolist(), b.day[sel].tolist(), np.round(b.stake[sel], 9).tolist()))
    return out


if __name__ == "__main__":
    print("calendar")
    check("a day inside a season", Q.season_of(CAL, "nhl", "2030-10-01") == "s2")
    check("a day between seasons belongs to none", Q.season_of(CAL, "nhl", "2030-09-15") is None)
    check("a sport with no calendar belongs to none", Q.season_of(CAL, "epl", "2030-10-01") is None)

    print("each sport, season by season")
    (t1, b1), (t2, b2) = synthetic(months=30), synthetic(months=30, flip_from=LAST)
    check("off-season rows exist in the made-up data", any(Q.season_of(CAL, r["sport"], r["day"]) is None for r in t1))
    D1, D2 = Q.sport_data(CAL, "nhl", t1, b1, t1), Q.sport_data(CAL, "nhl", t2, b2, t2)
    check("periods are the sport's seasons", D1.months == ["s1", "s2", "s3"], str(D1.months))
    check("only that sport, only in season", all(r["sport"] == "nhl" and Q.season_of(CAL, "nhl", r["day"]) for r in D1.T))
    r1, r2 = Q.settled(D1), Q.settled(D2)
    for per, lab in ((0, "s1"), (1, "s2"), (2, "s3")):
        a, b = bets_of(r1, per), bets_of(r2, per)
        diff = [k for k in a if a[k] != b[k] and k != "4"]
        check(f"reversing every s3 result changes no bet placed in {lab}", not diff, ",".join(diff))
    k1, k2 = bets_of(r1, 2)["4"], bets_of(r2, 2)["4"]
    check("quarter-Kelly: same games in s3 either way (stakes follow the bankroll)", [x[:3] for x in k1] == [x[:3] for x in k2])
    check("results in s3 did change", any(not np.allclose(r1[k]["bets"].pnl, r2[k]["bets"].pnl) for k in ("3", "13a")))
    check("a model bets nothing in the first season", int((r1["10"]["bets"].month == 0).sum()) == 0)
    check("two seasons kept when one is wanted to test", Q.sport_data(CAL, "nhl", t1, b1, t1, seasons=1).months == ["s2", "s3"])

    rows = Q.by_period(r1["3"]["bets"], D1.months, boot=200)
    b = r1["3"]["bets"]
    check("by_period: one row a season, nets add up", len(rows) == 3 and abs(sum(r["net"] for r in rows) - float(b.pnl.sum())) < 0.05)
    check("by_period: range brackets nothing impossible", all(r["p05"] <= r["p95"] for r in rows))

    sports = {"nhl": {"approaches": {k: {"name": v["name"], "ranked": v["ranked"], "periods": Q.by_period(v["bets"], D1.months, boot=200),
                                         "daily_tested": Q.daily_pnl(v["bets"], (1, 2)).tolist()} for k, v in r1.items()}}}
    table = Q.rank(sports)
    top = next(r for r in table if r["ranked"])
    row3 = next(r for r in table if r["id"] == "3")
    check("ranking leaves the first season out", abs(row3["net"] - sum(r["net"] for r in rows[1:])) < 0.02 and row3["seasons"] == 2)
    check("ranking is by net, ranked approaches first", top["rank"] == 1 and all(top["net"] >= r["net"] for r in table if r["ranked"]))
    check("the every-offer control is not ranked", "rank" not in next(r for r in table if r["id"] == "1"))

    print("the window")
    cal6 = {"nfl": [{"label": "a", "start": "2030-09-05", "end": "2031-02-10"}],
            "ncaaf": [{"label": "a", "start": "2030-08-25", "end": "2031-01-20"}],
            "nba": [{"label": "a", "start": "2030-10-20", "end": "2031-06-20"}],
            "nhl": [{"label": "a", "start": "2030-10-05", "end": "2031-06-25"}],
            "mlb": [{"label": "a", "start": "2030-03-27", "end": "2030-11-02"}],
            "epl": [{"label": "a", "start": "2030-08-15", "end": "2031-05-25"}]}
    w = Q.window(cal6, 2030)
    check("window opens when the fifth sport starts and closes when it drops to four",
          w["start"] == "2030-10-05" and w["end"] == "2031-01-20", f"{w['start']} to {w['end']}")
    check("no window when the sports never overlap enough", Q.window({"nfl": cal6["nfl"]}, 2030) is None)
    per = Q.cycle_period([{"cycle": "c0", "start": "2030-10-05", "end": "2031-01-20"}, {"cycle": "c1", "start": "2031-10-05", "end": "2032-01-20"}])
    labs = [per({"day": d}) for d in ("2030-09-01", "2030-10-05", "2031-01-20", "2031-03-01", "2031-11-01", "2032-02-01")]
    check("period labels run in time order", labs == sorted(labs) and labs[1] == labs[2] and len(set(labs)) == 5, str(labs))

    wins = [{"cycle": "c0", "start": "2030-03-01", "end": "2030-06-30"}, {"cycle": "c1", "start": "2031-03-01", "end": "2031-06-30"},
            {"cycle": "c2", "start": "2032-03-01", "end": "2032-06-28"}]
    cut = "2032-03"                                              # reverse every result from the last window on
    (t3, b3) = synthetic(months=30, flip_from=26)
    Da = Q.S.Data(two=t1, wide=t1, books=b1, v1=[], load_v1=False, period=Q.cycle_period(wins), model_start=1)
    Db = Q.S.Data(two=t3, wide=t3, books=b3, v1=[], load_v1=False, period=Q.cycle_period(wins), model_start=1)
    ra, rb = Q.settled(Da), Q.settled(Db)
    last = Da.mi["02b c2"]
    check("the last window is the last period", last == len(Da.months) - 1 and all(r["day"][:7] >= cut for r in Da.T if Da.per(r) == "02b c2"))
    a, b = bets_of(ra, last), bets_of(rb, last)
    diff = [k for k in a if a[k] != b[k] and k != "4"]
    check("reversing the last window's results changes no bet placed in it", not diff, ",".join(diff))

    print(f"\n{'ALL PASS' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
