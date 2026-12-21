"""The factory's one config file.

factory.json (local, not committed) is laid over factory.example.json, which is
laid over DEFAULTS. An unknown key or a wrong type is an error, so a typo
cannot quietly do nothing.
"""
from __future__ import annotations

import copy
import json
import os
from typing import Optional

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ConfigError(ValueError):
    pass


#: Every gate the factory knows. factory/gates.py must implement exactly these.
RULE_GATES = ("price_band", "min_fair", "min_edge", "form", "checks", "public_side")
GATE_NAMES = RULE_GATES + ("stake_rules", "not_started", "price_available", "quote_fresh", "no_same_team_twice",
                           "no_contradiction", "human_review")

DEFAULTS = {
    "mode": "shadow",                 # shadow: beside the current card. live: the Desk reads the factory's slate.
    "bankroll": "from_app",
    "unit": "from_app",
    "books": None,                    # None = the books the app is set to shop
    "sports": None,
    "markets": None,
    "price_min": 1.60,
    "price_max": 2.05,
    "min_fair": 0.46,
    "max_price_gap_points": 1.5,      # how far worse than the sharp line a form-backed game pick may be priced
    "stake_ladder": {"1": 0.5, "2": 0.75, "3": 1.0, "4": 1.25, "5": 1.5},
    "max_stake_units": 5.0,
    "daily_exposure_units": None,
    "picks_per_day": 8,
    "one_per_game": True,
    "per_sport_share": None,
    "quote_age_limit_s": 900,
    "price_tolerance": 0.02,
    "retries": 1,
    # Gates that can stop a pick. The rest are recorded as "would have failed".
    "binding_gates": list(RULE_GATES) + ["stake_rules"],
    "human_review": {"enabled": False, "stake_units_at_least": 2.0, "risk_flags_at_least": 3},
    "agents": {},                     # name -> false switches an agent off
    "trace_keep": 60,
}

_NUM = (int, float)
_TYPES = {
    "mode": str, "bankroll": (str,) + _NUM, "unit": (str,) + _NUM, "books": (list, type(None)), "sports": (list, type(None)),
    "markets": (list, type(None)), "price_min": _NUM, "price_max": _NUM, "min_fair": _NUM, "max_price_gap_points": _NUM,
    "stake_ladder": dict, "max_stake_units": _NUM, "daily_exposure_units": _NUM + (type(None),), "picks_per_day": int,
    "one_per_game": bool, "per_sport_share": _NUM + (type(None),), "quote_age_limit_s": _NUM, "price_tolerance": _NUM,
    "retries": int, "binding_gates": list, "human_review": dict, "agents": dict, "trace_keep": int,
}


def validate(cfg: dict) -> dict:
    for k, v in cfg.items():
        if k not in DEFAULTS:
            raise ConfigError(f"factory config: unknown setting '{k}'")
        want = _TYPES[k]
        if isinstance(v, bool) and want is not bool and bool not in (want if isinstance(want, tuple) else (want,)):
            raise ConfigError(f"factory config: '{k}' has the wrong type")
        if not isinstance(v, want):
            raise ConfigError(f"factory config: '{k}' has the wrong type")
    if cfg["mode"] not in ("shadow", "live"):
        raise ConfigError("factory config: 'mode' must be shadow or live")
    if not (1.0 < float(cfg["price_min"]) < float(cfg["price_max"])):
        raise ConfigError("factory config: 'price_min' must be above 1 and below 'price_max'")
    if not (0.0 < float(cfg["min_fair"]) < 1.0):
        raise ConfigError("factory config: 'min_fair' must be between 0 and 1")
    for g in cfg["binding_gates"]:
        if g not in GATE_NAMES:
            raise ConfigError(f"factory config: 'binding_gates' names an unknown gate '{g}'")
    if sorted(cfg["stake_ladder"]) != ["1", "2", "3", "4", "5"] or not all(
            isinstance(v, _NUM) and not isinstance(v, bool) and v >= 0 for v in cfg["stake_ladder"].values()):
        raise ConfigError("factory config: 'stake_ladder' needs a stake for each confidence 1 to 5")
    for k in cfg["human_review"]:
        if k not in DEFAULTS["human_review"]:
            raise ConfigError(f"factory config: unknown setting 'human_review.{k}'")
    if int(cfg["picks_per_day"]) < 1 or int(cfg["retries"]) < 0:
        raise ConfigError("factory config: 'picks_per_day' must be at least 1 and 'retries' at least 0")
    return cfg


def _read(path: str) -> Optional[dict]:
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as ex:
        raise ConfigError(f"factory config: {os.path.basename(path)} could not be read ({type(ex).__name__})")
    if not isinstance(data, dict):
        raise ConfigError(f"factory config: {os.path.basename(path)} must hold one object")
    return data


def load(path: Optional[str] = None, example: Optional[str] = None) -> dict:
    """The config in force: DEFAULTS, then the example file, then factory.json."""
    cfg = copy.deepcopy(DEFAULTS)
    for p in (example or os.path.join(HERE, "factory.example.json"), path or os.path.join(HERE, "factory.json")):
        over = _read(p)
        if not over:
            continue
        for k, v in over.items():
            if k == "human_review" and isinstance(v, dict):
                cfg[k] = dict(cfg[k], **v)
            else:
                cfg[k] = v
    return validate(cfg)


def spec(cfg: dict) -> dict:
    """The config's pick rules as a calc.filters spec (see calc.handicapper.SPEC)."""
    return {"min_dec": float(cfg["price_min"]), "max_dec": float(cfg["price_max"]), "min_fair": float(cfg["min_fair"]),
            "min_edge_pp": -float(cfg["max_price_gap_points"]), "one_per_game": bool(cfg["one_per_game"]),
            "max_per_day": int(cfg["picks_per_day"]), "rank_by": "edge_pp"}
