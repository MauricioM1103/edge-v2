"""Fifteen ways of picking bets, judged one way, a month at a time.

    python tools/sb15_run.py        # the table; saves .odds_cache/sb15_results.json

Everything here reads the lab's saved datasets (backtest/lab.py, tools/lab_books.py)
and the version-1 pick logs (backtest/walkforward.py). No network, no credits.

The judging rules, the same for every approach:

  * Walk-forward by calendar month. A month is bet with what was known from
    games dated before that month; the first WARMUP (6) months are history
    only unless run() is given another warmup. Thresholds, models and "which approach is leading" are all chosen
    from earlier months. A line move is the sharp book's change up to the
    snapshot the offer is priced from, so it was known when the price was.
  * Real quoted prices (the bookmaker's margin is in them). A push returns
    the stake. Games with no result were dropped when the datasets were built.
  * One bet per game and market, at most BET_CAP (5) units a bet and DAY_CAP
    (25) units a day, best-ranked first. Bankroll $1,500 at $15 a unit.

An approach returns Picks (what it wants to bet, with a rank and a stake);
settle() applies the limits and the bankroll; metrics() scores the test months.
"""
from __future__ import annotations

import collections
import math
import os
import sys
from typing import Dict, List, Optional

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
for _p in (ROOT, TOOLS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from backtest import lab as L  # noqa: E402

WARMUP = 6
UNIT_USD = 15.0
BANKROLL_USD = 1500.0
BANK_UNITS = BANKROLL_USD / UNIT_USD
BET_CAP = 5.0
DAY_CAP = 25.0
KELLY_FRACTION = 0.25
US_BOOKS = ("BetOnline.ag", "MyBookie.ag", "GTbets", "Everygame", "BetAnything", "BetAnySports")   # as tools/lab_math.py
EXCH = ("Betfair", "Matchbook")
SHRINK_K = 200.0        # a threshold's past record is scored as net / (bets + K)
MIN_PAST = 50           # ...and needs this many past bets before it can be chosen
NAN = float("nan")
#: Sport and market where bookmakers outside the US-facing group quote a different bet from the sharp
#: book (hockey totals: regulation time only). Found from prices alone, see side_gaps().
OTHER_MARKET = {("nhl", "totals")}


# --------------------------------------------------------------------------
# picks and the shared data
# --------------------------------------------------------------------------
class Picks:
    """Parallel arrays, one entry per wanted bet.
    key   the exact bet (game, market, side, number) as an int; -1 for a parlay
    gm    game and market as an int: settle() keeps one bet per gm
    plu   profit per unit staked at `dec` (dec-1 won, -1 lost, 0 push)
    p     win chance used for Kelly staking (NaN when not used)"""
    FIELDS = ("key", "gm", "day", "month", "dec", "plu", "rank", "stake", "p")

    def __init__(self, key, gm, day, month, dec, plu, rank, stake=1.0, p=None):
        n = len(dec)
        self.key = np.asarray(key, dtype=np.int64).reshape(n)
        self.gm = np.asarray(gm, dtype=np.int64).reshape(n)
        self.day = np.asarray(day, dtype="U10").reshape(n)
        self.month = np.asarray(month, dtype=np.int64).reshape(n)
        self.dec = np.asarray(dec, dtype=float).reshape(n)
        self.plu = np.asarray(plu, dtype=float).reshape(n)
        self.rank = np.asarray(rank, dtype=float).reshape(n)
        self.stake = np.broadcast_to(np.asarray(stake, dtype=float), (n,)).copy()
        self.p = np.full(n, NAN) if p is None else np.asarray(p, dtype=float).reshape(n)

    def __len__(self):
        return len(self.dec)

    def take(self, sel) -> "Picks":
        return Picks(*(getattr(self, f)[sel] for f in self.FIELDS))

    @staticmethod
    def empty() -> "Picks":
        return Picks([], [], [], [], [], [], [], 1.0)


def _col(rows, name, default=NAN):
    return np.array([default if r.get(name) is None else r[name] for r in rows], dtype=float)


class Data:
    """The three saved datasets, loaded once, with the columns the approaches use.
    Rows can be passed in (tests do); otherwise they are read from .odds_cache/lab."""

    def __init__(self, two: Optional[List[dict]] = None, wide: Optional[List[dict]] = None,
                 books: Optional[List[dict]] = None, v1: Optional[List[dict]] = None, load_v1: bool = True,
                 period=None, model_start: Optional[int] = None):
        #: row -> the label of the period it is bet in (labels sort in time order). A calendar month
        #: unless a caller passes something else (backtest/sb_seasons.py passes seasons).
        self.per = period or (lambda r: r["day"][:7])
        self.model_start = MODEL_START if model_start is None else model_start
        books = L.load("books") if books is None else books
        two = L.load("two_years") if two is None else two
        self.wide_raw = wide
        self.B = books
        self._idx = {(r["game_id"], r["market"], r["side"], r.get("point")): r for r in books}
        self.T = self.join(two)
        self._wide = None
        if v1 is None and load_v1:
            try:
                from backtest import walkforward as V
                v1 = V.load_history()
            except Exception:                      # no logs on this machine: approach 14 reports it
                v1 = []
        self.v1 = v1 or []
        self.months = sorted({self.per(r) for r in self.T} | {self.per(r) for r in self.B})
        self.mi = {m: i for i, m in enumerate(self.months)}
        self._codes: Dict[tuple, int] = {}
        self.t = self._offers(self.T)
        self.b = self._books(self.B)

    # -- helpers
    def join(self, rows: List[dict]) -> List[dict]:
        """Offers with what the all-books data knows about the same bet (as tools/lab_cells.joined, plus n_cons)."""
        out = []
        for r in rows:
            b = self._idx.get((r["game_id"], r["market"], r["side"], r.get("point")), {})
            out.append(dict(r, cons=b.get("cons"), ex=b.get("ex"), n_cons=b.get("n_cons"), weekday=b.get("weekday")))
        return out

    @property
    def wide(self) -> List[dict]:
        if self._wide is None:
            self._wide = self.join(L.load("two_years_wide") if self.wide_raw is None else self.wide_raw)
        return self._wide

    def code(self, k: tuple) -> int:
        return self._codes.setdefault(k, len(self._codes))

    def key_of(self, r: dict) -> int:
        return self.code((r["game_id"], r["market"], r["side"], r.get("point")))

    def gm_of(self, r: dict) -> int:
        return self.code((r["game_id"], r["market"]))

    def month_of(self, rows) -> np.ndarray:
        return np.array([self.mi[self.per(r)] for r in rows], dtype=np.int64)

    def picks(self, rows: List[dict], rank, stake=1.0, p=None) -> Picks:
        """Picks from offer rows (which carry `dec` and `pl`)."""
        return Picks([self.key_of(r) for r in rows], [self.gm_of(r) for r in rows], [r["day"] for r in rows],
                     self.month_of(rows), [r["dec"] for r in rows], [r["pl"] for r in rows], rank, stake, p)

    def _offers(self, rows) -> dict:
        t = {"key": np.array([self.key_of(r) for r in rows], dtype=np.int64),
             "gm": np.array([self.gm_of(r) for r in rows], dtype=np.int64),
             "day": np.array([r["day"] for r in rows], dtype="U10"), "month": self.month_of(rows)}
        for name in ("dec", "pl", "fair", "edge_pp", "cons", "ex", "move_pp", "move_pt", "lead_h", "n_cons"):
            t[name] = _col(rows, name)
        return t

    def _books(self, rows) -> dict:
        """Per all-books row: the best price at any bookmaker, the best at a US-facing one, and how far the
        top bookmaker stands above the middle of the others (the 'lagging book').

        Hockey totals are a different bet at several European books (60 minutes only, where the sharp book
        and the results here count overtime): see side_gaps(). Their hockey-total prices are left out of
        the best price and the middle price, and `mixed` marks those rows because the saved all-book
        average (`cons`) still includes them. The *_raw columns keep every bookmaker, for reference."""
        n = len(rows)
        best_all, best_us, lag, lag_us, best_raw, lag_raw = (np.full(n, NAN) for _ in range(6))
        mixed = np.zeros(n, dtype=bool)

        def top_and_lag(ps, pin, only=None):
            cand = ps if only is None else [x for x in ps if x[1] in only]
            if not cand:
                return NAN, NAN
            rest = [d for d, b in ps if b != cand[0][1]] + [pin]
            return cand[0][0], (cand[0][0] / float(np.median(rest)) - 1.0) if len(rest) >= 4 else NAN

        for i, r in enumerate(rows):
            ps = sorted(((d, b) for b, d in r["books"].items() if b not in EXCH), reverse=True)
            best_raw[i], lag_raw[i] = top_and_lag(ps, r["pin"])
            if (r["sport"], r["market"]) in OTHER_MARKET:
                mixed[i] = True
                ps = [x for x in ps if x[1] in US_BOOKS]
            best_all[i], lag[i] = top_and_lag(ps, r["pin"])
            best_us[i], lag_us[i] = top_and_lag(ps, r["pin"], US_BOOKS)
        t = {"key": np.array([self.key_of(r) for r in rows], dtype=np.int64),
             "gm": np.array([self.gm_of(r) for r in rows], dtype=np.int64),
             "day": np.array([r["day"] for r in rows], dtype="U10"), "month": self.month_of(rows),
             "w": np.array([r["w"] for r in rows], dtype=float), "best_all": best_all, "best_us": best_us,
             "lag": lag, "lag_us": lag_us, "best_raw": best_raw, "lag_raw": lag_raw, "mixed": mixed}
        for name in ("fair", "cons", "ex", "n_cons", "move_pp"):
            t[name] = _col(rows, name)
        return t

    def book_picks(self, sel, price, rank, stake=1.0, p=None) -> Picks:
        b = self.b
        d = price[sel]
        return Picks(b["key"][sel], b["gm"][sel], b["day"][sel], b["month"][sel], d,
                     np.where(b["w"][sel] > 0, d - 1.0, -1.0), rank[sel], stake, None if p is None else p[sel])

    def offer_picks(self, sel, rank, stake=1.0, p=None) -> Picks:
        t = self.t
        return Picks(t["key"][sel], t["gm"][sel], t["day"][sel], t["month"][sel], t["dec"][sel], t["pl"][sel],
                     rank[sel], stake, None if p is None else p[sel])


# --------------------------------------------------------------------------
# the judging: limits, bankroll, scores
# --------------------------------------------------------------------------
def first_in_group(group: np.ndarray, score: np.ndarray) -> np.ndarray:
    """Mask of the best-scored entry in each group (ties: the earlier entry)."""
    n = len(group)
    mask = np.zeros(n, dtype=bool)
    if not n:
        return mask
    s = np.where(np.isfinite(score), score, -np.inf)
    order = np.lexsort((-s, group))
    g = group[order]
    first = np.ones(n, dtype=bool)
    first[1:] = g[1:] != g[:-1]
    mask[order[first]] = True
    return mask


def kelly_fraction(p, dec):
    """Share of bankroll full Kelly would stake: (p*dec - 1) / (dec - 1), never below zero."""
    p, dec = np.asarray(p, dtype=float), np.asarray(dec, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        f = (p * dec - 1.0) / (dec - 1.0)
    return np.where(np.isfinite(f) & (f > 0), f, 0.0)


def settle(P: Picks, kelly: bool = False, raw: bool = False, warmup: int = WARMUP) -> Picks:
    """Apply the limits. Returns the bets actually placed (stake > 0), in day order, with .pnl in units.

    One bet per game and market (best rank), each stake cut to BET_CAP, and a day's stakes filled best
    rank first until DAY_CAP is used (the bet that crosses it gets what is left). With `kelly` the stake
    is a quarter of the Kelly share of the bankroll as it stood that morning; the bankroll starts at
    BANK_UNITS when the test months start and moves with each day's result. `raw` skips every limit
    (the every-offer control). Nothing here looks at a result before staking."""
    if len(P) and not raw:
        P = P.take(first_in_group(P.gm, P.rank))
    if not len(P):
        out = Picks.empty()
        out.pnl = np.zeros(0)
        return out
    order = np.lexsort((-P.rank, P.day))
    P = P.take(order)
    stake = np.zeros(len(P))
    bank = BANK_UNITS
    bounds = np.nonzero(np.r_[True, P.day[1:] != P.day[:-1], True])[0]
    for a, b in zip(bounds[:-1], bounds[1:]):
        st = KELLY_FRACTION * kelly_fraction(P.p[a:b], P.dec[a:b]) * max(bank, 0.0) if kelly else P.stake[a:b].copy()
        if not raw:
            st = np.minimum(st, BET_CAP)
            used = np.cumsum(st) - st
            st = np.clip(DAY_CAP - used, 0.0, st)
        stake[a:b] = st
        if P.month[a] >= warmup:
            bank += float((st * P.plu[a:b]).sum())
    keep = stake > 1e-12
    out = P.take(keep)
    out.stake = stake[keep]
    out.pnl = out.stake * out.plu
    return out


def metrics(bets: Picks, n_months: int, warmup: int = WARMUP, boot: int = 4000, seed: int = 7) -> dict:
    """Scores over the test months (month index >= warmup)."""
    test = n_months - warmup
    sel = bets.month >= warmup
    n = int(sel.sum())
    base = {"bets": n, "test_months": test}
    if not n:
        return dict(base, net=0.0, flat_net=0.0, staked=0.0, roi=0.0, win_rate=0.0, wins=0, losses=0, pushes=0, avg_odds=0.0,
                    max_drawdown=0.0, boot_p05=0.0, boot_p95=0.0, t_monthly=0.0, months_up=0, months_bet=0,
                    monthly=[0.0] * test, end_bankroll_usd=BANKROLL_USD, low_bankroll_usd=BANKROLL_USD, bust=False,
                    first_half=0.0, second_half=0.0)
    pnl, plu, stake, dec = bets.pnl[sel], bets.plu[sel], bets.stake[sel], bets.dec[sel]
    month, day = bets.month[sel], bets.day[sel]
    days, inv = np.unique(day, return_inverse=True)
    daily = np.bincount(inv, weights=pnl, minlength=len(days))
    cum = np.cumsum(daily)
    dd = float(np.max(np.maximum.accumulate(np.maximum(cum, 0.0)) - cum))      # deepest fall from a high (0 at the start)
    monthly = np.bincount(month - warmup, weights=pnl, minlength=test)
    played = np.bincount(month - warmup, minlength=test) > 0
    sd = float(monthly.std(ddof=1)) if test > 1 else 0.0
    rng = np.random.default_rng(seed)
    sims = daily[rng.integers(0, len(daily), size=(boot, len(daily)))].sum(axis=1)
    wins, losses = int((plu > 0).sum()), int((plu < 0).sum())
    net = float(pnl.sum())
    half = test // 2
    return dict(base, net=net, flat_net=float(plu.sum()), staked=float(stake.sum()), roi=net / float(stake.sum()) * 100.0,
                win_rate=wins / max(1, wins + losses) * 100.0, wins=wins, losses=losses, pushes=n - wins - losses,
                avg_odds=float(dec.mean()), max_drawdown=dd, boot_p05=float(np.percentile(sims, 5)),
                boot_p95=float(np.percentile(sims, 95)),
                t_monthly=float(monthly.mean() / (sd / math.sqrt(test))) if sd > 0 else 0.0,
                months_up=int((monthly > 0).sum()), months_bet=int(played.sum()), monthly=[round(float(x), 3) for x in monthly],
                end_bankroll_usd=BANKROLL_USD + UNIT_USD * net, low_bankroll_usd=BANKROLL_USD + UNIT_USD * float(min(cum.min(), 0.0)),
                bust=bool(cum.min() <= -BANK_UNITS), first_half=float(monthly[:half].sum()), second_half=float(monthly[half:].sum()))


def walk_threshold(sig, month, gm, plu, grid, default, n_months, k=SHRINK_K, min_past=MIN_PAST):
    """Bet the best-signal entry of each game and market when its signal clears a threshold that is
    re-chosen every month from the months before it: the grid value with the best past return per bet
    after shrinking (net / (bets + k)), among those with `min_past` past bets; `default` until one has.
    Returns (mask of entries to bet, {month index: threshold used})."""
    sig = np.where(np.isfinite(sig), sig, -np.inf)
    cand = np.nonzero(first_in_group(gm, sig) & (sig > -np.inf))[0]
    keep = np.zeros(len(sig), dtype=bool)
    chosen = {}
    for m in range(n_months):
        past = cand[month[cand] < m]
        thr, top = default, -np.inf
        for g in grid:
            s = past[sig[past] >= g]
            if len(s) >= min_past:
                sc = float(plu[s].sum()) / (len(s) + k)
                if sc > top:
                    top, thr = sc, g
        chosen[m] = thr
        cur = cand[month[cand] == m]
        keep[cur[sig[cur] >= thr]] = True
    return keep, chosen


def band(price):
    """The lab's price range (1.25 to 5.00): shorter and the margin eats the return, longer and a few results decide it."""
    return np.isfinite(price) & (price >= L.MIN_DEC) & (price <= L.MAX_DEC)


# --------------------------------------------------------------------------
# the approaches
# --------------------------------------------------------------------------
def a1_every_offer(D: Data) -> Picks:
    """1. Every offer in the two-year dataset at one unit (the control)."""
    t = D.t
    return D.offer_picks(np.ones(len(t["dec"]), dtype=bool), t["edge_pp"])


def a2_agent(D: Data) -> Picks:
    """2. The agent as it runs today: calc.handicapper's own checklist and confidence stakes, one a game,
    eight a day (backtest.lab.handicapper). Its settings are fixed, and were set with these two years in view."""
    rows = L.handicapper(D.T)
    return D.picks(rows, [r["edge_pp"] for r in rows], [r["_units"] for r in rows])


def a3_beats_sharp(D: Data, us: bool = False, raw: bool = False) -> Picks:
    """3. The best price at any bookmaker (or any US-facing one) is at or above the sharp book's no-vig price.
    `raw` keeps the hockey totals of the books that quote a different bet (reference only)."""
    b = D.b
    price = b["best_raw"] if raw else b["best_us"] if us else b["best_all"]
    ev = b["fair"] * price - 1.0
    return D.book_picks(band(price) & (ev >= 0), price, ev, 1.0, b["fair"])


def a5_consensus(D: Data, raw: bool = False):
    """5. The all-book average (no-vig) is the fair price: bet the best bookmaker price that beats it by a
    margin re-chosen monthly from earlier games. Hockey totals are left out (their saved average mixes
    two different bets) unless `raw`."""
    b = D.b
    price = b["best_raw"] if raw else b["best_all"]
    ok = band(price) & (b["n_cons"] >= 3) & (raw | ~b["mixed"])
    ev = np.where(ok, b["cons"] * price - 1.0, NAN)
    keep, chosen = walk_threshold(ev, b["month"], b["gm"], np.where(b["w"] > 0, price - 1.0, -1.0),
                                  (0.0, 0.01, 0.02, 0.03, 0.05), 0.02, len(D.months))
    return D.book_picks(keep, price, ev, 1.0, b["cons"]), chosen


def a6_exchange(D: Data):
    """6. Bet an offer only when the exchanges' no-vig chance is above the sharp book's, by a margin
    re-chosen monthly from earlier games."""
    t = D.t
    gap = t["ex"] - t["fair"]
    keep, chosen = walk_threshold(gap, t["month"], t["gm"], t["pl"], (0.0025, 0.005, 0.01, 0.02), 0.01, len(D.months))
    return D.offer_picks(keep, gap), chosen


def move_signal(D: Data, fade: bool = False, min_pp: float = 1.5, min_pt: float = 0.25):
    """(mask, strength) by the rule in backtest.lab.sharp_move: a handicap or total whose number moved
    counts on the number (min_pt), anything else on the change in win chance (min_pp)."""
    t = D.t
    sign = -1.0 if fade else 1.0
    known = np.isfinite(t["move_pp"])
    pt = sign * np.where(np.isfinite(t["move_pt"]), t["move_pt"], 0.0)
    pp = sign * np.where(known, t["move_pp"], 0.0)
    ok = known & np.where(pt != 0, pt >= min_pt, pp >= min_pp)
    return ok, np.where(pt != 0, pt * 10.0, pp)


def a7_follow_move(D: Data) -> Picks:
    """7. Back the side the sharp line has moved toward since the first snapshot."""
    ok, s = move_signal(D)
    return D.offer_picks(ok, s)


def a8_fade_move(D: Data) -> Picks:
    """8. Back the side the sharp line has moved away from."""
    ok, s = move_signal(D, fade=True)
    return D.offer_picks(ok, s)


def a9_lagging_book(D: Data, us: bool = False, raw: bool = False):
    """9. One bookmaker's price stands well above the middle price of the other books (four or more of
    them): bet it there. 'Well above' is re-chosen monthly from earlier games (3%, 5% or 8%)."""
    b = D.b
    price = b["best_raw"] if raw else b["best_us"] if us else b["best_all"]
    lag = np.where(band(price), b["lag_raw"] if raw else b["lag_us"] if us else b["lag"], NAN)
    keep, chosen = walk_threshold(lag, b["month"], b["gm"], np.where(b["w"] > 0, price - 1.0, -1.0),
                                  (0.03, 0.05, 0.08), 0.05, len(D.months))
    return D.book_picks(keep, price, lag), chosen


MODEL_START = 3     # months of history before a win model is first fitted
VALUE_GRID = (0.0, 0.01, 0.02, 0.04)


def _model_walk(D: Data, X: np.ndarray, fit_predict, min_train: int = 500):
    """Refit before every month on the months before it and price that month's offers. Returns the
    out-of-sample win chance per offer (NaN where there is none yet)."""
    t = D.t
    y = (t["pl"] > 0).astype(float)
    graded = t["pl"] != 0
    p = np.full(len(y), NAN)
    for m in range(D.model_start, len(D.months)):
        tr = (t["month"] < m) & graded
        te = t["month"] == m
        if tr.sum() >= min_train and te.any() and 0 < y[tr].sum() < tr.sum():
            p[te] = fit_predict(X[tr], y[tr], X[te])
    return p


def _value_picks(D: Data, p: np.ndarray):
    """Bet where model chance x price - 1 clears a value threshold chosen from the model's own earlier
    out-of-sample months."""
    t = D.t
    ev = p * t["dec"] - 1.0
    keep, chosen = walk_threshold(ev, t["month"], t["gm"], t["pl"], VALUE_GRID, 0.02, len(D.months))
    return D.offer_picks(keep, ev, 1.0, p), chosen


def a10_logit(D: Data):
    """10. Win model, simple: ridge logistic on the sharp line, other books, exchanges, line moves, side,
    market and time to start (the design of tools/lab_walk.py), refitted before every month."""
    import lab_math as M
    import lab_walk as W
    X = W.design(D.T)

    def fp(Xa, ya, Xb):
        w, _ = M.fit(Xa, ya, l2=1.0)
        return 1.0 / (1.0 + np.exp(-Xb @ w))
    return _value_picks(D, _model_walk(D, X, fp))


def tree_matrix(D: Data) -> np.ndarray:
    t = D.t
    extra = np.column_stack([t["cons"] - t["fair"], t["ex"] - t["fair"], t["n_cons"], t["move_pp"], t["move_pt"]])
    return np.hstack([np.array([L._vector(r) for r in D.T], dtype=float).reshape(len(D.T), -1), extra])


def a11_trees(D: Data):
    """11. Win model, trees: scikit-learn's histogram gradient boosting (settings of backtest.lab.fit_trees)
    on the same facts plus form and the extra checks, refitted before every month. Returns (None, reason)
    when scikit-learn is not installed."""
    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
    except ImportError:
        return None, "scikit-learn is not installed"

    def fp(Xa, ya, Xb):
        model = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.03, min_samples_leaf=200,
                                               l2_regularization=5.0, random_state=7)
        empty = ~np.isfinite(Xa).any(axis=0)           # a fact with no value at all in the training games
        if empty.any():
            Xa, Xb = Xa.copy(), Xb.copy()
            Xa[:, empty] = 0.0
            Xb[:, empty] = 0.0
        model.fit(Xa, ya)
        return model.predict_proba(Xb)[:, 1]
    return _value_picks(D, _model_walk(D, tree_matrix(D), fp))


def cells_setup(D: Data):
    import lab_cells as C
    rows = D.wide
    months = sorted({r["day"][:7] for r in rows})
    fs = C.filters()
    cells = {(sp, mk): C.Cell([r for r in rows if r["sport"] == sp and r["market"] == mk], months, fs)
             for sp in C.SPORTS for mk in C.MARKETS}
    return C, cells, {k: c.pl for k, c in cells.items()}


def a12_cells(D: Data, setup=None) -> Picks:
    """12. A rule per sport and market (18 cells), each cell's rule re-chosen every month from its own
    earlier games: tools/lab_cells.py as it stands. Each cell bets one offer a game."""
    C, cells, real = setup or cells_setup(D)
    _, bets = C.walk(cells, real, warmup=1)
    rows = [cells[k].rows[i] for k, i in bets]
    return D.picks(rows, [r["edge_pp"] for r in rows])


FAV_LO, FAV_HI = 1.25, 1.60


def a13_favourites(D: Data) -> Picks:
    """13a. Short-priced favourites, 1.25 to 1.60, as singles (the likeliest such side per game and market)."""
    t = D.t
    return D.offer_picks((t["dec"] >= FAV_LO) & (t["dec"] <= FAV_HI), t["fair"])


def _pair_picks(D: Data, pairs: List[dict]) -> Picks:
    return Picks([-1] * len(pairs), [D.code(("pair", p["game_id"])) for p in pairs], [p["day"] for p in pairs],
                 [D.mi[D.per(p["legs"][0])] for p in pairs], [p["dec"] for p in pairs], [p["pl"] for p in pairs],
                 [p["legs"][0]["fair"] * p["legs"][1]["fair"] for p in pairs])


def a13_parlays(D: Data) -> Picks:
    """13b. The same favourites as two-leg parlays: one leg a game, two games on the same day at the same
    book (backtest.lab.pairs); a pushed leg leaves a single on the other."""
    legs = L.one_per_game([r for r in D.T if FAV_LO <= r["dec"] <= FAV_HI], lambda r: r["fair"])
    return _pair_picks(D, L.pairs(legs, FAV_LO * FAV_LO - 0.01, FAV_HI * FAV_HI + 0.01))


def a13_short_pairs(D: Data) -> Picks:
    """13c. Two shorter legs (1.08 to 1.35) combined to 1.25-1.60: the lab's earlier reading (tools/lab_methods.py)."""
    import lab_methods as LM
    return _pair_picks(D, LM.whale_pairs({"legs": (1.08, 1.35), "combined": (1.25, 1.6)})(D.wide))


V1_MARKET = {"ML": "h2h", "Spread": "spreads", "Total": "totals"}
V1_MIN = 15           # backtest.walkforward.MIN_SEGMENT
V1_SHRINK = 40.0      # backtest.walkforward.SHRINK_K


def v1_segments(v1: List[dict], before: Optional[str] = None) -> Dict[tuple, float]:
    """Version-1 segments (sport, market, side) that held up: 15+ graded picks dated before `before`
    (a 'YYYY-MM' month; None = the whole log), a profit, and a profit in each half of them. Only
    moneyline, handicap and total picks in the six sports can be matched to the two-year offers."""
    seg = collections.defaultdict(list)
    for r in sorted(v1, key=lambda r: r["day"]):
        mk = V1_MARKET.get(r.get("cat"))
        if mk and r["sport"] in L._SPORTS and (before is None or r["day"][:7] < before):
            seg[(r["sport"], mk, r["side"])].append(r["pl"])
    out = {}
    for k, pls in seg.items():
        h = len(pls) // 2
        if len(pls) >= V1_MIN and sum(pls) > 0 and sum(pls[:h]) > 0 and sum(pls[h:]) > 0:
            out[k] = sum(pls) / (len(pls) + V1_SHRINK)
    return out


def a14_v1(D: Data, strict: bool = True):
    """14. Version-1 carry-over. strict: a month uses only version-1 picks logged before that month.
    Not strict (hindsight, for illustration only): segments from the whole log applied to every month.
    A 'team' segment does not say which side, so the side priced best against the sharp line is taken."""
    rows, rank, used = [], [], {}
    whole = None if strict else v1_segments(D.v1)
    cache = {}
    for r in D.T:
        m = r["day"][:7]
        if strict and m not in cache:
            cache[m] = v1_segments(D.v1, before=m)
        segs = cache[m] if strict else whole
        if not segs:
            continue
        side = r["side"] if r["side"] in ("over", "under", "draw") else "team"
        s = segs.get((r["sport"], r["market"], side))
        if s is not None:
            used.setdefault(m, set()).add((r["sport"], r["market"], side))
            rows.append(r)
            rank.append(s * 100.0 + r["edge_pp"] / 1000.0)
    return D.picks(rows, rank), {m: sorted("/".join(k) for k in v) for m, v in used.items()}


def a15_ensemble(D: Data, settled: Dict[str, Picks], top: int = 5, min_bets: int = 30, k: float = 100.0,
                 base_stake: float = 1.0, step: float = 0.5):
    """15. Each month the leading approaches are the (at most `top`) with a winning flat record over all
    earlier months, by net / (bets + k), `min_bets` bets needed. A bet is placed when two or more of
    them want the same side of the same market: `base_stake` for two, `step` more for each one beyond.
    The price is the lowest of the prices those approaches quoted (all were on offer; the lowest is safe)."""
    names = list(settled)
    leaders, agg = {}, {}
    for m in range(1, len(D.months)):
        sc = {}
        for nm in names:
            b = settled[nm]
            s = b.month < m
            n = int(s.sum())
            if n >= min_bets:
                v = float(b.plu[s].sum()) / (n + k)
                if v > 0:
                    sc[nm] = v
        lead = sorted(sc, key=lambda x: (-sc[x], x))[:top]
        leaders[D.months[m]] = lead
        if len(lead) < 2:
            continue
        for nm in lead:
            b = settled[nm]
            for i in np.nonzero((b.month == m) & (b.key >= 0))[0]:
                a = agg.setdefault((m, int(b.key[i])), [0, float("inf"), 0.0, int(b.gm[i]), str(b.day[i])])
                a[0] += 1
                a[1] = min(a[1], float(b.dec[i]))
                a[2] = float(np.sign(b.plu[i]))
    out = [(key, gm, day, m, dec, (dec - 1.0) if sg > 0 else (-1.0 if sg < 0 else 0.0), cnt + dec / 1000.0,
            base_stake + step * (cnt - 2)) for (m, key), (cnt, dec, sg, gm, day) in agg.items() if cnt >= 2]
    if not out:
        return Picks.empty(), leaders
    return Picks(*zip(*out)), leaders


# --------------------------------------------------------------------------
# is every bookmaker quoting the same bet?
# --------------------------------------------------------------------------
def side_gaps(books: List[dict], min_quotes: int = 100, min_gap: float = 0.025) -> List[dict]:
    """Bookmakers whose two sides of a market sit very differently against the sharp line, from prices
    alone (no results are read). A margin lowers both sides about equally; when one side averages
    `min_gap` better than the other AND beats the sharp no-vig price on average, the bookmaker is
    pricing a different bet (hockey totals over 60 minutes instead of the whole game). Such prices
    cannot be graded with the results saved here."""
    acc = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0]))
    for r in books:
        if r["side"] in ("over", "under", "home", "away"):
            for bk, d in r["books"].items():
                a = acc[(r["sport"], r["market"], bk)][r["side"]]
                a[0] += 1
                a[1] += r["fair"] * d - 1.0
    out = []
    for (sp, mk, bk), sides in acc.items():
        pair = [s for s in ("over", "under", "home", "away") if s in sides]
        if len(pair) != 2 or any(sides[s][0] < min_quotes for s in pair):
            continue
        ev = {s: sides[s][1] / sides[s][0] for s in pair}
        if abs(ev[pair[0]] - ev[pair[1]]) >= min_gap and max(ev.values()) > 0 and bk not in EXCH:
            out.append({"sport": sp, "market": mk, "book": bk, "quotes": sides[pair[0]][0],
                        **{f"{s}_vs_sharp_pct": round(ev[s] * 100.0, 2) for s in pair}})
    return sorted(out, key=lambda x: (x["sport"], x["market"], x["book"]))


