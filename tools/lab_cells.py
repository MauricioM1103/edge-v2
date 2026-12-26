"""A separate filter for every sport and market, chosen from earlier games only.

    python tools/lab_cells.py            # the table, the walk-forward record and the no-edge comparison
    python tools/lab_cells.py --sims 0   # skip the comparison (faster)

There are 18 cells (6 sports x moneyline / handicap / total). In each cell a
filter is one or two plain conditions together - which side, the price band,
how the price sits against the sharp line, form, the extra checks, time to
start, what other books and the exchanges say. A filter's bets are its best
offer per game (best price against the sharp line).

Choosing: a filter's past return is shrunk toward zero (net / (bets + K)), so
a filter needs both a good return and enough bets; the best one is used if it
clears +1% after shrinking and has 60+ bets, otherwise the cell is not bet.

Honesty: (1) walk-forward - each month every cell re-chooses its filter from
games before that month and bets the month with it; (2) the same procedure is
run on made-up results drawn from the sharp line's own chances, where no
filter can have an edge, to see what the procedure "finds" from luck alone.
"""
import argparse
import collections
import itertools
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L, window as W  # noqa: E402

SPORTS = ("nfl", "ncaaf", "nba", "nhl", "mlb", "epl")
MARKETS = ("h2h", "spreads", "totals")
MARKET_NAME = {"h2h": "moneyline", "spreads": "handicap", "totals": "total"}
WARMUP = 6          # months of history before the first bet, unless a caller says otherwise
FROM = 0            # what this tool uses: a cell sits out until a filter has MIN_BETS past bets
K = 200.0           # shrinkage: a filter is scored as net / (bets + K)
MIN_BETS = 60
MIN_SHRUNK = 0.01   # +1% after shrinking

CONDITIONS = [
    ("home side", lambda r: r["side"] == "home"),
    ("away side", lambda r: r["side"] == "away"),
    ("draw", lambda r: r["side"] == "draw"),
    ("over", lambda r: r["side"] == "over"),
    ("under", lambda r: r["side"] == "under"),
    ("favourite", lambda r: r["market"] == "h2h" and r["is_fav"]),
    ("underdog", lambda r: r["market"] == "h2h" and not r["is_fav"] and r["side"] != "draw"),
    ("gets points", lambda r: r["market"] == "spreads" and (r["point"] or 0) > 0),
    ("lays points", lambda r: r["market"] == "spreads" and (r["point"] or 0) < 0),
    ("price under 1.60", lambda r: r["dec"] < 1.60),
    ("price 1.60-1.90", lambda r: 1.60 <= r["dec"] < 1.90),
    ("price 1.90-2.10", lambda r: 1.90 <= r["dec"] < 2.10),
    ("price 2.10-3.00", lambda r: 2.10 <= r["dec"] < 3.00),
    ("price 3.00+", lambda r: r["dec"] >= 3.00),
    ("price within 1.5 pts of the sharp line", lambda r: r["edge_pp"] >= -1.5),
    ("price at or better than the sharp line", lambda r: r["edge_pp"] >= 0),
    ("form supports", lambda r: r["form"] == "supports"),
    ("form not against", lambda r: r["form"] in ("supports", "neutral")),
    ("a check supports", lambda r: L.net_checks(r) >= 1),
    ("no check against", lambda r: L.net_checks(r) >= 0),
    ("under 3h to start", lambda r: r["lead_h"] < 3),
    ("3-8h to start", lambda r: 3 <= r["lead_h"] < 8),
    ("8h+ to start", lambda r: r["lead_h"] >= 8),
    ("other books rate it lower", lambda r: r.get("cons") is not None and r["cons"] - r["fair"] <= -0.01),
    ("other books rate it higher", lambda r: r.get("cons") is not None and r["cons"] - r["fair"] >= 0.01),
    ("exchanges rate it higher", lambda r: r.get("ex") is not None and r["ex"] - r["fair"] >= 0.01),
    ("exchanges rate it lower", lambda r: r.get("ex") is not None and r["ex"] - r["fair"] <= -0.01),
    ("weekend", lambda r: r.get("weekday") is not None and r["weekday"] >= 5),
    ("weekday", lambda r: r.get("weekday") is not None and r["weekday"] < 5),
]
NAMES = [n for n, _ in CONDITIONS]


