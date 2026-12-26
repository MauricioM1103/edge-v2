"""Free data for the volatility backtest. Every part resumes where it stopped; nothing needs a key.

    python tools/vol_fetch.py mlb espn          # injured-list moves, play clocks and box scores
    python tools/vol_fetch.py lines live        # Kalshi: spread ladders before the game, winner prices during it

Saved in .odds_cache/volatility/vol.db, one row an item: item(kind, id, day, body as compressed JSON).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from statistics import NormalDist
from zoneinfo import ZoneInfo

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backtest import kflow_data as K  # noqa: E402
from backtest.blacksmith import preseason  # noqa: E402
from backtest.agent_walkforward import finals  # noqa: E402

DIR = os.path.join(ROOT, ".odds_cache", "volatility")
DB = os.path.join(DIR, "vol.db")
SINCE = dt.date(2023, 8, 1)
HISTORY = dt.date(2021, 10, 1)                       # box scores go back further, so the model can learn from absences before the first scored game
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
ESPN_PATH = {"nfl": "football/nfl", "nba": "basketball/nba", "nhl": "hockey/nhl"}
SPREADS = {"nfl": "KXNFLSPREAD", "ncaaf": "KXNCAAFSPREAD", "nba": "KXNBASPREAD", "nhl": "KXNHLSPREAD", "mlb": "KXMLBSPREAD"}
SIGMA = {"nfl": 13.0, "ncaaf": 16.0, "nba": 13.5, "nhl": 2.6, "mlb": 4.4}      # only to choose which lines to read
LINES = {"nfl": 4, "ncaaf": 3, "nba": 4, "nhl": 3, "mlb": 3}
MOST_GAMES = 1200                                    # a league, evenly spread over its dates: Kalshi allows about 4 quote reads a second
NY = ZoneInfo("America/New_York")
_local, _lock = threading.local(), threading.Lock()


def connect(path=DB):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path, timeout=60, check_same_thread=False)
    db.execute("pragma journal_mode=wal")
    db.execute("create table if not exists item(kind text, id text, day text, body blob, primary key(kind, id))")
    return db


def put(db, kind, key, day, body):
    with _lock:
        db.execute("insert or replace into item values(?,?,?,?)", (kind, str(key), day, zlib.compress(json.dumps(body).encode(), 6)))
        db.commit()


def items(kind, path=DB):
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    for k, day, b in db.execute("select id, day, body from item where kind=? order by day, id", (kind,)):
        yield k, day, json.loads(zlib.decompress(b))
    db.close()


def have(db, kind):
    return {k for k, in db.execute("select id from item where kind=?", (kind,))}


def get(url, tries=5, **q):
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    for k in range(tries):
        try:
            r = _local.s.get(url, params=q, timeout=25)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1.5 * 2 ** k)
    return None


def run(name, work, todo, jobs):
    t, bad = time.time(), 0
    with ThreadPoolExecutor(jobs) as ex:
        for i, ok in enumerate(ex.map(work, todo), 1):
            bad += not ok
            if i % 1000 == 0:
                print(name, i, "of", len(todo), "missing", bad, round(time.time() - t), "s", flush=True)
    print(name, "done", len(todo), "missing", bad, flush=True)


def ny_day(epoch):
    """The day a game counts for, in every source: its New York date. UTC puts most night games on the next day."""
    return dt.datetime.fromtimestamp(epoch, NY).date().isoformat()


def days(a, b, step=1):
    while a <= b:
        yield a
        a += dt.timedelta(days=step)


def mlb(db):
    today = dt.date.today()

    def work(a):
        j = get("https://statsapi.mlb.com/api/v1/transactions", startDate=a.isoformat(), endDate=(a + dt.timedelta(days=6)).isoformat(), sportId=1)
        if j is None:
            return False
        keep = [dict(date=x.get("date"), player=(x.get("person") or {}).get("id"), team=(x.get("toTeam") or x.get("fromTeam") or {}).get("name"), text=x["description"])
                for x in j["transactions"] if "injured list" in (x.get("description") or "")]
        put(db, "mlb_il", a.isoformat(), a.isoformat(), keep)
        return True
    done = have(db, "mlb_il")
    run("mlb", work, [a for a in days(dt.date(2021, 2, 15), today, 7) if a.isoformat() not in done or (today - a).days < 14], 4)


def _clock(s):
    m = re.fullmatch(r"(?:(\d+):)?([\d.]+)", s or "")
    return int(m[1] or 0) * 60 + float(m[2]) if m else None


def ice(j):
    """Skaters' minutes. Goalies are left out: they rest in turns."""
    return {t["team"]["displayName"]: [[a["athlete"]["id"], round((_clock(a["stats"][st["keys"].index("timeOnIce")]) or 0) / 60, 2), False, ""]
                                       for st in t["statistics"] if st.get("name") in ("forwards", "defenses") for a in st["athletes"] if a.get("stats")]
            for t in (j.get("boxscore") or {}).get("players") or []}


