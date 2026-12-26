"""Kalshi sharp-money backtests.

    python tools/kflow_run.py build    # tape -> signals (sealed games are written without their results)
    python tools/kflow_run.py tune     # the ten tests on games before 2026-07-01, settings frozen to a file
    python tools/kflow_run.py open     # score the frozen tests on the sealed games: once
    python tools/kflow_run.py seasons  # after opening: the frozen tests by season, printed only
    python tools/kflow_run.py gap      # after opening: add the money-share table the page draws; the test scores are not touched
"""
import collections
import json
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import kflow as F  # noqa: E402
from backtest import kflow_data as K  # noqa: E402
from backtest import window as W  # noqa: E402

DIR = os.path.dirname(K.PATH)
ROWS, FROZEN, OUT = os.path.join(DIR, "rows.pkl"), os.path.join(DIR, "frozen.json"), os.path.join(K.ROOT, "data", "kalshi_flow.json")
WORKERS = 6


def contests(db):
    """[(event, league, start, team A's ticker, team B's ticker)], only where every tape and quote is saved. Soccer's draw market is left out."""
    have = {t for t, in db.execute("select ticker from tape")}
    quoted = {t for t, in db.execute("select ticker from quote")}
    ev = collections.defaultdict(list)
    for t, e, lg, st in db.execute("select ticker,event,league,start from market order by ticker"):
        ev[e, lg, st].append(t)
    out, skip = [], collections.Counter()
    for (e, lg, st), ts in ev.items():
        if len(ts) != (3 if lg in K.THREE_WAY else 2):
            skip[lg, "not every side was listed"] += 1
        elif any(t not in have for t in ts) or ts[0] not in quoted:
            skip[lg, "not downloaded"] += 1
        else:
            out.append((e, lg, st, *[t for t in ts if lg not in K.THREE_WAY or not t.endswith("-TIE")]))
    return out, skip


def _orders(db, c):
    get = lambda t: K.unpack_trades(db.execute("select blob from tape where ticker=?", (t,)).fetchone()[0])
    a, b = get(c[3]), get(c[4])
    return F.contest_orders(a, b, c[1] in K.THREE_WAY), int(a[:, 4].sum() + b[:, 4].sum())


def _sizes(part):
    """Order-size counts per league and day, for the 'large order' cut."""
    db, out, fills, blocks = K.connect(), {}, 0, 0
    for c in part:
        o, bl = _orders(db, c)
        o = o[o[:, F.T1] < c[2] - (3600 if c[1] in F.LOOSE else 600)]
        fills, blocks = fills + len(o), blocks + bl
        h = out.setdefault((c[1], int(F.day_of(np.array([c[2]]))[0])), np.zeros(F.BINS))
        h += np.bincount(F.bin_of(o[:, F.USD]), minlength=F.BINS)
    return out, fills, blocks


def _signals(job):
    part, cuts = job
    db, out = K.connect(), []
    for c in part:
        o, _ = _orders(db, c)
        quotes = lambda t: K.unpack_quotes(db.execute("select blob from quote where ticker=?", (t,)).fetchone()[0])
        q, qb = quotes(c[3]), quotes(c[4]) if c[1] in K.THREE_WAY else None
        cut = cuts.get((c[1], int(F.day_of(np.array([c[2]]))[0])), {})
        row = {}
        for t in F.TIMES:
            px = F.quote_at(q, c[2] - t * 60)
            other = F.quote_at(qb, c[2] - t * 60) if qb is not None else px and (1 - px[1], 1 - px[0])
            for m in F.MIN_ORDER:
                s = F.signals(o, c[2] - t * 60, m, cut)
                if px:
                    s["bid"], s["ask"] = px
                if other:
                    s["bbid"], s["bask"] = other
                row[t, m] = [s[k] for k in F.FIELDS]
        out.append(row)
    return out


