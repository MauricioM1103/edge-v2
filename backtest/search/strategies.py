"""Families (the shape of a method) and the settings inside them.

A family is chosen by the search. Its settings (one threshold per signal and a price band) are chosen again
before every test period from training games only, by engine.py.
"""
from __future__ import annotations

import itertools
import random
from dataclasses import asdict, dataclass, replace
from typing import Dict, List, Tuple

import numpy as np

from backtest.search.config import Config

#: signal -> thresholds tried in training. A bet needs its signal at or above the threshold.
SIGNALS: Dict[str, Tuple[float, ...]] = {
    "value": (-0.02, 0.0, 0.01, 0.02, 0.04),     # price x fair chance - 1
    "sharp": (-0.02, 0.0, 0.01, 0.02, 0.04),     # the same against Pinnacle
    "model": (0.0, 0.05, 0.10, 0.20),            # expected return under our goal model
    "shots": (0.0, 0.05, 0.10, 0.20),            # the same from shots on target
    "form25": (0.0, 0.05, 0.10),                 # how often the last 25 would have won this, over break-even
    "form5": (0.0, 0.10, 0.20),                  # the same for the last 5
    "cold5": (0.0, 0.10, 0.20),                  # the opposite: go against the last 5
    "meetings": (0.0, 0.10, 0.20),               # head to head over two years
    "toward": (0.5, 1.0, 2.0),                   # the line moved this way, in points of chance
    "away": (0.5, 1.0, 2.0),                     # the line moved the other way
    "crowd": (1.0,),                             # not the public's side (favourites, overs, hot underdogs)
    "rest": (1.0,),                              # the rested side
}
BANDS = ((1.2, 1.8), (1.5, 2.05), (1.5, 3.5), (2.05, 3.5), (3.5, 8.0), (1.2, 8.0))
EV = ("value", "sharp", "model", "shots")        # signals that say how big the edge is, which Kelly staking needs
CLOSE_ONLY = ("toward", "away")
SIDES = {"h2h": ("any", "dog", "fav", "home", "away", "draw"), "spreads": ("any", "dog", "fav", "home", "away"),
         "totals": ("any", "over", "under"), "any": ("any",)}
SCOPES = {"soccer": ("soccer",), "us": ("us", "nfl", "ncaaf", "nba", "nhl", "mlb")}
MAX_GRID = 400


@dataclass(frozen=True)
class Family:
    signals: Tuple[str, ...]            # the first one also ranks the bets
    scope: str = "soccer"
    market: str = "any"
    side: str = "any"
    when: str = "close"                 # early: first saved price, close: closing price
    price: str = "book"                 # book: bet365, shop: best backed price among named bookmakers
    stake: str = "flat"                 # flat 1u, ladder 1-3u by checks passed, kelly: quarter Kelly 0.25-3u
    tune: str = "profit"                # what training maximises: profit, or clv (price against the closing fair price)
    window: str = "rolling"
    train: int = 12

    def to_dict(self):
        return dict(asdict(self), signals=list(self.signals))

    @staticmethod
    def from_dict(d) -> "Family":
        return Family(**dict(d, signals=tuple(d["signals"])))


def grid(f: Family) -> List[dict]:
    return [dict(th=th, band=b) for b in BANDS for th in itertools.product(*(SIGNALS[s] for s in f.signals))]


def allowed(f: Family) -> bool:
    us = f.scope in SCOPES["us"]
    s = f.signals
    return (1 <= len(s) <= 3 and len(set(s)) == len(s) and f.side in SIDES[f.market] and len(grid(f)) <= MAX_GRID
            and not (f.when == "early" and set(s) & set(CLOSE_ONLY))
            and not {"toward", "away"} <= set(s) and not {"form5", "cold5"} <= set(s)
            and not (f.tune == "clv" and (f.when != "early" or f.market not in ("h2h", "totals")))
            and not (f.stake == "kelly" and s[0] not in EV)
            and not (us and (f.when != "close" or f.price != "book" or f.side == "draw" or set(s) & {"shots", "sharp", "toward", "away"})))


def fit(f: Family, cfg: Config) -> Family:
    """Keep to the window options in the config. The training length means nothing in an expanding window."""
    w = f.window if f.window in cfg.windows else cfg.windows[0]
    return replace(f, window=w, train=0 if w == "expanding" else f.train if f.train in cfg.trains else cfg.trains[0])


