"""Write the market-making research as an Obsidian vault (plain Markdown, from the saved results).

    python tools/mm_run.py        # first: produces .odds_cache/kalshi_mm_results.json
    python tools/mm_vault.py      # then: (re)writes "Kalshi Market Making Research/"

Open the folder in Obsidian as a vault. Notes carry YAML frontmatter, so with
the Dataview plugin the tables on Dashboard.md are live; the Charts plugin
draws the `chart` blocks; Templater uses the files in Templates/. Without the
plugins every note still reads as ordinary Markdown, because each live table
has a plain copy under it.

Strategy and backtest notes are regenerated on every run. Anything under
Research/Notes/ and Journal/ is yours and is never touched.
"""
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import mm_data as D  # noqa: E402

VAULT = os.path.join(D.ROOT, "Kalshi Market Making Research")
RESULTS = os.path.join(D.ROOT, ".odds_cache", "kalshi_mm_results.json")


def slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9 \-]", "", name).strip()


def write(rel: str, text: str, keep: bool = False) -> None:
    path = os.path.join(VAULT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if keep and os.path.exists(path):
        return
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.rstrip() + "\n")


def front(d: dict) -> str:
    out = ["---"]
    for k, v in d.items():
        if isinstance(v, list):
            out.append(f"{k}: [{', '.join(str(x) for x in v)}]")
        elif isinstance(v, bool):
            out.append(f"{k}: {str(v).lower()}")
        elif isinstance(v, str):
            out.append(f'{k}: "{v}"')
        elif isinstance(v, float):
            out.append(f"{k}: {v:.3f}")
        else:
            out.append(f"{k}: {v}")
    return "\n".join(out + ["---", ""])


def table(head, rows) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def chart(kind: str, labels, series: dict, title: str = "") -> str:
    lines = ["```chart", f"type: {kind}", "labels: [" + ", ".join(str(x) for x in labels) + "]", "series:"]
    for name, vals in series.items():
        lines += [f'  - title: "{name}"', "    data: [" + ", ".join(f"{v:.2f}" for v in vals) + "]"]
    lines += ["tension: 0.1", "width: 90%", "beginAtZero: true", "```"]
    return (f"**{title}**\n\n" if title else "") + "\n".join(lines)


