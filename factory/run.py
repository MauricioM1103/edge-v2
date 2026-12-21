"""The orchestrator. Code owns the order, the retries, the checks and the final yes.

run() takes the board's rows through the six phases. Each agent is called
inside a guard and timed; each phase's envelope is built by code, checked
against its schema, and only then handed on. A required agent that fails, a
merge that disagrees with an agent, or an envelope that fails its check halts
the run there: nothing later is produced and the run is not accepted.
"""
from __future__ import annotations

import datetime as dt
import time
import uuid
from typing import Callable, Optional

from factory import agents as A, config as C, phases as P, schema as S, trace as T
from factory.agents.discovery import entries

NAMES = {1: "Signals", 2: "Edges", 3: "Candidates", 4: "Gates", 5: "Slate", 6: "Record"}


def _call(agent, env, ctx, retries: int):
    """(fragment or None, error text, tries used). Never raises."""
    err = ""
    for attempt in range(retries + 1):
        try:
            out = agent.fn(env, ctx)
            if isinstance(out, dict):
                return out, "", attempt
            err = f"returned {type(out).__name__}, not an object"
        except Exception as ex:
            err = f"{type(ex).__name__}: {ex}"[:300]
    return None, err, retries


def _summary(frag) -> dict:
    """What an agent proposed, small enough to keep: sizes, not the whole thing."""
    if not isinstance(frag, dict):
        return {}
    return {k: (len(v) if isinstance(v, (dict, list)) else v) for k, v in frag.items()}


class _Halt(Exception):
    def __init__(self, phase: int, reason: str):
        super().__init__(reason)
        self.phase, self.reason = phase, reason


def _agents(n: int, env, ctx, tr: T.Trace, state: dict) -> dict:
    frags = {}
    ctx.fragments = frags
    off = ctx.config.get("agents") or {}
    din = T.digest(env) if env is not None else T.digest(len(ctx.rows))
    for a in A.for_phase(n):
        if off.get(a.name) is False:
            tr.step(n, "agent", a.name, 0.0, din, None, decision="off")
            if a.required:
                raise _Halt(n, f"{a.name} is required but switched off in the config")
            continue
        t0 = time.perf_counter()
        frag, err, tries = _call(a, env, ctx, int(ctx.config.get("retries") or 0))
        ms = (time.perf_counter() - t0) * 1000.0
        tr.step(n, "agent", a.name, ms, din, _summary(frag), error=err, decision="proposed" if frag is not None else "failed",
                retries=tries)
        if frag is None:
            state["errors"] += 1
            if a.required:
                raise _Halt(n, f"{a.name} failed: {err}")
            continue
        frags[a.name] = frag
    return frags


def _seal(n: int, kind: str, merged: tuple, tr: T.Trace, head: dict, t0: float, counts: dict) -> dict:
    items, extra, notes = merged
    env = S.envelope(kind, head["run_id"], n, items, created_at=head["started_at"], config_digest=head["config_digest"],
                     notes=notes, **extra)
    errs = S.problems(env)
    tr.step(n, "validation", kind, 0.0, T.digest(env), {"problems": errs[:5]}, error="; ".join(errs[:3]),
            decision="passed" if not errs else "failed")
    if errs:
        raise _Halt(n, f"the {kind} envelope failed its check: {errs[0]}")
    tr.step(n, "phase", NAMES[n], (time.perf_counter() - t0) * 1000.0, T.digest(env), dict(counts), decision="done")
    return env


def _phase(n: int, env, ctx, tr, head, state, build: Callable) -> dict:
    t0 = time.perf_counter()
    frags = _agents(n, env, ctx, tr, state)
    try:
        merged = build(frags)
    except P.PhaseError as ex:
        tr.step(n, "validation", P.KINDS[n - 1], 0.0, T.digest(_summary(frags)), None, error=str(ex), decision="failed")
        raise _Halt(n, str(ex))
    return _seal(n, P.KINDS[n - 1], merged, tr, head, t0, {"items": len(merged[0])})


def _gate_steps(tr: T.Trace, report: dict) -> None:
    tally = {}
    for g in report["items"]:
        for r in g["gates"]:
            t = tally.setdefault(r["gate"], {"passed": 0, "failed": 0, "binding": r["binding"]})
            t["passed" if r["passed"] else "failed"] += 1
    for name, t in tally.items():
        tr.step(4, "gate", name, 0.0, T.digest(name), t, decision="binding" if t["binding"] else "recorded only")


def _later(ctx, tr, head, state, envs: dict, approvals, scorecards) -> None:
    """Phases 3 to 6, from a checked EdgeReport."""
    edges = envs["EdgeReport"]
    ctx.keys = [i["pick_key"] for i in edges["items"]]
    envs["CandidatePicks"] = cands = _phase(3, edges, ctx, tr, head, state, lambda f: P.merge_3(f, ctx, edges))
    envs["GateReport"] = report = _phase(4, cands, ctx, tr, head, state, lambda f: P.merge_4(f, ctx, cands, edges, approvals))
    _gate_steps(tr, report)
    envs["FinalSlate"] = slate = _phase(5, report, ctx, tr, head, state, lambda f: P.merge_5(f, ctx, report, cands, edges))
    envs["LearningRecord"] = _phase(6, slate, ctx, tr, head, state, lambda f: P.merge_6(f, ctx, slate, scorecards))


