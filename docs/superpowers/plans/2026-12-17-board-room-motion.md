# Board Room Motion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the Desk feel like a tote board coming to life when it opens: digits roll up to their number, the price and stake are stamped onto each ticket, the amber rule draws across, and the headline numbers settle in.

**Architecture:** CSS only (Streamlit gives no script control). A small pure helper, `ui/motion.py`, turns a number string into digit reels; `ui/desk.py` uses it for the Desk headline and its four stats. Everything else is CSS added to the motion block of `ui/tote.py`. The resting state of every element is its final state, so anything that fails to animate still reads correctly.

**Tech Stack:** Python 3, Streamlit, plain CSS keyframes.

**Spec:** the user's pick of "Board room" from `mockups/motion-options.html` on 17 Dec 2026, built without the scrolling ticker.

## Global Constraints

- CSS only. No JavaScript, no new dependency.
- Animate `transform` and `opacity` only.
- Curves: `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)` (already in `ui/tote.py`) and a new `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`.
- Board lines (`.bd-line`) do not animate in: the Board redraws every 30 seconds while its numbers are being read. This is an existing rule in `ui/tote.py` and stays.
- No scrolling ticker.
- Every animation has a `prefers-reduced-motion: reduce` rule: movement off, opacity fades kept.
- A screen reader hears each number once, as the number (not "0 1 2 3 ...").
- Selecting and copying a rolled number gives the number.
- No commit until the user says so.

## Review Focus

1. A redraw that changes nothing (the 30-second live refresh) must not replay the Desk's entrance. Checked in the running app, not in a unit test.
2. A number with a sign, a decimal point, a comma or a dollar sign (`+2.79`, `$1,500`, `5-2-1`) keeps its punctuation in place and only digits roll. Unit test.
3. Text that is not a number (`not set`) passes through untouched and escaped. Unit test.
4. Phone width: reels do not change the width or the line height of the headline or stats. Checked in the running app at 375 px.
5. Reduced motion: digits show their final value with no roll. Unit test on the CSS, checked in the running app.

---

### Task 1: Digit reels

**Files:**
- Create: `ui/motion.py`
- Test: `tests/test_motion.py`

**Interfaces:**
- Produces: `reel(text) -> str`. Returns HTML: `<span class="rollnum"><span class="rn-sr">TEXT</span><span class="rn-vis" aria-hidden="true">…</span></span>`, where each digit `d` of TEXT becomes `<span class="reel"><span style="transform:translateY(-{d}em)">0<br>1<br>…9<br></span></span>` and every other character is escaped and kept in place. A string with no digit returns the escaped text alone, with no wrapper.

- [ ] **Step 1: Write the failing tests** in `tests/test_motion.py` (same standalone `check()` style as `tests/test_desk.py`):
  - `reel("5-2")` contains exactly two `class="reel"`, contains `translateY(-5em)` and `translateY(-2em)`, and `<span class="rn-sr">5-2</span>`.
  - `reel("+2.79")`: three reels; the visible part, with tags stripped and the `0…9` strips removed, reads `+.` in order.
  - `reel("$1,500")`: four reels; `$` and `,` kept.
  - `reel("not set") == "not set"`; `reel("<b>") == "&lt;b&gt;"`.
  - `reel(0)` works on a non-string (one reel, `translateY(-0em)`).
  - `'aria-hidden="true"'` is on the `rn-vis` span.
- [ ] **Step 2: Run** `python tests/test_motion.py`. Expected: fails on import.
- [ ] **Step 3: Implement `reel`** in `ui/motion.py` using `html.escape`.
- [ ] **Step 4: Run** `python tests/test_motion.py`. Expected: all PASS.

### Task 2: The motion CSS

**Files:**
- Modify: `ui/tote.py` (the `/* ---------- motion ---------- */` block and its reduced-motion block)
- Test: `tests/test_motion.py`

**Interfaces:**
- Consumes: the class names from Task 1 (`rollnum`, `rn-sr`, `rn-vis`, `reel`).
- Produces: keyframes `toteRoll`, `toteDraw`, `toteStamp`, `toteSettle`, `toteLand`.

- [ ] **Step 1: Write the failing tests** against the string `ui.tote.TOTE_CSS`:
  - contains `@keyframes toteRoll`, `toteDraw`, `toteStamp`, `toteSettle`, `toteLand`.
  - contains `--ease-in-out:cubic-bezier(0.77, 0, 0.175, 1)`.
  - the text after `prefers-reduced-motion: reduce` names `.reel`, `.tk-px`, `.topbar-rule`, `.desk-stats`, `.rl-mark`.
  - does not contain `transition:all`, `scale(0)`, or `marquee`.
  - no rule animates `.bd-line` in: the string has no `.bd-line{ animation` and no `.bd-line{animation`.
- [ ] **Step 2: Run** `python tests/test_motion.py`. Expected: the new checks FAIL.
- [ ] **Step 3: Add the CSS.** Values:
  - `.rn-sr`: visually hidden (1px clip), still selectable is not needed; `.rn-vis` gets `user-select:none` and `.rn-sr` is what a screen reader reads.
  - `.reel`: `display:inline-block; height:1em; line-height:1; overflow:hidden; vertical-align:top`. `.reel > span`: `display:block; animation:toteRoll .7s var(--ease-in-out) both`. `@keyframes toteRoll{ from{ transform:translateY(0); } }`.
  - `.topbar-rule`: `transform-origin:left; animation:toteDraw .5s var(--ease-out) both`. `@keyframes toteDraw{ from{ transform:scaleX(0); } }`.
  - `.desk-stats > div`: `animation:toteSettle .26s var(--ease-out) both`, delays 0, .04s, .08s, .12s. `@keyframes toteSettle{ from{ opacity:0; transform:translateY(6px); } }`.
  - `.tickets > .ticket .tk-px`: `animation:toteStamp .22s var(--ease-out) .26s both`; `.tk-st`: same, delay `.36s`. `@keyframes toteStamp{ from{ opacity:0; transform:scale(1.18); } }`.
  - `.rl-mark`: `animation:toteLand .5s var(--ease-out) .15s both`. `@keyframes toteLand{ from{ opacity:0; transform:translateX(-24px); } }` (only if `.rl-mark` has no transform of its own; if it has, animate `translate` instead, as `.slipbar` does).
  - `.funnel .fn-bar i`: `transform-origin:left; animation:toteDraw .45s var(--ease-out) both`.
  - Reduced motion: `.reel > span, .topbar-rule, .funnel .fn-bar i{ animation:none; }` and `.desk-stats > div, .tickets > .ticket .tk-px, .tickets > .ticket .tk-st, .rl-mark{ animation-name:toteFade; animation-delay:0s; }`.
- [ ] **Step 4: Run** `python tests/test_motion.py`. Expected: all PASS.

### Task 3: Roll the Desk's numbers

**Files:**
- Modify: `ui/desk.py` (`render_desk`, the `desk-head` block)

**Interfaces:**
- Consumes: `ui.motion.reel`.

- [ ] **Step 1:** In the `desk-head` HTML, wrap the card count in the headline and the four `<dd>` values with `reel(...)`. These five call sites replace `esc`-free f-string values, so `reel` does the escaping. "not set" stays plain through `reel`.
- [ ] **Step 2: Run** `python run_tests.py --offline`. Expected: every file passes, total one file more than before (15).
- [ ] **Step 3: Check in the running app** (`?demo=1` for tickets): the headline and stats roll once on load; the count reads correctly; phone width 375 px has no sideways scroll; waiting through one live refresh does not replay the roll; with reduced motion on, numbers are simply there.
