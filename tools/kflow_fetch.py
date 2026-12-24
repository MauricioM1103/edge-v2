"""Download Kalshi's tape for the sharp-money backtests. Free and public; safe to stop and run again.

    python tools/kflow_fetch.py [--minutes 170]
"""
import collections
import json
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, ThreadPoolExecutor, wait

import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import kflow_data as K  # noqa: E402


def games(db, get):
    with ThreadPoolExecutor(8) as ex:
        lists = ex.map(lambda s: (s, K.list_series(s, get)), K.SERIES)
        kinds = ex.map(lambda k: K.list_starts(get, k), K.MILESTONES)
        starts = {}
        for d in kinds:
            for e, t in d.items():
                starts[e] = min(t, starts.get(e, 9e18))
        why, keep = collections.Counter(), []
        for s, ms in lists:
            lg = K.SERIES[s]
            for m in ms:
                st, v = starts.get(m["event_ticker"]), m.get("settlement_value_dollars")
                if v in (None, ""):
                    why[lg, "no settlement value"] += 1
                elif st is None:
                    why[lg, "no start time"] += 1
                elif not K.start_ok(lg, st, K.ts(m["close_time"])):
                    why[lg, "start too close to the end"] += 1
                else:
                    keep.append({"ticker": m["ticker"], "event": m["event_ticker"], "league": lg, "start": st, "close": K.ts(m["close_time"]),
                                 "value": float(v), "volume": float(m.get("volume_fp") or 0)})
    K.save_markets(db, keep)
    db.execute("insert or replace into note values('dropped',?)", (json.dumps({f"{a}: {b}": n for (a, b), n in sorted(why.items())}),))
    db.commit()
    print(f"{len(keep)} markets kept; dropped {dict(why)}; {get.n} requests", flush=True)


def fill(db, get, table, tickers, fn, stop, cutoff):
    cols = ("ticker", "event", "league", "start", "close", "value", "volume")
    rows = {r[0]: dict(zip(cols, r)) for r in db.execute("select * from market")}
    left, t0, done, bad = [t for t in K.todo(db, table) if t in tickers], time.time(), 0, 0
    print(f"{table}: {len(left)} to go", flush=True)

    def one(t):
        m = rows[t]
        old = m["close"] < cutoff
        b = fn(m, get, old)
        return t, b if b is not None else fn(m, get, not old)
    it, live = iter(left), set()
    with ThreadPoolExecutor(12) as ex:
        while True:
            while len(live) < 24 and time.time() < stop:
                t = next(it, None)
                if t is None:
                    break
                live.add(ex.submit(one, t))
            if not live:
                break
            ready, live = wait(live, return_when=FIRST_COMPLETED)
            for f in ready:
                t, b = f.result()
                if b is None:
                    bad += 1
                    continue
                db.execute(f"insert or replace into {table} values(?,?)", (t, b))
                done += 1
                if done % 200 == 0:
                    db.commit()
                if done % 4000 == 0:
                    print(f"{table}: {done}/{len(left)} in {(time.time() - t0) / 60:.0f} min, {bad} failed, {get.n} requests ({get.slowed} slowed)", flush=True)
    db.commit()
    print(f"{table}: saved {done}, failed {bad}, still missing {len([t for t in K.todo(db, table) if t in tickers])}", flush=True)


def _enough(part):
    """Contests with the 20 orders and $500 every rule needs. Fewer can never be bet, so their quotes are not worth asking for."""
    from backtest import kflow as F
    db, out = K.connect(), []
    for a, b, start, league in part:
        ts = [K.unpack_trades(db.execute("select blob from tape where ticker=?", (t,)).fetchone()[0]) for t in (a, b) if t]
        o = np.concatenate([F.merge_orders(t) for t in ts])
        o = o[o[:, F.T1] < start - (3600 if league in F.LOOSE else 600)]
        out.append((a, len(o) >= 20 and o[:, F.USD].sum() >= 500))
    return out


def thin(db):
    """Save an empty quote, which means "no bet", for every contest too small to qualify."""
    need, have = set(K.todo(db, "quote")) & K.quote_tickers(db), {t for t, in db.execute("select ticker from tape")}
    ev = collections.defaultdict(list)
    for t, e, st, lg in db.execute("select ticker,event,start,league from market order by ticker"):
        ev[e].append((t, st, lg))
    jobs = []
    for ts in ev.values():
        three = ts[0][2] in K.THREE_WAY
        for t, st, lg in ts if three else ts[:1]:
            other = None if three or len(ts) < 2 else ts[1][0]
            if t in need and t in have and (other is None or other in have):
                jobs.append((t, other, st, lg))
    with ProcessPoolExecutor(6) as ex:
        got = [r for p in ex.map(_enough, [jobs[i:i + 300] for i in range(0, len(jobs), 300)]) for r in p]
    small = [t for t, ok in got if not ok]
    db.executemany("insert or replace into quote values(?,?)", [(t, K.pack_quotes([])) for t in small])
    db.commit()
    print(f"quotes: {len(small)} of {len(got)} contests are too thin to bet, skipped", flush=True)


def recent(db, get, cutoff):
    want = set(K.todo(db, "quote")) & K.quote_tickers(db)
    rows = sorted((st, t) for t, st, c in db.execute("select ticker,start,close from market") if t in want and c >= cutoff)
    n, i = 0, 0
    while i < len(rows):
        j = i
        while j < len(rows) and j - i < 50 and rows[j][0] - rows[i][0] <= 1800:
            j += 1
        got = K.get_quotes_many([{"ticker": t, "start": st} for st, t in rows[i:j]], get)
        db.executemany("insert or replace into quote values(?,?)", list(got.items()))
        db.commit()
        n, i = n + len(got), j
    print(f"quotes: {n} of {len(rows)} recent contests saved in batches", flush=True)


if __name__ == "__main__":
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 600
    db, get, stop = K.connect(), K.Client(), time.time() + minutes * 60
    if "--games" in sys.argv or not db.execute("select count(*) from market").fetchone()[0]:
        games(db, get)
    cutoff = K.ts(get("/historical/cutoff")["trades_created_ts"])
    everything = {t for t, in db.execute("select ticker from market")}
    fill(db, get, "tape", everything, K.get_tape, stop, cutoff)
    thin(db)
    recent(db, get, cutoff)
    fill(db, get, "quote", K.quote_tickers(db), K.get_quotes, stop, cutoff)
    print("size MB", os.path.getsize(K.PATH) // 2 ** 20)
