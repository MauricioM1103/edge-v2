"""Walk-forward backtests: every choice is made from earlier games only.

    python tools/lab_walk.py

The three years (backtest/window.py) are walked a calendar month at a time. Before each month every
method may look at all the games that finished before that month began - to
fit a model, to choose settings, to decide whether a rule has earned a bet -
and nothing later. It then bets that month with those choices frozen. The
record starts with the first saved month: a method that has to learn sits out
until its own minimum of past games is met. Months of 2024 with no saved prices
are skipped, not counted.

That is different from the split in lab_run.py, where a rule is found once and
read once. Here nothing about a month's results can leak into the choice of
what to bet in it.

  A. the agent                 as it runs today; with its settings re-chosen each month from the past;
                               and with sports dropped or kept on their own past record
  B. win model                 the sharp line plus other books, exchanges, moves, home/over, time to start; refitted monthly
  C. best-looking segments     each month, bet the segments that looked best up to then
  D. named rules               the patterns found earlier, bet only from the month their own past record earned it
"""
import collections
import itertools
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backtest import lab as L, window as D3  # noqa: E402
import lab_math as M  # noqa: E402

WARMUP = 6          # months of history before the first bet, unless a caller says otherwise
FROM = 0            # what this tool uses: every method has its own minimum of past bets
EXCH = M.EXCH


def months(rows):
    return sorted({r["day"][:7] for r in rows})


def walk(rows, choose, warmup=WARMUP):
    """choose(past rows, this month's rows) -> bets for the month. Returns {month: bets}. `past` is every row
    dated before the month; the function never sees anything else."""
    ms = months(rows)
    by = collections.defaultdict(list)
    for r in rows:
        by[r["day"][:7]].append(r)
    out, past = {}, []
    for i, m in enumerate(ms):
        if i >= warmup:
            out[m] = choose(past, by[m])
        past = past + by[m]
    return out


# ---------------------------------------------------------------- scoring
def lab_score(bets):
    return L.score(bets)


def tally(per_month, score):
    """Whole-record score plus how the months went."""
    allb = [b for m in sorted(per_month) for b in per_month[m]]
    s = score(allb)
    nets = [score(per_month[m]) for m in sorted(per_month)]
    played = [x for x in nets if x and x["n"]]
    return s, sum(1 for x in played if x["net"] > 0), len(played), len(per_month)


def show(name, per_month, score, kind):
    s, up, played, total = tally(per_month, score)
    if not s or not s["n"]:
        print(f"  {name:<58} no bets in {total} months")
        return {"n": 0, "months": total}
    luck = s["luck"] if kind == "lab" else 1.645 * s["sd"]
    z = s["z"] if kind == "lab" else s["z_vs_zero"]
    flag = "beyond luck" if s["net"] > luck else "below luck" if s["net"] < -luck else "inside luck"
    print(f"  {name:<58}{s['n']:>5} bets {s['net']:+7.1f}u {s['roi']:+5.1f}%  luck +/-{luck:5.1f}u  z {z:+.2f}  "
          f"{up} of {played} months up{'' if played == total else f' ({total - played} with no bet)'}  {flag}")
    seasons = {}
    for m in sorted(per_month):
        seasons.setdefault(D3.season(m + "-01"), []).extend(per_month[m])
    seasons = {k: score(b) for k, b in seasons.items() if b}
    print("      " + "   ".join(f"{k}: {x['n']} bets {x['net']:+.1f}u {x['roi']:+.1f}%" for k, x in seasons.items()))
    return {"n": s["n"], "net": round(s["net"], 2), "roi": round(s["roi"], 2), "luck": round(luck, 2), "z": round(z, 2),
            "months_up": up, "months_bet": played, "months": total,
            "seasons": {k: {"n": x["n"], "net": round(x["net"], 2), "roi": round(x["roi"], 2)} for k, x in seasons.items()}}


# ---------------------------------------------------------------- A. the agent
GRID = [dict(price_min=lo, price_max=hi, max_gap=gap, form=form, checks_against=chk)
        for (lo, hi), gap, form, chk in itertools.product(
            ((1.40, 1.90), (1.50, 2.05), (1.60, 2.05), (1.60, 2.25), (1.70, 2.10), (1.80, 2.50)),
            (1.0, 1.5, 2.5), (("supports",), ("supports", "neutral")), (2, None))]


def tuned_agent(rows, min_bets=100, warmup=WARMUP):
    """Each month: the grid setting with the best record on earlier games (by z, at least `min_bets` bets);
    no bets if nothing has a positive record yet. Picks are per game and per day, so running a setting once
    over all rows and slicing by date is the same as running it on each slice."""
    picks = [L.agent(**dict(L.AGENT_NOW, **g))(rows) for g in GRID]
    ms = months(rows)
    out, chosen = {}, {}
    for i, m in enumerate(ms):
        if i < warmup:
            continue
        best, best_z = None, 0.0
        for k, p in enumerate(picks):
            s = L.score([b for b in p if b["day"][:7] < m])
            if s["n"] >= min_bets and s["z"] > best_z:
                best, best_z = k, s["z"]
        chosen[m] = best
        out[m] = [b for b in picks[best] if b["day"][:7] == m] if best is not None else []
    return out, chosen


