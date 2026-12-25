"""Save today's DraftKings betting splits, so the crowd check can be tested on real numbers later.

    python tools/save_splits.py

Writes one new file per run in .odds_cache/splits_history and never changes an old one. Reads every
page of every league in apis.splits.LEAGUES (the page shows ten games at a time). Free: no Odds API
credits. A line per run goes to log.txt there. Exit code 1 when any league failed.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import time
from typing import Callable, Optional, Sequence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from apis import splits as S  # noqa: E402

FOLDER = os.path.join(ROOT, ".odds_cache", "splits_history")


def get_page(sport: str, n: int) -> str:
    return S._get(S.LEAGUES[sport], "n7days", n)


def starts(when: str, now: dt.datetime) -> Optional[str]:
    """'Fri 1/2 · 7:30 PM ET' -> '2027-01-02T19:30' (Eastern). The page gives no year: take the nearest."""
    m = re.search(r"(\d+)/(\d+)\D+(\d+):(\d+)\s*([AP])M", when or "")
    if not m:
        return None
    mo, d, h, mi = (int(m.group(i)) for i in range(1, 5))
    out = []
    for y in (now.year - 1, now.year, now.year + 1):
        try:
            out.append(dt.datetime(y, mo, d, h % 12 + (12 if m.group(5) == "P" else 0), mi))
        except ValueError:                # Feb 29
            pass
    return min(out, key=lambda t: abs(t - now.replace(tzinfo=None))).isoformat(timespec="minutes") if out else None


def read_sport(sport: str, now: dt.datetime, get: Callable[[str, int], str] = get_page, wait: float = 3) -> dict:
    games, seen, errors, last, n = [], set(), [], 1, 1
    while n <= last:
        page = None
        for tries in range(3):
            try:
                page = get(sport, n)
                break
            except (OSError, ValueError) as ex:      # URLError and timeouts are OSErrors
                err = type(ex).__name__
                time.sleep(wait * (tries < 2))
        if page is None:
            errors.append(f"page {n}: {err}")
        else:
            last = max(last, S.last_page(page))
            found = S.parse(page)
            blocks = page.count('class="tb-se ')
            if len(found) < blocks:
                errors.append(f"page {n}: {blocks - len(found)} of {blocks} games could not be read")
            for g in found:
                k = (g["away"], g["home"], g["when"])
                if k not in seen:
                    seen.add(k)
                    games.append(dict(g, starts=starts(g["when"], now)))
        n += 1
    return {"games": games, "pages": last, "error": "; ".join(errors) or None}


def save(folder: str = FOLDER, now: Optional[dt.datetime] = None, sports: Optional[Sequence[str]] = None,
         get: Callable[[str, int], str] = get_page) -> str:
    now = now or dt.datetime.now(dt.timezone.utc)
    doc = {"saved_at": now.isoformat(timespec="seconds"), "source": "DraftKings betting splits, next 7 days",
           "sports": {sp: read_sport(sp, now, get) for sp in sports or S.LEAGUES}}
    os.makedirs(folder, exist_ok=True)
    base, i = os.path.join(folder, now.strftime("%Y-%m-%d_%H%M%SZ")), 1
    path = base + ".json"
    while os.path.exists(path):
        i += 1
        path = f"{base}_{i}.json"
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    os.replace(tmp, path)
    bad = [f"{sp} ({x['error']})" for sp, x in doc["sports"].items() if x["error"]]
    line = (f"{doc['saved_at']} {sum(len(x['games']) for x in doc['sports'].values())} games: "
            + ", ".join(f"{sp} {len(x['games'])}" for sp, x in doc["sports"].items() if x["games"])
            + (" | FAILED: " + ", ".join(bad) if bad else ""))
    with open(os.path.join(folder, "log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)
    return path


if __name__ == "__main__":
    out = json.load(open(save(), encoding="utf-8"))
    sys.exit(any(x["error"] for x in out["sports"].values()))
