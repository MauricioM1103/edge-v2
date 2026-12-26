"""Walk-forward test of the Handicapper agent.

    python tools/walkforward_agent.py                        # the three-year window by season, from the lab's saved prices
    python tools/walkforward_agent.py --plan                 # snapshot count and credit cost, spends nothing
    python tools/walkforward_agent.py --max-credits 8000     # fetch (cached forever) and grade

The first form is the agent's own checklist and stakes on every saved price since August 2023 (backtest/window.py). It
spends nothing and leaves the picks the Desk reads alone. It has no weather check: that would need the network.

Periods of the other two: the last three months, and the same three months one year earlier.
"""
import argparse
import collections
import datetime as dt
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
from backtest import agent_walkforward as W  # noqa: E402


def line(label, s):
    if not s:
        return f"  {label:22} no bets"
    rng = f"{s['lo']:+.0f}% to {s['hi']:+.0f}%" if s.get("lo") is not None else "too few to say"
    return (f"  {label:22}{s['n']:5}  {s['wins']:4}-{s['losses']:<4}{('-' + str(s['pushes'])) if s['pushes'] else '':4}"
            f"{s['wins'] / max(1, s['wins'] + s['losses']) * 100:6.1f}%  flat {s['units']:+7.2f}u {s['roi']:+6.1f}%  ({rng})"
            f"  staked {s['agent_units']:+7.2f}u {s['agent_roi']:+6.1f}%  avg price {s['avg_dec']:.2f}")


def report(tag, r):
    b = r["bets"]
    print(f"\n=== {tag}: {r['start']} to {r['end']}")
    print(f"  {r['snapshots']} snapshots ({r['missing']} not fetched), {r['games']} games priced, "
          f"{r['candidates']} bets on offer, {r['picks']} picked, {r['ungraded']} could not be graded")
    print(f"  {'':22}{'bets':>5}  {'record':10}{'win%':>7}")
    print(line("ALL", W.summarize(b)))
    print(line("price and form only", W.summarize(r.get("base_bets") or [])))
    for name, key in (("by sport", lambda x: x["sport"]), ("by market", lambda x: x["market"]),
                      ("by month", lambda x: x["day"][:7]), ("by confidence", lambda x: f"conf {x['confidence']} ({x['units']:g}u)"),
                      ("by form", lambda x: f"form {x['form']}")):
        print(f"  -- {name}")
        groups = collections.defaultdict(list)
        for x in b:
            groups[key(x)].append(x)
        for k in sorted(groups):
            print(line(str(k), W.summarize(groups[k])))
    base = r.get("base_bets") or []
    print("  -- each extra check, on the price-and-form picks (before the checks decide anything)")
    for name in W.R.ORDER:
        for verdict in ("supports", "contradicts", "neutral", "unknown"):
            grp = [x for x in base if (x.get("reads") or {}).get(name) == verdict]
            if grp:
                print(line(f"{name} {verdict}", W.summarize(grp)))
    print("  -- checks for minus checks against, same picks")
    net = collections.defaultdict(list)
    for x in base:
        vs = list((x.get("reads") or {}).values())
        d = vs.count("supports") - vs.count("contradicts")
        net["+2 or more" if d >= 2 else "-2 or less" if d <= -2 else f"{d:+d}"].append(x)
    for k in ("+2 or more", "+1", "+0", "-1", "-2 or less"):
        if net.get(k):
            print(line(k, W.summarize(net[k])))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--max-credits", type=int, default=None)
    ap.add_argument("--step", type=int, default=2, help="daily sports: test every Nth day")
    ap.add_argument("--sports", default=",".join(W.PLAN))
    ap.add_argument("--end", default=dt.date.today().isoformat())
    a = ap.parse_args()
    if not a.plan and a.max_credits is None:
        from backtest import lab, window
        b = lab.handicapper(window.us_rows("two_years"))
        day, dec, pl, st = ([x[k] for x in b] for k in ("day", "dec", "pl", "_units"))
        window.show("The Handicapper, 1 unit a bet", day, dec, pl)
        window.show("The Handicapper, staked by confidence", day, dec, [p * s for p, s in zip(pl, st)], st)
        for k in ("sport", "market"):
            for v in sorted({x[k] for x in b}):
                g = [x for x in b if x[k] == v]
                window.show(f"{v}, 1 unit a bet", [x["day"] for x in g], [x["dec"] for x in g], [x["pl"] for x in g])
        sys.exit(0)
    end = dt.date.fromisoformat(a.end) - dt.timedelta(days=1)       # yesterday: today's games are not final
    start = end - dt.timedelta(days=91)
    sports = tuple(s for s in a.sports.split(",") if s in W.PLAN)
    periods = [("this year", start, end), ("a year earlier", start.replace(year=start.year - 1), end.replace(year=end.year - 1))]
    if a.plan:
        total = 0
        for tag, s, e in periods:
            look = dt.timedelta(days=W.form.DEFAULT_LOOKBACK + 2)
            fin = {sp: W.finals(sp, s - look, e + dt.timedelta(days=2)) for sp in sports}
            print(f"  {tag}: ESPN finals", {sp: len(v) for sp, v in fin.items()})
            plan = W.snapshots(s, e, sports, a.step, W.active_days(fin))
            need = sum(1 for sp, iso, _ in plan if not W._is_cached(W.espn.ODDS_API_SPORT_KEYS[sp], iso))
            total += need * W.COST
            print(f"{tag}: {s} to {e}: {len(plan)} snapshots, {need} to buy = {need * W.COST} credits",
                  dict(collections.Counter(sp for sp, _, _ in plan)))
        print(f"total to buy: {total} credits")
        sys.exit(0)
    budget = a.max_credits
    for tag, s, e in periods:
        r = W.run(s, e, sports, a.step, budget)
        budget -= r["spent"]
        print(f"[{tag}] spent {r['spent']} credits; saved {W.save(tag.replace(' ', '_'), r)}")
        report(tag, r)