def _finish(head: dict, envs: dict, tr: T.Trace, state: dict, t0: float, halt: Optional[_Halt]) -> dict:
    sig, edges = envs.get("NormalizedGameSignals"), envs.get("EdgeReport")
    cands, report, slate = envs.get("CandidatePicks"), envs.get("GateReport"), envs.get("FinalSlate")
    counts = {
        "games": len(sig["items"]) if sig else 0,
        "signals": sum(len(g["odds"]) for g in sig["items"]) if sig else 0,
        "edges": len(edges["items"]) if edges else 0,
        "candidates": sum(1 for c in cands["items"] if c["proposes"]) if cands else 0,
        "accepted": sum(1 for g in report["items"] if g["decision"] == "accepted") if report else 0,
        "held": sum(1 for g in report["items"] if g["decision"] == "held") if report else 0,
        "slate": len(slate["items"]) if slate else 0,
    }
    return dict(head, ms=round((time.perf_counter() - t0) * 1000.0, 1), accepted=halt is None,
                halted_at=halt.phase if halt else None, halt_reason=halt.reason if halt else "",
                envelopes=envs, trace=tr.steps, counts=counts, errors=state["errors"])


def _head(config: dict, clock, run_id) -> dict:
    return {"run_id": run_id or uuid.uuid4().hex[:12], "started_at": (clock or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"),
            "config_digest": T.digest(config), "mode": config["mode"]}


def run(rows: list, config: dict, sources=None, clock: Optional[dt.datetime] = None, opener: Optional[Callable] = None,
        approvals: Optional[dict] = None, scorecards: Optional[dict] = None, run_id: Optional[str] = None) -> dict:
    """One pass of the factory over the board's rows. Never raises for a bad agent or a bad envelope."""
    t0 = time.perf_counter()
    config = C.validate(config)
    head = _head(config, clock, run_id)
    tr = T.Trace(head["run_id"], head["started_at"])
    ctx = A.Ctx(config, sources, rows, clock, C.spec(config), opener)
    envs, state, halt = {}, {"errors": 0}, None
    try:
        envs["NormalizedGameSignals"] = sig = _phase(1, None, ctx, tr, head, state, lambda f: P.merge_1(f, ctx))
        ctx.keys = P.weighed(sig, ctx.spec)
        envs["EdgeReport"] = _phase(2, sig, ctx, tr, head, state, lambda f: P.merge_2(f, ctx, sig))
        _later(ctx, tr, head, state, envs, approvals, scorecards)
    except _Halt as h:
        halt = h
        tr.step(h.phase, "phase", NAMES[h.phase], 0.0, T.digest(h.reason), None, error=h.reason, decision="halted")
    return _finish(head, envs, tr, state, t0, halt)


def slate_digest(rows: list, config: dict, sources=None, clock: Optional[dt.datetime] = None) -> str:
    """A fingerprint of everything a run depends on: the prices, the facts read for them, the config and the day."""
    seen = []
    for e in rows or []:
        fact = None
        if sources is not None and sources.was_read(e):
            _, sig, fm, reads = sources._rows[id(e)]
            fact = [(sig or {}).get("read"), (fm or {}).get("verdict"),
                    sorted((k, (v or {}).get("verdict")) for k, v in (reads or {}).items())]
        seen.append([e.get("_sport"), e.get("event_id") or e.get("matchup"), e.get("market"), e.get("side_label"),
                     e.get("point"), e.get("price"), e.get("fair_prob"), e.get("book"), e.get("status_state"),
                     str(e.get("start_utc") or e.get("commence_time") or ""), fact])
    return T.digest([seen, T.digest(config), (clock.date().isoformat() if clock else "")])


def run_cached(rows: list, config: dict, sources=None, clock=None, store: Optional[dict] = None, **kw) -> dict:
    """run(), but an unchanged slate is answered from `store` instead of being run again."""
    store = store if store is not None else {}
    key = slate_digest(rows, config, sources, clock) + T.digest(kw.get("approvals") or {})
    if store.get("key") == key and store.get("run"):
        return dict(store["run"], cached=True)
    out = dict(run(rows, config, sources, clock, **kw), slate_key=key)
    store.update(key=key, run=out)
    return out


def from_lab_rows(lab_rows: list, config: dict) -> list:
    """Phases 3 to 5 on saved backtest rows (backtest/lab.py's shape). Returns the rows that made the slate."""
    config = C.validate(config)
    head = _head(config, None, "backtest")
    tr = T.Trace(head["run_id"], head["started_at"])
    ctx = A.Ctx(config, None, [], None, C.spec(config), None)
    items = []
    for i, b in enumerate(lab_rows):
        items.append({
            "pick_key": S.pick_key(b["sport"], b["game_id"], b["market"], b["side"], None) + f"#{i}", "row": i,
            "game_id": str(b["game_id"]), "day": str(b["day"]), "sport": b["sport"], "market": b["market"],
            "base_market": b["market"], "selection": f"{b['market']} {b['side']}", "point": None, "book": "saved odds",
            "odds_decimal": float(b["dec"]), "odds_american": None, "fair_prob": float(b["fair"]),
            "fair_source": "sharp book, margin removed", "edge_pct": float(b["edge_pp"]), "ev_pct": float(b["ev_pct"]),
            "confidence": 1.0, "is_prop": False, "side": b["side"], "is_fav": b.get("is_fav"), "game": str(b["game_id"]),
            "home": "", "away": "", "start_utc": "", "started": False, "quote_age_s": None, "player": "", "movement": {},
            "context": {"splits": None, "form": {"verdict": b.get("form"), "text": ""},
                        "reads": {k: {"verdict": v, "text": ""} for k, v in (b.get("reads") or {}).items()},
                        "status": "read", "news": {}}})
    envs = {"EdgeReport": S.validate(S.envelope("EdgeReport", head["run_id"], 2, items, config_digest=head["config_digest"]))}
    _later(ctx, tr, head, {"errors": 0}, envs, None, None)
    return [lab_rows[p["row"]] for p in envs["FinalSlate"]["items"]]
