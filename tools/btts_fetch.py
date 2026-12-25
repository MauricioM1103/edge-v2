"""Save Kalshi's settled both-teams-to-score markets with their hourly buy and sell prices. Free public data, no login, no Odds API credits.

    python tools/btts_fetch.py          # carries on where it stopped
"""
import datetime as dt
import json
import os
import sys
import time

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, ".odds_cache", "early_price", "btts.jsonl")
BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = {"KXEPLBTTS": "E0", "KXLALIGABTTS": "SP1", "KXBUNDESLIGABTTS": "D1", "KXSERIEABTTS": "I1", "KXLIGUE1BTTS": "F1"}


def get(path, **params):
    for wait in (1, 2, 4, 8, 16, None):
        r = requests.get(BASE + path, params=params, timeout=30)
        if r.status_code == 200:
            return r.json()
        if r.status_code not in (429, 500, 502, 503, 504) or wait is None:
            raise RuntimeError(f"{path} {r.status_code} {r.text[:120]}")
        time.sleep(wait)


def ts(z):
    return int(dt.datetime.fromisoformat(z.replace("Z", "+00:00")).timestamp())


def listing(path, series):
    out, cur = [], None
    while True:
        j = get(path, series_ticker=series, limit=1000, **({"cursor": cur} if cur else {}))
        out += j["markets"]
        cur = j.get("cursor")
        if not cur or not j["markets"]:
            return out


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            done = {json.loads(x)["ticker"] for x in f}
    todo = {}
    for s, lg in SERIES.items():
        for path, old in (("/markets", False), ("/historical/markets", True)):
            for m in listing(path, s):
                if m.get("result") in ("yes", "no") and m["ticker"] not in done:
                    todo[m["ticker"]] = (m, lg, s, old)
    print(len(done), "saved,", len(todo), "to fetch", flush=True)
    bad = 0
    with open(OUT, "a", encoding="utf-8") as f:
        for i, (k, (m, lg, s, old)) in enumerate(todo.items(), 1):
            path = f"/historical/markets/{k}/candlesticks" if old else f"/series/{s}/markets/{k}/candlesticks"
            end = ts(m["close_time"])
            try:
                c = get(path, start_ts=max(ts(m["open_time"]), end - 8 * 86400), end_ts=end, period_interval=60).get("candlesticks") or []
            except RuntimeError as e:
                bad += 1
                print(e, flush=True)
                continue
            q = lambda x, side: ((x.get(side) or {}).get("close_dollars") or (x.get(side) or {}).get("close"))  # noqa: E731
            f.write(json.dumps(dict(ticker=k, league=lg, result=m["result"], rules=m.get("rules_primary"), close=m["close_time"],
                                    bars=[[x["end_period_ts"], q(x, "yes_bid"), q(x, "yes_ask"), x.get("volume_fp") or x.get("volume")] for x in c])) + "\n")
            if i % 200 == 0:
                print(i, flush=True)
            time.sleep(.08)
    print("finished,", bad, "failed", flush=True)


if __name__ == "__main__":
    sys.exit(main())