if __name__ == "__main__":
    with open(RESULTS, "r", encoding="utf-8") as f:
        R = json.load(f)
    rows = R["rows"]
    today = dt.date.today().isoformat()
    run_id = f"{today} later-half comparison"
    C = R.get("central", "queue")

    # ---------------- strategies
    for i, r in enumerate(rows, 1):
        m, s, g = r[C], r["strict"], r["generous"]
        has = bool(m.get("markets"))
        fm = {"type": "strategy", "rank": i, "status": r.get("status", "tested"), "as_form": r["family"],
              "extends_reference_repo": bool(r.get("repo")),
              "net_units": m.get("units", 0.0), "net_units_strict": s.get("units", 0.0),
              "net_units_generous": g.get("units", 0.0), "fee_units": m.get("fee_units", 0.0),
              "cents_per_100": m.get("per_100", 0.0), "fill_rate": m.get("fill_rate", 0.0),
              "win_rate": m.get("win_rate", 0.0), "max_drawdown": m.get("drawdown", 0.0),
              "avg_inventory": m.get("avg_inv", 0.0), "turnover": int(m.get("turnover", 0)),
              "sharpe": m.get("sharpe", 0.0), "games": m.get("markets", 0), "earlier_half_units": r.get("earlier_units", 0.0),
              "run": run_id, "tags": ["strategy", "market-making"] + (["reference-repo"] if r.get("repo") else [])}
        defaults = R.get("defaults", {})
        changed = {k: v for k, v in r["params"].items() if defaults.get(k) != v}
        body = [front(fm), f"# {r['name']}", "", r.get("what", r["family"]), "",
                "## Settings", "", table(["setting", "value"], sorted(changed.items())) if changed else "Defaults.", "",
                "## Result on the later half", ""]
        if has:
            body += [table(["fill assumption", "net units", "fees (units)", "cents per 100 traded", "fill rate", "max drawdown", "avg inventory", "contracts traded"],
                           [[lab, f"{x['units']:+.2f}", f"{x['fee_units']:.2f}", f"{x['per_100']:+.1f}", f"{x['fill_rate'] * 100:.1f}%",
                             f"{x['drawdown']:.2f}", f"{x['avg_inv']:.1f}", f"{x['turnover']:.0f}"]
                            for lab, x in (("strict", s), ("queue model", m), ("generous", g)) if x.get("markets")]), "",
                     "By sport (queue model): " + ", ".join(f"{k[2:-4]} {v:+.2f}" for k, v in r["by_series"].items()), ""]
            if r.get("daily"):
                days = [d for d, _ in r["daily"]]
                cum, t = [], 0.0
                for _, u in r["daily"]:
                    t += u
                    cum.append(t)
                body += [chart("line", [f'"{d[5:]}"' for d in days], {"cumulative units": cum}, "Equity curve (queue model)"), ""]
        else:
            body += ["No games qualified on the later half.", ""]
        body += ["## Links", "", f"- Run: [[{run_id}]]", "- [[Dashboard]]"]
        write(f"Strategies/{slug(r['name'])}.md", "\n".join(body))

    # ---------------- the run
    rg, mo = R["regimes"], R["markout"]
    head = ["#", "approach", "net units", "strict", "generous", "fees", "c/100", "fill %", "drawdown", "avg inv", "traded", "games", "sharpe"]
    trs = []
    for i, r in enumerate(rows, 1):
        m = r[C]
        if not m.get("markets"):
            trs.append([i, f"[[{slug(r['name'])}]]", "no games"] + [""] * 10)
            continue
        trs.append([i, f"[[{slug(r['name'])}]]", f"{m['units']:+.2f}", f"{r['strict']['units']:+.2f}", f"{r['generous']['units']:+.2f}",
                    f"{m['fee_units']:.2f}", f"{m['per_100']:+.1f}", f"{m['fill_rate'] * 100:.1f}", f"{m['drawdown']:.2f}", f"{m['avg_inv']:.1f}",
                    f"{m['turnover']:.0f}", f"{m['traded']}/{m['markets']}", f"{m['sharpe']:+.2f}"])
    plain = table(head, trs)
    write(f"Backtests/{run_id}.md", front({"type": "backtest", "date": today, "games": R["games"], "earlier_half": R["train"],
                                           "later_half": R["test"], "unit_dollars": 15, "queue_depth": R.get("depth", 0),
                                           "best": slug(rows[0]["name"]), "best_net_units": rows[0][C].get("units", 0.0),
                                           "tags": ["backtest", "market-making"]}) + "\n".join([
        f"# {run_id}", "",
        f"{R['games']} Kalshi game markets, split by date: settings chosen on the earlier {R['train']}, results read on the later {R['test']}.",
        f"One unit is $15. Quotes rest for a minute; real trades decide fills. Queue model: an order that joins a price waits behind {R.get('depth', 0):,.0f} contracts.",
        "", "## Ranking", "", plain, "", "## The market itself", "",
        f"- Spread is 1c in {rg['spread_1c'] * 100:.0f}% of pre-game minutes, 2c in {rg['spread_2c'] * 100:.0f}%, 3c or more in {rg['spread_3c_plus'] * 100:.0f}%.",
        f"- Maker fee on a 10-contract round trip at 50c: {rg['round_trip_fee_c_at_50']:.1f}c per contract.",
        f"- Five minutes after the best bid is hit, the middle has moved {mo['after_bid_hit_c']:+.2f}c for the buyer; after the best ask is lifted, {mo['after_ask_lift_c']:+.2f}c for the seller.",
        "", "[[Dashboard]]"]))

    # ---------------- dashboard
    top = [r for r in rows if r[C].get("markets")][:8]
    dash = [front({"type": "dashboard", "updated": today, "tags": ["dashboard"]}), "# Kalshi market making: dashboard", "",
            f"Latest run: [[{run_id}]]. Findings: [[Findings]]. Recommendation: [[Recommendation]].", "",
            "Sportsbook betting, 15 approaches: [[Sportsbook comparison]]. Season by season: [[Sportsbook by season]].", "",
            "## Ranking (live, needs the Dataview plugin)", "", "```dataview",
            'TABLE WITHOUT ID file.link AS "approach", net_units AS "net units", net_units_strict AS "strict", net_units_generous AS "generous", '
            'fee_units AS "fees", fill_rate AS "fill rate", max_drawdown AS "drawdown", avg_inventory AS "avg inv", sharpe, as_form AS "form"',
            'FROM "Strategies"', "WHERE type = \"strategy\"", "SORT net_units DESC", "```", "",
            "## Ranking (plain copy)", "", plain, "",
            "## Reference-repo extensions only (live)", "", "```dataview",
            "TABLE net_units, max_drawdown, avg_inventory", 'FROM #reference-repo', "SORT net_units DESC", "```", "",
            chart("bar", [f'"{r["name"][:22]}"' for r in top],
                  {"queue model": [r[C]["units"] for r in top], "strict": [r["strict"]["units"] for r in top],
                   "generous": [r["generous"]["units"] for r in top]}, "Net units by fill assumption (needs the Charts plugin)"), "",
            "## Runs (live)", "", "```dataview", "TABLE date, games, best, best_net_units", 'FROM "Backtests"', "SORT date DESC", "```"]
    write("Dashboard.md", "\n".join(dash))
    write("Results/Ranking.md", front({"type": "results", "updated": today, "tags": ["results"]}) + f"# Ranking\n\nFrom [[{run_id}]].\n\n" + plain)

    # ---------------- templates (Templater) and the user's own space
    write("Templates/Strategy.md", "\n".join([
        "---", "type: strategy", "status: idea", 'as_form: ""', "extends_reference_repo: false", "net_units: 0", "net_units_strict: 0",
        "net_units_generous: 0", "fee_units: 0", "fill_rate: 0", "max_drawdown: 0", "avg_inventory: 0", "sharpe: 0", "games: 0",
        'created: <% tp.date.now("YYYY-MM-DD") %>', "tags: [strategy, market-making]", "---", "", "# <% tp.file.title %>", "",
        "## Idea", "", "## How it quotes", "", "## What would show it is wrong", "", "## Result", ""]), keep=True)
    write("Templates/Backtest.md", "\n".join([
        "---", "type: backtest", 'date: <% tp.date.now("YYYY-MM-DD") %>', "games: 0", "earlier_half: 0", "later_half: 0", "unit_dollars: 15",
        'best: ""', "best_net_units: 0", "tags: [backtest, market-making]", "---", "", "# <% tp.file.title %>", "",
        "## What changed since the last run", "", "## Ranking", "", "## What I believe now", ""]), keep=True)
    write("Templates/Observation.md", "\n".join([
        "---", "type: observation", 'date: <% tp.date.now("YYYY-MM-DD HH:mm") %>', "tags: [observation]", "---", "",
        "<% tp.file.cursor() %>", ""]), keep=True)
    write("Journal/README.md", "# Journal\n\nYour notes. Nothing here is overwritten by `tools/mm_vault.py`.\n"
          "Use the Observation template (Templater, or a QuickAdd capture pointed at this folder).\n", keep=True)
    write("Research/Notes/README.md", "# Your research notes\n\nNothing here is overwritten.\n", keep=True)
    print(f"vault written to {VAULT}: {len(rows)} strategy notes")
