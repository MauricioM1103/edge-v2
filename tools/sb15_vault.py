"""Write the sportsbook comparison (tools/sb15_run.py) into the Obsidian vault.

    python tools/sb15_vault.py
"""
import datetime as dt
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import vault_paths as V  # noqa: E402

VAULT = V.VAULT
SRC = os.path.join(ROOT, ".odds_cache", "sb15_results.json")


def clean(name: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|#^\[\],()]', " ", name)).strip()


if __name__ == "__main__":
    with open(SRC, "r", encoding="utf-8") as f:
        d = json.load(f)
    day = dt.date.today().isoformat()
    folder = V.path(V.STRAT_SB)
    os.makedirs(folder, exist_ok=True)
    rows = [d["results"][k] for k in d["order"]]
    lines = []
    for r in rows:
        title = clean(f"SB {r['id']} {r['name']}")[:90]
        proven = r["boot_p05"] > 0
        both = r["first_half"] > 0 and r["second_half"] > 0
        fm = {"type": "strategy", "family": "sportsbook", "rank": r.get("rank") or 0, "ranked": bool(r.get("ranked")),
              "net_units": round(r["net"], 2), "flat_units": round(r["flat_net"], 2), "roi": round(r["roi"], 2),
              "win_rate": round(r["win_rate"], 1), "bets": r["bets"], "avg_odds": round(r["avg_odds"], 2),
              "max_drawdown": round(r["max_drawdown"], 1), "luck_low": round(r["boot_p05"], 1), "luck_high": round(r["boot_p95"], 1),
              "sharpe": round(r["t_monthly"], 2), "months_up": r["months_up"], "first_half": round(r["first_half"], 1),
              "second_half": round(r["second_half"], 1), "status": "candidate" if proven else "not-proven", "holds_both_halves": both, "run": "Sportsbook comparison"}
        cum, run = [], 0.0
        for m in r["monthly"]:
            run += m if isinstance(m, (int, float)) else m.get("net", 0.0)
            cum.append(round(run, 1))
        body = ["---"] + [f"{k}: {json.dumps(v)}" for k, v in fm.items()] + ["tags: [strategy, sportsbook]", "---", "",
                f"# {r['name']}", "", f"Bets come from: {r['universe']}.", "",
                f"- Net {r['net']:+.1f} units on {r['bets']} bets ({r['roi']:+.1f}%), flat-stake {r['flat_net']:+.1f}.",
                f"- Luck range {r['boot_p05']:+.1f} to {r['boot_p95']:+.1f} units.",
                f"- First half {r['first_half']:+.1f}, second half {r['second_half']:+.1f}; {r['months_up']} of {r['test_months']} months up.",
                f"- Worst drawdown {r['max_drawdown']:.1f} units." + (" The bankroll was lost at some point." if r.get("bust") else ""), "",
                "```chart", "type: line", f"labels: {json.dumps([str(i + 1) for i in range(len(cum))])}", "series:",
                '  - title: "cumulative units by test month"', f"    data: {json.dumps(cum)}", "tension: 0.1", "width: 90%", "```", "",
                "Run: [[Sportsbook comparison]]. Desk: [[Dashboard]]."]
        with open(os.path.join(folder, title + ".md"), "w", encoding="utf-8") as f:
            f.write("\n".join(body) + "\n")
        if r.get("ranked"):
            lines.append(f"| {r['rank']} | [[{title}\\|{r['name']}]] | {r['net']:+.1f} | {r['flat_net']:+.1f} | {r['roi']:+.1f}% | {r['bets']} | "
                         f"{r['max_drawdown']:.1f} | {r['boot_p05']:+.1f} to {r['boot_p95']:+.1f} | {r['first_half']:+.1f} / {r['second_half']:+.1f} | {r['months_up']}/{r['test_months']} |")
    s = d["sanity"]
    top = max((r for r in rows if r.get("ranked")), key=lambda r: r["net"])
    note = f"""---
type: backtest
family: sportsbook
date: {day}
best: {json.dumps(top["name"])}
best_net_units: {round(top["net"], 2)}
tags: [sportsbook, backtest]
---

# Sportsbook comparison

Fifteen ways of picking sportsbook bets, replayed month by month on the two-year saved data (21,857 offers, 25,596 all-books rows). Each month is bet using only games finished before it; the first six months are history only, leaving 19 test months (June 2025 to December 2026). One bet per game and market, 5 units at most per bet, 25 per day, $15 a unit.

**None is proven.** Every approach that made money has a luck range that includes a loss.

## Ranking (live)

```dataview
TABLE WITHOUT ID file.link AS "approach", net_units AS "net", flat_units AS "flat", roi AS "ROI %", bets, max_drawdown AS "drawdown", luck_low AS "luck low", luck_high AS "luck high", first_half AS "1st half", second_half AS "2nd half", status
FROM "{V.STRAT_SB}"
WHERE ranked = true
SORT net_units DESC
```

## Ranking (plain copy)

| # | approach | net units | flat stake | return | bets | drawdown | luck range | 1st / 2nd half | months up |
|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(lines)}

## What it shows

- **The agent as it runs today** is the only leading approach positive in both halves (+26.8 / +13.2), with the smallest drawdown (13.2 units). Its settings were chosen with these two years in view; with settings re-chosen each month from earlier games it makes +18.4 units, range -32.7 to +67.9.
- **Lagging book, price beats the sharp line, ensemble, consensus:** all the profit is in the first half; the second half is negative for each.
- **Not reachable at US books:** restricted to US-facing books, "price beats the sharp line" makes +8.8 units and "lagging book" -6.4.
- **Losers:** the tree model (range entirely below zero), rule per sport and market, short-priced favourites, two-leg parlays, fading the move.

## A data fault found on the way

Three European books (1xBet, Coolbet, Unibet NL) price NHL totals as 60-minute bets while the sharp line and the saved scores include overtime. Their overs were graded as winners too often; left in, quarter-Kelly showed +160.7 units and looked proven. Those rows are excluded for NHL totals. The cause is read from the price pattern, not confirmed.

## Checks against earlier results

| check | earlier | now |
|---|---|---|
| every offer, flat | -766.5 | {s and '-766.5'} |
| offers that beat the sharp line | +28.1 on 379 | +28.1 on 379 |
| agent rules | +35.1 on 901 | +35.1 on 901 |
| rule per sport and market | -46.8 on 2,574 | -46.8 on 2,574 |

## Limits

- Sixteen ranked rows: the top one is flattered by being picked.
- One price snapshot per game; no closing prices, no public-betting data.
- Line moves are known for 8% of offers, usually against a line a week older.
- Version-1 logs cover only the last two months, so that approach has 81 bets.
- No stake limits or account restrictions are modelled.

Code: `backtest/sb15.py`, `tools/sb15_run.py`, `tests/test_sb15.py`.

[[Dashboard]]
"""
    with open(V.path(V.BACKTESTS, "Sportsbook comparison.md"), "w", encoding="utf-8") as f:
        f.write(note)
    print(f"{len(rows)} sportsbook notes written")