# --------------------------------------------------------------------------
# the earlier results this must agree with
# --------------------------------------------------------------------------
def sanity(D: Data, setup=None) -> dict:
    """The lab's earlier figures, recomputed here by the lab's own conventions."""
    T = D.T
    ev = [r for r in T if r["edge_pp"] >= 0]
    start = sorted({r["day"][:7] for r in D.wide})[WARMUP]
    ag = [b for b in L.agent(per_day=None)(D.wide) if b["day"][:7] >= start]
    C, cells, real = setup or cells_setup(D)
    _, bets = C.walk(cells, real)
    n, net, _ = C.total(cells, real, C.one_per_game(cells, bets))
    return {
        "all offers flat": {"n": len(T), "net": round(sum(r["pl"] for r in T), 2), "expected_n": 21857, "expected_net": -766.5},
        "offers with edge >= 0": {"n": len(ev), "net": round(sum(r["pl"] for r in ev), 2), "expected_n": 379, "expected_net": 28.1},
        "agent rules (one a game, no daily cap, flat, test months)": {"n": len(ag), "net": round(sum(b["pl"] for b in ag), 2),
                                                                      "expected_n": 901, "expected_net": 35.1},
        "per-cell walk-forward (one a game across cells)": {"n": n, "net": round(net, 2), "expected_n": 2574, "expected_net": -46.8},
    }


