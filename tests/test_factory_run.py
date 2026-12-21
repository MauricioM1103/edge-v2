"""The factory end to end: phases, agents, gates, the slate, failure handling and parity with the scan. No network."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import factory_fixtures as FX

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def _scan(rows):
    """The scan's card for these rows, and the frozen sources it read through."""
    from calc import handicapper as H
    from factory import sources as SRC
    calls = FX.Calls()
    src = SRC.Sources(fetch=FX.fetchers(calls), now=lambda: FX.NOW)
    units = SRC.scan_card(rows, H.SPEC, src)["units"]
    for e in rows:
        if id(e) in units:
            e["agent_pick"] = True
            e["capper"].update(units=float(units[id(e)]), taken=True)
    return src.freeze(), calls


def _run(rows=None, cfg=None, **kw):
    from factory import config as C, run as R
    rows = FX.rows() if rows is None else rows
    with FX.patched():
        src, calls = _scan(rows)
        before = dict(calls.n)
        out = R.run(rows, cfg or C.DEFAULTS, src, clock=FX.NOW, opener=lambda *a: FX.OPENERS.get(a[:3]), **kw)
    return rows, out, calls, before


def _slate(out):
    return sorted((i["row"], i["stake_units"]) for i in out["envelopes"]["FinalSlate"]["items"])


def test_happy_path():
    print("== a clean run")
    from factory import schema as S, agents as A
    rows, out, calls, before = _run()
    check("the run is accepted", out["accepted"] and out["halted_at"] is None, str(out.get("halt_reason")))
    check("all six envelopes exist and are valid", list(out["envelopes"]) == list(S.SPECS)
          and all(not S.problems(e) for e in out["envelopes"].values()))
    check("every envelope names the same run and its phase", all(
        e["run_id"] == out["run_id"] and e["phase"] == S.PHASE_OF[k] for k, e in out["envelopes"].items()))
    scan = sorted((i, e["capper"]["units"]) for i, e in enumerate(rows) if e.get("agent_pick"))
    check("the slate is the scan's card, pick for pick and stake for stake", _slate(out) == scan, f"{_slate(out)} vs {scan}")
    check("the factory fetched nothing the scan had not", calls.n == before, f"{calls.n} vs {before}")
    check("fifteen agents are registered across six phases", len(A.REGISTRY) == 15
          and sorted({a.phase for a in A.REGISTRY.values()}) == [1, 2, 3, 4, 5, 6], str(len(A.REGISTRY)))
    names = [s["name"] for s in out["trace"] if s["kind"] == "agent"]
    check("every agent ran once and is in the trace", sorted(names) == sorted(A.REGISTRY), str(names))
    check("every phase and every gate decision is in the trace", {s["kind"] for s in out["trace"]} >= {"agent", "gate", "phase", "validation"})
    check("steps carry a time, an input fingerprint and no cost", all(
        s["ms"] >= 0 and s["input_digest"] and s["cost"] == 0.0 for s in out["trace"]))
    counts = out["counts"]
    check("the counts narrow from prices to picks", counts["signals"] >= counts["edges"] >= counts["candidates"]
          >= counts["accepted"] >= counts["slate"] == 4, str(counts))
    gr = {i["pick_key"]: i for i in out["envelopes"]["GateReport"]["items"]}
    cand = {i["pick_key"]: i for i in out["envelopes"]["CandidatePicks"]["items"]}
    check("every candidate has a gate result for every gate", all(
        len(gr[k]["gates"]) == 13 for k in cand), str({len(g["gates"]) for g in gr.values()}))
    rej = [g for g in gr.values() if g["decision"] == "rejected"]
    check("every rejection names the gate and a reason", rej and all(
        any(x["binding"] and not x["passed"] and x["reason"] for x in g["gates"]) for g in rej))
    sl = out["envelopes"]["FinalSlate"]
    check("exposure is the sum of the stakes", abs(sl["total_exposure_units"] - sum(i["stake_units"] for i in sl["items"])) < 1e-9)
    check("the pick dropped for a better one in its game is listed", any("game" in d["reason"] for d in sl["dropped"]), str(sl["dropped"]))
    check("candidates carry the strict fields", all(
        {"sport", "game", "market", "selection", "odds", "stake_units", "edge_estimate", "rationale", "risk_flags"} <= set(c) for c in cand.values()))


