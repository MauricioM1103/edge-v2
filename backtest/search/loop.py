"""The iteration loop: score a round of families, breed the next from the best, stop when the targets are met."""
from __future__ import annotations

import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field, replace
from typing import Callable, List, Optional

import numpy as np

from backtest.search import data as D
from backtest.search import engine as E
from backtest.search import evaluate as V
from backtest.search import strategies as S
from backtest.search.config import Config

MIN_BETS = 100                 # fewer test bets than this never leads the search


@dataclass
class History:
    tried: List[dict] = field(default_factory=list)
    best: Optional[dict] = None          # the winner, or the closest miss when nothing met the targets
    met: bool = False
    rounds: int = 0

    @property
    def count(self):
        return len(self.tried)


def measurable(f: S.Family) -> bool:
    """Can this family's prices be held against the close? Handicaps change line too often."""
    return f.when == "early" and f.market in ("h2h", "totals")


def first_round(rng: random.Random, cfg: Config, pool: str) -> List[S.Family]:
    out = [S.fit(f, cfg) for f in S.seeds(pool)]
    if cfg.rank == "clv":                     # the same ideas, asked of the early price
        out = [replace(f, when="early", tune="clv", market=f.market if f.market == "totals" else "h2h") for f in out]
        out = [f for f in dict.fromkeys(out) if S.allowed(f)]
    return out if cfg.per_round >= len(out) else out[:cfg.per_round]


def next_round(rng: random.Random, cfg: Config, pool: str, ranked: List[S.Family], seen: set) -> List[S.Family]:
    """Half changes to the best so far, a fifth crosses of two of them, the rest new."""
    top, out = ranked[:cfg.keep], []
    tries = 0
    while len(out) < cfg.per_round and tries < 5000:
        tries += 1
        u = rng.random()
        if len(top) >= 2 and u < 0.2:
            f = S.cross(rng, *rng.sample(top, 2), pool, cfg)
        elif top and u < 0.7:
            f = S.mutate(rng, rng.choice(top), pool, cfg)
        else:
            f = S.random_family(rng, pool, cfg)
        if f in seen or (cfg.rank == "clv" and not measurable(f)):
            continue
        seen.add(f)
        out.append(f)
    return out


def _rounds(cfg: Config, pool: str, score: Callable[[List[S.Family]], List[tuple]]):
    """The search itself, the same for real and made-up results. score() gives (z, bets, extra) for each family."""
    rng = random.Random(cfg.seed)
    fams = first_round(rng, cfg, pool)
    seen, board = set(fams), []
    for _ in range(cfg.rounds):
        got = score(fams)
        board += [(z if n >= MIN_BETS else -np.inf, -len(board) - i, f) for i, (f, (z, n, _x)) in enumerate(zip(fams, got))]
        board.sort(key=lambda b: (-b[0], -b[1]))
        yield fams, got, board[0][0]
        fams = next_round(rng, cfg, pool, [b[2] for b in board if np.isfinite(b[0]) and b[0] > 0], seen)


def clv_score(f: S.Family, clv: np.ndarray, stake: np.ndarray, week: np.ndarray) -> float:
    """How surely the prices taken beat the close. 0 for families it cannot be measured on."""
    return V.z_score(np.nan_to_num(clv) * stake, week) if measurable(f) else 0.0


def closest(cands: List[dict]) -> dict:
    """The best of a list: those that met every profit target first, then those with enough bets to mean anything."""
    enough = [c for c in cands if c["stats"]["bets"] >= MIN_BETS]
    return max([c for c in cands if not c["misses"]] or enough or cands, key=lambda c: c["stats"]["score"])


