"""Bets-versus-money splits, recent form, and how the handicapper uses them. No network."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apis import form, splits  # noqa: E402
from calc import filters as F  # noqa: E402
from calc import handicapper as H  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def row(sel, odds, handle, bets):
    return (f'<div class="tb-sodd"><div class="tb-slipline">{sel}</div><div><a href="#"> {odds} </a></div>'
            f'<div>{handle}% <div class="tb-progress"><div style="width: {handle}%"></div></div></div>'
            f'<div>{bets}% <div class="tb-progress"><div style="width: {bets}%"></div></div></div></div>')


def game(title, when, sections):
    body = "".join(f'<div class="mb-1"> {name} </div><div class="tb-sm">{"".join(rows)}</div>' for name, rows in sections)
    return (f'<div class="tb-se rounded-lg"><div class="tb-se-title"><h5><a href="#">{title}</a></h5><span>{when}</span></div>'
            f'<div class="tb-se-head"><div>Selection</div><div>Odds</div><div>Handle</div><div>Bets</div></div>'
            f'<div class="tb-market-wrap">{body}</div><div>Line movement</div><div>ML PHI 76ers -110 &rarr; -117</div></div>')


PAGE = "<html><body>" + game(
    "<img src='x'/> PHI 76ers @ <img src='y'/>ATL Hawks", "Fri 12/4 &middot; 7:10 PM ET",
    [("Moneyline", [row("ATL Hawks", "&minus;101", 2, 25), row("PHI 76ers", "&minus;117", 98, 75)]),
     ("Spread", [row("PHI 76ers -1.5", "&minus;114", 79, 75), row("ATL Hawks +1.5", "&minus;106", 21, 25)]),
     ("Total", [row("Over 227.5", "&minus;110", 4, 64), row("Under 227.5", "&minus;110", 96, 36)])],
) + game("Chelsea vs Liverpool", "Sat 12/5 &middot; 7:30 AM ET",
         [("Moneyline", [row("Chelsea", "+235", 12, 7), row("Liverpool", "+105", 88, 93)])]) + "</body></html>"


def test_splits():
    print("== splits page")
    games = splits.parse(PAGE)
    check("two games parsed", len(games) == 2, str(len(games)))
    g = games[0]
    check("'A @ B' is away at home", g["away"] == "PHI 76ers" and g["home"] == "ATL Hawks", f"{g['away']} @ {g['home']}")
    check("'A vs B' is home versus away", games[1]["home"] == "Chelsea" and games[1]["away"] == "Liverpool")
    check("three markets with two rows each", {k: len(v) for k, v in g["markets"].items()} == {"moneyline": 2, "spread": 2, "total": 2})
    check("odds with a unicode minus parse", g["markets"]["moneyline"][1]["odds"] == -117.0)
    check("line-movement text is not read as a row", all(len(v) == 2 for v in g["markets"].values()))
    under = splits.for_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "totals", "under", 227.5)
    check("under has 96% of the money on 36% of the bets: sharp", under and under["read"] == "sharp" and under["gap"] == 60, str(under))
    over = splits.for_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "totals", "over", 227.5)
    check("over has 64% of the bets and 4% of the money: public", over and over["read"] == "public", str(over))
    ml = splits.for_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "h2h", "away")
    check("moneyline row found from the full team name", ml and ml["handle"] == 98 and ml["read"] == "sharp", str(ml))
    sp = splits.for_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "spreads", "home", 1.5)
    check("spread row matched with its number stripped", sp and sp["selection"] == "ATL Hawks +1.5" and sp["read"] == "neutral", str(sp))
    check("a game that is not listed gives None", splits.for_pick(games, "Boston Celtics", "Miami Heat", "h2h", "home") is None)
    check("a market that is not listed gives None", splits.for_pick(games, "Chelsea", "Liverpool", "totals", "over", 2.5) is None)
    check("soccer names match without an abbreviation", splits.for_pick(games, "Chelsea", "Liverpool", "h2h", "away")["bets"] == 93)
    check("a changed page layout parses to nothing, not an error", splits.parse("<html>nothing here</html>") == [])
    check("an unknown sport fetches nothing", splits.fetch("curling") == [])


def test_form():
    print("== form")
    def g(d, home, away, hs, as_):
        return {"date": d, "home": home, "away": away, "hs": hs, "as": as_}
    games = [
        g("1", "Atlanta Hawks", "X", 110, 100), g("2", "Y", "Atlanta Hawks", 95, 105), g("3", "Atlanta Hawks", "Z", 100, 104),
        g("4", "Atlanta Hawks", "W", 108, 99), g("5", "V", "Atlanta Hawks", 101, 106),
        g("1", "Philadelphia 76ers", "X", 90, 101), g("2", "Y", "Philadelphia 76ers", 110, 96), g("3", "Philadelphia 76ers", "Z", 99, 108),
        g("4", "W", "Philadelphia 76ers", 104, 98), g("5", "Philadelphia 76ers", "V", 97, 95),
    ]
    a, p = form.team_form(games, "Atlanta Hawks"), form.team_form(games, "Philadelphia 76ers")
    check("Hawks 4-1 with the right sequence", (a["w"], a["l"], a["seq"]) == (4, 1, "WWLWW"), str(a))
    check("76ers 1-4", (p["w"], p["l"]) == (1, 4), str(p))
    check("average total is points for plus against", abs(a["total"] - (210 + 200 + 204 + 207 + 207) / 5) < 1e-9)
    check("a team with fewer than three games has no form", form.team_form(games, "X") is None)
    ml = form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "h2h", "home")
    check("the in-form home team: form supports", ml["verdict"] == "supports", ml["text"])
    check("the out-of-form away team: form contradicts",
          form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "h2h", "away")["verdict"] == "contradicts")
    over = form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "totals", "over", 227.5)
    check("recent totals near 203 against 227.5: over is contradicted, under supported",
          over["verdict"] == "contradicts"
          and form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "totals", "under", 227.5)["verdict"] == "supports", over["text"])
    check("a line close to the recent average is neutral",
          form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "totals", "over", 204.5)["verdict"] == "neutral")
    check("unknown teams give unknown, not a guess",
          form.check_pick(games, "Boston Celtics", "Miami Heat", "h2h", "home")["verdict"] == "unknown")
    check("spread: laying 9.5 on a +7 form gap is contradicted",
          form.check_pick(games, "Atlanta Hawks", "Philadelphia 76ers", "spreads", "home", -9.5)["verdict"] == "contradicts")


def test_every_page():
    print("== every page of the list")
    import tempfile
    ml = lambda t: [("Moneyline", [row(t, "-110", 60, 40)])]  # noqa: E731
    links = "".join(f'<a href="?tb_eg=1&#038;tb_page={i}">{i}</a>' for i in (1, 2, 3))
    pages = {i: game(f"A{i} @ B{i}", "Fri 1/2 · 7:30 PM ET", ml(f"B{i}")) + links for i in (1, 2, 3)}
    pages[2] += game("A1 @ B1", "Fri 1/2 · 7:30 PM ET", ml("B1"))      # moved down a page between two reads
    old, old_dir = splits._get, splits._CACHE_DIR
    splits._CACHE_DIR = tempfile.mkdtemp()
    try:
        splits._get = lambda league, window, n: pages[n]
        got = [g["home"] for g in splits.fetch("nhl")]
        check("games from all three pages, each once, in order", got == ["B1", "B2", "B3"], str(got))

        def broken(league, window, n):
            if n == 2:
                raise OSError("down")
            return pages[n]
        splits._get = broken
        got = [g["home"] for g in splits.fetch("nba")]
        check("a page that fails does not lose the others", got == ["B1", "B3"], str(got))
        check("and the app says the list is incomplete", "nba" in splits.status_line() and "page" in splits.status_line(), splits.status_line())
    finally:
        splits._get, splits._CACHE_DIR = old, old_dir
        splits.STATUS.clear()


def test_agent_uses_them():
    print("== handicapper with money and form")
    bet = F.from_edge({"event_id": "e", "market": "totals", "side_label": "Under 227.5", "fair_prob": 0.53, "price": -105,
                       "point": 227.5, "_sport": "nba"})   # 1.95, +1.8 pts
    sharp = {"handle": 96.0, "bets": 36.0, "gap": 60.0, "read": "sharp"}
    public = {"handle": 4.0, "bets": 64.0, "gap": -60.0, "read": "public"}
    supports = {"verdict": "supports", "text": "last 5 average 212 against 227.5"}
    none = H.assess(bet)
    check("with no form read a game pick is a pass, and the note says what is missing",
          not none["passes"] and "no recent form" in none["reasons"][0] and "no bets-versus-money data" in none["note"], none["note"])
    base = H.assess(bet, form=supports)
    check("form behind it and no splits: a play, and it says the splits are missing", base["passes"] and "no splits" in base["short"], base["short"])
    against = {"verdict": "contradicts", "text": "last 5 average 240 against 227.5"}
    best = H.assess(bet, splits=sharp, form=supports)
    check("sharp money on top of supporting form raises confidence by one",
          best["passes"] and best["confidence"] == base["confidence"] + 1, f"{base['confidence']} -> {best['confidence']}")
    check("and the stake goes up with it", best["units"] > base["units"], f"{base['units']} -> {best['units']}")
    check("the note carries the money and the form", "96% of the money on 36% of the bets" in best["note"] and "212" in best["note"])
    pub = H.assess(bet, splits=public, form=supports)
    check("the public side is a pass even with good form", not pub["passes"] and "public side" in pub["reasons"][0], pub["note"])
    bad = H.assess(bet, splits=None, form=against)
    check("form against is a pass", not bad["passes"] and bad["units"] == 0.0, bad["note"])
    mixed = H.assess(bet, splits=sharp, form=against)
    check("form against is a pass even with sharp money behind it", not mixed["passes"] and "other way" in mixed["reasons"][0], mixed["note"])
    neutral = H.assess(bet, splits={"handle": 52.0, "bets": 50.0, "gap": 2.0, "read": "neutral"}, form={"verdict": "neutral", "text": "x"})
    check("neutral form is a pass", not neutral["passes"] and "does not lean" in neutral["reasons"][0], neutral["note"])
    prop = H.assess(dict(bet, _edge={"is_prop": True}))
    check("a player prop has no form read and is not held to it", prop["passes"], prop["note"])
    check("confidence never leaves 1 to 5", all(1 <= x["confidence"] <= 5 for x in (base, best, pub, bad, mixed, neutral)))
    def ml(sport):
        return H.assess(F.from_edge({"event_id": "m", "market": "h2h", "picked_side_key": "home", "fair_prob": 0.53,
                                     "price": -108, "_sport": sport}))
    check("a baseball or hockey moneyline is his usual market: one step above a basketball one",
          ml("mlb")["confidence"] == ml("nhl")["confidence"] == ml("nba")["confidence"] + 1,
          f"mlb {ml('mlb')['confidence']} nhl {ml('nhl')['confidence']} nba {ml('nba')['confidence']}")


if __name__ == "__main__":
    test_splits()
    test_form()
    test_every_page()
    test_agent_uses_them()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