def test_gates_match_the_checklist():
    print("== the gates recompute the agent's checklist")
    from calc import filters, handicapper as H
    from factory import config as C, gates as G
    rows, out, _, _ = _run()
    check("gates.py implements exactly the configured gate names", tuple(G.GATES) == C.GATE_NAMES)
    edge = {i["pick_key"]: i for i in out["envelopes"]["EdgeReport"]["items"]}
    n = 0
    for c in out["envelopes"]["CandidatePicks"]["items"]:
        e = rows[c["row"]]
        want = e["capper"]["passes"]
        got = all(G.GATES[g](edge[c["pick_key"]], c, C.DEFAULTS, {"now": FX.NOW})[0] for g in C.RULE_GATES)
        n += got == want
    check("the rule gates agree with the checklist on every row", n == len(edge) and n >= 8, f"{n} of {len(edge)}")
    it = copy.deepcopy(next(iter(edge.values())))
    c = {"stake_units": 1.0, "confidence_1_5": 3, "risk_flags": [], "proposes": True}
    for g, bad in (("price_band", {"odds_decimal": 2.5}), ("min_fair", {"fair_prob": 0.40}), ("min_edge", {"edge_pct": -3.0}),
                   ("form", {"context": {"form": {"verdict": "contradicts"}}}),
                   ("public_side", {"context": {"splits": {"read": "public", "bets": 70, "handle": 40}}}),
                   ("checks", {"context": {"reads": {"rest": {"verdict": "contradicts"}, "venue": {"verdict": "contradicts"}}}})):
        ok, why = G.GATES[g](dict(it, **bad), c, C.DEFAULTS, {"now": FX.NOW})
        check(f"{g} fails a case that must fail, with a reason", ok is False and bool(why), why)
    check("a stake off the ladder fails", G.GATES["stake_rules"](it, dict(c, stake_units=2.0), C.DEFAULTS, {"now": FX.NOW})[0] is False)
    check("a stake of zero fails", G.GATES["stake_rules"](it, dict(c, stake_units=0.0), C.DEFAULTS, {"now": FX.NOW})[0] is False)
    check("a started game fails not_started", G.GATES["not_started"](dict(it, start_utc="2026-12-21T10:00:00+00:00"), c, C.DEFAULTS, {"now": FX.NOW})[0] is False)
    check("an old quote fails quote_fresh", G.GATES["quote_fresh"](dict(it, quote_age_s=3600), c, C.DEFAULTS, {"now": FX.NOW})[0] is False)
    check("a gate that raises counts as failed", G.apply([it], [dict(c, pick_key=it["pick_key"])], C.DEFAULTS, {"now": None},
                                                          gates={"boom": lambda *a: 1 / 0}, binding=["boom"])[0]["decision"] == "rejected")
    check("a gate that returns nothing counts as failed", G.apply([it], [dict(c, pick_key=it["pick_key"])], C.DEFAULTS, {"now": None},
                                                                 gates={"quiet": lambda *a: None}, binding=["quiet"])[0]["decision"] == "rejected")


