"""Download the Internet Archive's copies of VSiN's betting-splits pages (free), once each.

    python tools/splits_archive_fetch.py      # skips what is already on disk; safe to run again

Index: .odds_cache/splits_archive/index.txt ("timestamp url" lines). Pages: raw/<timestamp>_<hash>.html.gz
"""
from __future__ import annotations

import gzip
import hashlib
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DIR = os.path.join(ROOT, ".odds_cache", "splits_archive")
#: Page views that can list the leagues we have saved prices for (the plain address lists everything).
VIEWS = {"main", "unr", "starting", "yesterday", "tomorrow", "today", "cfb", "nfl", "nba", "nhl", "mlb"}
stop = threading.Event()


def name(ts: str, url: str) -> str:
    return f"{ts}_{hashlib.md5(url.encode()).hexdigest()[:8]}.html.gz"


def wanted():
    out = {}
    for line in open(os.path.join(DIR, "index.txt"), encoding="utf-8"):
        ts, _, url = line.strip().partition(" ")
        m = re.search(r"(?:view|sport)=(\w*)", url)
        if url and "circa" not in url.lower() and (m.group(1).lower() if m else "main") in VIEWS:
            out[name(ts, url)] = (ts, url)
    return out


def one(item):
    fn, (ts, url) = item
    path = os.path.join(DIR, "raw", fn)
    if os.path.exists(path) or stop.is_set():
        return "have" if os.path.exists(path) else "stopped"
    for tries in range(4):
        try:
            req = Request(f"https://web.archive.org/web/{ts}id_/{url}", headers={"User-Agent": "Mozilla/5.0 (compatible; edge-dashboard/2)"})
            with urlopen(req, timeout=60) as r:
                b = r.read()
            if b[:2] == b"\x1f\x8b":
                b = gzip.decompress(b)
            with open(path + ".tmp", "wb") as f:
                f.write(gzip.compress(b))
            os.replace(path + ".tmp", path)
            time.sleep(1)
            return "saved"
        except HTTPError as ex:
            if ex.code == 404:
                return "gone"
            time.sleep(15 * (tries + 1))            # 429 or 503: the archive asks for a pause
        except (OSError, EOFError):
            time.sleep(5 * (tries + 1))
    return "failed"


if __name__ == "__main__":
    import collections
    from backtest import lab
    priced = {r["day"].replace("-", "") for r in lab.load("two_years")}
    todo = sorted(wanted().items(), key=lambda x: x[1][0][:8] not in priced)      # game-day copies first
    print(len(todo), "pages wanted", flush=True)
    done = collections.Counter()
    with ThreadPoolExecutor(3) as ex:
        for i, r in enumerate(ex.map(one, todo), 1):
            done[r] += 1
            if done["failed"] >= 40:
                stop.set()
            if i % 50 == 0:
                print(i, dict(done), flush=True)
    print("done", dict(done))
    sys.exit(bool(done["failed"]))
