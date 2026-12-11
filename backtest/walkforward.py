"""Walk-forward test on the first-pitch (V1) pick record.

The V1 app (C:\\Users\\MR123\\first-pitch, deployed on Render) logs every pick
it shows and grades it against final scores, one file per day, on the `data`
branch of its GitHub repo. This module reads that record and answers one
question honestly: if you had only known the PAST record on each day, which
picks would a rule have bet, and how did those do?

    python tools/walkforward_v1.py            # report
    python tools/walkforward_v1.py --refresh  # pull the newest logs first

"Walk-forward" means every day is decided using results from earlier days
only. A day's own outcomes are added to the history after it is scored.

The record's prices came from Pinnacle and The Odds API; results from ESPN.
"""
from __future__ import annotations

import collections
import glob
import json
import os
import random
import re
import subprocess
import sys
from typing import Callable, Dict, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS_DIR = os.environ.get("FIRST_PITCH_LOGS") or os.path.join(ROOT, ".odds_cache", "v1_logs")
FIRST_PITCH_REPO = os.environ.get("FIRST_PITCH_REPO") or os.path.join(os.path.expanduser("~"), "first-pitch")
LONGSHOT_DEC = 5.0     # above this a bet is a lottery ticket; judged separately
SHRINK_K = 40          # a segment needs ~40 bets before its record counts for half
WARMUP_DAYS = 14       # history required before the first scored day
MIN_SEGMENT = 15


def refresh_logs() -> str:
    """Copy logs/ from the first-pitch repo's data branch into LOGS_DIR."""
    if not os.path.isdir(os.path.join(FIRST_PITCH_REPO, ".git")):
        return f"first-pitch repo not found at {FIRST_PITCH_REPO}"
    subprocess.run(["git", "-C", FIRST_PITCH_REPO, "fetch", "-q", "origin", "data"], capture_output=True, timeout=180)
    os.makedirs(LOGS_DIR, exist_ok=True)
    arch = subprocess.run(["git", "-C", FIRST_PITCH_REPO, "archive", "origin/data", "logs"], capture_output=True, timeout=180)
    if arch.returncode != 0:
        return "could not read the data branch"
    import io
    import tarfile
    n = 0
    with tarfile.open(fileobj=io.BytesIO(arch.stdout)) as tf:
        for m in tf.getmembers():
            name = os.path.basename(m.name)
            if m.isfile() and re.fullmatch(r"graded_\d{4}-\d{2}-\d{2}\.json", name):
                with open(os.path.join(LOGS_DIR, name), "wb") as f:
                    f.write(tf.extractfile(m).read())
                n += 1
    return f"{n} graded day files copied"


def market_cat(m: str) -> str:
    m = (m or "").upper()
    if "NRFI" in m or "YRFI" in m or "1ST INNING" in m: return "NRFI"
    if "F5" in m: return "F5"
    if "1H" in m or "FIRST HALF" in m: return "1H"
    if "TEAM TOTAL" in m: return "TeamTotal"
    if "WIN TO NIL" in m or "CLEAN SHEET" in m: return "WTN"
    if "CORRECT SCORE" in m: return "CS"
    if "BTTS" in m: return "BTTS"
    if "DRAW NO BET" in m or m == "DNB": return "DNB"
    if "DOUBLE CHANCE" in m or " OR DRAW" in m or m == "DC": return "DC"
    if "DISTANCE" in m: return "Distance"
    if "ALT" in m and "SPREAD" in m: return "AltSpread"
    if "ALT" in m and "TOTAL" in m: return "AltTotal"
    if "SPREAD" in m or "RUN LINE" in m or "RUNLINE" in m or "PUCK LINE" in m: return "Spread"
    if "TOTAL" in m or "O/U" in m: return "Total"
    if "ML" in m or "MONEYLINE" in m: return "ML"
    return m.title() or "?"