def build():
    t0, db = time.time(), K.connect()
    cs, skip = contests(db)
    parts = [cs[i:i + 250] for i in range(0, len(cs), 250)]
    with ProcessPoolExecutor(WORKERS) as ex:
        days, orders, blocks = {}, 0, 0
        for d, n, b in ex.map(_sizes, parts):
            orders, blocks = orders + n, blocks + b
            for k, h in d.items():
                days[k] = days.get(k, 0) + h
        cuts = {}
        for lg, day in days:
            h = sum((days[lg, x] for x in range(day - 60, day) if (lg, x) in days), np.zeros(F.BINS))
            cuts[lg, day] = {5: F.large_cut(h, .05), 2: F.large_cut(h, .02), 1: F.large_cut(h, .01)}
        rows = [r for p in ex.map(_signals, [(p, {k: v for k, v in cuts.items() if k in {(c[1], int(F.day_of(np.array([c[2]]))[0])) for c in p}}) for p in parts]) for r in p]
    X = F.empty(len(cs))
    ids = {e: i for i, e in enumerate(sorted({c[0] for c in cs}))}
    X["league"][:], X["event"][:], X["start"][:] = [c[1] for c in cs], [ids[c[0]] for c in cs], [c[2] for c in cs]
    value = dict(db.execute("select ticker,value from market where start < ?", (F.SEAL,)))
    X["value"][:], X["value_b"][:] = [value.get(c[3], np.nan) for c in cs], [value.get(c[4], np.nan) for c in cs]
    for key, d in X["at"].items():
        a = np.array([r[key] for r in rows], dtype=float)
        for j, k in enumerate(F.FIELDS):
            d[k][:] = a[:, j]
    info = {"games": len(ids), "contests": len(cs), "orders": orders, "blocks": blocks, "skipped": {f"{a}: {b}": n for (a, b), n in skip.items()},
            "by_league": dict(collections.Counter(c[1] for c in {(c[0], c[1]) for c in cs}))}
    with open(ROWS, "wb") as f:
        pickle.dump({"X": X, "tickers": [(c[3], c[4]) for c in cs], "info": info}, f)
    print(json.dumps(info, indent=1), f"\n{time.time() - t0:.0f}s; sealed results withheld for {int((X['start'] >= F.SEAL).sum())} contests")


def load():
    with open(ROWS, "rb") as f:
        return pickle.load(f)


def line(t, s):
    return f"{t['test']:2} {t['name']:24} n={s['n']:6} win {s['win']} need {s['breakeven']} mid {s['predicts']:+.2f} beyond {s['beyond']:+.2f} pays {s['pays']:+.2f} {s['range']} t={s['t']} roi {s['roi']}%"


def tune():
    X = load()["X"]
    L = F.ladder(F.take(X, X["start"] < F.SEAL))
    F.freeze(L, FROZEN)
    for t in L["tests"]:
        print(line(t, t["tuning"]), "| own", t["own"], "| changed", t["changed"], "| held up" if t["qualified"] else "| nothing qualified")
    print("score weights", [round(w, 3) for w in L["model"]["w"]])


def _late(d, db):
    """The sealed games with their results filled in."""
    late = d["X"]["start"] >= F.SEAL
    value = dict(db.execute("select ticker,value from market where start >= ?", (F.SEAL,)))
    Y = F.take(d["X"], late)
    Y["value"], Y["value_b"] = (np.array([value[t[k]] for t, l in zip(d["tickers"], late) if l]) for k in (0, 1))
    return Y


def _save(R):
    with open(OUT + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(R, f, separators=(",", ":"))
    os.replace(OUT + ".tmp", OUT)


def gap():
    with open(OUT, encoding="utf-8") as f:                  # exists only once the seal has been opened
        R = json.load(f)
    R["gap"] = F.gap_table(_late(load(), K.connect()))
    _save(R)
    for r in R["gap"]:
        print(r)


def open_it():
    d = load()
    X, db = d["X"], K.connect()
    Y = _late(d, db)
    R = F.open_seal(Y, FROZEN)
    R["gap"] = F.gap_table(Y)
    R["info"] = dict(d["info"], sealed_games=len(set(Y["event"].tolist())), first=float(X["start"].min()), last=float(X["start"].max()), seal=F.SEAL,
                     dropped=json.loads(db.execute("select v from note where k='dropped'").fetchone()[0]))
    _save(R)
    for t in R["tests"]:
        print(line(t, t["sealed"]), "| adj", t["adjusted"], "|", t["verdict"], "| one-sport:", t["fragile"])


def seasons():
    """Each frozen test on the games it was tuned on and on the opened ones, 1 unit a bet. Nothing is chosen or saved."""
    with open(FROZEN, encoding="utf-8") as f:
        Z = json.load(f)
    if not Z.get("opened"):
        raise SystemExit("The sealed games are still closed.")
    d = load()
    early, late = F.take(d["X"], d["X"]["start"] < F.SEAL), _late(d, K.connect())
    for t in Z["tests"]:
        k, sh = t["test"], t["shared"]
        for name, X, model in (("tuned on", early, F._forward(early, sh) if k == 10 else None), ("sealed", late, Z["model"] if k == 10 else None)):
            b = F.pick(X, k, t["own"], sh, model)
            day = np.datetime_as_string(b["start"].astype("datetime64[s]"), "D")
            W.show(f"{k} {t['name']}, {name}", day, 1 / b["cost"], b["net"] / b["cost"])


if __name__ == "__main__":
    {"seasons": seasons, "build": build, "tune": tune, "open": open_it, "gap": gap}[sys.argv[1]]()
