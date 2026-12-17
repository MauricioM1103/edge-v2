"""Record how many contracts wait at the best prices of Kalshi's open game markets.

    python tools/mm_depth.py                 # one snapshot of every game starting in the next 12 hours
    python tools/mm_depth.py --every 10 --for 120    # a snapshot every 10 minutes for two hours
    python tools/mm_depth.py --report        # what has been recorded so far

Public data, no sign-in, no orders. Each line of .odds_cache/kalshi_mm_depth_log.jsonl is one
market at one moment: best bid and ask in cents and the contracts resting at each. Selling Yes at
the best ask is the same order as bidding for No at 100 - ask, so the queue a seller joins is the
size of the best No bid.
"""
import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import mm_data as D  # noqa: E402

LOG = os.path.join(os.path.dirname(D.DIR), "kalshi_mm_depth_log.jsonl")


def top(levels):
    """(price in cents, contracts) of the best bid in a [[dollars, contracts], ...] ladder."""
    best = None
    for px, n in levels or []:
        c, n = round(float(px) * 100), float(n)
        if n > 0 and (best is None or c > best[0]):
            best = (c, n)
    return best


def snapshot(hours: float = 12.0, log=print) -> int:
    now, n = int(time.time()), 0
    with open(LOG, "a", encoding="utf-8") as f:
        for s in D.SERIES:
            j = D._get("/markets", {"status": "open", "series_ticker": s, "limit": 1000}) or {}
            for m in j.get("markets") or []:
                if str(m.get("ticker", "")).endswith("-TIE"):
                    continue
                st = D.real_start(m.get("event_ticker"))
                if st is None or not (now < st <= now + hours * 3600):
                    continue
                ob = (D._get(f"/markets/{m['ticker']}/orderbook", {}) or {}).get("orderbook_fp") or {}
                yb, nb = top(ob.get("yes_dollars")), top(ob.get("no_dollars"))
                if not yb or not nb:
                    continue
                f.write(json.dumps({"t": now, "series": s, "event": m["event_ticker"], "ticker": m["ticker"], "to_start": st - now,
                                    "bid": yb[0], "bid_n": yb[1], "ask": 100 - nb[0], "ask_n": nb[1]}) + "\n")
                n += 1
    log(f"{time.strftime('%H:%M')} {n} markets recorded")
    return n


def rows():
    out = []
    if os.path.exists(LOG):
        with open(LOG, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def summary(rs=None) -> dict:
    """Median and quartiles of the queue at the best ask, by sport, and for the moments when the two
    asks of a game add up to 102 or more (when the pair method quotes)."""
    rs = rows() if rs is None else rs
    out = {"snapshots": len({r["t"] for r in rs}), "markets": len({r["ticker"] for r in rs}), "rows": len(rs), "by_series": {}}

    def q(xs):
        xs = sorted(xs)
        if not xs:
            return None
        return {"n": len(xs), "p25": xs[len(xs) // 4], "median": statistics.median(xs), "p75": xs[(3 * len(xs)) // 4]}
    for s in sorted({r["series"] for r in rs}):
        out["by_series"][s] = q([r["ask_n"] for r in rs if r["series"] == s])
    out["all"] = q([r["ask_n"] for r in rs])
    out["bid_all"] = q([r["bid_n"] for r in rs])
    pair = {}
    for r in rs:
        pair.setdefault((r["t"], r["event"]), []).append(r)
    two = [v for v in pair.values() if len(v) == 2]
    wide = [r["ask_n"] for v in two if v[0]["ask"] + v[1]["ask"] >= 102 for r in v]
    out["pairs"] = len(two)
    out["pairs_102"] = sum(1 for v in two if v[0]["ask"] + v[1]["ask"] >= 102)
    out["ask_when_102"] = q(wide)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=float, default=0, help="minutes between snapshots")
    ap.add_argument("--for", dest="total", type=float, default=0, help="minutes to keep going")
    ap.add_argument("--hours", type=float, default=12.0)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if not a.report:
        end = time.time() + a.total * 60
        while True:
            snapshot(a.hours)
            if not a.every or time.time() + a.every * 60 > end:
                break
            time.sleep(a.every * 60)
    print(json.dumps(summary(), indent=1))
