"""The six envelopes and the code that checks them.

A spec is a plain dict: {"type": ..., "fields": {...}} and so on. check()
returns every problem with its place; validate() raises on the first envelope
that has any. No envelope moves to the next phase unchecked.
"""
from __future__ import annotations

from typing import Optional

VERSION = 1


class EnvelopeError(ValueError):
    pass


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check(value, spec: dict, path: str = "") -> list:
    """Every way `value` breaks `spec`, each as "place: problem"."""
    at = path or "value"
    if value is None:
        return [] if spec.get("nullable") else [f"{at}: missing"]
    t = spec.get("type", "any")
    if t == "any":
        return []
    if t == "num":
        if not _is_num(value):
            return [f"{at}: must be a number"]
        if "min" in spec and value < spec["min"]:
            return [f"{at}: below {spec['min']}"]
        if "max" in spec and value > spec["max"]:
            return [f"{at}: above {spec['max']}"]
        return []
    if t == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            return [f"{at}: must be a whole number"]
        if "min" in spec and value < spec["min"]:
            return [f"{at}: below {spec['min']}"]
        return []
    if t == "str":
        if not isinstance(value, str):
            return [f"{at}: must be text"]
        if "enum" in spec and value not in spec["enum"]:
            return [f"{at}: '{value}' is not one of {', '.join(spec['enum'])}"]
        if spec.get("nonempty") and not value:
            return [f"{at}: empty"]
        return []
    if t == "bool":
        return [] if isinstance(value, bool) else [f"{at}: must be true or false"]
    if t == "list":
        if not isinstance(value, list):
            return [f"{at}: must be a list"]
        out = []
        if "item" in spec:
            for i, v in enumerate(value):
                out += check(v, spec["item"], f"{path}[{i}]" if path else f"[{i}]")
        return out
    if t == "dict":
        if not isinstance(value, dict):
            return [f"{at}: must be an object"]
        fields = spec.get("fields")
        if fields is None:
            return []
        out = []
        for k, sub in fields.items():
            here = f"{path}.{k}" if path else k
            if k not in value:
                if not sub.get("optional"):
                    out.append(f"{here}: missing")
                continue
            out += check(value[k], sub, here)
        if not spec.get("open"):
            for k in value:
                if k not in fields:
                    out.append(f"{f'{path}.{k}' if path else k}: unknown field")
        return out
    return [f"{at}: unknown spec type {t}"]


def pick_key(sport, event_id, market, side, point, player: str = "") -> str:
    """One pick's name across all six envelopes. Uses the row's raw market."""
    p = "" if point is None else repr(float(point))
    return "|".join(str(x or "").strip().lower() for x in (sport, event_id, market, side)) + f"|{p}|{(player or '').strip().lower()}"


S, N, B, A = {"type": "str"}, {"type": "num"}, {"type": "bool"}, {"type": "any"}
KEY = {"type": "str", "nonempty": True}
PROB = {"type": "num", "min": 0, "max": 1}
_PLACE = {"row": {"type": "int", "min": 0}, "game_id": KEY, "day": S}
_STATUS = {"type": "dict", "open": True, "fields": {"status": {"type": "str", "optional": True}}}

_SIGNAL = {"type": "dict", "open": True, "fields": {
    "game_id": KEY, "sport": S, "home": S, "away": S, "start_utc": S, "started": B,
    "odds": {"type": "dict"}, "news": _STATUS, "movement": {"type": "dict"}}}

_EDGE = {"type": "dict", "open": True, "fields": dict(_PLACE, **{
    "pick_key": KEY, "sport": S, "market": S, "selection": S, "point": dict(N, nullable=True), "book": S,
    "odds_decimal": {"type": "num", "min": 1.0}, "odds_american": dict(N, nullable=True),
    "fair_prob": PROB, "fair_source": S, "edge_pct": N, "ev_pct": N, "confidence": PROB,
    "is_prop": B, "side": S, "context": {"type": "dict"}})}

_CAND = {"type": "dict", "open": True, "fields": dict(_PLACE, **{
    "pick_key": KEY, "sport": S, "game": S, "market": S, "selection": S,
    "odds": {"type": "num", "min": 1.0}, "stake_units": {"type": "num", "min": 0}, "edge_estimate": N,
    "rationale": S, "risk_flags": {"type": "list", "item": S}, "book": S, "fair_prob": PROB,
    "confidence_1_5": {"type": "int", "min": 0}, "steps": {"type": "list"}, "against": S,
    "stake_basis": S, "proposes": B})}

_GATE = {"type": "dict", "fields": {"gate": KEY, "passed": B, "reason": S, "binding": B}}
_GATED = {"type": "dict", "open": True, "fields": {
    "pick_key": KEY, "gates": {"type": "list", "item": _GATE}, "reviews": {"type": "list"},
    "decision": {"type": "str", "enum": ["accepted", "rejected", "held", "not_proposed"]},
    "clv_forecast": {"type": "str", "enum": ["better", "flat", "worse", "unknown"]}}}

_LEARN = {"type": "dict", "open": True, "fields": {"pick_key": KEY, "rationale": S, "recorded": B, "shadow": B}}


def _spec(kind: str, phase: int, item: dict, **extra) -> dict:
    fields = {"envelope": {"type": "str", "enum": [kind]}, "version": {"type": "int", "min": 1}, "run_id": KEY,
              "phase": {"type": "int", "min": phase}, "created_at": S, "config_digest": S,
              "notes": {"type": "list", "item": S}, "items": {"type": "list", "item": item}}
    fields.update(extra)
    return {"type": "dict", "fields": fields}


SPECS = {
    "NormalizedGameSignals": _spec("NormalizedGameSignals", 1, _SIGNAL),
    "EdgeReport": _spec("EdgeReport", 2, _EDGE),
    "CandidatePicks": _spec("CandidatePicks", 3, _CAND),
    "GateReport": _spec("GateReport", 4, _GATED),
    "FinalSlate": _spec("FinalSlate", 5, _CAND, total_exposure_units={"type": "num", "min": 0},
                        projected_units=N, dropped={"type": "list"}),
    "LearningRecord": _spec("LearningRecord", 6, _LEARN, settled={"type": "list"}, scorecards={"type": "dict"}),
}
PHASE_OF = {k: i for i, k in enumerate(SPECS, 1)}


def envelope(kind: str, run_id: str, phase: int, items: list, created_at: str = "", config_digest: str = "",
             notes: Optional[list] = None, **extra) -> dict:
    return dict({"envelope": kind, "version": VERSION, "run_id": run_id, "phase": phase, "created_at": created_at,
                 "config_digest": config_digest, "notes": list(notes or []), "items": items}, **extra)


def problems(env) -> list:
    """Every reason this envelope may not move on. Empty means it may."""
    if not isinstance(env, dict) or env.get("envelope") not in SPECS:
        return ["envelope: unknown kind"]
    out = check(env, SPECS[env["envelope"]])
    if env.get("version") != VERSION:
        out.append(f"version: this factory reads version {VERSION}")
    seen = set()
    key = "game_id" if env["envelope"] == "NormalizedGameSignals" else "pick_key"
    for i, it in enumerate(env.get("items") or []):
        k = it.get(key) if isinstance(it, dict) else None
        if k and k in seen:
            out.append(f"items[{i}].{key}: '{k}' appears twice")
        seen.add(k)
    return out


def validate(env: dict) -> dict:
    errs = problems(env)
    if errs:
        raise EnvelopeError("; ".join(errs[:5]) + (f" (and {len(errs) - 5} more)" if len(errs) > 5 else ""))
    return env
