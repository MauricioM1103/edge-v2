"""Looking for structure, not just rules, in two years of offers.

    python tools/lab_books.py     # once: every book's price for every offer (spends nothing)
    python tools/lab_math.py

  1. Is the sharp line right?           results against Pinnacle's no-vig chance, by price, sport and market
  2. Does anything add to it?           a win model on top of the sharp line: other books, exchanges, line moves,
                                        home / over, favourite or long shot. Fitted on 18 months, read on 6.
  3. Prices that beat the sharp line    every book, by how far the price beats it, and which books
  4. Every factor, one at a time        return by segment with a false-discovery control, then the next 6 months

A finding counts only if it is there in the first 18 months AND again in the
last 6. With hundreds of segments looked at, a few will look good by luck
alone; step 4 says how many that would be.
"""
import collections
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L  # noqa: E402

DEV_END = "2026-06-10"
#: The offshore books in the saved snapshots that take US players. (Bovada, LowVig and BetUS are not in this data.)
US_BOOKS = ("BetOnline.ag", "MyBookie.ag", "GTbets", "Everygame", "BetAnything", "BetAnySports")
EXCH = ("Betfair", "Matchbook")
CANON = {"h2h": "home", "spreads": "home", "totals": "over"}


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def zscore(wins, probs):
    """(observed - expected) wins, in standard deviations, if `probs` were the true chances."""
    exp = sum(probs)
    var = sum(p * (1 - p) for p in probs)
    return (wins - exp) / math.sqrt(var) if var > 0 else 0.0


def pval(z):
    return math.erfc(abs(z) / math.sqrt(2))


def bets_score(bets):
    """bets: [(dec, won, fair)] or [(dec, won, fair, market key)] at one unit each. Luck is judged against the
    sharp chance, not 1/price. With a market key, bets on different sides of one market are treated as one
    position (only one side can win), so two sides of the same game are not counted as two independent bets."""
    n = len(bets)
    if not n:
        return None
    net = sum((b[0] - 1) if b[1] else -1.0 for b in bets)
    exp = sum(b[2] * b[0] - 1 for b in bets)
    groups = collections.defaultdict(list)
    for i, b in enumerate(bets):
        groups[b[3] if len(b) > 3 else i].append(b)
    var = 0.0
    for g in groups.values():
        k = len(g)
        rest = max(0.0, 1.0 - sum(b[2] for b in g))                 # no side in the group wins
        mean = sum(b[2] * (b[0] - k) for b in g) + rest * (-k)
        var += sum(b[2] * (b[0] - k) ** 2 for b in g) + rest * k * k - mean * mean
    sd = math.sqrt(max(var, 0.0))
    return {"n": n, "net": net, "roi": net / n * 100, "expected": exp / n * 100, "sd": sd, "z_vs_sharp": (net - exp) / sd if sd else 0.0,
            "z_vs_zero": net / sd if sd else 0.0, "wins": sum(b[1] for b in bets)}


def fmt(s):
    if not s:
        return "no bets"
    return (f"{s['n']:>5} bets  {s['net']:+7.1f}u  {s['roi']:+5.1f}%  (sharp line expected {s['expected']:+5.1f}%)  "
            f"luck +/-{1.645 * s['sd']:5.1f}u  z {s['z_vs_zero']:+.2f}")