def slim(j, hockey=False):
    """What the backtest needs from an ESPN game page: the score by real time, and who played."""
    c = j["header"]["competitions"][0]
    side = {t["homeAway"]: t for t in c["competitors"]}
    plays = j.get("plays") or [p for d in (j.get("drives") or {}).get("previous", []) for p in d.get("plays", [])]
    out, last = [], None
    for p in sorted((p for p in plays if p.get("wallclock")), key=lambda p: p["wallclock"]):
        if "homeScore" not in p:
            continue
        t, sc = K.ts(p["wallclock"]), (p["homeScore"], p["awayScore"])
        if last is None or sc != last[1] or t - last[0] >= 55:
            out.append([round(t), p["period"]["number"], _clock((p.get("clock") or {}).get("displayValue")), *sc])
            last = (t, sc)
    who = ice(j) if hockey else {}
    for t in ([] if hockey else (j.get("boxscore") or {}).get("players") or []):
        for st in t["statistics"][:1]:
            if "minutes" in [x.lower() for x in st.get("keys", [])]:
                k = [x.lower() for x in st["keys"]].index("minutes")
                who[t["team"]["displayName"]] = [[a["athlete"]["id"], float(a["stats"][k]) if a.get("stats") and re.fullmatch(r"\d+(\.\d+)?", a["stats"][k]) else 0.0, bool(a.get("didNotPlay")), a.get("reason") or ""]
                                                 for a in st["athletes"] if a.get("athlete")]
    return dict(start=c["date"], home=side["home"]["team"]["displayName"], away=side["away"]["team"]["displayName"], hs=side["home"].get("score"), as_=side["away"].get("score"), plays=out, minutes=who)


def espn(db):
    for sp, path in ESPN_PATH.items():
        def ids(a):
            j = get(ESPN + path + "/scoreboard", dates=a)
            if j is None:
                raise RuntimeError(f"ESPN {sp} {a}: did not load")
            return [(e["id"], ny_day(K.ts(e["date"]))) for e in j.get("events", []) if e["status"]["type"]["completed"] and e.get("season", {}).get("type") in (2, 3, 5)]
        with ThreadPoolExecutor(6) as ex:
            games = sorted({g for w in ex.map(ids, sorted({g["date"] for g in finals(sp, SINCE if sp == "nfl" else HISTORY, dt.date.today() - dt.timedelta(days=1))})) for g in w})

        def work(g):
            j = get(ESPN + path + "/summary", event=g[0])
            try:
                put(db, "espn_" + sp, g[0], g[1], slim(j, sp == "nhl"))
                return True
            except (TypeError, KeyError, IndexError):
                return False
        done = have(db, "espn_" + sp)
        run("espn " + sp, work, [g for g in games if g[0] not in done], 8)


def fill(db):
    """College football scores for days the project's cache saved as empty after a failed download. The cache itself is left alone."""
    for f in sorted(os.listdir(os.path.join(ROOT, ".odds_cache", "form"))):
        m = re.fullmatch(r"ncaaf_(\d{8})\.json", f)
        if not m or not "0825" <= m[1][4:] <= "1215" or os.path.getsize(os.path.join(ROOT, ".odds_cache", "form", f)) > 2:
            continue
        j = get(ESPN + "football/college-football/scoreboard", dates=m[1], groups=80, limit=400)
        if j is None:
            raise RuntimeError(f"ESPN {m[1]}: did not load")
        out = []
        for e in j.get("events", []):
            t = {c["homeAway"]: c for c in e["competitions"][0]["competitors"]}
            if e["status"]["type"]["completed"]:
                out.append([t["home"]["team"]["displayName"], t["away"]["team"]["displayName"], int(t["home"]["score"]), int(t["away"]["score"])])
        put(db, "fill_ncaaf", m[1], f"{m[1][:4]}-{m[1][4:6]}-{m[1][6:]}", out)
        if out:
            print("fill", m[1], len(out), flush=True)


def candles(client, m, a, b):
    q = dict(start_ts=int(a), end_ts=int(b), period_interval=1)
    t = m["ticker"]
    d = client(f"/historical/markets/{t}/candlesticks" if m["old"] else f"/series/{t.split('-')[0]}/markets/{t}/candlesticks", **q)
    if d is None or "candlesticks" not in d:
        return None
    return json.loads(zlib.decompress(K.pack_quotes(d["candlesticks"] or [])))


