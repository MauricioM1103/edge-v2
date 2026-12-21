"""The factory's paper record, closing-line value and the shadow hook. No network; a temp ledger file."""
import datetime as dt
import json
import os
from datetime import datetime, timezone
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import factory_fixtures as FX
import test_factory_run as TR

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def test_record():
    print("== the factory's rows in the paper record")
    from calc import desk as D
    from factory import learn as L
    from storage import agent_ledger as AL, picks as PS
    rows, out, _, _ = TR._run()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "agent_picks.json")
        AL.log_card(rows, path=path, now=FX.NOW)
        mine = len(PS.list_picks(path))
        n = AL.log_factory(L.picks_to_log(out, rows), path=path, now=FX.NOW)
        led = PS.list_picks(path)
        fac = [p for p in led if p.get("trial") == L.KEY]
        check("four slate picks are recorded once each", n == 4 and len(fac) == 4, f"{n}, {len(fac)}")
        check("at the factory's stakes", sorted(p["risk_units"] for p in fac) == [1.0, 1.25, 1.25, 1.5])
        check("marked as a trial, never as the agent's own", all(AL.is_trial(p) and p["methodology"].startswith("Factory") for p in fac))
        check("the agent's record is untouched", len(D.agent_picks([D.from_ledger(p) for p in led])) == mine == 4)
        check("each row keeps the factory's own reasons", all(p.get("pick_key") and p.get("capper_note") and "factory" in p for p in fac))
        check("the price and fair value at the time are kept for the closing comparison",
              all(p.get("last_fair") and p.get("last_price") and p.get("seen_at") for p in fac))
        check("logging the same slate again adds nothing", AL.log_factory(L.picks_to_log(out, rows), path=path, now=FX.NOW) == 0
              and len(PS.list_picks(path)) == len(led))
        late = FX.NOW + dt.timedelta(days=2)
        other = os.path.join(tmp, "late.json")
        check("a game that has started is not recorded", AL.log_factory(L.picks_to_log(out, rows), path=other, now=late) == 0)

        moved = FX.rows()
        moved[2]["fair_prob"] = 0.58          # the sharp line moved toward the Northmen
        t1 = FX.NOW + dt.timedelta(minutes=30)
        k = AL.touch_closing(moved, path=path, now=t1)
        nm = next(p for p in PS.list_picks(path) if p.get("trial") == L.KEY and "Northmen" in p["selection"])
        check("a later sharp line replaces the last one seen", k >= 1 and abs(nm["last_fair"] - 0.58) < 1e-9 and nm["seen_at"] > FX.NOW.isoformat())
        check("the price taken is not changed", abs(nm["price_decimal"] - (1 + 100 / 115)) < 1e-9)
        moved[2]["fair_prob"] = 0.40
        AL.touch_closing(moved, path=path, now=FX.NOW + dt.timedelta(days=2))
        nm = next(p for p in PS.list_picks(path) if p.get("trial") == L.KEY and "Northmen" in p["selection"])
        check("nothing is updated once the game has started", abs(nm["last_fair"] - 0.58) < 1e-9)
        c = L.clv(nm)
        check("closing-line value is price taken times closing fair, minus one", c["status"] == "ok"
              and abs(c["clv_pct"] - ((1 + 100 / 115) * 0.58 - 1) * 100) < 1e-9, str(c))


def test_merge_and_remote():
    print("== syncing the record")
    from storage import agent_ledger as AL, remote
    a = {"id": "1", "source": AL.TRIAL_SOURCE, "trial": "factory", "event_id": "e", "market": "h2h", "selection": "X",
         "created_at": "2026-12-21T10:00:00", "status": "open", "last_fair": 0.50, "last_price": 1.9, "seen_at": "2026-12-21T10:00:00"}
    b = dict(a, last_fair=0.55, seen_at="2026-12-21T12:00:00")
    m = AL.merge([b], [a])
    check("the later closing reading survives a merge", len(m) == 1 and m[0]["last_fair"] == 0.55)
    m = AL.merge([a], [b])
    check("whichever copy holds it", len(m) == 1 and m[0]["last_fair"] == 0.55)
    graded = dict(a, status="win")
    check("a graded copy still wins", AL.merge([b], [graded])[0]["status"] == "win")
    check("closing readings alone do not force a save to the stored copy",
          remote.material_fingerprint([a]) == remote.material_fingerprint([b]))


