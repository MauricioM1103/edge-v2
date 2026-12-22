"""The Factory page's markup, built from a real run on the fixture rows. No network, no Streamlit."""
import os
import re
import sys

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


def _text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))


def test_page():
    print("== the page from a clean run")
    from factory import compare, learn
    from ui import factory as UF
    rows, out, _, _ = TR._run()
    cmp = compare.diff(out, rows)
    views = UF.pick_views(out)
    check("one view per weighed price", len(views) == 9)
    by = {v["row"]: v for v in views}
    check("a slate pick is punched at all six phases", [c["state"] for c in by[1]["punch"]] == ["ok"] * 5 + ["none"]
          and by[1]["stage"] == 6, str(by[1]["punch"]))
    check("a pick the handicapper passed stops at phase 3 with its reason", by[3]["stage"] == 3
          and by[3]["punch"][2]["state"] == "stop" and "form" in by[3]["punch"][2]["label"].lower(), str(by[3]["punch"][2]))
    check("a pick dropped for a better one stops at phase 5", by[0]["stage"] == 5 and by[0]["punch"][4]["state"] == "stop")
    line = UF.stops_html(out, recorded=4)
    t = _text(line)
    check("the list shows six stations with their counts", line.count('class="fx-st"') == 6
          and all(f" {n} " in t for n in (10, 9, 5, 4)), t[:200])
    check("each station names what it stopped", "not weighed" in t and "better price" in t)
    check("it is shut when nothing went wrong", "<details" in line and " open" not in line)
    check("every agent is in the swimlanes by name", all(n in _text(UF.agents_html(out)) for n in ("Odds Monitor", "Primary Handicapper", "Portfolio Optimizer", "Post-Pick Tracker")))
    tk = UF.tickets_html(out, recorded={by[1]["pick_key"]})
    check("slate picks are paper tickets, stopped ones are not", tk.count('class="fx-tk ticketish"') == 4 and tk.count('class="fx-row"') == 5, f"{tk.count('fx-tk ticketish')}, {tk.count('fx-row')}")
    check("a ticket shows pick, price, stake and what each agent said", all(x in _text(tk) for x in ("Harbor -3.5", "1.95", "1.25u", "Contrarian", "Bankroll-Aware Sizer")))
    check("a recorded pick says so", "Recorded" in _text(tk))
    check("status never rests on colour alone: every punch has words", 'class="fx-hole' in tk and tk.count("<b>") >= 9 * 6)
    cmp_ok = _text(UF.compare_html(cmp))
    check("the comparison says the cards match", "Same card" in cmp_ok and "4" in cmp_ok)
    rows[1]["agent_pick"] = False
    cmp_bad = _text(UF.compare_html(compare.diff(out, rows)))
    check("a difference is spelled out", "Different" in cmp_bad and "Harbor -3.5" in cmp_bad)
    ag = _text(UF.agents_html(out))
    check("the swimlanes list all fifteen agents with a time", ag.count(" ms") >= 15 and "Risk Reviewer" in ag)
    check("markup is escaped", "<script>" not in UF.compare_html({"same": False, "scan": 0, "factory": 0, "only_scan": [],
          "only_factory": [{"selection": "<script>x</script>", "units": 1}], "stake_diff": [], "error": ""}))


def test_halted_and_empty():
    print("== when the run halts or has nothing")
    from factory import agents as A
    from ui import factory as UF
    keep = A.REGISTRY["primary_handicapper"].fn
    A.REGISTRY["primary_handicapper"].fn = lambda env, ctx: 1 / 0
    try:
        rows, out, _, _ = TR._run()
    finally:
        A.REGISTRY["primary_handicapper"].fn = keep
    line = UF.stops_html(out)
    t = _text(line)
    check("a halted run marks the station it stopped at", 'fx-st halt' in line and "Halted" in t and "primary_handicapper" in t)
    check("a halt opens the list by itself and names the failed agent", " open" in line and "Primary Handicapper failed" in t, t[:300])
    check("later stations show as not reached", t.count("not reached") == 3, t[-300:])
    check("no tickets are drawn from a halted run", UF.tickets_html(out) == "" or "No picks" in _text(UF.tickets_html(out)))
    check("the failed agent is marked in the swimlanes", "failed" in _text(UF.agents_html(out)))
    rows, out, _, _ = TR._run(rows=[])
    check("an empty slate says so plainly", "No prices" in _text(UF.stops_html(out)) or "No picks" in _text(UF.tickets_html(out)))
    check("history handles no runs", "No runs" in _text(UF.history_html([])))
    hist = _text(UF.history_html([dict(out, compare={"same": True, "scan": 0, "factory": 0})]))
    check("history lists a run with its counts and time", "ms" in hist)
    from factory import learn
    c = _text(UF.clv_html(learn.clv_summary([])))
    check("closing-line value with no picks says there is nothing yet", "No closing" in c)
    c = _text(UF.clv_html(learn.clv_summary([{"price_decimal": 2.0, "last_fair": 0.52}, {"price_decimal": 2.0, "last_fair": 0.5}])))
    check("a small sample is labelled as too small to mean anything", "1 of 2" in c and "50" in c, c)


if __name__ == "__main__":
    test_page()
    test_halted_and_empty()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