def load_history(logs_dir: Optional[str] = None) -> List[dict]:
    """Graded V1 picks that had a real book price, oldest first."""
    rows = []
    for f in sorted(glob.glob(os.path.join(logs_dir or LOGS_DIR, "graded_*.json"))):
        day = re.search(r"graded_(\d{4}-\d{2}-\d{2})", f).group(1)
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for p in (d.get("picks") if isinstance(d, dict) else d) or []:
            res = {"w": "win", "l": "loss", "p": "push"}.get((p.get("result") or "").lower())
            dec = p.get("decimal")
            if res is None or not dec:
                continue
            text = (p.get("pick") or "").lower()
            fair, pin = p.get("fair_prob"), p.get("pinnacle_prob")
            rows.append({
                "day": day, "sport": p.get("sport_slug") or "", "cat": market_cat(p.get("market")),
                "dec": float(dec), "fair": fair, "pin": pin, "ev": p.get("ev_pct"),
                "strong": bool(p.get("strong")), "source": p.get("source") or "",
                "side": "under" if "under" in text else "over" if "over" in text else "draw" if "draw" in text else "team",
                "result": res, "pl": (float(dec) - 1.0) if res == "win" else (-1.0 if res == "loss" else 0.0),
                "gap": (fair - pin) * 100 if (fair is not None and pin is not None) else None,
            })
    return rows


def _bucket(v, cuts, labels):
    if v is None:
        return "na"
    for c, l in zip(cuts, labels):
        if v < c:
            return l
    return labels[-1]


def features(r: dict) -> List[str]:
    f = {
        "sport": r["sport"], "cat": r["cat"], "sport|cat": f"{r['sport']}|{r['cat']}", "source": r["source"],
        "side": r["side"], "strong": str(r["strong"]),
        "ev": _bucket(r["ev"], [3, 6, 10], ["<3", "3-6", "6-10", "10+"]),
        "fair": _bucket(r["fair"], [0.50, 0.55, 0.60, 0.66], ["<50", "50-55", "55-60", "60-66", "66+"]),
        "dec": _bucket(r["dec"], [1.6, 1.8, 2.0, 2.4, 3.5], ["<1.6", "1.6-1.8", "1.8-2.0", "2.0-2.4", "2.4-3.5", "3.5+"]),
        "gap": _bucket(r["gap"], [-1, 1, 3, 6], ["mkt>model", "agree", "+1-3", "+3-6", "+6"]),
    }
    return [f"{k}={v}" for k, v in f.items()]


def summarize(rs: List[dict]) -> dict:
    n = len(rs)
    if not n:
        return {"n": 0}
    pls = [r["pl"] for r in rs]
    out = {"n": n, "wins": sum(1 for r in rs if r["result"] == "win"), "losses": sum(1 for r in rs if r["result"] == "loss"),
           "units": sum(pls), "roi": sum(pls) / n * 100, "lo": None, "hi": None}
    if n >= 10:
        rnd = random.Random(11)
        b = sorted(sum(rnd.choice(pls) for _ in range(n)) / n for _ in range(800))
        out["lo"], out["hi"] = b[20] * 100, b[779] * 100
    return out


def learner(rows: List[dict], days: List[str], threshold: float) -> List[dict]:
    """Bet a pick when the shrunk past record of its segments averages at
    least `threshold` (as a fraction of stake). Past results only."""
    hist: Dict[str, list] = collections.defaultdict(lambda: [0, 0.0])
    start = days[WARMUP_DAYS] if len(days) > WARMUP_DAYS else None
    picked = []
    by_day = collections.defaultdict(list)
    for r in rows:
        by_day[r["day"]].append(r)
    for d in days:
        today = by_day.get(d, [])
        if start and d >= start:
            bn = sum(v[0] for k, v in hist.items() if k.startswith("sport="))
            bu = sum(v[1] for k, v in hist.items() if k.startswith("sport="))
            base = bu / bn if bn else 0.0
            for r in today:
                parts = []
                for f in r["_f"]:
                    n, u = hist[f]
                    if n >= MIN_SEGMENT:
                        parts.append((u / n) * n / (n + SHRINK_K) + base * SHRINK_K / (n + SHRINK_K))
                if parts and sum(parts) / len(parts) >= threshold:
                    picked.append(r)
        for r in today:
            for f in r["_f"]:
                hist[f][0] += 1
                hist[f][1] += r["pl"]
    return picked


