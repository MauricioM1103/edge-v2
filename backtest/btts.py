"""Both teams to score on Kalshi, held against a fair chance worked out from the bookmakers' prices.

The bookmaker files have no BTTS prices, so the fair chance comes from the other markets of the same game: a logistic
model of (chance of over 2.5, chance of home and away win) fitted on seasons before the first Kalshi game. A bet is Yes
or No on Kalshi at the asking price plus the taker fee, when that costs less than the fair chance by a set margin.

    python tools/btts_fetch.py          # once: Kalshi's settled markets (free)
    python -m backtest.btts

Two moments: early (the afternoon the bookmakers' first prices are saved: Friday for Saturday to Monday games, Tuesday
for Wednesday and Thursday games) and close (the last full hour before kick-off, against closing prices).
"""
from __future__ import annotations

import csv
import datetime as dt
import difflib
import glob
import json
import os
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from backtest import window as W  # noqa: E402
from backtest.search import data as D, evaluate as V  # noqa: E402

SAVED = os.path.join(ROOT, ".odds_cache", "early_price", "btts.jsonl")
UK = ZoneInfo("Europe/London")
FIT_BEFORE = "2025-07-01"
LEAGUES = ("E0", "SP1", "D1", "I1", "F1")
MARGINS = (0.0, 0.02, 0.04)
MAX_GAP = 0.05                       # skip a market whose buy and sell prices are further apart than this
ALIAS = {"man united": "manchester united", "man city": "manchester city", "ath madrid": "atletico madrid", "ath bilbao": "athletic bilbao",
         "paris sg": "paris saint germain psg", "nottm forest": "nottingham forest", "ein frankfurt": "eintracht frankfurt", "mgladbach": "borussia monchengladbach",
         "fc koln": "koln cologne", "vallecano": "rayo vallecano", "sociedad": "real sociedad", "betis": "real betis", "wolves": "wolverhampton", "rennes": "stade rennais",
         "la coruna": "deportivo la coruna", "santander": "racing santander", "inter": "inter internazionale", "milan": "ac milan", "espanol": "espanyol"}
JUNK = {"fc", "cf", "sc", "ac", "as", "ssc", "afc", "de", "1", "05", "04", "the"}


def words(name):
    name = re.sub("[\u00b4\u2019`']", "", name)
    s = unicodedata.normalize("NFKD", name.lower().replace("ø", "o").replace("ß", "ss")).encode("ascii", "ignore").decode()
    s = " ".join(re.findall(r"[a-z0-9]+", s))
    s = ALIAS.get(s, s)
    return [w for w in s.split() if w not in JUNK] or s.split()


def alike(a, b):
    """0 to 1: how well two team names agree, on their best-matching words."""
    a, b = words(a), words(b)
    s = lambda x, y: sum(max(difflib.SequenceMatcher(None, w, v).ratio() for v in y) for w in x) / len(x)  # noqa: E731
    return max(s(a, b), s(b, a)) * .6 + min(s(a, b), s(b, a)) * .4


def fair_fee(p):
    """Kalshi's taker fee for one contract at price p."""
    return 0.07 * p * (1 - p)


def games():
    """One row a game: kick-off, whether both scored, and the fair chances at both moments."""
    out = []
    for f in sorted(glob.glob(os.path.join(D.DEV_CSV, "*.csv"))):
        lg = os.path.basename(f).split("_")[0]
        if lg not in LEAGUES:
            continue
        with open(f, encoding="utf-8-sig", errors="replace") as fh:
            for x in csv.DictReader(fh):
                hg, ag = D._num(x.get("FTHG")), D._num(x.get("FTAG"))
                if not x.get("HomeTeam") or hg is None or ag is None:
                    continue
                day = D._day(x["Date"])
                h, m = (x.get("Time") or "15:00").split(":")[:2]
                ko = dt.datetime.fromisoformat(day).replace(hour=int(h), minute=int(m), tzinfo=UK)
                r = dict(league=lg, day=day, ko=ko.timestamp(), home=x["HomeTeam"], away=x["AwayTeam"], both=float(hg > 0 and ag > 0))
                for c, n in (("", "early"), ("C", "close")):
                    a = D.no_vig([D._num(x.get("Avg" + c + k)) for k in "HDA"])
                    o = D.no_vig([D._num(x.get("Avg" + c + k)) for k in (">2.5", "<2.5")])
                    r[n] = (o[0], a[0], a[2]) if a and o else None
                out.append(r)
    return out


def shape(v):
    o, h, a = np.array(v, float).T
    lo = np.log(o / (1 - o))
    gap = np.abs(h - a)
    return np.column_stack([np.ones(len(o)), lo, lo ** 2, gap, gap ** 2, lo * gap])


def fit(X, y, rounds=30):
    b = np.zeros(X.shape[1])
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-X @ b))
        b += np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(len(b)), X.T @ (y - p))
    return b


def chance(b, v):
    return 1 / (1 + np.exp(-shape(v) @ b))


def saved_hour(ko):
    """When the first bookmaker prices of a game are saved, or None when it is not clear (Tuesday and Friday games)."""
    d = dt.datetime.fromtimestamp(ko, UK)
    back = {5: 1, 6: 2, 0: 3, 2: 1, 3: 2}.get(d.weekday())
    return None if back is None else (d - dt.timedelta(days=back)).replace(hour=18, minute=0).timestamp()