# --------------------------------------------------------------------------
# run everything
# --------------------------------------------------------------------------
def run(D: Optional[Data] = None, boot: int = 4000, warmup: int = WARMUP) -> dict:
    """`warmup` 0 scores every month: an approach that has to learn then sits out, or uses its preset
    threshold, until it has enough earlier games."""
    from backtest import window as Win
    D = D or Data()
    nm = len(D.months)
    setup = cells_setup(D)
    res, notes, fitted, settled = {}, {}, {}, {}

    def add(key, name, picks, universe, ranked=True, base=False, **kw):
        bets = settle(picks, warmup=warmup, **kw)
        res[key] = dict(metrics(bets, nm, warmup, boot), id=key, name=name, universe=universe, ranked=ranked)
        s = bets.month >= warmup
        res[key]["card"] = dict(Win.card(bets.day[s], bets.dec[s], bets.pnl[s], bets.stake[s]),
                                seasons=Win.by_season(bets.day[s], bets.pnl[s], bets.stake[s]).to_dict("records"))
        if base:
            settled[key] = bets
        return bets

    two = "two-year offers, best price at the app's US books"
    allb = "all-books rows, best price at any bookmaker (exchanges excluded; hockey totals at US-facing books only), 1.25-5.00"
    usb = "all-books rows, best price at a US-facing bookmaker, 1.25-5.00"

    add("1", "Every offer, 1 unit (control; no limits applied)", a1_every_offer(D), two, raw=True)
    add("1b", "Every game and market once (best vs sharp), limits applied", a1_every_offer(D), two, ranked=False)
    add("2", "The agent as it runs today, stake by confidence", a2_agent(D), two, base=True)
    try:
        import lab_walk as W
        tuned, _ = W.tuned_agent(D.wide, warmup=warmup)
        rows = [b for m in sorted(tuned) for b in tuned[m]]
        add("2b", "Agent, settings re-chosen monthly from earlier games (flat)", D.picks(rows, [r["edge_pp"] for r in rows]),
            "wide offers", ranked=False)
    except Exception as e:                                             # pragma: no cover
        notes["2b"] = f"not run: {e}"
    p3 = a3_beats_sharp(D)
    add("3", "Price beats the sharp line, flat", p3, allb, base=True)
    add("3us", "Price beats the sharp line, US-facing books only, flat", a3_beats_sharp(D, us=True), usb, ranked=False)
    add("4", "Same bets as 3, quarter-Kelly, 5u cap, bankroll tracked", p3, allb, kelly=True)
    rawb = "all-books rows INCLUDING hockey totals quoted on a different basis (mis-graded; reference only)"
    add("3raw", "3 with the mis-matched hockey totals left in: NOT VALID", a3_beats_sharp(D, raw=True), rawb, ranked=False)
    add("4raw", "4 with the mis-matched hockey totals left in: NOT VALID", a3_beats_sharp(D, raw=True), rawb, ranked=False, kelly=True)
    add("5raw", "5 with the mis-matched hockey totals left in: NOT VALID", a5_consensus(D, raw=True)[0], rawb, ranked=False)
    add("9raw", "9 with the mis-matched hockey totals left in: NOT VALID", a9_lagging_book(D, raw=True)[0], rawb, ranked=False)
    p, fitted["5"] = a5_consensus(D)
    add("5", "Consensus of all books as the fair price", p, allb, base=True)
    p, fitted["6"] = a6_exchange(D)
    add("6", "Exchange agrees (rates the side above the sharp book)", p, two, base=True)
    add("7", "Follow the sharp move", a7_follow_move(D), two, base=True)
    add("8", "Fade the sharp move", a8_fade_move(D), two, base=True)
    p, fitted["9"] = a9_lagging_book(D)
    add("9", "Lagging book (one price well above the others' middle)", p, allb, base=True)
    p, fitted["9us"] = a9_lagging_book(D, us=True)
    add("9us", "Lagging book, US-facing books only", p, usb, ranked=False)
    p, fitted["10"] = a10_logit(D)
    add("10", "Win model, simple (logistic, refitted monthly)", p, two, base=True)
    p, why = a11_trees(D)
    if p is None:
        notes["11"] = f"not run: {why}"
    else:
        fitted["11"] = why
        add("11", "Win model, trees (sklearn gradient boosting, refitted monthly)", p, two, base=True)
    add("12", "Rule per sport and market, re-chosen monthly", a12_cells(D, setup), "wide offers (1.08-5.00)", base=True)
    add("13a", "Short-priced favourites 1.25-1.60, singles", a13_favourites(D), two, base=True)
    add("13b", "Short-priced favourites 1.25-1.60, two-leg parlays", a13_parlays(D), two)
    add("13c", "Two shorter legs (1.08-1.35) combined to 1.25-1.60", a13_short_pairs(D), "wide offers (1.08-5.00)", ranked=False)
    p, used = a14_v1(D, strict=True)
    fitted["14"] = used
    add("14", "Version-1 carry-over (only v1 picks logged before the month)", p, two, base=True)
    p, used = a14_v1(D, strict=False)
    fitted["14h"] = used
    add("14h", "Version-1 carry-over with hindsight (whole log, every month): LOOK-AHEAD", p, two, ranked=False)
    p, leaders = a15_ensemble(D, settled)
    fitted["15"] = leaders
    add("15", "Ensemble: two or more leading approaches agree", p, "lowest price quoted by the agreeing approaches")

    order = sorted((r for r in res.values() if r["ranked"]), key=lambda r: -r["net"])
    for i, r in enumerate(order):
        r["rank"] = i + 1
    t = D.t
    known = np.isfinite(t["move_pp"])
    test = t["month"] >= warmup
    info = {
        "months": D.months, "warmup": warmup, "first_test_month": D.months[warmup] if nm > warmup else None,
        "test_months": nm - warmup, "offers": len(D.T), "book_rows": len(D.B), "v1_picks": len(D.v1),
        "v1_first_day": min((r["day"] for r in D.v1), default=None), "v1_last_day": max((r["day"] for r in D.v1), default=None),
        "pushes_in_offers": int((t["pl"] == 0).sum()), "offers_with_move": int(known.sum()),
        "offers_with_move_test_months": int((known & test).sum()),
        "test_months_with_a_move": int(len(set(t["month"][known & test].tolist()))),
        "offers_with_exchange": int(np.isfinite(t["ex"]).sum()),
        "threshold_keys": {k: {D.months[m]: v for m, v in d.items()} if d and all(isinstance(m, (int, np.integer)) for m in d) else d
                           for k, d in fitted.items() if isinstance(d, dict)},
    }
    return {"info": info, "results": res, "order": [r["id"] for r in order], "sanity": sanity(D, setup) if warmup == WARMUP else {}, "notes": notes,
            "other_market_books": side_gaps(D.B)}
