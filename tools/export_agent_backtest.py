"""Save a slim copy of the agent's walk-forward results into the repo.

The runs live in .odds_cache/wf_agent/ (local, not committed), so the hosted
app had no backtest to show. This keeps only the graded picks and the fields
the Desk reads, and writes them to data/agent_backtest/. Run it again after
re-running tools/walkforward_agent.py.

    python tools/export_agent_backtest.py
"""
import glob
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, ".odds_cache", "wf_agent")
DST = os.path.join(HERE, "data", "agent_backtest")
KEEP = ("sport", "market", "side", "point", "home_team", "away_team", "team", "day", "dec", "book",
        "price", "units", "confidence", "form", "reads", "pl", "pl_units", "score")
SUMMARY = ("start", "end", "snapshots", "games", "candidates", "picks", "ungraded")


def main() -> int:
    os.makedirs(DST, exist_ok=True)
    n = 0
    for path in sorted(glob.glob(os.path.join(SRC, "*.json"))):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        slim = {k: data.get(k) for k in SUMMARY}
        slim["bets"] = [{k: b.get(k) for k in KEEP if k in b} for b in (data.get("bets") or [])]
        out = os.path.join(DST, os.path.basename(path))
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(slim, f, separators=(",", ":"))
        print(f"{os.path.basename(path)}: {len(slim['bets'])} picks")
        n += len(slim["bets"])
    print(f"{n} picks written to data/agent_backtest/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