def _one(rng: random.Random, gene: str, pool: str, cfg: Config):
    if gene == "signals":
        return tuple(rng.sample(list(SIGNALS), rng.choice((1, 2, 2, 3))))
    return rng.choice({"scope": SCOPES[pool], "market": tuple(SIDES), "side": ("any", "dog", "fav", "home", "away", "draw", "over", "under"),
                       "when": ("early", "close"), "price": ("book", "shop"), "stake": ("flat", "ladder", "kelly"),
                       "tune": ("profit", "clv"), "window": cfg.windows, "train": cfg.trains}[gene])


GENES = ("signals", "scope", "market", "side", "when", "price", "stake", "tune", "window", "train")


def random_family(rng: random.Random, pool: str, cfg: Config = Config()) -> Family:
    while True:
        f = fit(Family(**{g: _one(rng, g, pool, cfg) for g in GENES}), cfg)
        if allowed(f):
            return f


def mutate(rng: random.Random, f: Family, pool: str, cfg: Config = Config()) -> Family:
    """Change one or two things; half the time a signal is added, dropped or swapped."""
    while True:
        n = f
        for _ in range(rng.choice((1, 1, 2))):
            if rng.random() < 0.5:
                s, new = list(n.signals), rng.choice(list(SIGNALS))
                how = rng.choice(("add", "drop", "swap"))
                if how == "add":
                    s.insert(rng.randint(0, len(s)), new)
                elif how == "drop" and len(s) > 1:
                    s.pop(rng.randrange(len(s)))
                else:
                    s[rng.randrange(len(s))] = new
                n = replace(n, signals=tuple(s))
            else:
                g = rng.choice(GENES[1:])
                n = replace(n, **{g: _one(rng, g, pool, cfg)})
        n = fit(n, cfg)
        if n != f and allowed(n):
            return n


def cross(rng: random.Random, a: Family, b: Family, pool: str, cfg: Config = Config()) -> Family:
    """Each part from one parent or the other."""
    for _ in range(50):
        n = fit(Family(**{g: getattr(rng.choice((a, b)), g) for g in GENES}), cfg)
        if allowed(n):
            return n
    return mutate(rng, a, pool, cfg)


def seeds(pool: str) -> List[Family]:
    """Round 1: the handicapper's own ideas, written down before any result was seen."""
    if pool == "us":
        out = [Family((s,), scope="us") for s in SIGNALS]
        out += [Family(("model", "form25", "meetings"), scope="us"), Family(("model", "crowd", "rest"), scope="us"),
                Family(("value", "form25"), scope="us"), Family(("model", "crowd"), scope="us", side="dog", market="h2h")]
    else:
        out = [Family((s,)) for s in SIGNALS]                                               # each check alone
        out += [Family(("model", "form25", "meetings")), Family(("model", "crowd", "rest")),   # the five checks, in threes
                Family(("model", "form25", "toward")), Family(("form25", "crowd", "rest")),
                Family(("value", "form25"), price="shop"), Family(("value", "form5"), price="shop", when="early"),
                Family(("value",), price="shop", when="early", market="h2h", tune="clv"),
                Family(("sharp",), price="shop", when="early", market="h2h", tune="clv"),
                Family(("sharp",), price="shop"), Family(("model", "crowd"), side="dog", market="h2h"),
                Family(("shots", "cold5"), market="h2h"), Family(("model", "value"), stake="kelly", price="shop")]
    return [f for f in out if allowed(f)]


def signal(P, name: str, dec: np.ndarray) -> np.ndarray:
    """One number a row, higher is better. P is engine.Pool; only columns known at bet time are touched."""
    be = 1 / dec
    if name == "value":
        return dec * P.fair - 1
    if name == "sharp":
        return dec * P.sharp - 1
    if name == "model":
        return P.ew * (dec - 1) - P.el
    if name == "shots":
        return P.sw * (dec - 1) - P.sl
    return {"form25": lambda: P.rate25 - be, "form5": lambda: P.rate5 - be, "cold5": lambda: be - P.rate5, "meetings": lambda: P.h2h - be,
            "toward": lambda: P.move, "away": lambda: -P.move, "crowd": lambda: P.crowd, "rest": lambda: P.rest}[name]()


def stake(P, f: Family, dec: np.ndarray, first: np.ndarray) -> np.ndarray:
    if f.stake == "kelly":
        return np.clip(25 * np.nan_to_num(first) / (dec - 1), 0.25, 3.0)        # 1u is 1% of the bankroll
    if f.stake == "ladder":
        be = 1 / dec
        with np.errstate(invalid="ignore"):
            n = ((P.ew * (dec - 1) - P.el > 0).astype(int) + (P.rate25 > be) + (P.h2h > be) + (P.crowd > 0) + (P.rest > 0))
        return np.clip(n - 2, 1, 3).astype(float)
    return np.ones(len(dec))
