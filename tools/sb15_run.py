"""Fifteen sports-betting approaches, walked forward a month at a time (backtest/sb15.py).

    python tools/sb15_run.py             # the table; saves .odds_cache/sb15_results.json
    python tools/sb15_run.py --boot 1000 # fewer bootstrap draws (faster)

Reads only the saved lab datasets and the version-1 logs. No network, no credits.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import sb15 as S  # noqa: E402

OUT = os.path.join(S.ROOT, ".odds_cache", "sb15_results.json")


def line(r):
    rk = f"{r['rank']:>2}" if r.get("rank") else " -"
    return (f"{rk} {r['id']:<4} {r['name'][:62]:<62} {r['net']:>+8.1f} {r['flat_net']:>+8.1f} {r['roi']:>+6.1f}% {r['win_rate']:>5.1f}% "
            f"{r['bets']:>6} {r['avg_odds']:>5.2f} {r['max_drawdown']:>7.1f} {r['boot_p05']:>+8.1f} {r['boot_p95']:>+8.1f} "
            f"{r['t_monthly']:>+5.2f} {r['months_up']:>2}/{r['test_months']:<2} ({r['months_bet']:>2} bet) "
            f"{r['first_half']:>+7.1f} {r['second_half']:>+7.1f} {r['end_bankroll_usd']:>8.0f}{' BUST' if r['bust'] else ''}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=4000)
    a = ap.parse_args()
    t0 = time.time()
    out = S.run(boot=a.boot)
    i = out["info"]
    print(f"{i['offers']} offers, {i['book_rows']} all-books rows, {i['v1_picks']} version-1 picks "
          f"({i['v1_first_day']} to {i['v1_last_day']})")
    print(f"months {i['months'][0]} to {i['months'][-1]}; history only through {i['months'][i['warmup'] - 1]}; "
          f"bets from {i['first_test_month']} ({i['test_months']} test months)")
    print(f"a sharp line move is known for {i['offers_with_move']} offers ({i['offers_with_move_test_months']} in the test months, "
          f"in {i['test_months_with_a_move']} of them); an exchange price for {i['offers_with_exchange']}; "
          f"pushes among the offers: {i['pushes_in_offers']}")
    head = (f"{'rk':>2} {'id':<4} {'approach':<62} {'net u':>8} {'flat u':>8} {'ROI':>7} {'win':>6} {'bets':>6} {'odds':>5} "
            f"{'max dd':>7} {'luck 5%':>8} {'luck95%':>8} {'t':>5} {'months up':<15} {'1st half':>7} {'2nd half':>7} {'bank $':>8}")
    print("\n=== Ranked on net units (test months, limits applied) ===")
    print(head)
    for k in out["order"]:
        print(line(out["results"][k]))
    print("\n=== Variants and references (not ranked) ===")
    print(head)
    for r in out["results"].values():
        if not r["ranked"]:
            print(line(r))
    print("\n=== Earlier results, recomputed by the lab's own conventions ===")
    for k, v in out["sanity"].items():
        print(f"  {k:<58} {v['n']:>6} bets {v['net']:>+8.1f}u   earlier: {v['expected_n']} bets {v['expected_net']:+.1f}u")
    for k, v in out["notes"].items():
        print(f"  note {k}: {v}")
    print("\n=== Bookmakers quoting a different bet from the sharp book (from prices alone) ===")
    for x in out["other_market_books"]:
        print("  " + ", ".join(f"{k} {v}" for k, v in x.items()))
    lead = out["info"]["threshold_keys"].get("15", {})
    print("\n=== Ensemble: leading approaches by month (decided from earlier months) ===")
    for m in i["months"][i["warmup"]:]:
        print(f"  {m}: {', '.join(lead.get(m, [])) or 'none'}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=lambda o: sorted(o) if isinstance(o, set) else float(o))
    print(f"\nsaved {OUT}   ({time.time() - t0:.0f}s)")
