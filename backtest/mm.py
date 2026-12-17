"""Market-making backtest on Kalshi game markets (see backtest/mm_data.py for the data).

A maker rests a bid and an ask and is paid the gap between them when both
fill, at the cost of being left holding contracts when the price runs away.
This replays saved one-minute quotes and the real trade tape, and asks what
each way of setting those two prices would have made.

How a minute works (nothing later than the minute's own close is used):

    end of minute i   the method sees quotes, trades and its own position up
                      to here and names a bid and an ask, in whole cents
    minute i + 1      the quotes rest. Real trades of that minute decide fills.

Fills. A resting bid at b is hit by takers SELLING Yes:
    trades below b            always fill it (price priority: we were better)
    trades exactly at b       fill it fully only if b improved on the best bid
                              (front of the queue); if it only joined the best
                              bid or sat behind, a share `queue` of that volume
                              reaches us, because others were there first.
`queue` = 0 is the strict case, 1 the generous one; the truth is in between
and is not in the history (no depth). Asks mirror this with takers buying.

Money, in cents: cash moves at the quoted price; Kalshi's maker fee
(0.0175 x contracts x P x (1 - P), rounded up to the cent) is paid on every
fill and the taker fee (0.07 x ...) when a position is closed at the market;
contracts still held at the end pay 100 or 0. One unit is UNIT_CENTS.

Inventory `q` is in contracts, positive = long Yes. The quoting formulas take
it in lots (q / order size), so one lot is one fill of a full order.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Optional

import numpy as np

UNIT_CENTS = 1500.0        # one unit = $15
MAKER, TAKER = 0.0175, 0.07
WARM = 60                  # minutes watched before the first quote


def fee_cents(rate: float, contracts: float, price_cents: float) -> float:
    """Kalshi's fee for one fill, rounded up to the cent."""
    if contracts <= 0:
        return 0.0
    p = price_cents / 100.0
    return float(math.ceil(rate * contracts * p * (1 - p) * 100 - 1e-9))


# --------------------------------------------------------------------------
# what is knowable each minute
# --------------------------------------------------------------------------
def prepare(m: dict, fair: Optional[dict] = None) -> dict:
    """Arrays for one market. Every entry at index i uses minutes <= i only. `fair` is
    {"fair", "lead_h"}: the sharp book's win chance and how long before the start it was read;
    it is not used before that moment."""
    b = np.array(m["bars"], dtype=float)
    ts, bid, ask = b[:, 0].astype(np.int64), b[:, 1], b[:, 2]
    mid = (bid + ask) / 2.0
    n = len(ts)
    d = np.diff(mid, prepend=mid[0])
    sig = np.zeros(n)
    jump = np.zeros(n)
    for i in range(n):
        lo = max(1, i - 29)
        sig[i] = d[lo:i + 1].std() if i - lo >= 4 else 0.0
        jump[i] = abs(mid[i] - mid[max(0, i - 5)])
    buys = [{int(p): v for p, v in (m["buys"].get(str(t)) or {}).items()} for t in ts]
    sells = [{int(p): v for p, v in (m["sells"].get(str(t)) or {}).items()} for t in ts]
    bv = np.array([sum(x.values()) for x in buys])
    sv = np.array([sum(x.values()) for x in sells])
    cb, cs = np.cumsum(bv), np.cumsum(sv)
    imb = np.zeros(n)
    for i in range(n):
        j = max(0, i - 10)
        nb, ns = cb[i] - cb[j], cs[i] - cs[j]
        imb[i] = (nb - ns) / (nb + ns) if nb + ns > 0 else 0.0
    w = min(WARM, n)
    pre = ts < m["start"]
    bar_vol, tape_vol = float(b[pre, 3].sum()), float((bv[pre] + sv[pre]).sum())
    return {"tape_ok": abs(bar_vol - tape_vol) <= max(5.0, 0.02 * bar_vol),      # the tape accounts for the bars' volume
            "ticker": m["ticker"], "series": m["series"], "result": m["result"], "start": m["start"],
            "close": m["close"], "ts": ts, "bid": bid, "ask": ask, "mid": mid, "sig": sig, "jump": jump,
            "imb": imb, "buys": buys, "sells": sells, "n": n, "full": bool(m.get("full", True)),
            **_fair(m, fair, ts, mid),
            "obs_spread": float((ask[:w] - bid[:w]).mean()), "obs_volume": float((bv[:w] + sv[:w]).sum())}


