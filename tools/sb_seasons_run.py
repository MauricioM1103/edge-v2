"""Run the season-by-season sportsbook backtest (backtest/sb_seasons.py) and print its tables.

    python tools/sb_seasons_run.py              # reads saved data only: no credits
    python tools/sb_seasons_run.py --calendar   # re-read the season calendar from ESPN first
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backtest import sb_seasons as Q    # noqa: E402

OUT = os.path.join(Q.ROOT, ".odds_cache", "sb_seasons_results_3y.json")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--calendar", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    R = Q.run(cal=Q.calendar(refresh=a.calendar))
    h = R["history"]
    print(f"\nsaved odds history: {h['first_day']} to {h['last_day']}, {h['offers']:,} offers; "
          f"outside a season and dropped: {', '.join(f'{k} {v}' for k, v in h['outside_a_season'].items() if v) or 'none'}")

    print(f"\n== seasons on disk (wanted {R['wanted']['seasons']} tested per sport)")
    for sp, d in R["sports"].items():
        for i, s in enumerate(d["seasons"]):
            tag = "history only" if i == 0 else "tested"
            print(f"  {sp:<6}{s['label']:<9}{s['start']} to {s['end']}   games on disk {s['first_game']} to {s['last_game']}"
                  f"   {s['offers']:>5} offers   {'whole' if s['whole'] else 'PART'}   {tag}")

    print("\n== each sport, season by season (net units; bets)")
    for sp, d in R["sports"].items():
        labs = [s["label"] for s in d["seasons"]]
        print(f"\n  {sp}   " + "".join(f"{l + (' *' if i == 0 else ''):>20}" for i, l in enumerate(labs)))
        rows = sorted(d["approaches"].items(), key=lambda kv: -sum(p["net"] for p in kv[1]["periods"][1:]))
        for k, v in rows:
            print(f"   {k:>4} {v['name'][:44]:<44}" + "".join(f"{p['net']:>+10.1f} ({p['bets']:>4})  " for p in v["periods"]))
    print("  * first season on disk: nothing earlier to choose settings from, defaults used, not ranked")

    print("\n== all tested sport-seasons, ranked by net units")
    print(f"  {'#':>2} {'approach':<52}{'net':>8}{'range':>18}{'bets':>7}{'roi%':>7}{'up':>7}   by sport")
    for r in R["ranking"]:
        print(f"  {str(r.get('rank', '-')):>2} {r['name'][:50]:<52}{r['net']:>+8.1f}{f'{r[chr(112) + chr(48) + chr(53)]:+.0f} to {r[chr(112) + chr(57) + chr(53)]:+.0f}':>18}"
              f"{r['bets']:>7}{r['roi']:>+7.1f}{str(r['seasons_up']) + '/' + str(r['seasons']):>7}   "
              + ", ".join(f"{s} {u:+.1f}" for s, u in r["by_sport"].items()))
    best = R["best"]
    print(f"\n  best: {best}  {next(r['name'] for r in R['ranking'] if r['id'] == best)}")

    print("\n== every season from August 1, 2023, all sports, first seasons at preset settings: units (bets)")
    names = sorted({s["season"] for c in R["window"].values() for s in c["seasons"]})
    print(f"  {'':<7}{'units':>8}{'bets':>7}{'roi%':>7}{'likely':>18}{'luck':>6}" + "".join(f"{s:>19}" for s in names))
    for k, c in sorted(R["window"].items(), key=lambda kv: -kv[1].get("units", 0)):
        if c["bets"]:
            by, likely = {s["season"]: s for s in c["seasons"]}, f"{c['low']:+.1f} to {c['high']:+.1f}"
            print(f"  {k:<7}{c['units']:>+8.1f}{c['bets']:>7}{c['roi']:>+7.1f}{likely:>18}{c['luck']:>6.0%}"
                  + "".join(f"{by[s]['units']:>+11.1f} ({by[s]['bets']:>4}) " if s in by else f"{'-':>19}" for s in names))

    C = R["cycles"]
    print(f"\n== the window with {R['wanted']['most_of']}+ of {len(Q.SPORTS)} sports in season (wanted {R['wanted']['cycles']} cycles)")
    for w in C["windows"]:
        print(f"  {w['cycle']}: {w['start']} to {w['end']} ({w['days']} days)   games on disk {w['first_game']} to {w['last_game']}, "
              f"{w['offers']} offers, {'whole' if w['whole'] else 'PART'}, {'tested' if w['has_history'] else 'no earlier games: defaults, not counted'}")
    print(f"\n  {'approach':<54}" + "".join(f"{w['cycle']:>18}" for w in C["windows"]) + f"{'tested net':>12}{'range':>16}{'rest of year':>14}")
    for k, v in sorted(C["approaches"].items(), key=lambda kv: -kv[1]["net_tested"]):
        mark = ">>" if k == best else "  "
        print(f"{mark}{k:>4} {v['name'][:48]:<49}" + "".join(f"{c['net']:>+10.1f} ({c['bets']:>4})  " for c in v["cycles"])
              + f"{v['net_tested']:>+10.1f}{f'{v[chr(112) + chr(48) + chr(53)]:+.0f} to {v[chr(112) + chr(57) + chr(53)]:+.0f}':>16}{v['outside_window']:>+14.1f}")

    print("\nnot run by season: " + "; ".join(f"{k} ({v})" for k, v in R["skipped"].items()))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(R, f, indent=1)
    print(f"\nsaved to {OUT}; {time.time() - t0:.0f}s")
