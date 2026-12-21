"""Write the data the Imperial Edge Command page shows (command/index.html).

    python tools/command_page.py      # writes command/data.js

The page is static. It reads three things, joined here:
  command/agents.json   the roster: who, which wing, who they report to (kept by hand)
  command/addons.json   the add-on arsenal: tool, what it is, whether it is on this machine (kept by hand)
  command/log.json      one entry per finished piece of work under an agent's brief
  .odds_cache/kalshi_mm_results.json   the market-making ranking (from tools/mm_run.py)
It also writes command/desk.js (today's card, kept Board tickets, paper record) for the Bridge
hologram. That file holds real picks, so .gitignore keeps it out of the repository.

An agent's status and last action are those of its newest log entry. Nothing here runs an
agent, places an order or calls a paid service.
"""
import datetime as dt
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, "command")
RESULTS = os.path.join(ROOT, ".odds_cache", "kalshi_mm_results.json")
STATUSES = ("on shift", "idle", "blocked")
ADDON_STATUSES = ("ready", "not installed", "needs account")
#: A strategy may only carry this clearance with both sign-offs recorded next to it.
PRODUCTION = "production-ready"


def _load(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def chain(agent_id: str, agents: dict) -> list:
    """Who a report passes through on its way up, ending at 'boss'. Stops on a loop or a dead end."""
    out, seen = [], set()
    cur = agent_id
    while cur in agents and cur not in seen:
        seen.add(cur)
        cur = agents[cur].get("reports_to", "")
        out.append(cur)
    return out


def board(results: dict, clearance: dict) -> list:
    if not results:
        return []
    c = results.get("central", "queue")
    rows = []
    for r in results.get("rows", []):
        m = r.get(c) or {}
        if not m.get("markets"):
            continue
        cl = clearance.get(r["name"], "not cleared")
        if isinstance(cl, dict):                      # {"level": ..., "marshal": ..., "boss": ...}
            level = cl.get("level", "not cleared")
            if level == PRODUCTION and not (cl.get("marshal") and cl.get("boss")):
                level = "awaiting sign-off"
            cl = level
        elif cl == PRODUCTION:                        # a bare claim with no sign-offs is not accepted
            cl = "awaiting sign-off"
        rows.append({"name": r["name"], "net": round(m.get("units", 0.0), 2), "strict": round((r.get("strict") or {}).get("units", 0.0), 2),
                     "drawdown": round(m.get("drawdown", 0.0), 2), "games": m.get("markets", 0), "clearance": cl})
    rows.sort(key=lambda x: -x["net"])
    return rows


def arsenal(addons: list) -> list:
    """The add-on list by department. Anything without a known status counts as not installed, never as ready."""
    out = []
    for d in addons or []:
        items = [{"name": i.get("name", ""), "what": i.get("what", ""),
                  "status": i.get("status") if i.get("status") in ADDON_STATUSES else "not installed"} for i in d.get("items", [])]
        out.append({"id": d.get("id", ""), "name": d.get("name", ""), "items": items, "ready": sum(i["status"] == "ready" for i in items)})
    return out


def _decimal(p: dict) -> float:
    """A pick's price as decimal odds; 0.0 when it has none."""
    d = p.get("price_decimal")
    if d:
        return round(float(d), 2)
    a = p.get("price_american")
    if not a:
        return 0.0
    a = float(a)
    return round(1 + (a / 100 if a > 0 else 100 / -a), 2)


def _ticket(p: dict, now: str) -> dict:
    status = p.get("status") or "open"
    return {"label": p.get("selection", ""), "sport": p.get("sport", ""), "price": _decimal(p), "units": round(float(p.get("risk_units") or 0), 2),
            "edge": round((float(p.get("projected_prob") or 0) - float(p.get("implied_prob") or 0)) * 100, 1) if p.get("projected_prob") else 0.0,
            "status": status, "in_play": status == "open" and bool(p.get("start_utc")) and p["start_utc"] <= now}


def desk(picks: list, tickets: list, now: str) -> dict:
    """Today's card, the kept Board tickets and the paper record, for the Bridge hologram. Stays on this machine."""
    picks, tickets = [p for p in picks or [] if p.get("trial") != "factory"], tickets or []   # the factory's shadow twins are not the card
    date = max((p.get("pick_date") or "" for p in picks), default="")
    card = [_ticket(p, now) for p in picks if date and p.get("pick_date") == date]
    w = [p for p in picks if p.get("status") == "win"]
    lost = [p for p in picks if p.get("status") == "loss"]
    units = sum(float(p.get("win_units") or float(p.get("risk_units") or 0) * (_decimal(p) - 1)) for p in w) - sum(float(p.get("risk_units") or 0) for p in lost)
    return {"date": date, "card": card, "board": [_ticket(t, now) for t in tickets if (t.get("status") or "open") == "open"],
            "record": {"w": len(w), "l": len(lost), "units": round(units, 2), "risked": round(sum(float(p.get("risk_units") or 0) for p in w + lost), 2)},
            "at_risk": round(sum(c["units"] for c in card if c["status"] == "open"), 2)}


def build(roster: dict, log: list, results: dict, addons: list = None) -> dict:
    agents = {a["id"]: a for a in roster.get("agents", [])}
    entries = sorted((e for e in log if e.get("agent") in agents and e.get("status") in STATUSES), key=lambda e: e["ts"])
    last = {}
    for e in entries:
        last[e["agent"]] = e
    out = []
    for a in roster.get("agents", []):
        e = last.get(a["id"])
        out.append({**a, "chain": chain(a["id"], agents), "status": e["status"] if e else "idle",
                    "last": e["text"] if e else "No report filed yet.", "last_ts": e["ts"] if e else "", "needs": (e or {}).get("needs", "")})
    return {"built": dt.datetime.now().replace(microsecond=0).isoformat(), "wings": roster.get("wings", []), "agents": out,
            "log": list(reversed(entries))[:40], "board": board(results, roster.get("clearance", {})), "addons": arsenal(addons),
            "run": {"games": (results or {}).get("games", 0), "later": (results or {}).get("test", 0)}}


if __name__ == "__main__":
    data = build(_load(os.path.join(HERE, "agents.json"), {}), _load(os.path.join(HERE, "log.json"), []), _load(RESULTS, {}), _load(os.path.join(HERE, "addons.json"), []))
    with open(os.path.join(HERE, "data.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.COMMAND = " + json.dumps(data, indent=1, ensure_ascii=False) + ";\n")
    # The card and Board are real picks: they go to a separate file that git ignores, never into data.js.
    d = desk(_load(os.path.join(ROOT, "agent_picks.json"), []), _load(os.path.join(ROOT, "board_tickets.json"), []),
             dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with open(os.path.join(HERE, "desk.js"), "w", encoding="utf-8", newline="\n") as f:
        f.write("window.DESK = " + json.dumps(d, indent=1, ensure_ascii=False) + ";\n")
    print(f"command/desk.js written (local only): {len(d['card'])} on the card, {len(d['board'])} Board tickets")
    print(f"command/data.js written: {len(data['agents'])} agents, {len(data['log'])} log entries, {len(data['board'])} ranked approaches, "
          f"{sum(d['ready'] for d in data['addons'])} of {sum(len(d['items']) for d in data['addons'])} add-ons ready")
