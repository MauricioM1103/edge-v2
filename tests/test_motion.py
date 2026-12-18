"""Motion: digit reels and the motion rules in the app's stylesheet. No network."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def visible(markup: str) -> str:
    """What is left of the rolling part once the 0-9 strips and the tags are gone."""
    vis = markup.split('aria-hidden="true">', 1)[1]
    vis = re.sub(r'<span class="reel">.*?</span></span>', "#", vis)
    return re.sub(r"<[^>]+>", "", vis)


def test_reel():
    print("== digit reels")
    from ui.motion import reel
    r = reel("5-2")
    check("each digit gets its own reel", r.count('class="reel"') == 2, r[:120])
    check("a reel rests on its digit", "translateY(-5em)" in r and "translateY(-2em)" in r)
    check("a screen reader gets the number once", '<span class="rn-sr">5-2</span>' in r)
    check("the rolling part is hidden from screen readers", '<span class="rn-vis" aria-hidden="true">' in r)
    check("punctuation stays between the reels", visible(r) == "#-#", visible(r))
    check("sign and decimal point keep their place", visible(reel("+2.79")) == "+#.##", visible(reel("+2.79")))
    check("dollar sign and comma keep their place", visible(reel("$1,500")) == "$#,###", visible(reel("$1,500")))
    check("words pass through with no wrapper", reel("not set") == "not set", reel("not set"))
    check("markup in a value is escaped", reel("<b>") == "&lt;b&gt;", reel("<b>"))
    check("escaped inside a number too", "&lt;" in reel("<1") and "<1" not in reel("<1"))
    z = reel(0)
    check("a plain number works", z.count('class="reel"') == 1 and "translateY(-0em)" in z, z[:80])


def test_css():
    print("== motion rules")
    from ui.tote import TOTE_CSS as css
    for k in ("toteRoll", "toteDraw", "toteStamp", "toteSettle", "toteLand"):
        check(f"keyframes {k} exist", f"@keyframes {k}" in css)
    check("the on-screen movement curve is defined", "--ease-in-out:cubic-bezier(0.77, 0, 0.175, 1)" in css)
    reduced = css.split("prefers-reduced-motion: reduce", 1)[1]
    for sel in (".reel", ".tk-px", ".topbar-rule", ".desk-stats", ".rl-mark"):
        check(f"reduced motion covers {sel}", sel in reduced)
    for bad in ("transition:all", "scale(0)", "marquee"):
        check(f"no {bad}", bad not in css)
    check("board lines never animate in", not re.search(r"\.bd-line\s*\{[^}]*animation", css))


if __name__ == "__main__":
    test_reel()
    test_css()
    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