def test_learn():
    print("== closing-line value and scorecards")
    from factory import learn as L
    check("taken 2.00 with a closing fair of 52% is +4.0%", abs(L.clv({"price_decimal": 2.0, "last_fair": 0.52})["clv_pct"] - 4.0) < 1e-9)
    check("no closing reading is unknown, not zero", L.clv({"price_decimal": 2.0}) == {"clv_pct": None, "status": "unknown"})
    rows = [{"price_decimal": 2.0, "last_fair": f} for f in (0.52, 0.50, 0.49)]
    s = L.clv_summary(rows + [{"price_decimal": 1.9}])
    check("the summary counts, averages and gives an error margin", s["n"] == 3 and abs(s["mean_pct"] - 0.6667) < 1e-3
          and s["beat"] == 1 and s["stderr_pct"] > 0 and s["unknown"] == 1, str(s))
    check("an empty summary has no mean", L.clv_summary([])["mean_pct"] is None)
    led = [{"trial": L.KEY, "source": "handicapper-trial", "price_decimal": 2.0, "last_fair": 0.53, "status": "win", "risk_units": 1.0,
            "win_units": 1.0, "selection": "A", "factory": {"clv_forecast": "better", "flags": ["thin_edge"], "would_fail": ["quote_fresh"]}},
           {"trial": L.KEY, "source": "handicapper-trial", "price_decimal": 2.0, "last_fair": 0.47, "status": "loss", "risk_units": 1.0,
            "selection": "B", "factory": {"clv_forecast": "better", "flags": [], "would_fail": []}},
           {"trial": "cells", "source": "handicapper-trial", "price_decimal": 2.0, "status": "win", "risk_units": 1.0, "selection": "C"}]
    sc = L.scorecards(led)
    check("the closing-price forecaster is marked against what happened", sc["clv_predictor"]["calls"] == 2 and sc["clv_predictor"]["right"] == 1, str(sc["clv_predictor"]))
    check("picks a flag was raised on are tallied apart", sc["contrarian"]["thin_edge"]["n"] == 1 and sc["contrarian"]["thin_edge"]["net"] > 0)
    check("picks a non-binding gate would have stopped are tallied", sc["gates"]["quote_fresh"]["n"] == 1)
    check("another trial's rows are not the factory's", len(L.factory_rows(led)) == 2)
    r = L.record(led)
    check("the record is units won on the factory's own picks", r["n"] == 2 and r["wins"] == 1 and abs(r["net"] - 0.0) < 1e-9, str(r))


def test_shadow():
    print("== running beside the current card")
    from factory import shadow as SH, trace as T
    from storage import picks as PS
    with tempfile.TemporaryDirectory() as tmp, FX.patched():
        path = os.path.join(tmp, "agent_picks.json")
        runs = os.path.join(tmp, "runs")
        rows = FX.rows()
        src, calls = TR._scan(rows)
        store = {}
        kw = dict(store=store, now=FX.NOW, ledger_path=path, runs_folder=runs, config_path=os.path.join(tmp, "none.json"),
                  opener=lambda *a: None)
        out = SH.shadow(rows, src, **kw)
        check("the shadow run matches the card it ran beside", out["compare"]["same"] and out["run"]["accepted"], str(out.get("error")))
        check("its picks are recorded", out["new"] == 4 and len(PS.list_picks(path)) == 4)
        check("the run is saved with its comparison", len(os.listdir(runs)) == 1 and T.recent(runs)[0]["compare"]["same"] is True)
        again = SH.shadow(rows, src, **kw)
        check("the same slate is not run or saved twice", again["run"].get("cached") and again["new"] == 0 and len(os.listdir(runs)) == 1)
        demo = SH.shadow(FX.rows(), None, **dict(kw, store={}, demo=True, ledger_path=os.path.join(tmp, "demo.json")))
        check("a demo slate records nothing", demo["new"] == 0 and not os.path.exists(os.path.join(tmp, "demo.json")))
        bad = os.path.join(tmp, "factory.json")
        json.dump({"nonsense": 1}, open(bad, "w"))
        err = SH.shadow(rows, src, **dict(kw, store={}, config_path=bad))
        check("a broken config is reported, not raised", err["run"] is None and "nonsense" in err["error"])
        boom = SH.shadow(None, object(), **dict(kw, store={}))
        check("any other failure is reported, not raised", boom["run"] is None or boom["run"]["accepted"] in (True, False))