def fit(X, y, l2=1.0, iters=30):
    """Ridge logistic by Newton steps. X includes its own intercept column(s)."""
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + l2 * w
        H = (X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    p = 1 / (1 + np.exp(-X @ w))
    cov = np.linalg.inv((X * (p * (1 - p))[:, None]).T @ X + l2 * np.eye(X.shape[1]))
    return w, np.sqrt(np.diag(cov))


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


if __name__ == "__main__":
    rows = L.load("books")
    dev = [r for r in rows if r["day"] <= DEV_END]
    hold = [r for r in rows if r["day"] > DEV_END]
    print(f"{len(rows)} offers in {len({r['game_id'] for r in rows})} games, {rows[0]['day']} to {rows[-1]['day']}; "
          f"first 18 months {len(dev)}, last 6 months {len(hold)}")
    out = {}

    # ------------------------------------------------------------ 1
    print("\n=== 1. Is the sharp line right? (one side per game and market: home, or over) ===")
    canon = [r for r in rows if r["side"] == CANON[r["market"]]]
    z = zscore(sum(r["w"] for r in canon), [r["fair"] for r in canon])
    print(f"  all {len(canon)}: won {sum(r['w'] for r in canon) / len(canon) * 100:.2f}%, the line said "
          f"{sum(r['fair'] for r in canon) / len(canon) * 100:.2f}%  (z {z:+.2f})")
    out["calibration"] = {"all": {"n": len(canon), "z": round(z, 2)}}
    for mk in ("h2h", "spreads", "totals"):
        for sp in ("mlb", "nhl", "nba", "ncaaf", "nfl", "epl"):
            xs = [r for r in canon if r["market"] == mk and r["sport"] == sp]
            if len(xs) < 150:
                continue
            z = zscore(sum(r["w"] for r in xs), [r["fair"] for r in xs])
            zd = zscore(sum(r["w"] for r in xs if r["day"] <= DEV_END), [r["fair"] for r in xs if r["day"] <= DEV_END])
            zh = zscore(sum(r["w"] for r in xs if r["day"] > DEV_END), [r["fair"] for r in xs if r["day"] > DEV_END])
            print(f"  {CANON[mk]:>4} {mk:<7} {sp:<5} {len(xs):>5}: won {sum(r['w'] for r in xs) / len(xs) * 100:5.1f}% vs line "
                  f"{sum(r['fair'] for r in xs) / len(xs) * 100:5.1f}%  z {z:+.2f}   (first 18m {zd:+.2f}, last 6m {zh:+.2f})")
            out["calibration"][f"{mk}/{sp}"] = {"n": len(xs), "z": round(z, 2), "z_dev": round(zd, 2), "z_hold": round(zh, 2)}
    print("  by how likely the line makes it (every side of every moneyline):")
    ml = [r for r in rows if r["market"] == "h2h"]
    for lo, hi in ((0, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, .7), (.7, .8), (.8, 1.01)):
        xs = [r for r in ml if lo <= r["fair"] < hi]
        if xs:
            z = zscore(sum(r["w"] for r in xs), [r["fair"] for r in xs])
            print(f"    line {lo * 100:3.0f}-{min(hi, 1) * 100:3.0f}%: {len(xs):>5} sides, won {sum(r['w'] for r in xs) / len(xs) * 100:5.1f}% vs "
                  f"{sum(r['fair'] for r in xs) / len(xs) * 100:5.1f}%  z {z:+.2f}")

    # ------------------------------------------------------------ 2
    print("\n=== 2. Does anything add to the sharp line? (win model, fitted on the first 18 months) ===")
    names = ["sharp line (1 = taken as is)", "other books disagree", "exchanges disagree", "line moved toward (per pt)",
             "number moved toward (per pt)", "is the home side", "is the over", "is a moneyline", "hours before start (per 10)"]

    def design(rs):
        X, y = [], []
        for r in rs:
            lf = logit(r["fair"])
            X.append([lf, (logit(r["cons"]) - lf) if r["cons"] else 0.0, (logit(r["ex"]) - lf) if r["ex"] else 0.0,
                      (r["move_pp"] or 0.0) if not r.get("move_pt") else 0.0, r.get("move_pt") or 0.0,
                      1.0 if r["side"] == "home" else 0.0, 1.0 if r["side"] == "over" else 0.0,
                      1.0 if r["market"] == "h2h" else 0.0, r["lead_h"] / 10.0])
            y.append(r["w"])
        return np.array(X), np.array(y, dtype=float)

    cd = [r for r in canon if r["day"] <= DEV_END]
    ch = [r for r in canon if r["day"] > DEV_END]
    Xd, yd = design(cd)
    Xh, yh = design(ch)
    w, se = fit(Xd, yd, l2=1.0)
    wh, seh = fit(Xh, yh, l2=1.0)
    print(f"  {'factor':<34} {'first 18m':>10} {'z':>6}   {'last 6m':>8} {'z':>6}")
    model = {}
    for i, nm in enumerate(names):
        z1 = (w[i] - (1.0 if i == 0 else 0.0)) / se[i]
        z2 = (wh[i] - (1.0 if i == 0 else 0.0)) / seh[i]
        print(f"  {nm:<34} {w[i]:>+10.3f} {z1:>+6.2f}   {wh[i]:>+8.3f} {z2:>+6.2f}")
        model[nm] = {"dev": round(float(w[i]), 4), "z_dev": round(float(z1), 2), "hold": round(float(wh[i]), 4), "z_hold": round(float(z2), 2)}
    base = logloss(np.array([r["fair"] for r in ch]), yh)
    mine = logloss(1 / (1 + np.exp(-Xh @ w)), yh)
    print(f"  on the last 6 months the fitted model's error is {mine:.5f} against {base:.5f} for the sharp line alone "
          f"({'better' if mine < base else 'worse'} by {abs(mine - base):.5f})")
    out["model"] = {"coef": model, "logloss_model": round(mine, 5), "logloss_sharp": round(base, 5)}

    # Betting the model: every side, at the best price among books you can use, when the model makes it worth 2%+.
    def model_prob(r):
        X, _ = design([r])
        return float(1 / (1 + np.exp(-X @ w))[0])

    def best(r, books=None):
        ps = [(d, b) for b, d in r["books"].items() if b not in EXCH and (books is None or b in books)]
        return max(ps) if ps else (None, None)

    print("  betting the model on the last 6 months (it never saw them), best price at books open to US players.")
    print("  It was fitted on home sides and overs, so only those are bet; in practice this is 'home or over, close to the start':")
    for thr in (0.0, 0.02, 0.04):
        bets = []
        seen = set()
        for r in hold:
            d, _ = best(r, US_BOOKS)
            if d and r["side"] == CANON[r["market"]] and (r["game_id"], r["market"]) not in seen and model_prob(r) * d - 1 >= thr:
                seen.add((r["game_id"], r["market"]))
                bets.append((d, r["w"], r["fair"]))
        print(f"    model sees {thr * 100:.0f}%+ value: {fmt(bets_score(bets))}")
        out["model"][f"hold_bets_{thr}"] = bets_score(bets)

    # ------------------------------------------------------------ 3
    print("\n=== 3. Prices that beat the sharp line ===")
    for label, books in (("any of the ~30 books (many are not open to US players)", None), ("books open to US players", US_BOOKS)):
        print(f"  {label}; best price on each side, bet when it beats the line by at least:")
        for thr in (0.0, 0.01, 0.02, 0.03, 0.05):
            row = []
            for part in (dev, hold):
                bets = [(d, r["w"], r["fair"]) for r in part for d, _ in [best(r, books)] if d and r["fair"] * d - 1 >= thr]
                row.append(bets_score(bets))
            print(f"    {thr * 100:>3.0f}%: first 18m {fmt(row[0])}")
            print(f"          last 6m   {fmt(row[1])}")
            out.setdefault("beat_sharp", {})[f"{'all' if books is None else 'us'}_{thr}"] = {"dev": row[0], "hold": row[1]}
    print("  the same 1%+ rule at US books, split by price (whole two years); and the sharp book's own prices, every offer:")
    for lo, hi in ((1.0, 2.0), (2.0, 3.0), (3.0, 5.0), (5.0, 99.0)):
        mine = [(d, r["w"], r["fair"]) for r in rows for d, _ in [best(r, US_BOOKS)] if d and lo <= d < hi and r["fair"] * d - 1 >= 0.01]
        pin = [(r["pin"], r["w"], r["fair"], (r["game_id"], r["market"])) for r in rows if lo <= r["pin"] < hi]
        print(f"    price {lo:g} to {hi:g}: beats the line  {fmt(bets_score(mine))}")
        print(f"                    Pinnacle itself  {fmt(bets_score(pin))}")
        out.setdefault("by_price", {})[f"{lo}-{hi}"] = {"beats_line": bets_score(mine), "pinnacle": bets_score(pin)}
    print("  book by book, every price that beats the line by 2%+ (whole two years):")
    per = collections.defaultdict(list)
    quoted = collections.Counter()
    for r in rows:
        for b, d in r["books"].items():
            quoted[b] += 1
            if r["fair"] * d - 1 >= 0.02:
                per[b].append((d, r["w"], r["fair"], r["day"]))
    out["books"] = {}
    for b, bets in sorted(per.items(), key=lambda kv: -len(kv[1])):
        if len(bets) < 60:
            continue
        s = bets_score([x[:3] for x in bets])
        sd_ = bets_score([x[:3] for x in bets if x[3] <= DEV_END])
        sh_ = bets_score([x[:3] for x in bets if x[3] > DEV_END])
        us = "US" if b in US_BOOKS else "exch" if b in EXCH else "  "
        print(f"    {b:<18} {us:<4} beats it on {len(bets) / quoted[b] * 100:4.1f}% of prices: {s['n']:>4} bets {s['roi']:+6.1f}% "
              f"(expected {s['expected']:+5.1f}%) z {s['z_vs_zero']:+.2f} | first 18m {sd_['roi'] if sd_ else 0:+6.1f}% "
              f"({sd_['n'] if sd_ else 0}), last 6m {sh_['roi'] if sh_ else 0:+6.1f}% ({sh_['n'] if sh_ else 0})")
        out["books"][b] = {"all": s, "dev": sd_, "hold": sh_}

    # ------------------------------------------------------------ 4
    print("\n=== 4. Every factor, one at a time (best US price on each offer) ===")

    def facts(r):
        d, _ = best(r, US_BOOKS)
        f = {"sport": r["sport"], "market": r["market"], "side": r["side"] if r["side"] in ("home", "away", "over", "under", "draw") else "other",
             "price": "under 1.5" if d < 1.5 else "1.5-1.9" if d < 1.9 else "1.9-2.1" if d < 2.1 else "2.1-3" if d < 3 else "3+",
             "lead": "under 3h" if r["lead_h"] < 3 else "3-8h" if r["lead_h"] < 8 else "8-24h" if r["lead_h"] < 24 else "24h+",
             "weekday": "weekend" if r["weekday"] >= 5 else "weekday", "month": r["day"][5:7],
             "books vs line": "n/a" if r["cons"] is None else "books higher 1pt+" if r["cons"] - r["fair"] >= .01 else
             "books lower 1pt+" if r["cons"] - r["fair"] <= -.01 else "agree",
             "exchange vs line": "n/a" if r["ex"] is None else "exch higher 1pt+" if r["ex"] - r["fair"] >= .01 else
             "exch lower 1pt+" if r["ex"] - r["fair"] <= -.01 else "agree",
             "gap": "beats line" if r["fair"] * d >= 1 else "within 2%" if r["fair"] * d >= .98 else "2-4% under" if r["fair"] * d >= .96 else "4%+ under"}
        return f

    priced = [(r, best(r, US_BOOKS)[0]) for r in rows]
    priced = [(r, d, facts(r)) for r, d in priced if d]
    segs = collections.defaultdict(lambda: ([], []))
    keys = list(priced[0][2])
    for r, d, f in priced:
        part = 0 if r["day"] <= DEV_END else 1
        for k in keys:
            segs[(f"{k}={f[k]}",)][part].append((d, r["w"], r["fair"], (r["game_id"], r["market"])))
        for i, k1 in enumerate(keys):
            for k2 in keys[i + 1:]:
                segs[(f"{k1}={f[k1]}", f"{k2}={f[k2]}")][part].append((d, r["w"], r["fair"], (r["game_id"], r["market"])))
    tested = []
    for key, (a, b) in segs.items():
        if len(a) >= 150 and len(b) >= 50:
            sa, sb = bets_score(a), bets_score(b)
            tested.append((key, sa, sb, pval(sa["z_vs_sharp"])))
    tested.sort(key=lambda t: t[3])
    m = len(tested)
    cut = max([i for i, t in enumerate(tested) if t[3] <= 0.10 * (i + 1) / m], default=-1)
    passed = tested[:cut + 1]                                                    # Benjamini-Hochberg at 10%
    xs = np.array([t[1]["z_vs_sharp"] for t in tested])
    ys = np.array([t[2]["z_vs_sharp"] for t in tested])
    corr = float(np.corrcoef(xs, ys)[0, 1])
    print(f"  {m} segments with enough bets in both periods (one factor, or two together).")
    print(f"  results against what the sharp line expected: by luck alone about {m * 0.05:.0f} would look 'significant' at 5%; "
          f"{sum(1 for t in tested if t[3] < 0.05)} do.")
    print(f"  after the false-discovery control (10%): {len(passed)} pass.")
    print(f"  do segments that beat the line in the first 18 months beat it again in the last 6? correlation {corr:+.3f} "
          f"(0 = no carry-over, 1 = full)")
    pos = [t for t in tested if t[1]["net"] > 0]
    print(f"  {len(pos)} segments made money in the first 18 months; {sum(1 for t in pos if t[2]['net'] > 0)} of those did again in the last 6.")
    print("  the 12 furthest from the sharp line's expectation in the first 18 months, either way, and what followed:")
    for key, sa, sb, p in tested[:12]:
        print(f"    {' & '.join(key):<52} first 18m {sa['n']:>5} bets {sa['roi']:+5.1f}% (exp {sa['expected']:+5.1f}%, z {sa['z_vs_sharp']:+.2f})"
              f"   last 6m {sb['n']:>4} bets {sb['roi']:+5.1f}% (exp {sb['expected']:+5.1f}%, z {sb['z_vs_sharp']:+.2f})")
    both = [t for t in tested if t[1]["net"] > 0 and t[2]["net"] > 0 and t[1]["z_vs_zero"] > 1 and t[2]["z_vs_zero"] > 0.5]
    both.sort(key=lambda t: -(t[1]["z_vs_zero"] + t[2]["z_vs_zero"]))
    print(f"  segments profitable in BOTH periods with some strength ({len(both)}); the strongest:")
    for key, sa, sb, p in both[:12]:
        print(f"    {' & '.join(key):<52} first 18m {sa['n']:>5} bets {sa['net']:+6.1f}u {sa['roi']:+5.1f}% z {sa['z_vs_zero']:+.2f}"
              f"   last 6m {sb['n']:>4} bets {sb['net']:+6.1f}u {sb['roi']:+5.1f}% z {sb['z_vs_zero']:+.2f}")
    out["scan"] = {"segments": m, "nominal_5pct": sum(1 for t in tested if t[3] < 0.05), "fdr_pass": len(passed), "carry_over": round(corr, 3),
                   "profitable_dev": len(pos), "profitable_both": sum(1 for t in pos if t[2]["net"] > 0),
                   "both_strong": [{"segment": list(k), "dev": a, "hold": b} for k, a, b, _ in both[:12]]}
    path = os.path.join(L.LAB_DIR, "books_math.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    print("\nsaved", path)
