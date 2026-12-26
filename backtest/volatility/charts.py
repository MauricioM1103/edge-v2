"""One picture of the results.   python -m backtest.volatility.charts   (after run, inplay and stress)"""
from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from backtest.volatility import games as G  # noqa: E402

DIR = os.path.join(G.ROOT, ".odds_cache", "volatility")
OUT = os.path.join(DIR, "volatility.png")
BACK, INK, SOFT, GRID, BLUE, ORANGE = "#ffffff", "#191919", "#666666", "#e4e4e0", "#257de0", "#f47230"
NAME = dict(nfl="NFL", ncaaf="College football", nba="NBA", nhl="NHL", mlb="MLB")


def load(name):
    with open(os.path.join(DIR, name), encoding="utf-8") as f:
        return json.load(f)


def frame(ax, title, note):
    ax.set_facecolor(BACK)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0, colors=SOFT, labelsize=9.5)
    ax.set_title(title, loc="left", color=INK, fontsize=12.5, fontweight="bold", pad=26)
    ax.text(0, 1.03, note, transform=ax.transAxes, color=SOFT, fontsize=9.5, va="bottom")


def dots(ax, rows, y, color, label):
    """rows: (middle, low, high)."""
    for k, (m, lo, hi) in enumerate(rows):
        ax.plot([lo, hi], [y[k]] * 2, color=color, lw=2, solid_capstyle="round", zorder=2)
        ax.plot(m, y[k], "o", ms=8, color=color, mec=BACK, mew=2, zorder=3, label=label if k == 0 else None)


def main():
    r, live, bank = load("results.json"), load("inplay.json"), load("bankroll.json")
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.4), facecolor=BACK)
    plt.rcParams["font.family"] = "DejaVu Sans"

    ax = axes[0, 0]
    frame(ax, "Injuries clearly helped in the NBA, volatility nowhere", "Better score forecast than the simpler version. Past the dashed line is more than chance")
    sports = [s["sport"] for s in r["sports"]]
    for i, s in enumerate(r["sports"]):
        q = {(x["stat"], x["spread"]): x.get("gain_t") for x in s["quality"]}
        ax.plot(q["margin", "changing"], i + .13, "o", ms=9, color=BLUE, mec=BACK, mew=2, zorder=3, label="Volatility changes by game" if i == 0 else None)
        if s["sport"] != "ncaaf":
            ax.plot(q["margin", "fixed + injuries"], i - .13, "o", ms=9, color=ORANGE, mec=BACK, mew=2, zorder=3, label="Injuries added" if i == 0 else None)
    ax.axvline(0, color=SOFT, lw=1)
    ax.axvline(1.96, color=SOFT, lw=1, ls=(0, (4, 3)))
    ax.set_yticks(range(len(sports)), [NAME[s] for s in sports], color=INK)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Strength of evidence (t score)", color=SOFT, fontsize=9.5)
    ax.legend(frameon=False, fontsize=9.5, labelcolor=INK, loc="upper center", bbox_to_anchor=(.5, -.12), ncol=2)

    ax = axes[0, 1]
    frame(ax, "No way of betting it clearly won", "Return per unit bet, with the 90% likely range")
    want = [("us", "model injuries changing", .05, "Sportsbooks, full model"), ("us", "model fixed", .05, "Sportsbooks, simple model"), ("us", "market changing", .02, "Sportsbooks, volatility only"),
            ("kalshi", "model injuries changing", .05, "Kalshi spreads, full model"), ("kalshi", "market changing", .02, "Kalshi spreads, volatility only")]
    pick = {(c["src"], c["method"], c["edge"]): c for c in r["cells"] if c["kind"] == "all" and c["sport"] == "all"}
    rows = [(label, pick[a, b, e]) for a, b, e, label in want if (a, b, e) in pick]
    for x in live:
        b = next(z for z in x["bets"] if z["wait"] == 1 and z["edge"] == .05)
        rows.append((f"During {NAME[x['sport']]} games", b))
    dots(ax, [(c["roi"], c["low"], c["high"]) for _, c in rows], list(range(len(rows))), BLUE, None)
    for i, (_, c) in enumerate(rows):
        ax.text(1.01, i, f"{c['roi']:+.1%}   {c['bets']:,} bets", transform=ax.get_yaxis_transform(), va="center", color=INK, fontsize=9.5)
    ax.axvline(0, color=SOFT, lw=1)
    ax.set_yticks(range(len(rows)), [n for n, _ in rows], color=INK)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.set_axisbelow(True)

    ax = axes[1, 0]
    frame(ax, "The model's edge was not real", "Return the model promised and what the same bets returned, sportsbook prices")
    ev = bank["by_claim"]
    ax.plot([x["claim"] for x in ev], [x["claim"] for x in ev], color=SOFT, lw=1.2, ls=(0, (4, 3)))
    ax.annotate("If the promise were true", (ev[-2]["claim"], ev[-2]["claim"]), xytext=(10, -4), textcoords="offset points", ha="left", color=SOFT, fontsize=9.5)
    for x in ev:
        ax.plot([x["claim"]] * 2, [x["low"], x["high"]], color=ORANGE, lw=2, solid_capstyle="round")
    ax.plot([x["claim"] for x in ev], [x["roi"] for x in ev], "o-", color=ORANGE, lw=2, ms=8, mec=BACK, mew=2)
    ax.annotate("What happened", (ev[-1]["claim"], ev[-1]["roi"]), xytext=(-14, -26), textcoords="offset points", ha="right", color=INK, fontsize=9.5)
    ax.axhline(0, color=SOFT, lw=1)
    for a in (ax.xaxis, ax.yaxis):
        a.set_major_formatter(matplotlib.ticker.PercentFormatter(1, 0))
    ax.set_xlabel("Promised return", color=SOFT, fontsize=9.5)
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)

    ax = axes[1, 1]
    frame(ax, "Even a real 3% edge is a rough ride", "100 units after 1,000 bets: middle 90% of 10,000 simulated runs")
    plans = [("flat", "Flat 1 unit"), ("percent", "1% of bankroll"), ("quarter", "Quarter Kelly"), ("half", "Half Kelly"), ("full", "Full Kelly")]
    get = {(x["case"], x["plan"]): x for x in bank["known"]}
    for case, off, color, label in (("nothing wrong", -.15, BLUE, "Win chances exactly right"), ("chances 4 points too high", .15, ORANGE, "Win chances 4 points too high")):
        dots(ax, [(get[case, p]["median"], get[case, p]["low"], get[case, p]["high"]) for p, _ in plans], [i + off for i in range(len(plans))], color, label)
    ax.set_xscale("log", base=2)
    ax.set_xticks([12.5, 25, 50, 100, 200, 400, 800], ["12.5", "25", "50", "100", "200", "400", "800"])
    ax.minorticks_off()
    ax.axvline(100, color=SOFT, lw=1)
    ax.set_yticks(range(len(plans)), [n for _, n in plans], color=INK)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9.5, labelcolor=INK, loc="upper center", bbox_to_anchor=(.5, -.07), ncol=2)

    fig.tight_layout(h_pad=4, w_pad=3)
    fig.savefig(OUT, dpi=130, facecolor=BACK)
    print(OUT)


if __name__ == "__main__":
    main()