def test_config_changes_the_slate():
    print("== the config is in charge")
    from factory import config as C
    cfg = dict(copy.deepcopy(C.DEFAULTS), picks_per_day=2)
    rows, out, _, _ = _run(cfg=cfg)
    sl = out["envelopes"]["FinalSlate"]
    check("a daily cap of two keeps the two best prices", len(sl["items"]) == 2 and any("cap" in d["reason"] for d in sl["dropped"]), str(_slate(out)))
    cfg = dict(copy.deepcopy(C.DEFAULTS), binding_gates=C.DEFAULTS["binding_gates"] + ["not_started"])
    late = FX.rows()
    late[2]["start_utc"] = "2026-12-21T10:00:00Z"
    rows, out, _, _ = _run(rows=late, cfg=cfg)
    check("making not_started binding stops a started game", 2 not in [r for r, _ in _slate(out)])
    rows, out2, _, _ = _run(rows=copy.deepcopy(late))
    g = next(i for i in out2["envelopes"]["GateReport"]["items"] if i["pick_key"].startswith("nhl|e2"))
    ns = next(x for x in g["gates"] if x["gate"] == "not_started")
    check("left non-binding it is only recorded as would-have-failed", 2 in [r for r, _ in _slate(out2)]
          and ns["passed"] is False and ns["binding"] is False)
    cfg = dict(copy.deepcopy(C.DEFAULTS), human_review={"enabled": True, "stake_units_at_least": 1.0, "risk_flags_at_least": 9})
    rows, out, _, _ = _run(cfg=cfg)
    check("switching review on is enough to hold picks, without listing the gate as binding",
          any(i["decision"] == "held" for i in out["envelopes"]["GateReport"]["items"]))
    cfg = dict(copy.deepcopy(C.DEFAULTS), binding_gates=C.DEFAULTS["binding_gates"] + ["human_review"],
               human_review={"enabled": True, "stake_units_at_least": 1.0, "risk_flags_at_least": 9})
    rows, out, _, _ = _run(cfg=cfg)
    held = [i for i in out["envelopes"]["GateReport"]["items"] if i["decision"] == "held"]
    check("with review on, big stakes are held and leave the slate", held and all(
        h["pick_key"] not in {i["pick_key"] for i in out["envelopes"]["FinalSlate"]["items"]} for h in held), str(len(held)))
    ok = {held[0]["pick_key"]: "approved"}
    rows, out, _, _ = _run(cfg=cfg, approvals=ok)
    check("an approved pick goes through the gates again and on to the slate", held[0]["pick_key"] in
          {i["pick_key"] for i in out["envelopes"]["FinalSlate"]["items"]})
    cfg = dict(copy.deepcopy(C.DEFAULTS), agents={"contrarian": False})
    rows, out, _, _ = _run(cfg=cfg)
    check("an agent can be switched off in the config", out["accepted"] and "contrarian" not in
          [s["name"] for s in out["trace"] if s["kind"] == "agent" and not s["decision"] == "off"])


def test_failures():
    print("== when an agent fails")
    from factory import agents as A, config as C
    def boom(env, ctx):
        raise RuntimeError("feed down")
    keep = A.REGISTRY["contrarian"].fn
    A.REGISTRY["contrarian"].fn = boom
    try:
        rows, out, _, _ = _run()
    finally:
        A.REGISTRY["contrarian"].fn = keep
    scan = sorted((i, e["capper"]["units"]) for i, e in enumerate(rows) if e.get("agent_pick"))
    step = next(s for s in out["trace"] if s["name"] == "contrarian")
    check("an optional agent failing does not stop the run", out["accepted"] and _slate(out) == scan)
    check("its failure and the retry are in the trace", "feed down" in step["error"] and step["retries"] == 1 and out["errors"] == 1)
    keep = A.REGISTRY["primary_handicapper"].fn
    A.REGISTRY["primary_handicapper"].fn = boom
    try:
        rows, out, _, _ = _run()
    finally:
        A.REGISTRY["primary_handicapper"].fn = keep
    check("a required agent failing halts the run at its phase", not out["accepted"] and out["halted_at"] == 3
          and "primary_handicapper" in out["halt_reason"])
    check("no later envelope is produced", list(out["envelopes"]) == ["NormalizedGameSignals", "EdgeReport"])
    def bad_edge(env, ctx):
        return {"edge": {i: {"edge_pct": 99.0, "ev_pct": 99.0} for i in ctx.keys}}
    keep = A.REGISTRY["inefficiency_detector"].fn
    A.REGISTRY["inefficiency_detector"].fn = bad_edge
    try:
        rows, out, _, _ = _run()
    finally:
        A.REGISTRY["inefficiency_detector"].fn = keep
    check("an agent's wrong arithmetic is caught by code and halts the run", not out["accepted"] and out["halted_at"] == 2, str(out.get("halt_reason")))
    def inflate(env, ctx):
        return {"stakes": {i["pick_key"]: {"stake_units": 5.0, "basis": "all in"} for i in env["items"]}}
    keep = A.REGISTRY["bankroll_sizer"].fn
    A.REGISTRY["bankroll_sizer"].fn = inflate
    try:
        rows, out, _, _ = _run()
    finally:
        A.REGISTRY["bankroll_sizer"].fn = keep
    check("an agent that inflates stakes gets every pick rejected by the stake gate", out["accepted"]
          and out["envelopes"]["FinalSlate"]["items"] == [], str(_slate(out)))
    def junk(env, ctx):
        return ["not", "a", "dict"]
    keep = A.REGISTRY["odds_monitor"].fn
    A.REGISTRY["odds_monitor"].fn = junk
    try:
        rows, out, _, _ = _run()
    finally:
        A.REGISTRY["odds_monitor"].fn = keep
    check("an agent that returns the wrong shape is a failure, not a crash", not out["accepted"] and out["halted_at"] == 1)
    rows, out, _, _ = _run(rows=[])
    check("an empty slate is an accepted run with nothing on it", out["accepted"] and out["envelopes"]["FinalSlate"]["items"] == [])


