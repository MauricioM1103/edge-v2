"""Factory core: config, envelope checks and the trace. No network."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def raises(fn, exc):
    try:
        fn()
    except exc as ex:
        return str(ex) or type(ex).__name__
    except Exception as ex:  # the wrong kind of failure is a failure
        return ""
    return ""


def test_config():
    print("== config")
    from factory import config as C
    with tempfile.TemporaryDirectory() as tmp:
        missing = os.path.join(tmp, "none.json")
        check("no file gives the defaults", C.load(missing, example=missing) == C.DEFAULTS)
        p = os.path.join(tmp, "factory.json")
        json.dump({"picks_per_day": 5}, open(p, "w"))
        cfg = C.load(p)
        check("a file overrides one value and keeps the rest", cfg["picks_per_day"] == 5 and cfg["price_min"] == 1.60)
        json.dump({"pick_per_day": 5}, open(p, "w"))
        msg = raises(lambda: C.load(p), C.ConfigError)
        check("an unknown key is an error that names it", "pick_per_day" in msg, msg)
        json.dump({"mode": "auto"}, open(p, "w"))
        check("an unknown mode is an error", "mode" in raises(lambda: C.load(p), C.ConfigError))
        json.dump({"price_min": 2.2}, open(p, "w"))
        check("a price range that is upside down is an error", "price_min" in raises(lambda: C.load(p), C.ConfigError))
        json.dump({"picks_per_day": "eight"}, open(p, "w"))
        check("a wrong type is an error", "picks_per_day" in raises(lambda: C.load(p), C.ConfigError))
        json.dump({"binding_gates": ["no_such_gate"]}, open(p, "w"))
        check("an unknown gate name is an error", "no_such_gate" in raises(lambda: C.load(p), C.ConfigError))
        json.dump({"human_review": {"enabled": True}}, open(p, "w"))
        check("a nested block keeps its other defaults", C.load(p)["human_review"] == dict(C.DEFAULTS["human_review"], enabled=True))
        open(p, "w").write("{not json")
        check("a file that is not JSON is an error", bool(raises(lambda: C.load(p), C.ConfigError)))
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    check("the committed example equals the defaults", C.load(os.path.join(here, "factory.example.json")) == C.DEFAULTS)
    spec = C.spec(C.DEFAULTS)
    check("the default rules are the agent's rules", (spec["min_dec"], spec["max_dec"], spec["min_fair"], spec["min_edge_pp"],
                                                       spec["one_per_game"], spec["max_per_day"], spec["rank_by"])
          == (1.60, 2.05, 0.46, -1.5, True, 8, "edge_pp"), str(spec))


def _items(kind):
    from factory import schema as S
    k = S.pick_key("nba", "e1", "totals", "over", 221.5)
    base = {"pick_key": k, "row": 0, "game_id": "e1", "day": "2026-12-21", "sport": "nba", "market": "totals",
            "selection": "Over 221.5", "point": 221.5, "book": "Bovada", "odds_decimal": 1.91, "odds_american": -110,
            "fair_prob": 0.54, "fair_source": "pinnacle", "edge_pct": 1.6, "ev_pct": 3.1, "confidence": 1.0,
            "is_prop": False, "side": "over", "context": {}}
    cand = {"pick_key": k, "row": 0, "game_id": "e1", "day": "2026-12-21", "sport": "nba", "game": "A @ B", "market": "totals",
            "selection": "Over 221.5", "odds": 1.91, "stake_units": 1.25, "edge_estimate": 1.6, "rationale": "r",
            "risk_flags": [], "book": "Bovada", "fair_prob": 0.54, "confidence_1_5": 4, "steps": [], "against": "",
            "stake_basis": "ladder", "proposes": True}
    return {
        "NormalizedGameSignals": [{"game_id": "e1", "sport": "nba", "home": "B", "away": "A", "start_utc": "2026-12-22T01:10:00+00:00",
                                   "started": False, "odds": {}, "news": {"status": "not read"}, "movement": {}}],
        "EdgeReport": [base],
        "CandidatePicks": [cand],
        "GateReport": [{"pick_key": k, "gates": [{"gate": "price_band", "passed": True, "reason": "", "binding": True}],
                        "reviews": [], "decision": "accepted", "clv_forecast": "unknown"}],
        "FinalSlate": [dict(cand)],
        "LearningRecord": [{"pick_key": k, "rationale": "r", "recorded": True, "shadow": True}],
    }[kind]


def test_schema():
    print("== envelopes")
    from factory import schema as S
    extra = {"FinalSlate": {"total_exposure_units": 1.25, "projected_units": 0.04, "dropped": []},
             "LearningRecord": {"settled": [], "scorecards": {}}}
    for i, kind in enumerate(S.SPECS, 1):
        env = S.envelope(kind, "run1", i, _items(kind), **extra.get(kind, {}))
        check(f"a minimal {kind} is valid", not S.check(env, S.SPECS[kind]), "; ".join(S.check(env, S.SPECS[kind])[:2]))
    env = S.envelope("EdgeReport", "run1", 2, _items("EdgeReport"))
    del env["items"][0]["pick_key"]
    errs = S.check(env, S.SPECS["EdgeReport"])
    check("a missing pick key is reported with its place", any("items[0].pick_key" in e for e in errs), str(errs[:2]))
    env = S.envelope("CandidatePicks", "run1", 3, _items("CandidatePicks"))
    env["items"][0]["stake_units"] = -1
    check("a negative stake fails", any("stake_units" in e for e in S.check(env, S.SPECS["CandidatePicks"])))
    env = S.envelope("GateReport", "run1", 4, _items("GateReport"))
    env["items"][0]["decision"] = "maybe"
    check("an unknown decision fails", any("decision" in e for e in S.check(env, S.SPECS["GateReport"])))
    env = S.envelope("EdgeReport", "run1", 2, _items("EdgeReport"))
    env["surprise"] = 1
    check("an unknown top-level key fails", any("surprise" in e for e in S.check(env, S.SPECS["EdgeReport"])))
    env = S.envelope("EdgeReport", "run1", 2, _items("EdgeReport") * 2)
    msg = raises(lambda: S.validate(env), S.EnvelopeError)
    check("the same pick twice in one envelope fails", "twice" in msg, msg)
    env = S.envelope("EdgeReport", "run1", 2, _items("EdgeReport"))
    env["version"] = 2
    check("an unknown schema version fails", bool(raises(lambda: S.validate(env), S.EnvelopeError)))
    check("validate returns a good envelope", S.validate(S.envelope("EdgeReport", "r", 2, _items("EdgeReport")))["envelope"] == "EdgeReport")
    a = S.pick_key("nba", "e1", "player_points", "over", 24.5, "A. Smith")
    b = S.pick_key("nba", "e1", "player_points", "over", 24.5, "B. Jones")
    check("two props that differ only by player have different keys", a != b)
    check("no line and a line of zero have different keys", S.pick_key("nhl", "e", "h2h", "home", None) != S.pick_key("nhl", "e", "h2h", "home", 0.0))
    check("a first-half spread is not the full-game spread", S.pick_key("nfl", "e", "spreads_h1", "home", -3) != S.pick_key("nfl", "e", "spreads", "home", -3))
    check("a bad type is named", any("fair_prob" in e for e in S.check({"fair_prob": "x"}, {"type": "dict", "fields": {"fair_prob": {"type": "num"}}})))
    check("a number out of range is named", bool(S.check(1.5, {"type": "num", "min": 0, "max": 1})))
    check("true is not a number", bool(S.check(True, {"type": "num"})))


def test_trace():
    print("== trace")
    from factory import trace as T
    t = T.Trace("run1", "2026-12-21T12:00:00+00:00")
    a = t.step(1, "agent", "odds_monitor", 1.5, T.digest({"a": 1}), {"x": 1})
    b = t.step(1, "gate", "schema", 0.1, T.digest({}), None, decision="passed")
    check("steps are numbered in order", (a["seq"], b["seq"]) == (1, 2) and len(t.steps) == 2)
    check("a step says which run and phase it belongs to", a["run_id"] == "run1" and a["phase"] == 1 and a["cost"] == 0.0)
    check("a digest does not depend on key order", T.digest({"a": 1, "b": [1, 2]}) == T.digest({"b": [1, 2], "a": 1}))
    check("a digest changes with the content", T.digest({"a": 1}) != T.digest({"a": 2}))
    with tempfile.TemporaryDirectory() as tmp:
        folder = os.path.join(tmp, "runs")
        for i in range(5):
            run = {"run_id": f"r{i}", "started_at": f"2026-12-21T12:00:0{i}+00:00", "trace": []}
            path = T.save(run, folder, keep=3)
        check("a run is saved and read back", path and T.load(path)["run_id"] == "r4")
        check("only the newest runs are kept", len(os.listdir(folder)) == 3)
        check("recent runs come newest first", [r["run_id"] for r in T.recent(folder, 2)] == ["r4", "r3"])
        blocker = os.path.join(tmp, "file")
        open(blocker, "w").write("x")
        check("a folder that cannot be written is not an error", T.save({"run_id": "z", "started_at": "2026"}, os.path.join(blocker, "runs")) is None)
        check("a missing folder has no runs", T.recent(os.path.join(tmp, "nowhere")) == [])
    T.MEMORY.clear()
    for i in range(25):
        T.remember({"run_id": f"m{i}"})
    check("memory holds the newest twenty", len(T.MEMORY) == 20 and T.MEMORY[0]["run_id"] == "m24")


if __name__ == "__main__":
    test_config()
    test_schema()
    test_trace()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