def quote(bars, at):
    """(bid, ask) of the last full hour ended by `at`, at most three hours old."""
    b = [x for x in bars if x[0] <= at and x[1] is not None and x[2] is not None]
    if not b or b[-1][0] < at - 3 * 3600:
        return None
    bid, ask = float(b[-1][1]), float(b[-1][2])
    return (bid, ask) if 0.02 <= bid < ask <= 0.98 and ask - bid <= MAX_GAP + 1e-9 else None


def match(markets, gs):
    """Pair each Kalshi market with its game: same league, within a day, both names."""
    by, out, lost = {}, [], []
    for g in gs:
        by.setdefault((g["league"], g["day"]), []).append(g)
    for m in markets:
        t = re.search(r"^If (.+?) and (.+?) both score", m["rules"] or "")
        d = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", m["ticker"])
        if not t or not d:
            lost.append(m["ticker"])
            continue
        day = dt.datetime.strptime("".join(d.groups()).title(), "%y%b%d").date()
        best = (0, None)
        for k in (-1, 0, 1):
            for g in by.get((m["league"], (day + dt.timedelta(days=k)).isoformat()), []):
                for a, b in (t.groups(), t.groups()[::-1]):
                    best = max(best, (min(alike(a, g["home"]), alike(b, g["away"])), g), key=lambda z: z[0])
        (out.append((m, best[1])) if best[0] >= 0.72 else lost.append(f"{m['ticker']} {t.groups()} {best[0]:.2f} {best[1] and (best[1]['home'], best[1]['away'])}"))
    return out, lost


def offers(pairs, model):
    rows = []
    for m, g in pairs:
        for when, at in (("early", saved_hour(g["ko"])), ("close", g["ko"])):
            if at is None or g[when] is None:
                continue
            q = quote(m["bars"], at)
            if q is None:
                continue
            fair = float(chance(model[when], [g[when]])[0])
            yes, no = q[1] + fair_fee(q[1]), 1 - q[0] + fair_fee(1 - q[0])
            won = g["both"]
            for side, cost, p, w in (("yes", yes, fair, won), ("no", no, 1 - fair, 1 - won)):
                rows.append(dict(ticker=m["ticker"], league=g["league"], day=g["day"], when=when, side=side, cost=cost, fair=p, edge=p - cost, mid=(q[0] + q[1]) / 2 if side == "yes" else 1 - (q[0] + q[1]) / 2,
                                 won=w, pl=(w - cost) / cost))           # units for 1 unit staked
    return pd.DataFrame(rows)


def main():
    gs = games()
    old = [g for g in gs if g["day"] < FIT_BEFORE]
    model = {}
    for w in ("early", "close"):
        x = [g for g in old if g[w]]
        model[w] = fit(shape([g[w] for g in x]), np.array([g["both"] for g in x]))
        new = [g for g in gs if g["day"] >= FIT_BEFORE and g[w]]
        p, y = chance(model[w], [g[w] for g in new]), np.array([g["both"] for g in new])
        q = pd.qcut(p, 5, labels=False)
        print(f"fair chance, {w}: fitted on {len(x)} games; on {len(new)} later games", " ".join(f"{100 * p[q == k].mean():.0f}%>{100 * y[q == k].mean():.0f}%" for k in range(5)))
    with open(SAVED, encoding="utf-8") as f:
        ms = [json.loads(z) for z in f]
    pairs, lost = match(ms, gs)
    bad = [m["ticker"] for m, g in pairs if (m["result"] == "yes") != bool(g["both"])]
    pairs = [(m, g) for m, g in pairs if m["ticker"] not in set(bad)]
    print(len(ms), "markets,", len(pairs), "matched,", len(lost), "not matched,", len(bad), "result disagrees (dropped)")
    print("  ", ascii(lost[:40]), bad[:6])
    t = offers(pairs, model)
    t.to_csv(os.path.join(os.path.dirname(SAVED), "btts_offers.csv"), index=False)
    out = []
    for w, a in t.groupby("when"):
        first, last = a.day.min(), a.day.max()
        n_two = ((pd.Timestamp(last) - pd.Timestamp(first)).days + 1) / 14
        for name, d in [(f"every {s}", a[a.side == s]) for s in ("yes", "no")] + [(f"fair by {m:.0%}+", a[a.edge >= m]) for m in MARGINS]:
            if len(d) < 5:
                out.append(dict(when=w, bet=name, bets=len(d)))
                continue
            lo, hi = V.roi_range(d.day.to_numpy(), d.pl.to_numpy(), np.ones(len(d)))
            out.append(dict(when=w, bet=name, bets=len(d), won=d.won.mean(), needed=d.cost.mean(), units=d.pl.sum(), two_weeks=d.pl.sum() / n_two, roi=d.pl.mean(), lo=lo, hi=hi))
    d = t[(t.when == "early") & (t.edge >= 0)]
    W.show("early price below fair", d.day.to_numpy(str), 1 / d.cost.to_numpy(), d.pl.to_numpy())
    y = t[t.side == "yes"]
    print("games with a price:", dict(y.groupby("when").ticker.nunique()), t.day.min(), t.day.max())
    for w, a in y.groupby("when"):
        print(w, "who is closer to the results? Kalshi's middle price", round(float(((a.mid - a.won) ** 2).mean()), 4), "our fair chance", round(float(((a.fair - a.won) ** 2).mean()), 4), "(lower is better)")
    print(pd.DataFrame(out).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