def sport_gate(min_bets=30):
    """The agent as it runs, but a sport is bet in a month only if the agent's own earlier picks in that sport
    are not losing (or it has fewer than `min_bets` of them, when it is given the benefit of the doubt)."""
    pick = L.agent(**L.AGENT_NOW)

    def choose(past, month):
        rec = collections.defaultdict(list)
        for b in pick(past):
            rec[b["sport"]].append(b["pl"])
        ok = {sp for sp in {r["sport"] for r in month} if len(rec[sp]) < min_bets or sum(rec[sp]) >= 0}
        return [b for b in pick(month) if b["sport"] in ok]
    return choose


# ---------------------------------------------------------------- B. win model
def best(r, books=M.US_BOOKS):
    ps = [d for b, d in r["books"].items() if b not in EXCH and (books is None or b in books)]
    return max(ps) if ps else None


def design(rs):
    X = []
    for r in rs:
        lf = M.logit(r["fair"])
        X.append([lf, (M.logit(r["cons"]) - lf) if r["cons"] else 0.0, (M.logit(r["ex"]) - lf) if r["ex"] else 0.0,
                  (r["move_pp"] or 0.0) if not r.get("move_pt") else 0.0, r.get("move_pt") or 0.0,
                  1.0 if r["side"] == "home" else 0.0, 1.0 if r["side"] == "over" else 0.0,
                  1.0 if r["market"] == "h2h" else 0.0, r["lead_h"] / 10.0])
    return np.array(X, dtype=float).reshape(-1, 9)


def model_month(threshold):
    def choose(past, month):
        tr = [r for r in past if r["side"] == M.CANON[r["market"]]]
        te = [r for r in month if r["side"] == M.CANON[r["market"]] and best(r)]
        if len(tr) < 500 or not te:
            return []
        w, _ = M.fit(design(tr), np.array([r["w"] for r in tr], dtype=float), l2=1.0)
        p = 1 / (1 + np.exp(-design(te) @ w))
        return [(best(r), r["w"], r["fair"], (r["game_id"], r["market"])) for r, q in zip(te, p) if q * best(r) - 1 >= threshold]
    return choose


# ---------------------------------------------------------------- C. best-looking segments
def facts(r, d):
    return {"sport": r["sport"], "market": r["market"],
            "side": r["side"] if r["side"] in ("home", "away", "over", "under", "draw") else "other",
            "price": "under 1.5" if d < 1.5 else "1.5-1.9" if d < 1.9 else "1.9-2.1" if d < 2.1 else "2.1-3" if d < 3 else "3+",
            "lead": "under 3h" if r["lead_h"] < 3 else "3-8h" if r["lead_h"] < 8 else "8-24h" if r["lead_h"] < 24 else "24h+",
            "weekday": "weekend" if r["weekday"] >= 5 else "weekday",
            "books vs line": "n/a" if r["cons"] is None else "books higher" if r["cons"] - r["fair"] >= .01 else
            "books lower" if r["cons"] - r["fair"] <= -.01 else "agree",
            "exchange vs line": "n/a" if r["ex"] is None else "exch higher" if r["ex"] - r["fair"] >= .01 else
            "exch lower" if r["ex"] - r["fair"] <= -.01 else "agree"}


def keys_of(f):
    ks = list(f)
    one = [(f"{k}={f[k]}",) for k in ks]
    two = [(f"{a}={f[a]}", f"{b}={f[b]}") for i, a in enumerate(ks) for b in ks[i + 1:]]
    return one + two


def segment_month(top=3, min_bets=200, min_z=1.5, log=None):
    """Each month: score every one- and two-factor segment on earlier games, keep the `top` that made money
    with z >= `min_z` over at least `min_bets` bets, and bet every offer in them this month."""
    def choose(past, month):
        segs = collections.defaultdict(list)
        for r in past:
            d = best(r)
            if d:
                bet = (d, r["w"], r["fair"], (r["game_id"], r["market"]))
                for k in keys_of(facts(r, d)):
                    segs[k].append(bet)
        ranked = []
        for k, bets in segs.items():
            if len(bets) >= min_bets:
                s = M.bets_score(bets)
                if s["net"] > 0 and s["z_vs_zero"] >= min_z:
                    ranked.append((s["z_vs_zero"], k))
        picked = [k for _, k in sorted(ranked, reverse=True)[:top]]
        if log is not None:
            log.append(picked)
        if not picked:
            return []
        out, seen = [], set()
        for r in month:
            d = best(r)
            if d and (r["game_id"], r["market"]) not in seen and any(k in picked for k in keys_of(facts(r, d))):
                seen.add((r["game_id"], r["market"]))
                out.append((d, r["w"], r["fair"], (r["game_id"], r["market"])))
        return out
    return choose


