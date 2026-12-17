"""Strategy lab: many ways of picking bets, judged on the same priced games.

The Handicapper's own walk-forward (backtest/agent_walkforward.py) answers
"what would the agent as written have done". This asks the wider question:
of the ways the app could pick moneyline, spread and total bets, which holds
up on prices it never saw?

Two parts.

1. dataset(): every bet that was on offer in the historical snapshots (the
   same snapshots and candidates the walk-forward uses), each with what was
   knowable before the game (the sharp fair value, the price, the form check
   and the extra checks) and how it finished. Built once, saved to
   .odds_cache/lab/. Buying snapshots is the only thing that costs credits.

2. Methods and the judging protocol (further down). A method sees a day's
   offers and returns the ones it bets. The time span is cut into three:

       train     methods with numbers to fit are fitted here
       select    every method is scored here; the winner is chosen here
       holdout   looked at once, for the winner and the baselines

   Choosing the best of many on the same data it is scored on always finds
   a "winner": with dozens of tries one of them is far ahead by luck alone.
   The holdout is what says whether the choice meant anything.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sys
from typing import Callable, Dict, Iterable, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

LAB_DIR = os.path.join(ROOT, ".odds_cache", "lab")
READS = ("rest", "venue", "h2h", "rated", "move", "exchange")
#: Offers outside this price range are not kept: below it the margin eats the
#: return, above it a few results decide everything.
MIN_DEC, MAX_DEC = 1.25, 5.0


# --------------------------------------------------------------------------
# 1. dataset
# --------------------------------------------------------------------------
def build(start: dt.date, end: dt.date, sports=None, step: int = 2, max_credits: int = 0, log=print,
          plan_only: bool = False, min_dec: float = MIN_DEC) -> dict:
    """Price, describe and grade every offer in [start, end]. Returns
    {"rows": [...], "spent", "missing", "snapshots", "games"}."""
    from apis import form
    from backtest import agent_walkforward as W
    from backtest import filter_backtest as FB
    from calc import reads as R

    sports = tuple(sports or W.PLAN)
    look = dt.timedelta(days=R.DEFAULT_SEASON_DAYS + 2)
    fin = {sp: W.finals(sp, start - look, end + dt.timedelta(days=2)) for sp in sports}
    act = W.active_days(fin)
    plan = W.snapshots(start, end, sports, step, act)
    if step != 1:
        # snapshots bought earlier on another step are free: use them as well
        have = {(sp, iso) for sp, iso, _ in plan}
        plan += [x for x in W.snapshots(start, end, sports, 1, act)
                 if (x[0], x[1]) not in have and W._is_cached(W.espn.ODDS_API_SPORT_KEYS[x[0]], x[1])]
        plan.sort(key=lambda x: (x[1], x[0]))
    if plan_only:
        need = [sp for sp, iso, _ in plan if not W._is_cached(W.espn.ODDS_API_SPORT_KEYS[sp], iso)]
        import collections
        return {"snapshots": len(plan), "on_disk": len(plan) - len(need), "to_buy": len(need),
                "by_sport": dict(collections.Counter(need))}
    games, spent, missing = W.fetch_games(plan, max_credits, log)
    by_day = {sp: {} for sp in sports}
    for sp, gs in fin.items():
        for g in gs:
            by_day[sp].setdefault(g["date"], []).append(g)
    by_id = {g["id"]: g for g in games}
    today = dt.datetime.now(dt.timezone.utc).date()
    memo: Dict[tuple, tuple] = {}
    rows, ungraded = [], 0
    for g in games:
        for b in FB.candidates(g):
            if not (min_dec <= b["dec"] <= MAX_DEC):
                continue
            res = W.result_for(b, by_day[b["sport"]])
            if res is None:
                ungraded += 1
                continue
            sp = b["sport"]
            day = b["start"].astimezone(W.CT).date()
            day8 = day.strftime("%Y%m%d")
            if (sp, day8) not in memo:
                lo = (day - dt.timedelta(days=form.LOOKBACK_DAYS.get(sp, form.DEFAULT_LOOKBACK))).strftime("%Y%m%d")
                slo = (day - dt.timedelta(days=R.season_days(sp))).strftime("%Y%m%d")
                season = [x for x in fin.get(sp, []) if slo <= x["date"] < day8]      # strictly before the bet's day
                memo[(sp, day8)] = ([x for x in season if x["date"] >= lo], season, R.ratings(season))
            seen, season, rt = memo[(sp, day8)]
            fm = form.check_pick(seen, b["home_team"], b["away_team"], b["market"], b["side"], b.get("point"))
            rd = _reads(b, by_id.get(b["game_id"]), season, rt, day8)
            rows.append({
                "game_id": b["game_id"], "sport": sp, "market": b["market"], "side": b["side"], "point": b.get("point"),
                "home_team": b["home_team"], "away_team": b["away_team"], "day": b["day"], "lead_h": round(b["lead_h"], 2),
                "fair": round(b["fair"], 5), "dec": round(b["dec"], 4), "book": b["book"], "edge_pp": round(b["edge_pp"], 3),
                "is_fav": b.get("is_fav"), "form": fm["verdict"], "reads": rd,
                **line_move(b, by_id.get(b["game_id"])),
                "pl": round(FB.grade(b, res), 4), "score": f"{res['away']}-{res['home']}",
            })
    rows.sort(key=lambda r: (r["day"], r["game_id"], r["market"], r["side"]))
    return {"start": start.isoformat(), "end": end.isoformat(), "rows": rows, "spent": spent, "missing": missing,
            "snapshots": len(plan), "games": len(games), "ungraded": ungraded}


def _reads(b, game, season, rt, day8) -> dict:
    """The extra checks that can be rebuilt for a past day (no weather: it
    would mean a network lookup for every total, and it only covers totals)."""
    from calc import reads as R
    sp, home, away, mk, side, pt = b["sport"], b["home_team"], b["away_team"], b["market"], b["side"], b.get("point")
    out = {
        "rest": R.rest(season, home, away, sp, day8, mk, side),
        "venue": R.venue(season, home, away, mk, side, pt),
        "h2h": R.h2h(season, home, away, mk, side, pt),
        "rated": R.rated(rt, home, away, sp, mk, side, pt, b.get("dec") or 0.0),
    }
    name = R.outcome_name(game or {}, mk, side)
    if game and name:
        prev = game.get("_prev")
        then = R.book_line(prev, ("pinnacle",), mk, name) if prev else None
        out["move"] = R.move(then, {"fair": b["fair"], "point": pt}, mk, side)
        out["exchange"] = R.exchange(b["fair"], R.book_line(game, R.EXCHANGES, mk, name, pt, same_point=True))
    return {k: v["verdict"] for k, v in out.items()}


def line_move(b: dict, game: Optional[dict]) -> dict:
    """How far the sharp book moved on this side between the first snapshot
    that listed the game and the one the offer is priced from.

    move_pp: change in its no-vig win chance, in points (+ = toward this side).
    move_pt: change in the handicap or total, in the side's favour (+0.5 means
             the number moved half a point toward this side); 0 for moneylines.
    prev_h:  hours between the two snapshots.
    All three are None when there is no earlier sharp line."""
    from calc import reads as R
    none = {"move_pp": None, "move_pt": None, "prev_h": None}
    prev = (game or {}).get("_prev")
    name = R.outcome_name(game or {}, b["market"], b["side"])
    if not prev or not name:
        return none
    then = R.book_line(prev, ("pinnacle",), b["market"], name)
    if not then:
        return none
    pt = 0.0
    p0, p1 = then.get("point"), b.get("point")
    if b["market"] != "h2h" and p0 is not None and p1 is not None:
        d = float(p1) - float(p0)
        pt = (d if b["side"] == "over" else -d) if b["market"] == "totals" else -d
        if b["market"] == "totals" and b["side"] not in ("over", "under"):
            pt = 0.0
    hours = None
    try:
        hours = round((_ts(game.get("_snap")) - _ts(prev.get("_snap"))).total_seconds() / 3600.0, 1)
    except (TypeError, ValueError, AttributeError):
        pass
    return {"move_pp": round((float(b["fair"]) - float(then["fair"])) * 100.0, 2), "move_pt": round(pt, 2), "prev_h": hours}


def _ts(s):
    return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def save(name: str, data: dict) -> str:
    os.makedirs(LAB_DIR, exist_ok=True)
    path = os.path.join(LAB_DIR, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    return path


def load(name: str) -> List[dict]:
    with open(os.path.join(LAB_DIR, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)["rows"]


# --------------------------------------------------------------------------
# 2. scoring
# --------------------------------------------------------------------------
Z90 = 1.645


def score(bets: List[dict]) -> dict:
    """Flat one-unit stakes. `luck` is the half-width of the range 9 in 10
    bettors with no edge would finish in on these same prices (each bet wins
    1/price of the time), so net > luck means "better than luck explains"."""
    n = len(bets)
    if not n:
        return {"n": 0, "wins": 0, "losses": 0, "net": 0.0, "roi": 0.0, "luck": 0.0, "z": 0.0, "avg_dec": 0.0, "days": 0}
    net = sum(b["pl"] for b in bets)
    var = sum(b["dec"] - 1.0 for b in bets)
    sd = math.sqrt(var)
    return {"n": n, "wins": sum(1 for b in bets if b["pl"] > 0), "losses": sum(1 for b in bets if b["pl"] < 0),
            "net": net, "roi": net / n * 100.0, "luck": Z90 * sd, "z": net / sd if sd else 0.0,
            "avg_dec": sum(b["dec"] for b in bets) / n, "days": len({b["day"] for b in bets})}


def one_per_game(bets: List[dict], rank: Callable[[dict], float], per_day: Optional[int] = None) -> List[dict]:
    """Best-ranked bet per game, then at most `per_day` a day (best first)."""
    best: Dict[str, dict] = {}
    for b in bets:
        cur = best.get(b["game_id"])
        if cur is None or rank(b) > rank(cur):
            best[b["game_id"]] = b
    out = list(best.values())
    if per_day:
        days: Dict[str, List[dict]] = {}
        for b in out:
            days.setdefault(b["day"], []).append(b)
        out = [b for d in days.values() for b in sorted(d, key=rank, reverse=True)[:per_day]]
    return sorted(out, key=lambda b: (b["day"], b["game_id"]))


def split(rows: List[dict], train_end: str, select_end: str):
    """(train, select, holdout) by day: train <= train_end < select <= select_end < holdout."""
    return ([r for r in rows if r["day"] <= train_end],
            [r for r in rows if train_end < r["day"] <= select_end],
            [r for r in rows if r["day"] > select_end])


# --------------------------------------------------------------------------
# 3. methods
# --------------------------------------------------------------------------
def net_checks(r: dict) -> int:
    vs = list((r.get("reads") or {}).values())
    return vs.count("supports") - vs.count("contradicts")


def rule(min_dec=MIN_DEC, max_dec=MAX_DEC, min_edge=None, max_edge=None, min_fair=None, max_fair=None, form=None,
         markets=None, sports=None, fav=None, min_checks=None, need=None, avoid=None, per_day=None,
         rank: Callable[[dict], float] = lambda b: b["edge_pp"]) -> Callable[[List[dict]], List[dict]]:
    """A fixed rule. `need` / `avoid` are {check: verdict}: bet only when the
    check says that / never when it says that."""
    def pick(rows: List[dict]) -> List[dict]:
        out = []
        for b in rows:
            if not (min_dec <= b["dec"] <= max_dec):
                continue
            if min_edge is not None and b["edge_pp"] < min_edge:
                continue
            if max_edge is not None and b["edge_pp"] > max_edge:
                continue
            if min_fair is not None and b["fair"] < min_fair:
                continue
            if max_fair is not None and b["fair"] >= max_fair:
                continue
            if form is not None and b["form"] not in form:
                continue
            if markets is not None and b["market"] not in markets:
                continue
            if sports is not None and b["sport"] not in sports:
                continue
            if fav is not None and b.get("is_fav") is not fav:
                continue
            if min_checks is not None and net_checks(b) < min_checks:
                continue
            rd = b.get("reads") or {}
            if need and any(rd.get(k) != v for k, v in need.items()):
                continue
            if avoid and any(rd.get(k) == v for k, v in avoid.items()):
                continue
            out.append(b)
        return one_per_game(out, rank, per_day)
    return pick


def move_strength(r: dict) -> Optional[float]:
    """One number for "the sharp line moved toward this side": the handicap or
    total move in points when the number itself changed, otherwise the change
    in win chance. None when no earlier line is known."""
    if r.get("move_pp") is None:
        return None
    pt = r.get("move_pt") or 0.0
    return pt * 10.0 if pt else float(r["move_pp"])


def sharp_move(min_pp: float = 1.5, min_pt: float = 0.25, fade: bool = False, min_dec: float = MIN_DEC, max_dec: float = MAX_DEC,
               markets=None, sports=None, max_gap: Optional[float] = None, per_day: Optional[int] = None):
    """Back the side the sharp line has moved toward (or, with `fade`, the side
    it moved away from). A handicap or total whose number changed counts when
    it moved at least `min_pt` its way (win chances at two different numbers
    cannot be compared, so the number decides); anything else counts when the
    win chance moved `min_pp`.
    `max_gap` is the most the price may sit below the sharp line, in points."""
    def pick(rows: List[dict]) -> List[dict]:
        out = []
        for b in rows:
            if b.get("move_pp") is None or not (min_dec <= b["dec"] <= max_dec):
                continue
            if markets is not None and b["market"] not in markets:
                continue
            if sports is not None and b["sport"] not in sports:
                continue
            if max_gap is not None and b["edge_pp"] < -max_gap:
                continue
            pt, pp = b.get("move_pt") or 0.0, b["move_pp"]
            if fade:
                pt, pp = -pt, -pp
            if pt:
                if pt < min_pt:
                    continue
            elif pp < min_pp:
                continue
            out.append(b)
        sign = -1.0 if fade else 1.0
        return one_per_game(out, lambda b: sign * (move_strength(b) or 0.0), per_day)
    return pick


def pairs(legs: List[dict], lo: float, hi: float, rank: Callable[[dict], float] = lambda b: b["fair"],
          same_book: bool = True) -> List[dict]:
    """Two-leg bets from one day's legs: best-ranked leg first, joined to the
    next unused leg from another game whose combined price lands in [lo, hi].
    Each leg is used once. A pushed leg leaves a single on the other one.
    With `same_book` both legs must be priced at one book, since a two-leg
    bet cannot be split across two."""
    days: Dict[str, List[dict]] = {}
    for b in legs:
        days.setdefault(b["day"], []).append(b)
    out = []
    for day in sorted(days):
        pool = sorted(days[day], key=rank, reverse=True)
        used: set = set()
        for i, a in enumerate(pool):
            if i in used:
                continue
            for j in range(i + 1, len(pool)):
                c = pool[j]
                if j in used or c["game_id"] == a["game_id"] or not (lo <= a["dec"] * c["dec"] <= hi):
                    continue
                if same_book and a.get("book") != c.get("book"):
                    continue
                used.update((i, j))
                dec = a["dec"] * c["dec"]
                if a["pl"] < 0 or c["pl"] < 0:
                    pl = -1.0
                elif a["pl"] == 0 or c["pl"] == 0:
                    pl = a["pl"] + c["pl"]
                else:
                    pl = dec - 1.0
                out.append({"game_id": a["game_id"] + "+" + c["game_id"], "day": day, "dec": round(dec, 4), "pl": round(pl, 4),
                            "sport": a["sport"] if a["sport"] == c["sport"] else "mixed", "market": "pair", "legs": [a, c]})
                break
    return out


def features(b: dict) -> List[str]:
    """Named yes/no facts about an offer, for the fitted methods."""
    f = [f"sport={b['sport']}", f"market={b['market']}", f"sport*market={b['sport']}/{b['market']}", f"form={b['form']}"]
    d = b["dec"]
    f.append("price=" + ("<1.6" if d < 1.6 else "1.6-1.85" if d < 1.85 else "1.85-2.05" if d <= 2.05 else "2.05-2.6" if d < 2.6 else ">2.6"))
    e = b["edge_pp"]
    f.append("gap=" + ("<-3" if e < -3 else "-3..-1.5" if e < -1.5 else "-1.5..0" if e < 0 else "0..1.5" if e < 1.5 else ">1.5"))
    if b.get("is_fav") is not None:
        f.append("fav" if b["is_fav"] else "dog")
    if b["market"] == "totals":
        f.append(f"total={b['side']}")
    if b["side"] in ("home", "away"):
        f.append(f"side={b['side']}")
    for k, v in (b.get("reads") or {}).items():
        if v in ("supports", "contradicts"):
            f.append(f"{k}={v}")
    return f


def fit_segments(train: List[dict], shrink: float = 150.0) -> Dict[str, float]:
    """Each fact's return per bet in the training span, pulled toward the
    all-bets return: a fact seen `shrink` times counts for half."""
    base = sum(b["pl"] for b in train) / max(1, len(train))
    tot: Dict[str, List[float]] = {}
    for b in train:
        for k in features(b):
            t = tot.setdefault(k, [0.0, 0])
            t[0] += b["pl"]
            t[1] += 1
    return {"_base": base, **{k: ((s / n) - base) * (n / (n + shrink)) for k, (s, n) in tot.items()}}


def segment_score(model: Dict[str, float], b: dict) -> float:
    return model["_base"] + sum(model.get(k, 0.0) for k in features(b))


def fit_logit(train: List[dict], l2: float = 200.0, iters: int = 25) -> Dict[str, float]:
    """Does the bet win more often than the sharp line says? Logistic model on
    top of the sharp probability (offset), one weight per fact, ridge penalty
    `l2` (in bets: a fact needs about that many bets before its weight counts).
    A weight of zero everywhere reproduces the sharp line exactly."""
    import numpy as np
    data = [b for b in train if b["pl"] != 0 and 0.02 < b["fair"] < 0.98]
    names = sorted({k for b in data for k in features(b)})
    idx = {k: i for i, k in enumerate(names)}
    X = np.zeros((len(data), len(names)))
    for r, b in enumerate(data):
        for k in features(b):
            X[r, idx[k]] = 1.0
    off = np.array([math.log(b["fair"] / (1 - b["fair"])) for b in data])
    y = np.array([1.0 if b["pl"] > 0 else 0.0 for b in data])
    w = np.zeros(len(names))
    eye = np.eye(len(names)) * l2
    for _ in range(iters):                      # Newton steps; converges in a handful
        p = 1.0 / (1.0 + np.exp(-(off + X @ w)))
        g = X.T @ (p - y) + l2 * w
        h = (X * (p * (1 - p))[:, None]).T @ X + eye
        step = np.linalg.solve(h, g)
        w -= step
        if float(np.abs(step).max()) < 1e-7:
            break
    return {k: float(w[i]) for k, i in idx.items()}


def logit_prob(w: Dict[str, float], b: dict) -> float:
    z = math.log(b["fair"] / (1 - b["fair"])) + sum(w.get(k, 0.0) for k in features(b))
    return 1.0 / (1.0 + math.exp(-z))


_V = {"supports": 1.0, "contradicts": -1.0}
_SPORTS = ("nfl", "ncaaf", "epl", "nba", "nhl", "mlb")
_MARKETS = ("h2h", "spreads", "totals")


def _vector(b: dict) -> List[float]:
    rd = b.get("reads") or {}
    return ([b["fair"], b["dec"], b["edge_pp"], min(b.get("lead_h") or 0.0, 48.0),
             1.0 if b.get("is_fav") else 0.0 if b.get("is_fav") is False else 0.5, _V.get(b["form"], 0.0),
             1.0 if b["side"] in ("home", "over") else 0.0]
            + [_V.get(rd.get(k), 0.0) for k in READS]
            + [1.0 if b["sport"] == s else 0.0 for s in _SPORTS] + [1.0 if b["market"] == m else 0.0 for m in _MARKETS])


def fit_trees(train: List[dict]):
    """Gradient-boosted trees on the raw numbers (price, sharp probability,
    gap, form and check verdicts, sport, market): can find combinations the
    one-weight-per-fact model cannot. Shallow and heavily regularised, since
    the signal, if there is any, is tiny next to the noise. None when
    scikit-learn is not installed (it is not an app dependency)."""
    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
    except ImportError:
        return None
    data = [b for b in train if b["pl"] != 0]
    model = HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.03, min_samples_leaf=200,
                                           l2_regularization=5.0, random_state=7)
    model.fit([_vector(b) for b in data], [1 if b["pl"] > 0 else 0 for b in data])
    return model


def tree_scores(model, rows: List[dict]) -> Dict[int, float]:
    """{id(row): expected return per unit} for every row, in one pass."""
    if model is None or not rows:
        return {}
    p = model.predict_proba([_vector(b) for b in rows])[:, 1]
    return {id(b): float(pi) * b["dec"] - 1.0 for b, pi in zip(rows, p)}


def scored(score_fn: Callable[[dict], float], threshold: float, per_day: Optional[int] = None,
           min_dec: float = MIN_DEC, max_dec: float = MAX_DEC) -> Callable[[List[dict]], List[dict]]:
    def pick(rows: List[dict]) -> List[dict]:
        out = [dict(b, _s=score_fn(b)) for b in rows if min_dec <= b["dec"] <= max_dec]
        return one_per_game([b for b in out if b["_s"] >= threshold], lambda b: b["_s"], per_day)
    return pick


#: The agent's settings as it runs today (calc/handicapper.py).
AGENT_NOW = dict(price_min=1.60, price_max=2.05, min_fair=0.46, max_gap=1.5, form=("supports",), checks_against=2, per_day=8)


def agent(price_min=1.60, price_max=2.05, min_fair=0.46, max_gap=1.5, form=("supports",), checks_against=2, per_day=8,
          sports=None, markets=None) -> Callable[[List[dict]], List[dict]]:
    """The Handicapper's rules with every number adjustable, for sweeps.
    With no arguments it is the agent as it runs (tests hold it to that).
    `max_gap` None = no limit on how far the price may sit behind the sharp
    line; `form` None = form not required; `checks_against` None = the extra
    checks cannot veto; `per_day` None = no daily cap."""
    def pick(rows: List[dict]) -> List[dict]:
        out = []
        for b in rows:
            if not (price_min <= b["dec"] <= price_max) or b["fair"] < min_fair:
                continue
            if max_gap is not None and b["edge_pp"] < -max_gap - 1e-9:
                continue
            if form is not None and b["form"] not in form:
                continue
            if checks_against is not None and -net_checks(b) >= checks_against:
                continue
            if sports is not None and b["sport"] not in sports:
                continue
            if markets is not None and b["market"] not in markets:
                continue
            out.append(b)
        return one_per_game(out, lambda b: b["edge_pp"], per_day)
    return pick


def handicapper(rows: List[dict]) -> List[dict]:
    """The agent as it runs today, through calc.handicapper itself (no splits,
    as in any backtest). One per game and eight a day by price against the
    sharp line, as calc.handicapper.cap does."""
    from calc import handicapper as H
    keep = []
    for b in rows:
        a = H.assess({"dec": b["dec"], "fair": b["fair"], "edge_pp": b["edge_pp"], "market": b["market"], "sport": b["sport"],
                      "side": b["side"], "is_prop": False},
                     form={"verdict": b["form"], "text": ""},
                     reads={k: {"verdict": v, "text": ""} for k, v in (b.get("reads") or {}).items()})
        if a["passes"]:
            keep.append(dict(b, _units=a["units"], _conf=a["confidence"]))
    return one_per_game(keep, lambda b: b["edge_pp"], 8)
