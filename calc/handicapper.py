"""Handicapper agent, modelled on how the "Blacksmith Bets" capper works.

What the channel shows about his method (read from his own breakdown posts,
summarised here, not copied):

  * Price band. Almost every play is priced about 1.60 to 2.05. When a side
    he likes is shorter than that he pairs it with a second leg or a
    derivative market to get into the band; longshots are rare and staked
    at a quarter unit.
  * Follow the professional money. For each game he compares the share of
    BETS on a side with the share of MONEY on it. More money than bets means
    larger, sharper bettors; a side with most of the bets but a line that
    will not move is a "trap". He also asks which result the bookmaker
    needs.
  * Then check the read against form: last five or ten games, head to head,
    home and away splits, and who is injured or missing.
  * Name the risk before the conclusion, and pass when the form contradicts
    the market read.
  * Stake by confidence, roughly 0.6 to 2 units, and expect about 5% return
    over hundreds of bets, not a quick multiple of the bankroll.

How this app reproduces it:

  * Bets versus money comes from DraftKings' public splits page
    (apis/splits.py): a side with at least 10 points more of the money than
    of the bets is read as professional money; a side with 60%+ of the bets
    and the money lagging is the public side and is passed.
  * Form comes from ESPN final scores (apis/form.py): last five games for
    both teams, read against the pick. Recent form has to back the pick:
    form that is neutral, unknown or against it is a pass. (In the
    walk-forward test, tools/walkforward_agent.py, picks that form backed
    were the only group ahead in both years tested, and picks it
    contradicted were the worst.) Player props have no form read and are
    exempt.
  * Pinnacle's no-vig line stays as the price check. A game pick that form
    backs may be priced up to MAX_PRICE_GAP_PP (1.5) points worse than the
    sharp fair value; a player prop must still be at least as good as it.
    Why not "at least as good" for everything: over two three-month windows
    (Sep to Dec 2025 and 2026) that rule found 11 bets, too few to use. At
    1.5 points the same windows gave 408 bets, 224-183, +2.2% flat, with a
    likely range of -7% to +11%, so it is a way to get a testable number
    of bets, not a shown edge. Form is read before the one-per-game and
    eight-a-day limits, so a game's form-backed bet is not lost to a
    better-priced one that form does not back.
  * More checks (calc/reads.py): rest days, home and away form, earlier
    meetings, form adjusted for opponents, which way the sharp line has
    moved, a second sharp price from an exchange, weather for outdoor
    totals, and on the live Board the injury report and MLB probable
    pitchers. Each says "for", "against" or nothing. A pick is passed when
    the ones against outnumber the ones for by CHECKS_AGAINST (2) or more,
    and gains a confidence point when the ones for lead by CHECKS_FOR (2)
    or more. Injuries are counted crudely (a quarterback out, or three more
    players out than the opponent), not weighed by who the player is.

When splits or form are missing for a game the agent says so and decides on
what it has. This is a disciplined shortlist in his style, not a copy of his
edge. It is unproven; see tools/backtest_filters.py and
tools/walkforward_v1.py for how the rule has done on the data available.
"""
from __future__ import annotations

from typing import List, Optional

from calc import reads as _reads

PRICE_MIN = 1.60
PRICE_MAX = 2.05
MIN_FAIR = 0.46
#: Markets he reaches for most: totals, both-teams-to-score, draw-no-bet,
#: spreads and player props, more than bare moneylines.
DERIVATIVE_MARKETS = ("totals", "spreads", "btts", "draw_no_bet")
#: Sports where his posted winners are mostly plain moneylines. From 1,095
#: "Syndicate Winner" posts, June to December 2026, after dropping what a
#: Texas bettor is not offered (horse racing, rugby league, Asian baseball,
#: CFL: 39% of the list): MLB 95 of 137 were moneylines, NHL 19 of 25,
#: tennis 9 of 17. A moneyline there is his usual market, not a thin one.
#: That list is winners only, so it shows what he bets, not what wins.
MONEYLINE_SPORTS = ("mlb", "nhl", "tennis", "atp", "wta")
#: Confidence (1-5) -> units. His plays run about 0.6u to 2u; this ladder
#: stays inside that and below the app's per-bet cap.
UNITS = {1: 0.5, 2: 0.75, 3: 1.0, 4: 1.25, 5: 1.5}