def test_compare_and_cache():
    print("== comparing with the scan, and running once per slate")
    from factory import compare, config as C, run as R
    rows, out, _, _ = _run()
    d = compare.diff(out, rows)
    check("the same card compares as the same", d["same"] and d["scan"] == d["factory"] == 4 and not d["only_scan"] and not d["only_factory"], str(d))
    rows[1]["agent_pick"] = False
    d = compare.diff(out, rows)
    check("a pick only the factory made is named", not d["same"] and len(d["only_factory"]) == 1 and "Harbor" in d["only_factory"][0]["selection"])
    a = R.slate_digest(FX.rows(), C.DEFAULTS, None, FX.NOW)
    b = R.slate_digest(FX.rows(), C.DEFAULTS, None, FX.NOW)
    moved = FX.rows()
    moved[0]["price"] = -112
    check("the same slate has the same fingerprint", a == b)
    check("a moved price changes it", R.slate_digest(moved, C.DEFAULTS, None, FX.NOW) != a)
    check("a changed config changes it", R.slate_digest(FX.rows(), dict(C.DEFAULTS, picks_per_day=3), None, FX.NOW) != a)
    store = {}
    with FX.patched():
        r1, c1 = FX.rows(), None
        src, _ = _scan(r1)
        x = R.run_cached(r1, C.DEFAULTS, src, clock=FX.NOW, store=store)
        r2 = FX.rows()
        src2, _ = _scan(r2)
        y = R.run_cached(r2, C.DEFAULTS, src2, clock=FX.NOW, store=store)
    check("an unchanged slate is not run twice", x["run_id"] == y["run_id"] and y.get("cached") is True)


def test_backtest_parity():
    print("== on saved backtest rows the factory makes the lab's picks")
    from backtest import lab
    from factory import run as R, config as C
    made = []
    for g in range(14):
        for j, (fair, dec, form) in enumerate(((0.55, 1.90, "supports"), (0.52, 1.95, "supports"), (0.50, 2.04, "neutral"))):
            made.append({"game_id": f"g{g}", "day": "2026-11-0%d" % (1 + g // 10), "sport": "nba", "market": ("h2h", "totals", "spreads")[j],
                         "side": ("home", "over", "home")[j], "fair": fair - g * 0.001, "dec": dec, "implied": 1 / dec,
                         "edge_pp": (fair - g * 0.001 - 1 / dec) * 100, "ev_pct": ((fair - g * 0.001) * dec - 1) * 100,
                         "is_fav": True, "form": form, "splits": None, "won": 1})
    want = sorted((b["game_id"], b["market"]) for b in lab.handicapper(made))
    got = sorted((b["game_id"], b["market"]) for b in R.from_lab_rows(made, C.DEFAULTS))
    check("fourteen games, eight a day: the same picks as the lab", want and got == want, f"{len(got)} vs {len(want)}")


if __name__ == "__main__":
    test_happy_path()
    test_gates_match_the_checklist()
    test_config_changes_the_slate()
    test_failures()
    test_compare_and_cache()
    test_backtest_parity()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
