"""Write the season-by-season sportsbook backtest into the Obsidian vault.

    python tools/sb_seasons_run.py && python tools/sb_seasons_vault.py
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import vault_paths as V  # noqa: E402

SRC = os.path.join(ROOT, ".odds_cache", "sb_seasons_results.json")
NOTE = V.path(V.BACKTESTS, "Sportsbook by season.md")
NAMES = {"nfl": "NFL", "ncaaf": "College football", "nba": "NBA", "nhl": "NHL", "mlb": "MLB", "epl": "Premier League"}


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def cell(p):
    return f"{p['net']:+.1f} ({p['bets']})" if p["bets"] else "no bets"


if __name__ == "__main__":
    with open(SRC, encoding="utf-8") as f:
        R = json.load(f)
    rk, C, h, want = R["ranking"], R["cycles"], R["history"], R["wanted"]
    best = next(r for r in rk if r["id"] == R["best"])
    tested = sum(len(d["seasons"]) - 1 for d in R["sports"].values())
    L = ["---", "type: backtest", "family: sportsbook", f"date: {dt.date.today().isoformat()}", "games: ", f"best: \"{best['name']}\"", f"best_net_units: {best['net']}",
         "tags: [backtest, sportsbook, seasons]", "---", "", "# Sportsbook by season", "",
         f"The approaches of [[Sportsbook comparison]], judged a season at a time instead of a month at a time. Saved odds history: "
         f"{h['first_day']} to {h['last_day']}, {h['offers']:,} offers, six sports. Code: `backtest/sb_seasons.py`, `tools/sb_seasons_run.py`.", "",
         f"**{want['seasons']} seasons a sport and {want['cycles']} cycles were asked for. The saved history holds {tested} tested sport-seasons "
         f"(one or two a sport) and {sum(1 for w in C['windows'] if w['has_history'])} tested cycles.** Older odds have to be bought; "
         "the code uses whatever is on disk.", "",
         "## Rules", "",
         "- A season is the regular season and the playoffs (ESPN's season calendar). Preseason, spring training and off-season games are dropped. "
         "The Premier League feed holds league matches only.",
         "- A sport's season is bet with what was known from that sport's earlier seasons. Settings are chosen at the season boundary.",
         "- A sport's first season on disk has nothing before it: history only, shown with an asterisk, not ranked.",
         "- One bet a game and market, 5 units a bet, 25 units a day per sport, $15 a unit.", "",
         "## Seasons on disk", "",
         table(["sport", "season", "regular season starts", "playoffs end", "games on disk", "offers", "", "role"],
               [[NAMES[sp], s["label"], s["start"], s["end"], f"{s['first_game']} to {s['last_game']}", s["offers"],
                 "whole" if s["whole"] else "part", "history only" if i == 0 else "tested"]
                for sp, d in R["sports"].items() for i, s in enumerate(d["seasons"])]), "",
         "## All tested sport-seasons, ranked by net units", "",
         table(["#", "approach", "net units", "luck range", "bets", "return", "seasons up", "by sport"],
               [[r.get("rank", "-"), r["name"], f"{r['net']:+.1f}", f"{r['p05']:+.0f} to {r['p95']:+.0f}", r["bets"], f"{r['roi']:+.1f}%",
                 f"{r['seasons_up']}/{r['seasons']}", ", ".join(f"{NAMES[s]} {u:+.1f}" for s, u in r["by_sport"].items())] for r in rk]), "",
         "Rows without a rank are references (US-facing books only, and the bet-everything control).", ""]
    for sp, d in R["sports"].items():
        labs = [s["label"] + (" *" if i == 0 else "") for i, s in enumerate(d["seasons"])]
        rows = sorted(d["approaches"].values(), key=lambda v: -sum(p["net"] for p in v["periods"][1:]))
        L += [f"## {NAMES[sp]}", "", table(["approach"] + labs, [[v["name"]] + [cell(p) for p in v["periods"]] for v in rows]), ""]
    L += ["Net units (bets). * first season on disk, default settings, not ranked.", "",
          f"## The window: {want['most_of']} or more of the six sports in season", "",
          table(["cycle", "window", "days", "games on disk", "offers", "", "role"],
                [[w["cycle"], f"{w['start']} to {w['end']}", w["days"], f"{w['first_game']} to {w['last_game']}", w["offers"],
                  "whole" if w["whole"] else "part", "tested" if w["has_history"] else "no earlier games, not counted"] for w in C["windows"]]), "",
          "All sports together; a cycle is bet with what was known before its window opened.", "",
          table(["approach"] + [w["cycle"] for w in C["windows"]] + ["tested net", "luck range", "rest of the year"],
                [[("**" + v["name"] + "**") if k == R["best"] else v["name"]] + [cell(c) for c in v["cycles"]]
                 + [f"{v['net_tested']:+.1f}", f"{v['p05']:+.0f} to {v['p95']:+.0f}", f"{v['outside_window']:+.1f}"]
                 for k, v in sorted(C["approaches"].items(), key=lambda kv: -kv[1]["net_tested"])]), "",
          "The approach in bold is the best by season. The window results use the same games as the season results, so they are not a second, independent test.", "",
          "## Not run by season", "", *[f"- Approach {k}: {v}." for k, v in R["skipped"].items()], "",
          "[[Dashboard]]"]
    with open(NOTE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    print(f"written: {NOTE}")