def test_clv_waits_for_the_start():
    print("== a line seen before the game starts is not a closing line")
    from factory import learn
    now = datetime(2026, 12, 21, 18, 0, tzinfo=timezone.utc)
    later, earlier = "2026-12-21T23:00:00+00:00", "2026-12-21T15:00:00+00:00"
    rows = [{"price_decimal": 2.0, "last_fair": 0.52, "start_utc": later, "status": "open"},
            {"price_decimal": 2.0, "last_fair": 0.52, "start_utc": earlier, "status": "open"},
            {"price_decimal": 2.0, "last_fair": 0.49, "start_utc": later, "status": "win"},
            {"price_decimal": 2.0, "last_fair": 0.51}]
    s = learn.clv_summary(rows, now=now)
    check("a game still to start is waiting, not counted", s["n"] == 3 and s["waiting"] == 1 and s["unknown"] == 0, str(s))
    check("started, settled and undated rows count", s["beat"] == 2)
    check("without a clock every reading counts, as before", learn.clv_summary(rows)["n"] == 4)


def test_review_fixes():
    print("== closing readings: only real later readings count, both sides are followed, and they reach the stored copy")
    import copy
    from factory import learn as L
    from storage import agent_ledger as AL, picks as PS, remote
    from tools import command_page as CP
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "agent_picks.json")
        rows, out, _, _ = TR._run()
        AL.log_factory(L.picks_to_log(out, rows), path=path, now=FX.NOW)
        mine = L.factory_rows(PS._load(path))
        after = FX.NOW + dt.timedelta(days=3)
        s = L.clv_summary(mine, now=after)
        check("a pick never seen again has no closing line", s["n"] == 0 and s["unknown"] == 4, str(s))
        # the board now shows the other side of one market the factory took
        t1 = FX.NOW + dt.timedelta(minutes=10)
        taken = next(e for e in rows if e.get("agent_pick") and e["market"] == "h2h")
        flipped = copy.deepcopy(taken)
        other = taken["away_team"] if taken["picked_side_key"] == "home" else taken["home_team"]
        flipped.update(picked_side_key="away" if taken["picked_side_key"] == "home" else "home", side_label=other, fair_prob=0.58)
        sent = []
        keep = (remote.after_save, AL._synced)
        remote.after_save = lambda rows_, **kw: sent.append(kw)
        try:
            n = AL.touch_closing([flipped], path=path, now=t1)
            row = next(p for p in PS._load(path) if p.get("trial") == "factory" and p["event_id"] == taken["event_id"] and p["market"] == "h2h")
            check("the other side on the board still gives a reading (one minus its chance)", n == 1 and abs(row["last_fair"] - 0.42) < 1e-9, f"{n} {row.get('last_fair')}")
            check("a local-only file sends nothing", sent == [])
            AL._synced = lambda fp: True
            AL._sync = (lambda keep_sync: (lambda fp, force=False: True))(AL._sync)
            AL.touch_closing([flipped], path=path, now=t1 + dt.timedelta(minutes=10))
            check("readings are offered to the stored copy, on the quiet schedule", len(sent) == 1 and sent[0].get("paper") is True
                  and not sent[0].get("force"), str(sent))
        finally:
            remote.after_save, AL._synced = keep
            import importlib
            importlib.reload(AL)
        s = L.clv_summary(L.factory_rows(PS._load(path)), now=after)
        check("after a later reading it counts", s["n"] == 1 and s["unknown"] == 3, str(s))
        led = PS._load(path)
        d = CP.desk(led + [dict(led[0], trial=None, source="agent-paper")], [], FX.NOW.isoformat())
        check("the standalone command page leaves factory rows off its card", len(d["card"]) == 1, str(len(d["card"])))


if __name__ == "__main__":
    test_record()
    test_merge_and_remote()
    test_learn()
    test_shadow()
    test_clv_waits_for_the_start()
    test_review_fixes()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