def _agent(lo=1.60, hi=2.05, gap=1.5, form=("supports",), extra=None):
    def ok(r):
        return (lo <= r["dec"] <= hi and r["fair"] >= 0.46 and r["edge_pp"] >= -gap - 1e-9 and r["form"] in form
                and -L.net_checks(r) < 2 and (extra is None or extra(r)))
    return ok


#: A small family around the agent's own rules: the only thing a cell may choose between.
FAMILY = [
    ("the agent's rules as they are", _agent()),
    ("agent, prices from 1.50", _agent(lo=1.50)),
    ("agent, prices up to 2.25", _agent(hi=2.25)),
    ("agent, price within 1 pt of the sharp line", _agent(gap=1.0)),
    ("agent, form only has to be not against", _agent(form=("supports", "neutral"))),
    ("agent, and a check must support", _agent(extra=lambda r: L.net_checks(r) >= 1)),
]


def joined(wide, books):
    """The agent's offers with what the all-books data knows about the same offer."""
    idx = {(r["game_id"], r["market"], r["side"], r.get("point")): r for r in books}
    out = []
    for r in wide:
        b = idx.get((r["game_id"], r["market"], r["side"], r.get("point")), {})
        out.append(dict(r, cons=b.get("cons"), ex=b.get("ex"), weekday=b.get("weekday")))
    return out


def filters(pairs=True):
    fs = [()] + [(i,) for i in range(len(CONDITIONS))]
    if pairs:
        fs += list(itertools.combinations(range(len(CONDITIONS)), 2))
    return fs


def label(f):
    return " and ".join(NAMES[i] for i in f) if f else "every game"


class Cell:
    """One sport and market. `picks[f]` marks the rows filter f would bet: its best offer per game by price
    against the sharp line. Which row that is never depends on results, so it is worked out once."""

    def __init__(self, rows, months, fs, conditions=None):
        conditions = conditions or CONDITIONS
        rows = sorted(rows, key=lambda r: (r["game_id"], -r["edge_pp"]))
        self.rows = rows
        n = len(rows)
        self.pl = np.array([r["pl"] for r in rows], dtype=float)
        self.dec = np.array([r["dec"] for r in rows], dtype=float)
        mi = {m: i for i, m in enumerate(months)}
        self.month = np.array([mi[r["day"][:7]] for r in rows], dtype=int)
        gid = np.zeros(n, dtype=int)
        start = np.zeros(n, dtype=int)
        g = s = 0
        for i, r in enumerate(rows):
            if i and r["game_id"] != rows[i - 1]["game_id"]:
                g, s = g + 1, i
            gid[i], start[i] = g, s
        C = np.array([[bool(fn(r)) for _, fn in conditions] for r in rows], dtype=bool).reshape(n, len(conditions))
        self.fs = fs
        P = np.zeros((len(fs), n), dtype=bool)
        for k, f in enumerate(fs):
            m = np.ones(n, dtype=bool)
            for i in f:
                m &= C[:, i]
            cs = np.cumsum(m)
            before = cs - m
            P[k] = m & (cs - before[start] == 1)          # the first passing row in its game
        self.picks = P
        self.onehot = np.zeros((n, len(months)))
        self.onehot[np.arange(n), self.month] = 1.0
        self.n_month = P.astype(float) @ self.onehot      # filters x months: bets

    def nets(self, pl):
        return (self.picks * pl) @ self.onehot            # filters x months: units


def choose(n_cum, net_cum, k=K, min_bets=MIN_BETS, min_shrunk=MIN_SHRUNK, default=None):
    """Index of the filter to use given each filter's bets and units so far, or None for 'do not bet'.
    `default`: the filter to use while none has `min_bets` bets yet (None = wait)."""
    if default is not None and not (n_cum >= min_bets).any():
        return default
    score = np.where(n_cum >= min_bets, net_cum / (n_cum + k), -1.0)
    best = int(np.argmax(score))
    return best if score[best] >= min_shrunk else None


