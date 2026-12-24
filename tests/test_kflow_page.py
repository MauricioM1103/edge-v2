"""Offline checks for the Kalshi sharp-money section of the Backtest tab. Run: python tests/test_kflow_page.py"""
import copy
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ui import kalshi_flow as W  # noqa: E402

FAILS = 0


def check(name, ok, detail=""):
    global FAILS
    FAILS += not ok
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail and not ok else ""))


REAL = json.load(open(W.RESULTS, encoding="utf-8"))


def test_payload():
    print("== what the page is handed")
    p = W.payload(REAL)
    check("ten tests in order", [t["k"] for t in p["tests"]] == list(range(1, 11)))
    for t, r in zip(p["tests"], REAL["tests"]):
        s = r["sealed"]
        check(f"test {t['k']} shows its sealed score, not its tuning score",
              (t["n"], t["win"], t["need"], t["pays"], t["lo"], t["hi"]) == (s["n"], s["win"], s["breakeven"], s["pays"], *s["range"]), str(t))
    check("a range that includes zero is not called a loss", [t["k"] for t in p["tests"] if t["call"] == "unclear"] == [5, 10] and
          all(t["call"] == "loss" for t in p["tests"] if t["k"] not in (5, 10)))
    check("every test says what it does", all(len(t["how"]) > 20 for t in p["tests"]))
    check("the scale has all six steps", [g["n"] for g in p["gap"]] == [g["n"] for g in REAL["gap"]])
    check("the headline counts games from the file", p["games"] == REAL["info"]["sealed_games"] and p["title"] == "No sharp-money rule made money")
    d = copy.deepcopy(REAL)
    d["tests"][2]["verdict"] = "Pays"
    check("a paying test changes the headline", W.payload(d)["title"] == "1 of 10 sharp-money rules made money", W.payload(d)["title"])
    d = copy.deepcopy(REAL)
    d["tests"][4]["sealed"].update(range=[None, None])
    check("a test with no range is unclear, not a crash", W.payload(d)["tests"][4]["call"] == "unclear")
    d["gap"][0].update(n=0, win=None, said=None, need=None, luck=None, money=None, bets=None)
    check("an empty step is left off the scale", len(W.payload(d)["gap"]) == 5)


def test_broken():
    print("== no results")
    tmp = tempfile.mkdtemp()
    bad = os.path.join(tmp, "bad.json")
    with open(bad, "w") as f:
        f.write("{oops")
    check("a missing or broken file reads as none", W.payload(W.load(os.path.join(tmp, "none.json"))) is None and W.payload(W.load(bad)) is None)
    old = {k: v for k, v in REAL.items() if k != "gap"}
    check("half a file is not drawn", all(W.payload(d) is None for d in (None, 5, [], {}, {"tests": []}, old, dict(REAL, gap=[]), dict(REAL, tests=REAL["tests"][:3]))))


    def broken(change):
        d = copy.deepcopy(REAL)
        change(d)
        return W.payload(d)
    nan = float("nan")
    check("a missing or impossible number is never handed to the page", all(broken(c) is None for c in (
        lambda d: d["tests"][3]["sealed"].update(n=0, win=None, breakeven=None), lambda d: d["tests"][3]["sealed"].update(pays=None),
        lambda d: d["tests"][3]["sealed"].update(pays=nan), lambda d: d["tests"][3]["sealed"].update(range=[nan, 1.0]),
        lambda d: d["gap"][2].update(win=None), lambda d: d["info"].update(seal=1e20))))


def test_wording():
    print("== what it claims")
    page = W.page_html(W.payload(REAL))
    check("the gap chart names the side it scores", "bigger share of the money than of the bets" in page and "side with the bigger money" not in page and "small bets disagree" not in page)
    p = W.payload(REAL)
    check("it counts the tests where no setting held up", p["unproven"] == sum(not t["qualified"] for t in REAL["tests"]) == 7 and "F.unproven" in page)
    check("it says not every game was bet", "F.most" in page and p["most"] == max(t["n"] for t in REAL["tests"]))
    d = copy.deepcopy(REAL)
    d["tests"][9]["sealed"]["pays"] = 1.2
    check("ahead but unproven is not called a loss", W.payload(d)["title"] == "No sharp-money rule proved it makes money", W.payload(d)["title"])


def test_page():
    print("== the page")
    page = W.page_html(W.payload(REAL))
    check("its data is inlined, with nothing left to fetch", "window.FLOW = {" in page and 'src="flow.js"' not in page)
    evil = W.payload(REAL)
    evil["tests"][0]["name"] = "</script><script>alert(1)</script>"
    check("no text can close the script", W.page_html(evil).count("</script>") == page.count("</script>"))
    check("the scale comes before the submarines", 0 < page.index('id="scale"') < page.index('id="depth"'))
    check("the slider and pictures are named", 'for="gap"' in page and len(re.findall(r'<canvas[^>]*role="img"', page)) == 2)
    check("motion can be stopped", 'id="motion"' in page and "prefers-reduced-motion" in page)
    check("no words are painted on the small canvases", "fillText" not in page)
    check("no em dashes", "\u2014" not in page)


def test_tab():
    print("== in the Backtest tab")
    from streamlit.testing.v1 import AppTest

    def tab(path):
        from ui import kalshi_flow
        kalshi_flow.render(path)
    ok = AppTest.from_function(tab, args=(W.RESULTS,), default_timeout=60).run()
    check("the section draws", not ok.exception and not ok.markdown, str(ok.exception))
    none = AppTest.from_function(tab, args=("nowhere.json",), default_timeout=60).run()
    check("without results it says so and the tab goes on", not none.exception and any("No complete results" in m.value for m in none.markdown))
    src = open(os.path.join(ROOT, "ui", "pages.py"), encoding="utf-8").read()
    body = src[src.index("def render_backtest("):]
    check("the Backtest tab opens with it", 0 < body.index("kalshi_flow.render()") < body.index("_render_filter_backtest()"))


if __name__ == "__main__":
    for f in (test_payload, test_broken, test_wording, test_page, test_tab):
        f()
    print("\nall passed" if not FAILS else f"\n{FAILS} failed")
    sys.exit(1 if FAILS else 0)