#: Fixed rules, written down before looking at the out-of-sample window.
RULES: "collections.OrderedDict[str, Callable[[dict], bool]]" = collections.OrderedDict([
    ("V1 'strong' picks", lambda r: r["strong"]),
    ("Main markets only (moneyline, spread, total)", lambda r: r["cat"] in ("ML", "Spread", "Total")),
    ("Main markets plus BTTS and draw-no-bet", lambda r: r["cat"] in ("ML", "Spread", "Total", "BTTS", "DNB")),
    ("Alt lines and team totals", lambda r: r["cat"] in ("AltSpread", "AltTotal", "TeamTotal")),
    ("First-half markets", lambda r: r["cat"] == "1H"),
    ("EV 3% to 6%", lambda r: r["ev"] is not None and 3 <= r["ev"] < 6),
    ("EV 6% to 10%", lambda r: r["ev"] is not None and 6 <= r["ev"] < 10),
    ("EV 10% or more", lambda r: r["ev"] is not None and r["ev"] >= 10),
    ("Price 1.60 to 2.40", lambda r: 1.6 <= r["dec"] < 2.4),
    ("Handicapper band: price 1.60-2.05, EV >= 0, fair >= 46%",
     lambda r: 1.6 <= r["dec"] <= 2.05 and r["ev"] is not None and r["ev"] >= 0 and (r["fair"] or 0) >= 0.46),
    ("Handicapper band on main markets only",
     lambda r: 1.6 <= r["dec"] <= 2.05 and r["ev"] is not None and r["ev"] >= 0 and (r["fair"] or 0) >= 0.46
     and r["cat"] in ("ML", "Spread", "Total", "BTTS", "DNB")),
    ("Unders", lambda r: r["side"] == "under"),
    ("Overs", lambda r: r["side"] == "over"),
])


def report(logs_dir: Optional[str] = None) -> dict:
    rows = load_history(logs_dir)
    if not rows:
        return {"available": False, "reason": f"no V1 graded files in {logs_dir or LOGS_DIR}"}
    for r in rows:
        r["_f"] = features(r)
    days = sorted({r["day"] for r in rows})
    core = [r for r in rows if r["dec"] <= LONGSHOT_DEC]
    start = days[WARMUP_DAYS] if len(days) > WARMUP_DAYS else days[0]
    oos = [r for r in core if r["day"] >= start]
    mid = days[WARMUP_DAYS + (len(days) - WARMUP_DAYS) // 2] if len(days) > WARMUP_DAYS + 2 else start
    table = []

    def add(group, name, rs):
        s = summarize(rs)
        if s["n"]:
            s["h1"] = summarize([r for r in rs if r["day"] < mid]).get("roi")
            s["h2"] = summarize([r for r in rs if r["day"] >= mid]).get("roi")
        table.append(dict(s, group=group, name=name))

    add("V1 record, whole period", "Every priced pick as logged", rows)
    add("V1 record, whole period", f"Excluding longshots over {LONGSHOT_DEC:.2f}", core)
    add("V1 record, whole period", f"Longshots over {LONGSHOT_DEC:.2f} only", [r for r in rows if r["dec"] > LONGSHOT_DEC])
    add("Out of sample", "Baseline: bet every V1 pick", oos)
    for th in (0.0, 0.02, 0.04):
        add("Out of sample", f"Learner: bet when past record of its segments >= {th * 100:+.0f}%", learner(core, days, th))
    for name, fn in RULES.items():
        add("Out of sample, fixed rules", name, [r for r in oos if fn(r)])
    return {"available": True, "picks": len(rows), "days": len(days), "first_day": days[0], "last_day": days[-1],
            "oos_start": start, "split_day": mid, "table": table}


def print_report(rep: dict) -> None:
    if not rep.get("available"):
        print(rep.get("reason"))
        return
    print(f"V1 record: {rep['picks']} priced, graded picks over {rep['days']} days ({rep['first_day']} to {rep['last_day']})")
    print(f"out-of-sample window starts {rep['oos_start']}; halves split at {rep['split_day']}\n")
    group = None
    for r in rep["table"]:
        if r["group"] != group:
            group = r["group"]
            print(f"-- {group}")
        if not r["n"]:
            print(f"  {r['name']:58s}    0")
            continue
        rng = f"{r['lo']:+.0f}% to {r['hi']:+.0f}%" if r.get("lo") is not None else "too few bets"
        h = f"{r['h1']:+.0f}% / {r['h2']:+.0f}%" if r.get("h1") is not None and r.get("h2") is not None else "-"
        print(f"  {r['name']:58s} {r['n']:4d}  {r['wins']:3d}-{r['losses']:<3d} {r['units']:+7.1f}u  {r['roi']:+6.1f}%  {rng:>14s}   halves {h}")


if __name__ == "__main__":
    if "--refresh" in sys.argv[1:]:
        print(refresh_logs())
    print_report(report())