def walk(cells, pls, k=K, warmup=WARMUP, **kw):
    """{cell: [(month index, filter index or None)]} plus the bets as (cell, row index)."""
    plan, bets = {}, []
    for key, c in cells.items():
        net = c.nets(pls[key])
        ncum, netcum = np.cumsum(c.n_month, axis=1), np.cumsum(net, axis=1)
        plan[key] = []
        for m in range(warmup, c.onehot.shape[1]):
            none = np.zeros(len(ncum))
            f = choose(ncum[:, m - 1] if m else none, netcum[:, m - 1] if m else none, k, **kw)
            plan[key].append((m, f))
            if f is not None:
                bets += [(key, int(i)) for i in np.nonzero(c.picks[f] & (c.month == m))[0]]
    return plan, bets


def one_per_game(cells, bets):
    """A game can be picked in up to three cells; keep the one priced best against the sharp line."""
    best = {}
    for key, i in bets:
        r = cells[key].rows[i]
        cur = best.get(r["game_id"])
        if cur is None or r["edge_pp"] > cells[cur[0]].rows[cur[1]]["edge_pp"]:
            best[r["game_id"]] = (key, i)
    return list(best.values())


def total(cells, pls, bets):
    net = sum(pls[k][i] for k, i in bets)
    var = sum(cells[k].dec[i] - 1.0 for k, i in bets)
    return len(bets), float(net), math.sqrt(var)