#: Game picks need recent form on their side. See the module docstring.
REQUIRE_FORM = True
#: How many points worse than the sharp fair value a form-backed game pick
#: may be priced. Player props get no allowance. See the module docstring.
MAX_PRICE_GAP_PP = 1.5

#: The extra checks (calc/reads.py): pass when this many more go against the
#: pick than for it; add a confidence point when this many more are for it.
CHECKS_AGAINST = 2
CHECKS_FOR = 2

#: The same rule as a filter spec (see calc/filters.py). On its own the spec
#: knows nothing about form: use assess() on each bet, then cap().
SPEC = {
    "min_dec": PRICE_MIN, "max_dec": PRICE_MAX, "min_fair": MIN_FAIR, "min_edge_pp": -MAX_PRICE_GAP_PP,
    "one_per_game": True, "max_per_day": 8, "rank_by": "edge_pp",
}


def assess(bet: dict, splits: Optional[dict] = None, form: Optional[dict] = None, reads: Optional[dict] = None) -> dict:
    """Run one bet through the checklist.

    `bet` is the dict calc.filters.from_edge produces. `splits` is what
    apis.splits.for_pick returns (or None), `form` what apis.form.check_pick
    returns (or None), `reads` the extra checks from calc.reads by name
    (or None). Returns {passes, confidence, units, reasons, note,
    short}. `reasons` lists what failed.
    """
    dec = float(bet.get("dec") or 0.0)
    fair = float(bet.get("fair") or 0.0)
    edge = float(bet.get("edge_pp") or 0.0)
    market = (bet.get("market") or "").lower()
    is_prop = bool((bet.get("_edge") or {}).get("is_prop"))
    reasons: List[str] = []
    if dec < PRICE_MIN:
        reasons.append(f"price {dec:.2f} is shorter than {PRICE_MIN:.2f}")
    elif dec > PRICE_MAX:
        reasons.append(f"price {dec:.2f} is longer than {PRICE_MAX:.2f}")
    if fair < MIN_FAIR:
        reasons.append(f"sharp line gives it only {fair * 100:.0f}%")
    gap = 0.0 if is_prop else MAX_PRICE_GAP_PP
    if edge < -gap - 1e-9:
        reasons.append("the price is worse than the sharp line makes it" if is_prop or edge >= 0 or not gap else
                       f"the price is {-edge:.1f} pts worse than the sharp line, more than the {gap:g} allowed")
    read = (splits or {}).get("read")
    verdict = (form or {}).get("verdict")
    if read == "public":
        reasons.append(f"public side: {splits['bets']:.0f}% of bets but {splits['handle']:.0f}% of the money")
    if not is_prop and REQUIRE_FORM and verdict != "supports":
        reasons.append({"contradicts": "recent form points the other way",
                        "neutral": "recent form does not lean either way"}.get(verdict, "no recent form to back it"))
    n_for, n_against = _reads.tally(reads)
    if not is_prop and n_against - n_for >= CHECKS_AGAINST:
        reasons.append(f"{n_against} of the other checks go against it and {n_for} for")
    passes = not reasons
    conf = 1
    if n_for - n_against >= CHECKS_FOR:
        conf += 1
    if edge >= 1.0:
        conf += 1
    if read == "sharp":
        conf += 1
    if verdict == "supports":
        conf += 1
    usual = market in DERIVATIVE_MARKETS or (
        market.startswith("h2h") and (bet.get("sport") or "").lower().startswith(MONEYLINE_SPORTS))
    if fair >= 0.55 or is_prop or usual:
        conf += 1
    if verdict == "contradicts":
        conf -= 1
    conf = max(1, min(5, conf))
    units = UNITS[conf] if passes else 0.0
    if splits:
        money = (f"Money: {splits['handle']:.0f}% of the money on {splits['bets']:.0f}% of the bets"
                 + {"sharp": " (professional money)", "public": " (public side)"}.get(read, "") + ".")
        tag = {"sharp": "sharp money", "public": "public side"}.get(read, "money neutral")
    else:
        money, tag = "Money: no bets-versus-money data for this market.", "no splits"
    if form and verdict in ("supports", "contradicts", "neutral"):
        form_txt = f"Form {verdict}: {form.get('text')}."
        ftag = {"supports": "form backs it", "contradicts": "form against", "neutral": "form neutral"}[verdict]
    else:
        form_txt, ftag = "Form: " + ((form or {}).get("text") or "not available") + ".", "no form read"
    extra = " ".join(_reads.lines(reads))
    extra = (extra + " ") if extra else ""
    if "injuries" not in (reads or {}) or (reads["injuries"] or {}).get("verdict") == "unknown":
        extra += "Not checked: injuries. "
    checks = f" · checks {n_for} for, {n_against} against" if (n_for or n_against) else ""
    if passes:
        note = (f"Price: the sharp line makes this {fair * 100:.0f}% and the best price implies {100.0 / dec:.0f}% "
                f"({edge:+.1f} pts), at {dec:.2f}. {money} {form_txt} {extra}"
                f"Confidence {conf}/5, {units:g}u.")
        short = f"Handicapper {conf}/5 · {tag} · {ftag}{checks} · {units:g}u"
    else:
        note = "Pass: " + "; ".join(reasons) + f". {money} {form_txt} {extra}".rstrip()
        short = "Pass: " + reasons[0]
    # The same checklist as a trail the Desk can draw: one entry per step, in
    # the order the agent applies them. state is pass / fail / skip (skip =
    # nothing to read, or a step that does not apply to this kind of bet).
    implied = (100.0 / dec) if dec > 0 else 0.0
    steps = [
        {"key": "price", "label": "Price band",
         "state": "pass" if PRICE_MIN <= dec <= PRICE_MAX else "fail",
         "detail": f"{dec:.2f} (wants {PRICE_MIN:.2f} to {PRICE_MAX:.2f})"},
        {"key": "sharp", "label": "Sharp line",
         "state": "pass" if fair >= MIN_FAIR else "fail",
         "detail": f"{fair * 100:.0f}% to win (wants {MIN_FAIR * 100:.0f}% or more)"},
        {"key": "gap", "label": "Price vs sharp",
         "state": "pass" if edge >= -gap - 1e-9 else "fail",
         "detail": f"{round(edge, 1) + 0.0:+.1f} pts (price implies {implied:.0f}%, sharp says {fair * 100:.0f}%)"},
        {"key": "money", "label": "Money",
         "state": {"sharp": "pass", "public": "fail"}.get(read, "skip"),
         "detail": (f"{splits['handle']:.0f}% of money on {splits['bets']:.0f}% of bets" if splits
                    else "no bets-versus-money data")},
        {"key": "form", "label": "Recent form",
         "state": "skip" if is_prop else ("pass" if verdict == "supports" else "fail"),
         "detail": "not used for player props" if is_prop else ((form or {}).get("text") or "no recent form to read")},
        {"key": "checks", "label": "Other checks",
         "state": ("skip" if is_prop or not (n_for or n_against) else
                   "fail" if n_against - n_for >= CHECKS_AGAINST else
                   "pass" if n_for > n_against else "skip"),
         "detail": (f"{n_for} for, {n_against} against" if (n_for or n_against) else
                    "not run" if not reads else "none lean either way")},
    ]
    stopped = next((s["key"] for s in steps if s["state"] == "fail"), None)
    return {"passes": passes, "confidence": conf, "units": units, "reasons": reasons, "note": note, "short": short,
            "steps": steps, "stopped_at": stopped, "checks_for": n_for, "checks_against": n_against,
            "reads": {k: (v or {}).get("verdict") for k, v in (reads or {}).items()},
            "read_lines": {k: (v or {}).get("text") for k, v in (reads or {}).items()},
            "form": verdict, "money": read}


def cap(bets: List[dict]) -> List[dict]:
    """One play per game and eight a day, best price against the sharp line
    first. Give it only bets that assess() passed."""
    from calc import filters
    return filters.apply_strategy(SPEC, bets)


def stake_dollars(units: float, unit_dollars: float, cap_dollars: Optional[float] = None) -> float:
    s = max(0.0, float(units) * float(unit_dollars))
    return min(s, cap_dollars) if cap_dollars is not None else s
