"""Every knob of the search in one place. Change values here or pass a JSON file: tools/search_run.py --config my.json"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, replace
from typing import Tuple


@dataclass(frozen=True)
class Targets:
    """What a method must show on its walk-forward test bets."""
    bets: int = 300              # at least this many
    profit: float = 0.0          # units after the bookmaker's cut, more than
    roi: float = 0.05            # units won per unit staked, at least
    profit_factor: float = 1.05  # units won on winners / units lost on losers, at least
    drawdown: float = 40.0       # worst fall from a high point in units, less than
    streak: int = 15             # longest run of losing bets, less than


@dataclass(frozen=True)
class Config:
    # walk-forward
    test_months: int = 3         # length of each test period
    first_train: int = 12        # months of prices before the first test period
    score_from: str = ""         # no test period starts before this day's month; earlier games only train ("" = no such limit)
    windows: Tuple[str, ...] = ("rolling", "expanding")
    trains: Tuple[int, ...] = (12, 24)      # rolling window lengths to try, in months
    min_train_bets: int = 100    # a setting needs this many training bets to be chosen
    # betting
    day_bets: int = 8
    # search
    rounds: int = 40             # give up after this many
    per_round: int = 24          # new families a round
    keep: int = 8                # best families that breed
    rank: str = "profit"        # what the search ranks families on: profit, or clv (beating the closing fair price; early bets only)
    seed: int = 7
    # luck
    luck_runs: int = 200
    luck_pct: float = 98.75      # beat this share of whole searches run on made-up results: 95% overall, shared by four searches
    targets: Targets = field(default_factory=Targets)

    @staticmethod
    def load(path=None) -> "Config":
        if not path:
            return Config()
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        t = Targets(**d.pop("targets", {}))
        return replace(Config(targets=t), **{k: tuple(v) if isinstance(v, list) else v for k, v in d.items()})

    def to_dict(self):
        return asdict(self)