FAIR_MARGIN = 5400     # seconds; the estimated start can be this much before the real one
FAIR_SANE = 10.0       # cents; a "fair price" further than this from Kalshi is a mismatched game


def _fair(m: dict, fair: Optional[dict], ts, mid) -> dict:
    """When the sharp price may first be used. It was read `lead_h` before the REAL start;
    the estimated start can be earlier than the real one, so the read time is pushed later
    by that margin (never earlier than it truly was). A price far from Kalshi's own at that
    moment means the two feeds are not the same game or side, and it is dropped."""
    none = {"fair": None, "fair_ts": None}
    if not fair or fair.get("fair") is None:
        return none
    at = m["start"] - int(float(fair.get("lead_h") or 0) * 3600) + FAIR_MARGIN
    i = int(np.searchsorted(ts, at))
    if at >= m["start"] or i >= len(ts) or ts[i] >= m["start"]:
        return none
    if abs(fair["fair"] * 100 - mid[i]) > FAIR_SANE:
        return none
    return {"fair": float(fair["fair"]), "fair_ts": int(at)}


# --------------------------------------------------------------------------
# the methods
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class P:
    """One way of making a market. Prices in dollars (0-1) unless a name says cents."""
    model: str = "simple"         # ref | classic_raw | classic | simple | binary_raw | binary | touch
    spread: float = 0.02          # full quoted width (simple, binary)
    skew: float = 0.01            # price moved per lot held (simple, binary, ref uses its own factor)
    gamma: float = 0.1            # risk aversion (ref, classic, binary_raw)
    sigma: float = 0.05           # fixed volatility for the *_raw models and ref
    k: float = 1.5                # order-arrival decay
    alpha: float = 1.0            # time exponent (binary models)
    terminal: float = 0.05        # terminal inventory penalty per lot (binary models)
    widen: float = 0.005          # half-width added per lot held (binary models)
    min_spread: float = 0.03      # ref only
    vol_mult: float = 0.0         # half-width += vol_mult x recent minute volatility
    flow_beta: float = 0.0        # cents the centre moves for a fully one-sided tape
    guard: float = 0.0            # pause GUARD_MIN minutes after a move this many cents in 5 minutes (0 = off)
    window: str = "pre_flat"      # pre_flat: stop at game start and close out | pre_hold: stop and hold to result
    #                               all: quote until the market closes, hold what is left
    stop_add: int = 0             # minutes before the end of the window with no new inventory (only reducing)
    select: str = ""              # "" every market | wide: watched spread >= 2c | ref: busiest with widest spread
    size: int = 10                # contracts per order
    size_mode: str = "fixed"      # fixed | inv (smaller as the position grows) | vol (smaller when volatile)
    max_pos: int = 50             # hard cap, contracts, either direction
    fair_w: float = 0.0           # weight of the sharp-book fair price in the centre (needs m["fair"])
    one_sided: float = 0.0        # cents Kalshi must sit away from the fair price before a quote goes up on that side
    edge_asym: bool = False       # near 0 or 1, widen the side that risks the long way back


GUARD_MIN = 10