# ---------------------------------------------------------------- D. named rules
RULES = {
    "baseball +1.5 run line": lambda r: r["sport"] == "mlb" and r["market"] == "spreads" and r["point"] == 1.5,
    "baseball -1.5 run line (the losing side)": lambda r: r["sport"] == "mlb" and r["market"] == "spreads" and r["point"] == -1.5,
    "hockey +1.5 puck line": lambda r: r["sport"] == "nhl" and r["market"] == "spreads" and r["point"] == 1.5,
    "NFL overs": lambda r: r["sport"] == "nfl" and r["market"] == "totals" and r["side"] == "over",
    "college football overs": lambda r: r["sport"] == "ncaaf" and r["market"] == "totals" and r["side"] == "over",
    "home moneyline, under 3h to start": lambda r: r["market"] == "h2h" and r["side"] == "home" and r["lead_h"] < 3,
    "baseball favourites under 1.50": lambda r: r["sport"] == "mlb" and r["market"] == "h2h" and (best(r) or 9) < 1.5,
    "price beats the sharp line by 1%+": lambda r: bool(best(r)) and r["fair"] * best(r) - 1 >= 0.01,
}


def rule_month(test, gate):
    """gate None: bet the rule every month. Otherwise bet it only once its own earlier record has at least
    100 bets, a profit, and z >= gate."""
    def choose(past, month):
        if gate is not None:
            s = M.bets_score([(best(r), r["w"], r["fair"], (r["game_id"], r["market"])) for r in past if best(r) and test(r)])
            if not s or s["n"] < 100 or s["net"] <= 0 or s["z_vs_zero"] < gate:
                return []
        return [(best(r), r["w"], r["fair"], (r["game_id"], r["market"])) for r in month if best(r) and test(r)]
    return choose


if __name__ == "__main__":
    out = {}
    wide = D3.us_rows("two_years_wide")
    ms = months(wide)
    print(f"agent data: {len(wide)} offers, {ms[0]} to {ms[-1]}, {len(ms)} months with prices")

    print("\n=== A. the agent ===")
    now = L.agent(**L.AGENT_NOW)
    out["agent as it runs today"] = show("as it runs today (settings fixed; chosen with hindsight)", walk(wide, lambda past, month: now(month), FROM), lab_score, "lab")
    tuned, chosen = tuned_agent(wide, warmup=FROM)
    out["agent, settings re-chosen monthly"] = show("settings re-chosen each month from earlier games", tuned, lab_score, "lab")
    used = collections.Counter(chosen.values())
    for k, n in used.most_common(3):
        g = GRID[k] if k is not None else None
        print(f"      {n:>2} months used: " + ("no setting had a winning record yet" if g is None else
              f"prices {g['price_min']:.2f}-{g['price_max']:.2f}, up to {g['max_gap']} pts behind the line, form {'/'.join(g['form'])}, "
              f"checks {'can veto' if g['checks_against'] else 'ignored'}"))
    out["agent, sports kept on their own record"] = show("sports kept or dropped on their own earlier record", walk(wide, sport_gate(), FROM), lab_score, "lab")
    from calc import desk as D
    focus = set(D.VARIANTS["focus"]["sports"])
    out["agent, trial sports only"] = show("NHL, NBA, college football only (the Desk trial; hindsight)",
                                          walk(wide, lambda past, month: [b for b in now(month) if b["sport"] in focus], FROM), lab_score, "lab")

    books = D3.us_rows("books")
    ms = months(books)
    print(f"\nall-books data: {len(books)} offers, {ms[0]} to {ms[-1]}; {len(ms)} months with prices; "
          f"best price among the six US-facing books")

    print("\n=== B. win model, refitted before every month (home sides and overs) ===")
    for thr in (0.0, 0.02, 0.04):
        out[f"model {thr}"] = show(f"model sees {thr * 100:.0f}%+ value", walk(books, model_month(thr), FROM), M.bets_score, "math")

    print("\n=== C. the best-looking segments so far, re-picked every month ===")
    for top, mz in ((1, 1.5), (3, 1.5), (3, 2.0), (10, 1.0)):
        log = []
        out[f"segments top{top} z{mz}"] = show(f"top {top} with z {mz}+ on earlier games", walk(books, segment_month(top, 200, mz, log), FROM), M.bets_score, "math")
        if top == 3 and mz == 1.5:
            c = collections.Counter(" & ".join(k) for p in log for k in p)
            print("      picked most often: " + "; ".join(f"{k} ({n} months)" for k, n in c.most_common(4)))

    print("\n=== D. named rules: every month, and only once their own earlier record had earned it (100+ bets, profit, z 1+) ===")
    for name, test in RULES.items():
        out[f"rule {name}"] = show(f"{name}: every month", walk(books, rule_month(test, None), FROM), M.bets_score, "math")
        out[f"rule {name} (earned)"] = show(f"{'':>{len(name) - 5}}       only once earned", walk(books, rule_month(test, 1.0), FROM), M.bets_score, "math")

    path = os.path.join(L.LAB_DIR, "walk_forward_3y.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=float)
    print("\nsaved", path)