def judge(P: E.Pool, f: S.Family, cfg: Config) -> dict:
    """One family's walk-forward on real results."""
    r = E.walk(P, f, P.pl(f.price), cfg)
    pnl = P.pl(f.price)[r.idx] * r.stake
    s = V.stats(pnl, r.stake, getattr(P, f.price)[r.idx])
    c = P.clv(f.price)[r.idx]
    s["clv"] = float(np.nanmean(c)) if (~np.isnan(c)).any() else float("nan")
    s["clv_z"] = clv_score(f, c, r.stake, P.week[r.idx])
    s["z"] = V.z_score(pnl, P.week[r.idx])
    s["score"] = s["clv_z"] if cfg.rank == "clv" else s["z"]
    if f.price == "shop":
        s["second_profit"] = float((P.pl("second")[r.idx] * r.stake).sum())
    return dict(family=f.to_dict(), stats=s, misses=V.misses(s, cfg.targets), picks=r.picks, periods=r.periods, latest=r.latest)


def _init(P, cfg):
    global _P, _C
    _P, _C = P, cfg


def _judge(f):
    return judge(_P, f, _C)


def search(P: E.Pool, cfg: Config, pool: str, bar: float, jobs: int = 1, say=lambda s: None) -> History:
    """Run until a family meets every target and beats the luck bar, or the rounds run out."""
    h = History()
    ex = ProcessPoolExecutor(jobs, initializer=_init, initargs=(P, cfg)) if jobs > 1 else None

    def score(fams):
        got = list(ex.map(_judge, fams)) if ex else [judge(P, f, cfg) for f in fams]
        return [(g["stats"]["score"], g["stats"]["bets"], g) for g in got]
    try:
        for fams, got, _ in _rounds(cfg, pool, score):
            h.rounds += 1
            new = [dict(g[2], round=h.rounds) for g in got]
            h.tried += new
            won = [c for c in new if c["stats"]["bets"] >= MIN_BETS and not c["misses"] and c["stats"]["score"] > bar]
            h.met = bool(won)
            h.best = closest(won or h.tried)
            b = h.best["stats"]
            say(f"round {h.rounds}: {h.count} tried, best score {b['score']:.2f} (luck bar {bar:.2f}), {b['bets']} bets, "
                f"{b['profit']:+.1f}u, ROI {b['roi']:+.1%}, misses {h.best['misses']}")
            if h.met:
                break
    finally:
        if ex:
            ex.shutdown()
    return h


# ------------------------------------------------------------------ luck
def luck_run(P: E.Pool, cfg: Config, pool: str, seed: int) -> np.ndarray:
    """The whole search on one set of made-up break-even results: the best score after each round."""
    tiers = ("book", "shop") if pool == "soccer" else ("book",)
    pl = {t: D.null_pl(P.t, t, seed, P.group) for t in tiers}
    clv = {t: D.null_clv(P.t, t, seed + 500_000, P.group) for t in tiers}

    def score(fams):
        out = []
        for f in fams:
            r = E.walk(P, f, pl[f.price], cfg, clv[f.price])
            z = clv_score(f, clv[f.price][r.idx], r.stake, P.week[r.idx]) if cfg.rank == "clv" else V.z_score(pl[f.price][r.idx] * r.stake, P.week[r.idx])
            out.append((z, len(r.idx), None))
        return out
    return np.array([max(best, 0.0) for _, _, best in _rounds(cfg, pool, score)])      # 0 while nothing has enough bets


def _luck(a):
    return luck_run(_P, _C, *a)


def luck(P: E.Pool, cfg: Config, pool: str, jobs: int = 1, start: int = 1000, say=lambda s: None) -> np.ndarray:
    """[runs, rounds] best score so far. Always runs every round."""
    todo = [(pool, start + i) for i in range(cfg.luck_runs)]
    if jobs == 1:
        return np.array([luck_run(P, cfg, *a) for a in todo])
    out = []
    with ProcessPoolExecutor(jobs, initializer=_init, initargs=(P, cfg)) as ex:
        for i, r in enumerate(ex.map(_luck, todo), 1):
            out.append(r)
            if i % 10 == 0:
                say(f"luck {i}/{len(todo)}")
    return np.array(out)


def bar(runs: np.ndarray, cfg: Config) -> float:
    """One fixed bar: the chosen percentile of the best score after all rounds."""
    return float(np.percentile(runs[:, -1], cfg.luck_pct))
