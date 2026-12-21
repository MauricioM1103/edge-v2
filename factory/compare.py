"""The factory's slate beside the card the scan made from the same rows."""
from __future__ import annotations


def scan_card(rows: list) -> dict:
    """pick key -> {units, selection} for the rows the scan's agent took."""
    from calc import filters
    from factory.agents.intake import key_for
    out = {}
    for e in rows or []:
        units = float((e.get("capper") or {}).get("units") or 0)
        if not e.get("agent_pick") or units <= 0:
            continue
        b = filters.from_edge(e)
        if b is not None:
            out[key_for(e, b)] = {"units": units, "selection": e.get("side_label") or ""}
    return out


def diff(run: dict, rows: list) -> dict:
    """Units only: the dollar cap and the Kalshi depth cut are not part of the factory in shadow."""
    scan = scan_card(rows)
    slate = (run.get("envelopes") or {}).get("FinalSlate")
    if slate is None:
        return {"same": False, "scan": len(scan), "factory": 0, "only_scan": [], "only_factory": [], "stake_diff": [],
                "error": run.get("halt_reason") or "the factory did not finish"}
    fac = {p["pick_key"]: {"units": float(p["stake_units"]), "selection": p["selection"]} for p in slate["items"]}
    only_scan = [dict(v, pick_key=k) for k, v in scan.items() if k not in fac]
    only_fac = [dict(v, pick_key=k) for k, v in fac.items() if k not in scan]
    stakes = [{"pick_key": k, "selection": v["selection"], "scan": scan[k]["units"], "factory": v["units"]}
              for k, v in fac.items() if k in scan and abs(scan[k]["units"] - v["units"]) > 1e-9]
    return {"same": not (only_scan or only_fac or stakes), "scan": len(scan), "factory": len(fac),
            "only_scan": only_scan, "only_factory": only_fac, "stake_diff": stakes, "error": ""}
