"""What the factory's own picks went on to do: units won, closing-line value, and a scorecard per agent."""
from __future__ import annotations

import math
from typing import Optional

KEY = "factory"          # the trial key of the factory's rows in the paper record (storage/agent_ledger.FACTORY_KEY)
MIN_CLV_PICKS = 50       # below this a closing-line average is noise (per-pick spread is about 10 points)


def factory_rows(ledger: list) -> list:
    return [p for p in ledger or [] if p.get("trial") == KEY]


def picks_to_log(run: dict, rows: list) -> list:
    """The run's slate as agent_ledger.log_factory wants it."""
    envs = run.get("envelopes") or {}
    slate, report = envs.get("FinalSlate"), envs.get("GateReport")
    if not run.get("accepted") or slate is None or report is None:
        return []
    gates = {g["pick_key"]: g for g in report["items"]}
    out = []
    for p in slate["items"]:
        if p["row"] >= len(rows):
            continue
        g = gates.get(p["pick_key"]) or {}
        out.append({"edge": rows[p["row"]], "units": p["stake_units"], "confidence": p["confidence_1_5"], "form": p.get("form"),
                    "money": p.get("money"), "reads": p.get("reads") or {}, "steps": p.get("steps") or [],
                    "note": p.get("rationale"), "pick_key": p["pick_key"],
                    "extra": {"run_id": run.get("run_id"), "flags": list(p.get("risk_flags") or []),
                              "clv_forecast": g.get("clv_forecast") or "unknown",
                              "would_fail": [x["gate"] for x in g.get("gates") or [] if not x["passed"] and not x["binding"]],
                              "vig_removed": "sharp book, margin removed", "edge_at_pick": p.get("edge_estimate")}})
    return out


def clv(row: dict) -> dict:
    """Closing-line value: the price taken over the no-margin closing price, minus one, in percent."""
    try:
        dec, fair = float(row["price_decimal"]), float(row["last_fair"])
    except (KeyError, TypeError, ValueError):
        return {"clv_pct": None, "status": "unknown"}
    if dec <= 1.0 or not 0.0 < fair < 1.0:
        return {"clv_pct": None, "status": "unknown"}
    seen, made = row.get("seen_at"), row.get("logged_at") or row.get("created_at")
    if seen and made and str(seen) <= str(made):
        # Only the reading taken when the pick was written down: no later line was ever seen.
        return {"clv_pct": None, "status": "unknown"}
    return {"clv_pct": (dec * fair - 1.0) * 100.0, "status": "ok"}


def _still_to_start(row: dict, now) -> bool:
    """True for an open pick whose game has not begun: its last reading is not yet a closing line."""
    if now is None or (row.get("status") or "open") != "open" or not row.get("start_utc"):
        return False
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(row["start_utc"]).replace("Z", "+00:00")) > now
    except (TypeError, ValueError):
        return False


def clv_summary(rows: list, now=None) -> dict:
    """Closing-line value over picks whose games have started. Pass `now` to leave out games still to start."""
    rows = list(rows or [])
    counted = [r for r in rows if not _still_to_start(r, now)]
    vals = [c["clv_pct"] for c in (clv(r) for r in counted) if c["status"] == "ok"]
    n = len(vals)
    mean = sum(vals) / n if n else None
    sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (n - 1)) if n > 1 else None
    return {"n": n, "unknown": len(counted) - n, "waiting": len(rows) - len(counted), "mean_pct": mean,
            "stderr_pct": (sd / math.sqrt(n)) if sd is not None else None,
            "beat": sum(1 for v in vals if v > 0), "enough": n >= MIN_CLV_PICKS, "need": MIN_CLV_PICKS}


def record(ledger: list) -> dict:
    """Units won on the factory's own picks, with the same luck range the Desk uses."""
    from calc import desk as D
    return D.record([D.from_ledger(p) for p in factory_rows(ledger)])


def _tally(rows: list) -> dict:
    from storage.picks import net_units_of
    done = [p for p in rows if (p.get("status") or "open") in ("win", "loss")]
    return {"n": len(rows), "settled": len(done), "net": sum(net_units_of(p) for p in done),
            "wins": sum(1 for p in done if p["status"] == "win")}


def scorecards(ledger: list) -> dict:
    """How each judging agent's calls turned out, from the factory's recorded picks."""
    rows = factory_rows(ledger)
    calls = right = 0
    for p in rows:
        f = (p.get("factory") or {}).get("clv_forecast")
        c = clv(p)
        if f in ("better", "worse") and c["status"] == "ok" and (p.get("status") or "open") != "open":
            calls += 1
            right += (c["clv_pct"] > 0) == (f == "better")
    flags, gates = {}, {}
    for p in rows:
        x = p.get("factory") or {}
        for f in x.get("flags") or []:
            flags.setdefault(f, []).append(p)
        for g in x.get("would_fail") or []:
            gates.setdefault(g, []).append(p)
    return {"clv_predictor": {"calls": calls, "right": right},
            "contrarian": {k: _tally(v) for k, v in flags.items()},
            "gates": {k: _tally(v) for k, v in gates.items()},
            "all": _tally(rows)}