def quote(p: P, s: float, q_lots: float, tau: float, tau_min: float, sig_c: float, ratio: float):
    """(bid, ask) in dollars before rounding. `tau` is the share of the window left (1 -> 0),
    `tau_min` the minutes left, `sig_c` recent volatility in cents per minute,
    `ratio` the position as a share of the cap (-1 .. 1). The reference model takes its
    inventory in contracts, as the bot does; the others in lots."""
    q = q_lots * p.size if p.model == "ref" else q_lots
    if p.model == "touch":
        return None, None
    if p.model == "ref":                       # rodlaf/KalshiMarketMaker, core/avellaneda.py
        dg = p.gamma * (1 + 4 * ratio * ratio)
        base = dg * p.sigma ** 2 * tau + (2 / dg) * math.log(1 + dg / p.k)
        width = max(base * (1 + 2 * min(1.0, abs(ratio))), p.min_spread)
        r = s - q * p.skew * s - q * dg * p.sigma ** 2 * tau
        adj = width * abs(ratio) * 3
        if q > 0:
            bs, as_ = width / 2 + adj, max(width / 2 - adj, p.min_spread / 2)
        else:
            bs, as_ = max(width / 2 - adj, p.min_spread / 2), width / 2 + adj
        return max(0.01, min(s, r - bs)), min(0.99, max(s, r + as_))
    if p.model == "classic_raw":               # as pasted: the spread term is also taken off the centre
        term = (1 / p.gamma) * math.log(1 + p.gamma / p.k)
        r = s - q * p.gamma * p.sigma ** 2 * tau - term
        d = term + 0.5 * p.gamma * p.sigma ** 2 * tau
        return r - d, r + d
    if p.model == "classic":                   # Avellaneda-Stoikov with measured volatility and real minutes
        sm = max(sig_c, 0.1) / 100.0
        var = sm * sm * tau_min
        r = s - q * p.gamma * var
        d = (1 / p.gamma) * math.log(1 + p.gamma / p.k) + 0.5 * p.gamma * var
        return r - d, r + d
    if p.model == "binary_raw":                # as pasted
        r = s - q * p.gamma * p.sigma ** 2 * (max(tau, 1e-6) ** p.alpha) - p.terminal * q * (1 - tau)
        h = p.spread / 2 + p.widen * abs(q)
        return r - h, r + h
    if p.model == "binary":                    # pressure that grows toward the end
        r = s - q * p.skew * (1 + (1 - tau) ** p.alpha * 3) - p.terminal * q * (1 - tau) ** p.alpha
        h = p.spread / 2 + p.widen * abs(q)
        return r - h, r + h
    r = s - q * p.skew                         # simple
    h = p.spread / 2
    return r - h, r + h


def chosen(p: P, f: dict, pool: Optional[dict] = None) -> bool:
    """Is this market quoted at all? Decided from the watched first hour only."""
    if p.window == "all" and not f.get("full", True):
        return False                           # no in-play tape saved for this game
    if p.fair_w > 0 or p.one_sided > 0:
        if f.get("fair") is None:
            return False
    if p.select == "wide":
        return f["obs_spread"] >= 2.0
    if p.select == "ref":
        return bool(pool and f["ticker"] in pool)
    return True


def reference_pool(feats: List[dict], top_share: float = 0.4, vol_w: float = 0.35, spread_w: float = 0.65, trail: int = 40) -> set:
    """rodlaf's selection score (normalised volume and spread; tighter is better). The bot ranks
    the markets open at one moment; here each game is ranked, at the end of its watched hour,
    against the `trail` games whose watched hour ended before its own, and quoted if it is in
    the top share. Nothing that happened after the decision is used."""
    order = sorted(feats, key=lambda f: int(f["ts"][min(WARM, f["n"] - 1)]))
    out = set()
    for i, f in enumerate(order):
        pool = order[max(0, i - trail):i + 1]
        if len(pool) < 5:
            continue
        vs = [g["obs_volume"] for g in pool]
        ss = [g["obs_spread"] for g in pool]

        def sc(g):
            v = 1.0 if max(vs) == min(vs) else (g["obs_volume"] - min(vs)) / (max(vs) - min(vs))
            w = 1.0 if max(ss) == min(ss) else (g["obs_spread"] - min(ss)) / (max(ss) - min(ss))
            return vol_w * v + spread_w * (1 - w)
        mine = sc(f)
        if sum(1 for g in pool if sc(g) > mine) < max(1, int(round(len(pool) * top_share))):
            out.add(f["ticker"])
    return out


