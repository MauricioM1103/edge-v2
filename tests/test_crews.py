"""The three crew backtests (backtest/crews.py): the join, the arms and the judging. Made-up rows, no network."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backtest import crews as C  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def offer(gid="g1", sport="mlb", day="2026-05-01", side="home", dec=1.9, edge=0.0, fair=0.52, form="supports", reads=None, pl=0.9, market="h2h", **kw):
    return dict(game_id=gid, sport=sport, day=day, side=side, dec=dec, edge_pp=edge, fair=fair, form=form, reads=reads or {}, pl=pl, market=market,
                home_team="Home " + gid, away_team="Away " + gid, **kw)


def pred(gid="g1", day="2026-05-01", p=0.6, **kw):
    return dict(date=day, home="Home " + gid, away="Away " + gid, p_home=p, **kw)


SAME = lambda a, b: a == b
OLD = lambda o, p: dict(o, old=p)


def test_join():
    print("== joining old predictions to prices")
    j = C.join([offer(), offer(side="away")], {"mlb": [pred()]}, SAME)
    check("each side gets its own chance", [round(o["old"], 2) for o in j] == [0.6, 0.4])
    check("a game a day off is not matched", C.join([offer()], {"mlb": [pred(day="2026-05-02")]}, SAME) == [])
    check("a doubleheader is dropped", C.join([offer()], {"mlb": [pred(), pred(p=0.4)]}, SAME) == [])
    check("spreads and totals are left out", C.join([offer(market="totals")], {"mlb": [pred()]}, SAME) == [])
    s = C.join([offer(sport="epl", side="draw"), offer(sport="epl", side="away")], {"epl": [pred(p=0.5, p_draw=0.3, p_away=0.2)]}, SAME)
    check("soccer uses all three chances", [o["old"] for o in s] == [0.3, 0.2])
    check("a draw with no draw chance is dropped", C.join([offer(side="draw")], {"mlb": [pred()]}, SAME) == [])


def test_arms():
    print("== who bets what")
    check("agreeing exactly at break-even counts", C.agrees(OLD(offer(dec=2.0), 0.5)) and not C.agrees(OLD(offer(dec=2.0), 0.499)))
    rows = [OLD(offer("a"), 0.7), OLD(offer("b"), 0.3), OLD(offer("c", form="neutral"), 0.7), OLD(offer("d", dec=1.4, fair=0.7), 0.9),
            OLD(offer("e", edge=-3.0), 0.7), OLD(offer("f", reads={"rest": "contradicts", "venue": "contradicts"}), 0.7)]
    ids = lambda bets: sorted(b["game_id"] for b in bets)
    h = C.handicapper_arms(rows)
    check("the checklist's picks split in two", (ids(h["agrees"]), ids(h["disagrees"])) == (["a"], ["b"]))
    f = C.factory_arms(rows)
    check("the line as it is", ids(f["as_is"]) == ["a", "b"])
    check("each swap lets in only what that gate stopped, if the old model agrees",
          {k: ids(v) for k, v in f.items() if k != "as_is"} == {"price": ["a", "d"], "sharp": ["a", "e"], "form": ["a", "c"], "checks": ["a", "f"]},
          str({k: ids(v) for k, v in f.items()}))
    t = C.trial_arms(rows)["mlb"]
    check("the trial with form, with the old model, with both", (ids(t["form"]), ids(t["model"]), ids(t["both"])) == (["a", "b"], ["a", "c"], ["a"]), str(t.keys()))
    many = [OLD(offer(f"g{i}", edge=i / 10), 0.7) for i in range(10)]
    check("eight a day for the handicapper and factory, no limit for the trial",
          (len(C.handicapper_arms(many)["agrees"]), len(C.factory_arms(many)["as_is"]), len(C.trial_arms(many)["mlb"]["form"])) == (8, 8, 10))
    two = [OLD(offer("a", side="home", edge=-1.0), 0.7), OLD(offer("a", side="away", edge=0.5), 0.7)]
    check("one bet a game, best price first", [b["side"] for b in C.factory_arms(two)["as_is"]] == ["away"])
    later = [OLD(offer("a"), 0.7), OLD(offer("z", day="2026-06-01"), 0.7)]
    changed = [later[0], dict(later[1], pl=-1.0)]
    check("a later result changes no earlier pick", ids(C.factory_arms(later)["as_is"]) == ids(C.factory_arms(changed)["as_is"]))


def test_judging():
    print("== the verdict")
    mk = lambda n, pl, tag: [offer(f"{tag}{i}", day=f"2026-05-{i % 28 + 1:02d}", pl=pl(i)) for i in range(n)]
    win, lose, mixed = mk(60, lambda i: 0.9, "w"), mk(60, lambda i: -1.0, "l"), mk(60, lambda i: 0.9 if i % 2 else -1.0, "m")
    check("49 bets on one side is too few", C.compare(mk(49, lambda i: 0.9, "x"), lose)["verdict"] == "too few to say")
    check("no bets at all is too few, not a crash", C.compare([], [])["verdict"] == "too few to say")
    same = C.compare(mixed, mixed)
    check("the same bets twice is no difference", (same["diff"], same["verdict"]) == (0.0, "could be luck"))
    r = C.compare(win, lose)
    check("always winning against always losing is clear", r["verdict"] == "clear" and round(r["diff"], 1) == 190.0, str(r))
    check("the same seed gives the same range", C.compare(win, mixed) == C.compare(win, mixed))
    s = C.summary([offer(pl=0.0), offer(pl=0.9, day="2026-05-02"), offer(pl=-1.0, day="2026-05-03")])
    check("a push returns the stake", (s["n"], s["wins"], s["losses"], s["pushes"], s["net"]) == (3, 1, 1, 1, -0.1), str(s))
    check("the running line is dated and ends on the net", s["curve"][-1] == ["2026-05-03", -0.1])


def test_file():
    print("== the results file")
    rows = [OLD(offer("a"), 0.7), OLD(offer("b", day="2026-05-02"), 0.3)]
    out = C.run(rows)
    check("one block for each crew", set(out["tests"]) == {"handicapper", "trial", "factory"})
    text = str(out)
    check("no team, book or stake is written", "Home a" not in text and "book" not in text)
    check("the check on counts catches a change", C.count_problems(out) != [])


if __name__ == "__main__":
    test_join()
    test_arms()
    test_judging()
    test_file()
    print("\nall passed" if not FAILS else f"\n{FAILS} failed")
    sys.exit(1 if FAILS else 0)
