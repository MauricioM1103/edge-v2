"""Run the three crew backtests and save the figures the tabs show.

    python tools/crew_backtest.py

Reads saved files only (no network, no credits): the lab's prices in
.odds_cache/lab/ and the version 1 app's prediction files. Both exist only on
the PC that made them, so the result, data/crew_backtest.json, ships with the app.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from apis.team_mapping import same_team  # noqa: E402
from backtest import crews as C, lab as L  # noqa: E402

V1 = os.environ.get("FIRST_PITCH_REPO") or os.path.join(os.path.expanduser("~"), "first-pitch")
FILES = {"mlb": "mlb_multi", "nhl": "nhl", "epl": "soccer_epl", "nfl": "nfl_multi"}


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

    rows = C.join([o for o in L.load("two_years_wide") if C.START <= o["day"] <= C.END], preds, same)
    out = C.run(rows)
    bad = C.count_problems(out)
    if bad:
        print("Not saved. The bets differ from the design:\n  " + "\n  ".join(bad))
        return 1
    print("saved", C.save(out), os.path.getsize(C.OUT), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