# --------------------------------------------------------------------------
# the replay
# --------------------------------------------------------------------------
def simulate(f: dict, p: P, queue: float = 0.0, depth: Optional[float] = None) -> Optional[dict]:
    """Run one method over one market. None if the market is void or too short.

    With `depth` set, the share rule is replaced by a queue position: an order that joins a
    price (or sits behind the best) starts with `depth` contracts ahead of it. While it stays
    at that price, trades at the price work the queue down, and it is filled by what is left
    over once the queue is gone. Moving the price loses the place. An order that improves on
    the best price has nobody ahead. Cancels by others are not seen, so this errs on the slow side."""
    if f["result"] is None or f["n"] <= WARM + 5:
        return None
    ts, bid, ask, mid = f["ts"], f["bid"], f["ask"], f["mid"]
    n, start = f["n"], f["start"]
    end_ts = start if p.window != "all" else start + 3 * 3600
    t0 = ts[WARM]
    span = max(60.0, float(end_ts - t0))
    cash = fees = 0.0
    q = 0.0
    bought = sold = 0.0
    quoted = filled = 0
    inv_sum = 0.0
    steps = 0
    peak_cost = 0.0
    low = 0.0
    pause_until = -1
    rest_b = rest_a = None                     # (price, contracts ahead) of the resting bid / ask
    fair_all, fair_ts = f.get("fair"), f.get("fair_ts")
    last = n - 1
    for i in range(WARM, n - 1):
        if p.window != "all" and ts[i] >= start:
            last = i
            break
        fair = fair_all if fair_all is not None and (fair_ts is None or ts[i] >= fair_ts) else None
        steps += 1
        inv_sum += abs(q)
        eq = cash - fees + q * mid[i]
        low = min(low, eq)
        peak_cost = max(peak_cost, q * mid[i] if q > 0 else -q * (100 - mid[i]))
        if p.guard > 0 and f["jump"][i] >= p.guard:
            pause_until = i + GUARD_MIN
        if i < pause_until:
            rest_b = rest_a = None
            continue
        tau = max(0.0, min(1.0, (end_ts - ts[i]) / span))
        tau_min = max(1.0, (end_ts - ts[i]) / 60.0)
        s = mid[i] / 100.0
        if p.fair_w > 0 and fair is not None:
            s = p.fair_w * fair + (1 - p.fair_w) * s
        s += p.flow_beta * f["imb"][i] / 100.0
        size = float(p.size)
        if p.size_mode == "inv":
            size = max(1.0, round(p.size * (1 - 0.7 * abs(q) / p.max_pos)))
        elif p.size_mode == "vol":
            size = max(1.0, round(p.size * min(1.0, 0.25 / max(f["sig"][i], 0.05))))
        if p.model == "touch":
            b, a = bid[i], ask[i]
        else:
            rb, ra = quote(p, s, q / p.size, tau, tau_min, f["sig"][i], q / p.max_pos)
            extra = p.vol_mult * f["sig"][i] / 100.0
            rb, ra = rb - extra, ra + extra
            if p.edge_asym:
                if s < 0.15:
                    ra += 0.01
                elif s > 0.85:
                    rb -= 0.01
            b, a = math.floor(rb * 100 + 1e-9), math.ceil(ra * 100 - 1e-9)
        ref_b = ref_a = True
        if p.model == "ref":                   # the bot posts a buy only below the middle, a sell only above it
            ref_b, ref_a = rb < mid[i] / 100.0 - 1e-9, ra > mid[i] / 100.0 + 1e-9
        b = min(b, ask[i] - 1)                 # a resting order may not cross the market
        a = max(a, bid[i] + 1)
        if a <= b:
            a = b + 1
        nb = min(size, p.max_pos - q) if 1 <= b <= 99 else 0.0
        na = min(size, p.max_pos + q) if 1 <= a <= 99 else 0.0
        if p.model == "ref":                   # and offers its whole position on the reducing side
            if q > 0:
                na = max(na, min(q, float(p.max_pos))) if 1 <= a <= 99 else 0.0
            elif q < 0:
                nb = max(nb, min(-q, float(p.max_pos))) if 1 <= b <= 99 else 0.0
            nb, na = (nb if ref_b else 0.0), (na if ref_a else 0.0)
        if (p.one_sided > 0 or p.fair_w > 0) and fair is None:
            nb, na = min(nb, max(0.0, -q)), min(na, max(0.0, q))   # no fair price yet: only close
        if p.one_sided > 0 and fair is not None:
            gap = fair * 100 - mid[i]
            if gap < p.one_sided:              # only buy where Kalshi is cheap against the fair price ...
                nb = min(nb, max(0.0, -q))
            if -gap < p.one_sided:             # ... and only sell where it is dear; closing a position is always allowed
                na = min(na, max(0.0, q))
        if p.stop_add and (end_ts - ts[i]) <= p.stop_add * 60:
            nb = min(nb, max(0.0, -q))          # only what closes the position, never through zero
            na = min(na, max(0.0, q))
        if nb <= 0:
            rest_b = None
        elif rest_b is None or rest_b[0] != b:
            rest_b = (b, 0.0 if b > bid[i] else (depth or 0.0))
        if na <= 0:
            rest_a = None
        elif rest_a is None or rest_a[0] != a:
            rest_a = (a, 0.0 if a < ask[i] else (depth or 0.0))
        if nb <= 0 and na <= 0:
            continue
        quoted += 1
        j = i + 1
        hit = False
        if nb > 0:
            sv = f["sells"][j]
            if sv:
                through = sum(v for px, v in sv.items() if px < b)
                at = sv.get(int(b), 0.0)
                if depth is None:
                    got = min(nb, through + (at if b > bid[i] else queue * at))
                else:
                    ahead = 0.0 if through > 0 else rest_b[1]      # traded through: everyone at the price was filled
                    used = min(ahead, at)
                    rest_b = (b, ahead - used)
                    got = min(nb, through + at - used)
                if got > 0:
                    cash -= got * b
                    fees += fee_cents(MAKER, got, b)
                    q += got
                    bought += got
                    hit = True
        if na > 0:
            bv = f["buys"][j]
            if bv:
                through = sum(v for px, v in bv.items() if px > a)
                at = bv.get(int(a), 0.0)
                if depth is None:
                    got = min(na, through + (at if a < ask[i] else queue * at))
                else:
                    ahead = 0.0 if through > 0 else rest_a[1]
                    used = min(ahead, at)
                    rest_a = (a, ahead - used)
                    got = min(na, through + at - used)
                if got > 0:
                    cash += got * a
                    fees += fee_cents(MAKER, got, a)
                    q -= got
                    sold += got
                    hit = True
        filled += hit
    held = q
    if q != 0 and p.window == "pre_flat":
        px = bid[last] if q > 0 else ask[last]  # close out at the market, paying the taker fee
        cash += q * px
        fees += fee_cents(TAKER, abs(q), px)
        q = 0.0
    if q != 0:
        cash += q * 100.0 * f["result"]
    net = cash - fees
    return {"ticker": f["ticker"], "series": f["series"], "day": int(start // 86400), "net": net, "fees": fees,
            "gross": cash, "bought": bought, "sold": sold, "quoted": quoted, "filled": filled,
            "avg_inv": inv_sum / steps if steps else 0.0, "held": held, "peak_cost": peak_cost, "low": low}


def run(feats: List[dict], p: P, queue: float = 0.0, depth: Optional[float] = None) -> List[dict]:
    pool = reference_pool(feats) if p.select == "ref" else None
    out = []
    for f in feats:
        if not chosen(p, f, pool):
            continue
        r = simulate(f, p, queue, depth)
        if r:
            out.append(r)
    return out


def score(rs: List[dict]) -> dict:
    """The table row for one method."""
    if not rs:
        return {"markets": 0, "units": 0.0}
    rs = sorted(rs, key=lambda r: (r["day"], r["ticker"]))
    net = np.array([r["net"] for r in rs])
    turnover = sum(r["bought"] + r["sold"] for r in rs)
    traded = [r for r in rs if r["bought"] + r["sold"] > 0]
    cum = np.cumsum(net)
    dd = float((np.maximum.accumulate(np.concatenate([[0.0], cum])) - np.concatenate([[0.0], cum])).max())
    days: Dict[int, float] = {}
    for r in rs:
        days[r["day"]] = days.get(r["day"], 0.0) + r["net"]
    dv = np.array(list(days.values()))
    sharpe = float(dv.mean() / dv.std() * math.sqrt(len(dv))) if len(dv) > 2 and dv.std() > 0 else 0.0
    quoted = sum(r["quoted"] for r in rs)
    return {"markets": len(rs), "traded": len(traded),
            "units": float(net.sum() / UNIT_CENTS),
            "gross_units": float(sum(r["gross"] for r in rs) / UNIT_CENTS),
            "fee_units": float(sum(r["fees"] for r in rs) / UNIT_CENTS),
            "per_100": float(net.sum() / turnover * 100) if turnover else 0.0,   # cents per 100 contracts traded
            "win_rate": float(sum(1 for r in traded if r["net"] > 0) / len(traded)) if traded else 0.0,
            "fill_rate": float(sum(r["filled"] for r in rs) / quoted) if quoted else 0.0,
            "drawdown": dd / UNIT_CENTS,
            "worst_dip": float(min(r["low"] for r in rs) / UNIT_CENTS),
            "avg_inv": float(np.mean([r["avg_inv"] for r in rs])),
            "turnover": float(turnover),
            "peak_dollars": float(max(r["peak_cost"] for r in rs) / 100.0),
            "sharpe": sharpe, "days": len(dv)}


def split(feats: List[dict], share: float = 0.5):
    """Earlier games to choose settings on, later games to read the result on."""
    fs = sorted(feats, key=lambda f: f["start"])
    cut = int(len(fs) * share)
    return fs[:cut], fs[cut:]


def tune(train: List[dict], base: P, grid: Dict[str, list], queue: float, depth: Optional[float] = None) -> P:
    """The setting of `grid` with the best result on the earlier games (ties: first)."""
    best, best_u = base, None
    keys = list(grid)

    def walk(k, cur):
        nonlocal best, best_u
        if k == len(keys):
            u = score(run(train, cur, queue, depth))["units"]
            if best_u is None or u > best_u + 1e-9:
                best, best_u = cur, u
            return
        for v in grid[keys[k]]:
            walk(k + 1, replace(cur, **{keys[k]: v}))
    walk(0, base)
    return best


def fit_k(train: List[dict]) -> float:
    """Order-arrival decay from the tape: how fast the chance that a minute's trades reach a price
    falls with its distance from the middle. lambda(d) = A * exp(-k * d), d in dollars."""
    dist = [0.005, 0.015, 0.025, 0.035, 0.045]
    hits = np.zeros(len(dist))
    total = 0
    for f in train:
        for i in range(WARM, f["n"] - 1):
            if f["ts"][i] >= f["start"]:
                break
            total += 1
            sv = f["sells"][i + 1]
            if not sv:
                continue
            lowest = min(sv)
            for j, d in enumerate(dist):
                if lowest <= f["mid"][i] - d * 100 + 1e-9:
                    hits[j] += 1
    if total == 0 or (hits > 0).sum() < 2:
        return 150.0
    x = np.array([d for d, h in zip(dist, hits) if h > 0])
    y = np.log(np.array([h for h in hits if h > 0]) / total)
    slope = np.polyfit(x, y, 1)[0]
    return float(min(2000.0, max(20.0, -slope)))


# --------------------------------------------------------------------------
# both sides of one game
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Pair:
    """Sell Yes in BOTH team markets of a two-outcome game. Exactly one of the two pays 100, so a
    matched pair sold at a + b costs 100 at the end whatever happens: the profit is a + b - 100
    less two maker fees, with no view on the game. The risk is being filled on one side only."""
    offset: int = 0           # cents above the best ask (0 = join it)
    min_sum: int = 101        # only quote while the two asks add up to at least this
    size: int = 10
    max_imb: int = 30         # most contracts one side may be ahead of the other
    max_side: int = 200       # most contracts sold on one side
    stop_add: int = 0         # minutes before the start when only the lagging side still quotes
    window: str = "pre_flat"  # pre_flat: buy back the unmatched excess at the start | pre_hold: keep it


def _by_ts(f: dict, key: str) -> dict:
    return {int(t): d for t, d in zip(f["ts"], f[key]) if d}


def simulate_pair(fa: dict, fb: dict, p: Pair, queue: float = 0.0, depth: Optional[float] = None) -> Optional[dict]:
    """Replay the pair method over the two markets of one game (same minute clock for both)."""
    if fa["result"] is None or fb["result"] is None or fa["result"] + fb["result"] != 1:
        return None                                    # void, or not a two-outcome game
    start = min(fa["start"], fb["start"])
    t0 = max(int(fa["ts"][min(WARM, fa["n"] - 1)]), int(fb["ts"][min(WARM, fb["n"] - 1)]))
    if fa["n"] <= WARM + 5 or fb["n"] <= WARM + 5 or t0 >= start - 600:
        return None
    t0 = (t0 // 60) * 60
    F = (fa, fb)
    buys = (_by_ts(fa, "buys"), _by_ts(fb, "buys"))
    short = [0.0, 0.0]
    rest = [None, None]
    cash = fees = 0.0
    quoted = filled = steps = 0
    inv_sum = cost = peak = 0.0
    bought = 0.0
    T = t0
    while T < start:
        idx = [max(0, int(np.searchsorted(f["ts"], T, side="right")) - 1) for f in F]
        ask = [F[k]["ask"][idx[k]] + p.offset for k in (0, 1)]
        steps += 1
        inv_sum += abs(short[0] - short[1])
        ok = ask[0] + ask[1] >= p.min_sum
        hit = False
        any_q = False
        for k in (0, 1):
            a = ask[k]
            n = min(float(p.size), p.max_imb - (short[k] - short[1 - k]), p.max_side - short[k])
            if p.stop_add and start - T <= p.stop_add * 60:
                n = min(n, max(0.0, short[1 - k] - short[k]))
            if not ok or n <= 0 or not (1 <= a <= 99):
                rest[k] = None
                continue
            if rest[k] is None or rest[k][0] != a:
                rest[k] = (a, depth or 0.0)
            any_q = True
            bv = buys[k].get(T + 60)
            if not bv:
                continue
            through = sum(v for px, v in bv.items() if px > a)
            at = bv.get(int(a), 0.0)
            if depth is None:
                got = min(n, through + queue * at)
            else:
                ahead = 0.0 if through > 0 else rest[k][1]
                used = min(ahead, at)
                rest[k] = (a, ahead - used)
                got = min(n, through + at - used)
            if got > 0:
                cash += got * a
                fees += fee_cents(MAKER, got, a)
                short[k] += got
                cost += got * (100 - a)
                peak = max(peak, cost)
                hit = True
        quoted += any_q
        filled += hit
        T += 60
    held = short[0] - short[1]
    if held != 0 and p.window == "pre_flat":
        k = 0 if held > 0 else 1
        i = max(0, int(np.searchsorted(F[k]["ts"], start, side="right")) - 1)
        px = F[k]["ask"][i]
        cash -= abs(held) * px                         # buy the excess back at the market
        fees += fee_cents(TAKER, abs(held), px)
        short[k] -= abs(held)
        bought = abs(held)
    cash -= 100.0 * (short[0] * fa["result"] + short[1] * fb["result"])
    return {"ticker": fa["ticker"], "series": fa["series"], "day": int(start // 86400), "net": cash - fees, "fees": fees,
            "gross": cash, "bought": bought, "sold": short[0] + short[1] + bought, "quoted": quoted, "filled": filled,
            "avg_inv": inv_sum / steps if steps else 0.0, "held": held, "peak_cost": peak, "low": 0.0}


def run_pair(pairs: List[tuple], p: Pair, queue: float = 0.0, depth: Optional[float] = None) -> List[dict]:
    out = []
    for fa, fb in pairs:
        r = simulate_pair(fa, fb, p, queue, depth)
        if r:
            out.append(r)
    return out
