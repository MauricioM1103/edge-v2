"""Run the three crew backtests and save the figures the tabs show.

    python tools/crew_backtest.py            # the three-year window, by season; the app does not read it
    python tools/crew_backtest.py --design   # the dates of the December 22 design: what the tabs show

Reads saved files only (no network, no credits): the lab's prices in
.odds_cache/lab/ and the version 1 app's prediction files. Both exist only on
the PC that made them, so the design's result, data/crew_backtest.json, ships with the app.
The window's result goes to .odds_cache/crew_backtest_3y.json.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from apis.team_mapping import same_team  # noqa: E402
from backtest import crews as C, lab as L, window as W  # noqa: E402

V1 = os.environ.get("FIRST_PITCH_REPO") or os.path.join(os.path.expanduser("~"), "first-pitch")
FILES = {"mlb": "mlb_multi", "nhl": "nhl", "epl": "soccer_epl", "nfl": "nfl_multi"}
OUT = os.path.join(ROOT, ".odds_cache", "crew_backtest_3y.json")


def main() -> int:
    preds = {}
    for sp, name in FILES.items():
        with open(os.path.join(V1, f"{name}_backtest_cache.json"), encoding="utf-8") as f:
            preds[sp] = json.load(f)["predictions"]
    memo = {}

    def same(a, b):
        if (a, b) not in memo:
            memo[(a, b)] = a.lower() == b.lower() or bool(same_team(a, b))
        return memo[(a, b)]

    if "--design" not in sys.argv[1:]:
        return window(C.join(W.us_rows("two_years_wide"), preds, same))
    rows = C.join([o for o in L.load("two_years_wide") if C.START <= o["day"] <= C.END], preds, same)
    out = C.run(rows)
    bad = C.count_problems(out)
    if bad:
        print("Not saved. The bets differ from the design:\n  " + "\n  ".join(bad))
        return 1
    print("saved", C.save(out), os.path.getsize(C.OUT), "bytes")
    return 0


def window(rows) -> int:
    out = C.run(rows, W.START, max(o["day"] for o in rows))
    arms = {f"handicapper: {k}": v for k, v in C.handicapper_arms(rows).items()}
    arms.update({f"trial {sp}: {k}": v for sp, a in C.trial_arms(rows).items() for k, v in a.items()})
    arms.update({f"factory: {k}": v for k, v in C.factory_arms(rows).items()})
    out["seasons"] = {k: W.show(k, [b["day"] for b in v], [b["dec"] for b in v], [b["pl"] for b in v]) for k, v in arms.items()}
    t = out["tests"]
    res = {"handicapper, agrees minus disagrees": t["handicapper"]["result"], **{f"trial {sp}, model minus form": x["result"] for sp, x in t["trial"].items()},
           **{f"factory, {k} minus as it is": x for k, x in t["factory"]["results"].items()}}
    print()
    for k, x in res.items():
        print(f"{k:<40}" + ("too few to say" if x["diff"] is None else f"{x['diff']:+.1f} points a bet ({x['lo']:+.1f} to {x['hi']:+.1f}), {x['verdict']}"))
    print("saved", C.save(out, OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