def simulate(cells, rng):
    """Results redrawn from the sharp line's own chances: in each game and market one side wins with its
    no-vig chance. Pushes stay pushes. No filter can have an edge on these."""
    pls = {}
    for key, c in cells.items():
        groups = collections.defaultdict(list)
        for i, r in enumerate(c.rows):
            groups[r["game_id"]].append(i)
        pl = np.empty(len(c.rows))
        for idx in groups.values():
            u, lo = rng.random(), 0.0
            for i in idx:
                r = c.rows[i]
                hi = lo + r["fair"]
                pl[i] = 0.0 if r["pl"] == 0 else (r["dec"] - 1.0 if lo <= u < hi else -1.0)
                lo = hi
        pls[key] = pl
    return pls


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=200)
    a = ap.parse_args()
    rows = joined(W.us_rows("two_years_wide"), W.us_rows("books"))
    months = sorted({r["day"][:7] for r in rows})
    fs = filters()
    cells = {(sp, mk): Cell([r for r in rows if r["sport"] == sp and r["market"] == mk], months, fs)
             for sp in SPORTS for mk in MARKETS}
    real = {k: c.pl for k, c in cells.items()}
    print(f"{len(rows)} offers, {months[0]} to {months[-1]}; {len(cells)} cells, {len(fs)} filters each "
          f"({len(CONDITIONS)} conditions, alone or in pairs); bets from {months[FROM]}")

    # ---- walk-forward
    plan, bets = walk(cells, real, warmup=FROM)
    kept = one_per_game(cells, bets)
    n, net, sd = total(cells, real, kept)
    bym = collections.defaultdict(float)
    for k, i in kept:
        bym[cells[k].rows[i]["day"][:7]] += real[k][i]
    print("\n=== Walk-forward: every cell re-chooses its filter each month from earlier games ===")
    print(f"  all cells, one bet a game: {n} bets {net:+.1f}u {net / n * 100:+.1f}%  luck +/-{1.645 * sd:.1f}u  z {net / sd:+.2f}  "
          f"{sum(1 for v in bym.values() if v > 0)} of {len(bym)} months up")
    out = {"walk_forward": {"n": n, "net": round(net, 2), "roi": round(net / n * 100, 2), "luck": round(1.645 * sd, 2)}}
    show = lambda name, cs, pls, bs: W.show(name, [cs[k].rows[i]["day"] for k, i in bs], [cs[k].dec[i] for k, i in bs], [pls[k][i] for k, i in bs])
    out["walk_forward"].update(show("all cells, by season", cells, real, kept))
    print("  how sure is the choice? the same run with the shrinkage set looser and tighter, and with single conditions only:")
    for lab_, kk, pr in (("looser (K 100)", 100.0, True), ("tighter (K 500)", 500.0, True), ("single conditions only", K, False)):
        cs2 = cells if pr else {key: Cell(c.rows, months, filters(False)) for key, c in cells.items()}
        p2 = {key: c.pl for key, c in cs2.items()}
        _, b2 = walk(cs2, p2, kk, FROM)
        n2, net2, sd2 = total(cs2, p2, one_per_game(cs2, b2))
        print(f"    {lab_:<24} {n2:>5} bets {net2:+7.1f}u {net2 / max(n2, 1) * 100:+5.1f}%  luck +/-{1.645 * sd2:.1f}u")
        out[f"walk_forward {lab_}"] = {"n": n2, "net": round(net2, 2)}

    # ---- the table
    print("\n=== The method: the filter each cell would use from today (chosen on every saved month) ===")
    print(f"  {'cell':<26}{'filter':<62}{'all months (already seen)':>26}   {'walk-forward (not seen)':>26}")
    table = []
    for key, c in cells.items():
        net_all = c.nets(real[key])
        f = choose(c.n_month.sum(axis=1), net_all.sum(axis=1))
        wf = [i for k, i in bets if k == key]
        wn, wnet = len(wf), float(sum(real[key][i] for i in wf))
        months_bet = sum(1 for _, x in plan[key] if x is not None)
        name = f"{key[0]} {MARKET_NAME[key[1]]}"
        if f is None:
            seen = "do not bet"
            row = {"cell": name, "filter": None}
        else:
            fn, fnet = int(c.n_month[f].sum()), float(net_all[f].sum())
            seen = f"{fn:>4} bets {fnet:+6.1f}u {fnet / fn * 100:+5.1f}%"
            row = {"cell": name, "filter": [NAMES[i] for i in c.fs[f]], "n": fn, "net": round(fnet, 2), "roi": round(fnet / fn * 100, 2)}
        wtxt = f"{wn:>4} bets {wnet:+6.1f}u {wnet / wn * 100:+5.1f}%" if wn else f"no bets ({months_bet} months on)"
        print(f"  {name:<26}{(label(c.fs[f]) if f is not None else 'do not bet')[:60]:<62}{seen:>26}   {wtxt:>26}")
        row.update({"walk_n": wn, "walk_net": round(wnet, 2), "months_on": months_bet})
        table.append(row)
    out["table"] = table

    # ---- the tight version: a cell may only pick among six variants of the agent's rules, or sit out
    fam = [(i,) for i in range(len(FAMILY))]
    fcells = {key: Cell(c.rows, months, fam, FAMILY) for key, c in cells.items()}
    freal = {key: c.pl for key, c in fcells.items()}
    print("\n=== A tighter method: each cell picks among six variants of the agent's rules, or sits out ===")
    base = [(key, int(i)) for key, c in fcells.items() for i in np.nonzero(c.picks[0] & (c.month >= FROM))[0]]
    variants = (("agent's rules everywhere (no choosing)", None),
                ("cell must earn it: 40+ bets and +1% after shrinking", dict(min_bets=40)),
                ("agent's rules until a cell has 40 bets, then its best or out", dict(min_bets=40, default=0)),
                ("same, a cell is dropped only if clearly losing (below -1%)", dict(min_bets=40, default=0, min_shrunk=-0.01)))
    fam_runs = {}
    for name, kw in variants:
        fplan, fb = ({}, base) if kw is None else walk(fcells, freal, warmup=FROM, **kw)
        kept2 = one_per_game(fcells, fb)
        n2, net2, sd2 = total(fcells, freal, kept2)
        bm = collections.defaultdict(float)
        for k2, i in kept2:
            bm[fcells[k2].rows[i]["day"][:7]] += freal[k2][i]
        print(f"  {name:<62}{n2:>5} bets {net2:+7.1f}u {net2 / n2 * 100:+5.1f}%  luck +/-{1.645 * sd2:5.1f}u  z {net2 / sd2:+.2f}  "
              f"{sum(1 for v in bm.values() if v > 0)} of {len(bm)} months up")
        out[f"family {name}"] = {"n": n2, "net": round(net2, 2), "roi": round(net2 / n2 * 100, 2), "luck": round(1.645 * sd2, 2)}
        fam_runs[name] = (fplan, fb, kw)
        if kw is None:
            out[f"family {name}"].update(show(name, fcells, freal, kept2))
    fplan, fb, fkw = fam_runs[variants[2][0]]
    print("  cell by cell, for 'agent's rules until a cell has 40 bets, then its best or out':")
    print(f"  {'cell':<26}{'from today it would use':<46}{'all months (already seen)':>26}   {'walk-forward (not seen)':>26}  {'agent as is, same months':>26}")
    ftable = []
    for key, c in fcells.items():
        na, neta = c.n_month.sum(axis=1), c.nets(freal[key]).sum(axis=1)
        f = choose(na, neta, **fkw)
        wf = [i for k2, i in fb if k2 == key]
        wn, wnet = len(wf), float(sum(freal[key][i] for i in wf))
        ag = np.nonzero(c.picks[0] & (c.month >= FROM))[0]
        an, anet = len(ag), float(freal[key][ag].sum())
        name = f"{key[0]} {MARKET_NAME[key[1]]}"
        seen = "sit out" if f is None else f"{int(na[f]):>4} bets {neta[f]:+6.1f}u {neta[f] / max(na[f], 1) * 100:+5.1f}%"
        wtxt = f"{wn:>4} bets {wnet:+6.1f}u {wnet / wn * 100:+5.1f}%" if wn else "no bets"
        atxt = f"{an:>4} bets {anet:+6.1f}u {anet / an * 100:+5.1f}%" if an else "no bets"
        print(f"  {name:<26}{(FAMILY[f][0] if f is not None else 'sit out'):<46}{seen:>26}   {wtxt:>26}  {atxt:>26}")
        ftable.append({"cell": name, "use": FAMILY[f][0] if f is not None else None, "seen_n": int(na[f]) if f is not None else 0,
                       "seen_net": round(float(neta[f]), 2) if f is not None else 0, "walk_n": wn, "walk_net": round(wnet, 2),
                       "agent_n": an, "agent_net": round(anet, 2)})
    out["family_table"] = ftable

    # ---- no-edge comparison
    if a.sims:
        rng = np.random.default_rng(7)
        sims, seen_best = [], []
        for _ in range(a.sims):
            pls = simulate(cells, rng)
            _, b = walk(cells, pls, warmup=FROM)
            sn, snet, _ = total(cells, pls, one_per_game(cells, b))
            sims.append((sn, snet))
            tot_n = tot_net = 0.0
            for key, c in cells.items():
                na, neta = c.n_month.sum(axis=1), c.nets(pls[key]).sum(axis=1)
                f = choose(na, neta)
                if f is not None:
                    tot_n, tot_net = tot_n + na[f], tot_net + neta[f]
            seen_best.append((tot_n, tot_net))
        nets_ = np.array([s[1] for s in sims])
        real_seen_n = sum(r.get("n", 0) for r in table)
        real_seen_net = sum(r.get("net", 0) for r in table)
        sb = np.array([s[1] for s in seen_best])
        print(f"\n=== The same procedure on {a.sims} sets of made-up results where nothing has an edge ===")
        print(f"  walk-forward: made-up results averaged {nets_.mean():+.1f}u on {np.mean([s[0] for s in sims]):.0f} bets "
              f"(9 in 10 between {np.percentile(nets_, 5):+.1f}u and {np.percentile(nets_, 95):+.1f}u); the real result was {net:+.1f}u on {n}, "
              f"better than {np.mean(nets_ < net) * 100:.0f}% of them")
        print(f"  the table's 'already seen' column: the real filters total {real_seen_net:+.1f}u on {real_seen_n} bets; made-up results, "
              f"where every filter is worthless, average {sb.mean():+.1f}u (9 in 10 between {np.percentile(sb, 5):+.1f}u and "
              f"{np.percentile(sb, 95):+.1f}u); the real figure beats {np.mean(sb < real_seen_net) * 100:.0f}% of them")
        out["no_edge"] = {"sims": a.sims, "walk_mean": float(nets_.mean()), "walk_p05": float(np.percentile(nets_, 5)),
                          "walk_p95": float(np.percentile(nets_, 95)), "walk_beats": float(np.mean(nets_ < net)),
                          "seen_mean": float(sb.mean()), "seen_p95": float(np.percentile(sb, 95)), "seen_beats": float(np.mean(sb < real_seen_net))}
    path = os.path.join(L.LAB_DIR, "cells_3y.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    print("\nsaved", path)
