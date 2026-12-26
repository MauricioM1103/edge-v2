"""Run every method in the strategy lab and pick one honestly.

    python tools/lab_run.py                     # dataset "two_years"
    python tools/lab_run.py --name on_disk

Three years, cut at the season (backtest/window.py): 2023-24 and 2024-25 train,
2025-26 selects, 2026-27 so far is held out (see backtest/lab.py). The winner is
chosen on the select span only, among methods with enough bets there, by how
far its profit sits outside what luck explains (z), not by raw return: a 30%
return on 40 bets is noise. The holdout is then read once.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L, window as W  # noqa: E402

BAND = dict(min_dec=1.60, max_dec=2.05)
MIN_SELECT_BETS = 150


def fixed_methods():
    m = {
        "Every offer, one per game (pays the margin)": L.rule(),
        "Handicapper agent as it runs today": L.handicapper,
        "Price 1.60-2.05 only": L.rule(**BAND),
        "Price 1.60-2.05, form backs it": L.rule(**BAND, form=("supports",)),
        "Price 1.60-2.05, form backs it, 8 a day": L.rule(**BAND, form=("supports",), per_day=8),
        "Price 1.60-2.05, form against it (fade form)": L.rule(**BAND, form=("contradicts",)),
        "Form backs it, any price": L.rule(form=("supports",)),
        "Sharp line moved toward the bet": L.rule(need={"move": "supports"}),
        "Sharp line moved toward the bet, price 1.60-2.05": L.rule(**BAND, need={"move": "supports"}),
        "Sharp line moved away from the bet (fade the move)": L.rule(need={"move": "contradicts"}),
        "Exchange price agrees": L.rule(need={"exchange": "supports"}),
        "Rated form backs it": L.rule(need={"rated": "supports"}),
        "Rated form backs it, price 1.60-2.05": L.rule(**BAND, need={"rated": "supports"}),
        "Rest edge backs it": L.rule(need={"rest": "supports"}),
        "Two or more checks for, net": L.rule(min_checks=2),
        "Two or more checks for, net, price 1.60-2.05": L.rule(**BAND, min_checks=2),
        "No check against, form backs it, price 1.60-2.05": L.rule(**BAND, form=("supports",), min_checks=0,
                                                                    avoid={k: "contradicts" for k in L.READS}),
        "Favourites 1.40-1.90": L.rule(min_dec=1.40, max_dec=1.90, fav=True),
        "Underdogs 2.05-3.50": L.rule(min_dec=2.05, max_dec=3.50, fav=False),
        "Totals only, price 1.60-2.05": L.rule(**BAND, markets=("totals",)),
        "Spreads only, price 1.60-2.05": L.rule(**BAND, markets=("spreads",)),
        "Moneyline only, price 1.60-2.05": L.rule(**BAND, markets=("h2h",)),
    }
    m["Favourites 1.25-1.60"] = L.rule(min_dec=1.25, max_dec=1.60, fav=True)
    m["Home side or over, price 1.60-2.05"] = L.rule(**BAND, rank=lambda b: 1.0 if b["side"] in ("home", "over") else 0.0)
    for sp in ("nfl", "ncaaf", "epl", "nba", "nhl", "mlb"):
        m[f"{sp.upper()} only, price 1.60-2.05, form backs it"] = L.rule(**BAND, sports=(sp,), form=("supports",))
    for e in (-1.0, -0.5):
        m[f"Price within {-e:g} pts of the sharp line"] = L.rule(min_edge=e)
        m[f"Price within {-e:g} pts of the sharp line, price 1.60-2.05"] = L.rule(**BAND, min_edge=e)
        m[f"Price within {-e:g} pts of the sharp line, form backs it"] = L.rule(min_edge=e, form=("supports",))
    for e in (0.0, 1.0, 2.0, 3.0):
        m[f"Price beats the sharp line by {e:g}+ pts"] = L.rule(min_edge=e)
        m[f"Price beats the sharp line by {e:g}+ pts, price 1.60-2.05"] = L.rule(**BAND, min_edge=e)
    m["Price beats the sharp line by 1+ pts, form backs it"] = L.rule(min_edge=1.0, form=("supports",))
    m["Price beats the sharp line by 1+ pts, no check against"] = L.rule(min_edge=1.0, avoid={k: "contradicts" for k in L.READS})
    m["Price beats the sharp line by 1+ pts, 1.40-3.00"] = L.rule(min_dec=1.40, max_dec=3.00, min_edge=1.0)
    m["Price beats the sharp line by 2+ pts, 1.40-3.00, 8 a day"] = L.rule(min_dec=1.40, max_dec=3.00, min_edge=2.0, per_day=8)
    return m


def fitted_methods(train):
    """Methods whose numbers come from `train` only."""
    seg = L.fit_segments(train)
    w = L.fit_logit(train)
    m = {}
    for t in (0.0, 0.02, 0.04):
        m[f"Learned segments, expected return {t * 100:g}%+"] = L.scored(lambda b, seg=seg: L.segment_score(seg, b), t)
        m[f"Learned segments, expected return {t * 100:g}%+, price 1.60-2.05, 8 a day"] = L.scored(
            lambda b, seg=seg: L.segment_score(seg, b), t, per_day=8, **BAND)
        m[f"Learned win model, value {t * 100:g}%+"] = L.scored(lambda b, w=w: L.logit_prob(w, b) * b["dec"] - 1.0, t)
        m[f"Learned win model, value {t * 100:g}%+, price 1.60-2.05, 8 a day"] = L.scored(
            lambda b, w=w: L.logit_prob(w, b) * b["dec"] - 1.0, t, per_day=8, **BAND)
    trees = L.fit_trees(train)
    if trees is not None:
        memo = {}

        def tree_value(b, trees=trees, memo=memo):
            return memo[id(b)]

        def with_scores(fn, trees=trees, memo=memo):
            def pick(rows):
                memo.clear()
                memo.update(L.tree_scores(trees, rows))
                return fn(rows)
            return pick
        for t in (0.0, 0.02, 0.04):
            m[f"Boosted trees, value {t * 100:g}%+"] = with_scores(L.scored(tree_value, t))
            m[f"Boosted trees, value {t * 100:g}%+, price 1.60-2.05, 8 a day"] = with_scores(L.scored(tree_value, t, per_day=8, **BAND))
    return m, seg, w


def line(name, s, width=62):
    if not s["n"]:
        return f"  {name[:width]:{width}}  no bets"
    flag = "beyond luck" if s["net"] > s["luck"] else "below luck" if s["net"] < -s["luck"] else ""
    return (f"  {name[:width]:{width}}{s['n']:6} {s['wins']:5}-{s['losses']:<5}{s['net']:+8.1f}u {s['roi']:+6.1f}%"
            f"  luck +/-{s['luck']:5.1f}u  z {s['z']:+5.2f}  {flag}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="two_years")
    ap.add_argument("--train-end", default=None)
    ap.add_argument("--select-end", default=None)
    a = ap.parse_args()
    rows = W.us_rows(a.name)
    days = sorted({r["day"] for r in rows})
    # default cut: the last season is held out, the one before it selects, earlier ones train; with fewer than
    # three seasons the first half trains, the third quarter selects and the last quarter is held out
    ss = sorted({W.season(d) for d in days})
    last = lambda s: max(d for d in days if W.season(d) == s)
    train_end = a.train_end or (last(ss[-3]) if len(ss) > 2 else days[len(days) // 2])
    select_end = a.select_end or (last(ss[-2]) if len(ss) > 2 else days[len(days) * 3 // 4])
    train, select, hold = L.split(rows, train_end, select_end)
    print(f"{len(rows)} offers, {days[0]} to {days[-1]}")
    print(f"train to {train_end}: {len(train)} offers | select to {select_end}: {len(select)} | holdout: {len(hold)}")

    methods = fixed_methods()
    fit, seg, w = fitted_methods(train)
    methods.update(fit)
    res = {}
    for name, fn in methods.items():
        res[name] = {"train": L.score(fn(train)), "select": L.score(fn(select))}

    print(f"\n=== SELECT span ({train_end} to {select_end}): every method, best first")
    order = sorted(methods, key=lambda k: res[k]["select"]["z"], reverse=True)
    for name in order:
        print(line(name, res[name]["select"]))
    eligible = [k for k in order if res[k]["select"]["n"] >= MIN_SELECT_BETS]
    winner = eligible[0]
    print(f"\n{len(methods)} methods tried. With that many, the best of them would sit about "
          f"z = +{(2 * __import__('math').log(len(methods))) ** 0.5:.1f} ahead by luck alone.")
    print(f"WINNER on select (at least {MIN_SELECT_BETS} bets): {winner}")

    # holdout: fitted methods are refitted on everything before it (train + select)
    fit2, seg2, w2 = fitted_methods(train + select)
    final = dict(fixed_methods(), **fit2)
    show = [winner, "Handicapper agent as it runs today", "Every offer, one per game (pays the margin)"] + eligible[1:6]
    seen = set()
    print(f"\n=== HOLDOUT ({select_end} onward): the winner, the baselines, and the next five from select")
    out = {}
    for name in show:
        if name in seen:
            continue
        seen.add(name)
        s = L.score(final[name](hold))
        out[name] = s
        print(line(("* " if name == winner else "  ") + name, s, 64))
    print("\n=== the winner, span by span")
    for tag, part in (("train", train), ("select", select), ("holdout", hold)):
        fn = final[winner] if tag == "holdout" else methods[winner]
        print(line(tag, L.score(fn(part)), 10))
    print("\n=== season by season (the winner was fitted on and chosen from the seasons before the last one)")
    seasons = {}
    for name in dict.fromkeys((winner, "Handicapper agent as it runs today")):
        parts = [(methods, train), (methods, select), (final, hold)]
        b = [x for ms, part in parts for x in ms[name](part)]
        seasons[name] = W.show(name, [x["day"] for x in b], [x["dec"] for x in b], [x["pl"] for x in b])
        h = final[name](hold)
        seasons[name]["holdout"] = W.show("   held-out season alone", [x["day"] for x in h], [x["dec"] for x in h], [x["pl"] for x in h])
    print("\n=== facts the learned win model leans on most (fitted on train + select)")
    for k, v in sorted(w2.items(), key=lambda kv: -abs(kv[1]))[:12]:
        print(f"  {k:32}{v:+.3f}")
    path = os.path.join(L.LAB_DIR, f"{a.name}_results_3y.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"train_end": train_end, "select_end": select_end, "winner": winner, "methods": len(methods),
                   "select": {k: res[k]["select"] for k in order}, "train": {k: res[k]["train"] for k in order},
                   "holdout": out, "seasons": seasons}, f, indent=1)
    print("\nsaved", path)