@lru_cache(maxsize=1)
def winners():
    """{event name + league: (league, start, {side: last Yes price five minutes before the start}, event)} from the trades already
    saved. A side whose last trade was more than ten minutes older than that is left out."""
    db = sqlite3.connect(f"file:{K.PATH}?mode=ro", uri=True)
    out = {}
    q = "select m.event, m.ticker, m.league, m.start, t.blob from market m join tape t using(ticker) where m.league in ('nfl','ncaaf','nba','nhl','mlb')"
    for ev, tk, lg, start, blob in db.execute(q):
        x = K.unpack_trades(blob)
        x = x[x[:, 0] <= (start - 5 * 60) * 1000]
        if len(x) and start - x[-1, 0] / 1000 <= 15 * 60:
            out.setdefault(ev.split("-", 1)[1] + lg, (lg, start, {}, ev))[2][tk.rsplit("-", 1)[1]] = float(x[-1, 1]) / 1e4
    return out


def lines(db):
    client, win = K.Client(19.0), winners()
    for lg, series in SPREADS.items():
        by = {}
        for path, q in (("/historical/markets", {}), ("/markets", {"status": "settled"})):
            cur = ""
            while True:
                d = client(path, series_ticker=series, limit=1000, **q, **({"cursor": cur} if cur else {}))
                if d is None:
                    raise RuntimeError(series + ": the market list did not load")
                for m in d["markets"]:
                    if m.get("floor_strike") is not None and m["result"] in ("yes", "no"):
                        side = re.sub(r"\d+$", "", m["ticker"].rsplit("-", 1)[1])
                        by.setdefault(m["event_ticker"].split("-", 1)[1], {})[m["ticker"]] = dict(ticker=m["ticker"], side=side, line=float(m["floor_strike"]), won=m["result"] == "yes", old=path[1] == "h")
                cur = d.get("cursor") or ""
                if not cur or not d["markets"]:
                    break
        done, todo = have(db, "lines_" + lg), []
        for ev, ms in by.items():
            w = win.get(ev + lg)
            if w is None or len(w[2]) != 2 or ev in done:
                continue
            a, b = sorted(w[2])
            mid = SIGMA[lg] * NormalDist().inv_cdf(min(max(w[2][a] / (w[2][a] + w[2][b]), .02), .98))          # points a is expected to win by
            near = sorted((m for m in ms.values() if m["side"] in w[2]), key=lambda m: abs((m["line"] if m["side"] == a else -m["line"]) - mid))[:LINES[lg]]
            todo.append((ev, w[1], near))
        todo = sorted((x for x in todo if not preseason(lg, ny_day(x[1]))), key=lambda x: x[1])
        if len(todo) + len(done) > MOST_GAMES:
            keep = max(MOST_GAMES - len(done), 0)
            todo = [todo[i * len(todo) // keep] for i in range(keep)]
        print(lg, len(by), "games with spreads,", len(todo), "to read", flush=True)

        def work(x):
            ev, start, near = x
            out, new = [], [m["ticker"] for m in near if not m["old"]]
            got = {}
            if new:                                             # one request for all of a recent game's lines
                d = client("/markets/candlesticks", market_tickers=",".join(new), start_ts=int(start - 70 * 60), end_ts=int(start - 5 * 60), period_interval=1)
                if d is None:
                    return False
                got = {y["market_ticker"]: json.loads(zlib.decompress(K.pack_quotes(y.get("candlesticks") or []))) for y in d.get("markets") or []}
            for m in near:
                c = got.get(m["ticker"], []) if not m["old"] else candles(client, m, start - 70 * 60, start - 5 * 60)
                if c is None:
                    return False
                out.append(dict(side=m["side"], line=m["line"], won=m["won"], quotes=c[-15:]))
            put(db, "lines_" + lg, ev, ny_day(start), dict(start=start, winner=win[ev + lg][2], lines=out))
            return True
        run("lines " + lg, work, todo, 12)


def live(db):
    """The winner market's price each minute of the game, NFL and NBA."""
    client, win = K.Client(19.0), winners()
    flow = sqlite3.connect(f"file:{K.PATH}?mode=ro", uri=True)
    for lg in ("nfl", "nba"):
        first = {ev: (tk, close) for ev, tk, close in flow.execute("select event, min(ticker), close from market where league=? group by event", (lg,))}
        done = have(db, "live_" + lg)
        todo = [(k[:-len(lg)], w) for k, w in win.items() if w[0] == lg and k[:-len(lg)] not in done]

        def work(x):
            ev, w = x
            tk, close = first[w[3]]
            for old in (True, False):
                c = candles(client, dict(ticker=tk, old=old), w[1] - 600, min(close, w[1] + 6 * 3600) + 60)
                if c:
                    put(db, "live_" + lg, ev, ny_day(w[1]), dict(start=w[1], side=tk.rsplit("-", 1)[1], quotes=c))
                    return True
            return False
        run("live " + lg, work, todo, 12)


if __name__ == "__main__":
    base = connect()
    for part in sys.argv[1:]:
        dict(mlb=mlb, espn=espn, lines=lines, live=live, fill=fill)[part](base)
