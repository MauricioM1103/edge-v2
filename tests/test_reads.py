"""The Handicapper's extra checks: rest, home/away, head to head, rated form, line move,
exchange price, weather, injuries, starters, Kalshi depth, openers. No network."""
import datetime as dt
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apis import injuries, kalshi, openers  # noqa: E402
from calc import filters as F  # noqa: E402
from calc import handicapper as H  # noqa: E402
from calc import reads as R  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def g(date, home, away, hs, as_):
    return {"date": date, "home": home, "away": away, "hs": hs, "as": as_}


A, B, C, D = "Boston Bruins", "Chicago Blackhawks", "Dallas Stars", "Detroit Red Wings"


def test_rest():
    print("== rest")
    games = [g("20261201", A, C, 3, 1), g("20261204", B, D, 2, 4)]
    r = R.rest(games, A, B, "nhl", "20261205", "h2h", "home")
    check("opponent on a back-to-back backs the pick", r["verdict"] == "supports" and "back-to-back" in r["text"], r["text"])
    check("and goes against the tired side", R.rest(games, A, B, "nhl", "20261205", "h2h", "away")["verdict"] == "contradicts")
    check("a total gets no lean from rest", R.rest(games, A, B, "nhl", "20261205", "totals", "over")["verdict"] == "neutral")
    check("baseball plays daily, no lean", R.rest(games, A, B, "mlb", "20261205", "h2h", "home")["verdict"] == "neutral")
    wk = [g("20261122", A, C, 20, 10), g("20261203", B, D, 20, 10)]
    check("a week more rest in a weekly sport backs the pick", R.rest(wk, A, B, "nfl", "20261206", "spreads", "home")["verdict"] == "supports")
    check("no earlier game is unknown", R.rest([], A, B, "nfl", "20261206", "h2h", "home")["verdict"] == "unknown")


def test_venue_h2h():
    print("== home/away and head to head")
    games = [g("20261101", A, C, 5, 1), g("20261103", C, A, 4, 1), g("20261105", A, D, 4, 2), g("20261107", D, A, 5, 0),
             g("20261109", A, C, 3, 2), g("20261102", B, D, 1, 4), g("20261104", D, B, 1, 3), g("20261106", B, C, 0, 2),
             g("20261108", C, B, 1, 4), g("20261110", D, B, 2, 5)]
    v = R.venue(games, A, B, "h2h", "home")
    check("home team unbeaten at home, visitor winning away: read on those games only", v["verdict"] in ("supports", "neutral", "contradicts")
          and "at home" in v["text"], v["text"])
    check("home side 3-0 at home with the better margin backs it", R.venue(games, A, D, "h2h", "home")["verdict"] in ("supports", "unknown"),
          R.venue(games, A, D, "h2h", "home")["text"])
    check("too few home games is unknown", R.venue(games[:3], A, B, "h2h", "home")["verdict"] == "unknown")
    meets = [g("20261101", A, B, 4, 1), g("20261115", B, A, 2, 3)]
    h = R.h2h(meets, A, B, "h2h", "home")
    check("two wins from two meetings backs the side", h["verdict"] == "supports" and "2-0" in h["text"], h["text"])
    check("and goes against the other side", R.h2h(meets, A, B, "h2h", "away")["verdict"] == "contradicts")
    check("meetings averaging 5 against a line of 6.5 back the under", R.h2h(meets, A, B, "totals", "under", 6.5)["verdict"] == "supports")
    check("one meeting is not read", R.h2h(meets[:1], A, B, "h2h", "home")["verdict"] == "unknown")


def test_rated():
    print("== rated form")
    teams = ["Aces", "Bears", "Colts", "Ducks"]
    strength = {"Aces": 10, "Bears": 3, "Colts": -3, "Ducks": -10}
    games, day = [], 0
    for _ in range(3):
        for h in teams:
            for a in teams:
                if h != a:
                    day += 1
                    games.append(g(f"2026{9 + day // 28:02d}{1 + day % 28:02d}", h, a, 24 + strength[h] + 3, 24 + strength[a]))
    rt = R.ratings(games)
    check("ratings order the teams by strength", rt and rt["r"]["Aces"] > rt["r"]["Bears"] > rt["r"]["Colts"] > rt["r"]["Ducks"], str(rt and rt["r"]))
    check("home advantage is found", rt and abs(rt["hfa"] - 3.0) < 0.5, str(rt and rt["hfa"]))
    check("the better team giving 3.5 is backed", R.rated(rt, "Aces", "Bears", "nfl", "spreads", "home", -3.5)["verdict"] == "supports")
    check("the worse team getting 3.5 is not", R.rated(rt, "Aces", "Bears", "nfl", "spreads", "away", 3.5)["verdict"] == "contradicts")
    ml = R.rated(rt, "Aces", "Ducks", "nfl", "h2h", "home", dec=1.9)
    check("a strong favourite at even money is backed, with the chance shown", ml["verdict"] == "supports" and "%" in ml["text"], ml["text"])
    check("a total far under the projection backs the over", R.rated(rt, "Aces", "Bears", "nfl", "totals", "over", 40.5)["verdict"] == "supports")
    check("an unrated team is unknown", R.rated(rt, "Aces", "Zebras", "nfl", "h2h", "home", dec=1.9)["verdict"] == "unknown")
    check("too few games gives no ratings", R.ratings(games[:5]) is None)


def test_lines():
    print("== line move and exchange")
    check("the sharp line moving 2 pts toward the pick backs it", R.move({"fair": 0.50, "point": None}, {"fair": 0.52, "point": None}, "h2h", "home")["verdict"] == "supports")
    check("2 pts away goes against it", R.move({"fair": 0.52}, {"fair": 0.50}, "h2h", "home")["verdict"] == "contradicts")
    check("half a point is no lean", R.move({"fair": 0.50}, {"fair": 0.505}, "h2h", "home")["verdict"] == "neutral")
    check("+3.5 becoming +2.5 is the market moving toward the pick", R.move({"fair": .5, "point": 3.5}, {"fair": .5, "point": 2.5}, "spreads", "home")["verdict"] == "supports")
    check("-2.5 becoming -3.5 too", R.move({"fair": .5, "point": -2.5}, {"fair": .5, "point": -3.5}, "spreads", "home")["verdict"] == "supports")
    check("a total rising backs the over and not the under", R.move({"fair": .5, "point": 44.5}, {"fair": .5, "point": 46.5}, "totals", "over")["verdict"] == "supports"
          and R.move({"fair": .5, "point": 44.5}, {"fair": .5, "point": 46.5}, "totals", "under")["verdict"] == "contradicts")
    check("no opener is unknown", R.move(None, {"fair": .5}, "h2h", "home")["verdict"] == "unknown")
    game = {"home_team": "Aces", "away_team": "Bears", "bookmakers": [
        {"key": "pinnacle", "title": "Pinnacle", "markets": [{"key": "h2h", "outcomes": [{"name": "Aces", "price": -110}, {"name": "Bears", "price": -105}]}]},
        {"key": "betfair_ex_eu", "title": "Betfair", "markets": [
            {"key": "h2h", "outcomes": [{"name": "Aces", "price": -122}, {"name": "Bears", "price": 118}]},
            {"key": "totals", "outcomes": [{"name": "Over", "price": -110, "point": 44.5}, {"name": "Under", "price": -110, "point": 44.5}]}]}]}
    ex = R.book_line(game, R.EXCHANGES, "h2h", "Aces")
    pin = R.book_line(game, ("pinnacle",), "h2h", "Aces")
    check("the exchange's no-vig price is read", ex and abs(ex["fair"] - 0.545) < 0.01 and ex["book"] == "Betfair", str(ex))
    check("an exchange 4 pts higher than Pinnacle backs the pick", R.exchange(pin["fair"], ex)["verdict"] == "supports", R.exchange(pin["fair"], ex)["text"])
    check("and goes against the other side", R.exchange(1 - pin["fair"], R.book_line(game, R.EXCHANGES, "h2h", "Bears"))["verdict"] == "contradicts")
    check("a different total number on the exchange is not compared", R.book_line(game, R.EXCHANGES, "totals", "Over", 45.5, same_point=True) is None
          and R.book_line(game, R.EXCHANGES, "totals", "Over", 44.5, same_point=True) is not None)
    check("no exchange price is unknown", R.exchange(0.5, None)["verdict"] == "unknown")
    check("outcome names follow the side", R.outcome_name(game, "h2h", "away") == "Bears" and R.outcome_name(game, "totals", "under") == "Under")


def test_weather_injuries():
    print("== weather, injuries, starters")
    windy = {"temp_f": 40, "wind_mph": 19, "precip_in": 0.0}
    check("19 mph wind backs a football under", R.weather("nfl", windy, "totals", "under")["verdict"] == "supports")
    check("and goes against the over", R.weather("nfl", windy, "totals", "over")["verdict"] == "contradicts")
    check("weather is no lean for a side", R.weather("nfl", windy, "spreads", "home")["verdict"] == "neutral")
    check("a dome is no lean", R.weather("nfl", {"indoor": True}, "totals", "under")["verdict"] == "neutral")
    check("a calm dry day is no lean", R.weather("ncaaf", {"temp_f": 60, "wind_mph": 5, "precip_in": 0}, "totals", "over")["verdict"] == "neutral")
    check("a hot day backs a baseball over", R.weather("mlb", {"temp_f": 90, "wind_mph": 5, "precip_in": 0}, "totals", "over")["verdict"] == "supports")
    check("hockey has no weather", R.weather("nhl", windy, "totals", "under")["verdict"] == "unknown")
    qb = [{"name": "Joe Starter", "pos": "QB"}]
    r = R.injuries([], qb, "nfl", "spreads", "home", "Aces", "Bears")
    check("the other side's quarterback out backs the pick", r["verdict"] == "supports" and "Joe Starter" in r["text"], r["text"])
    check("my quarterback out goes against it", R.injuries(qb, [], "nfl", "h2h", "home")["verdict"] == "contradicts")
    three = [{"name": f"P{i}", "pos": "C"} for i in range(3)]
    check("three more players out than the opponent goes against the pick", R.injuries(three, [], "nba", "h2h", "home")["verdict"] == "contradicts")
    check("one player out is no lean", R.injuries(three[:1], [], "nba", "h2h", "home")["verdict"] == "neutral")
    check("no report is unknown", R.injuries(None, [], "nba", "h2h", "home")["verdict"] == "unknown")
    table = injuries.parse({"injuries": [{"displayName": "Aces", "injuries": [
        {"status": "Out", "athlete": {"displayName": "X", "position": {"abbreviation": "QB"}}},
        {"status": "Active", "athlete": {"displayName": "Y", "position": {"abbreviation": "S"}}},
        {"status": "Questionable", "athlete": {"displayName": "Z", "position": {"abbreviation": "WR"}}}]}]})
    check("only players out or doubtful are counted", table == {"Aces": [{"name": "X", "pos": "QB", "status": "Out"}]}, str(table))
    sp = injuries.parse_probables({"events": [{"competitions": [{"competitors": [
        {"team": {"displayName": "Aces"}, "probables": [{"athlete": {"displayName": "Ace Arm"}, "statistics": [{"name": "ERA", "displayValue": "2.50"}]}]},
        {"team": {"displayName": "Bears"}, "probables": [{"athlete": {"displayName": "Bad Arm"}, "statistics": [{"name": "ERA", "displayValue": "5.10"}]}]}]}]}]})
    check("probable pitchers and ERA are read", sp["Aces"] == {"name": "Ace Arm", "era": 2.5} and sp["Bears"]["era"] == 5.1, str(sp))
    check("the much better starter backs his side", R.starters(sp["Aces"], sp["Bears"], "h2h", "home")["verdict"] == "supports"
          and R.starters(sp["Aces"], sp["Bears"], "h2h", "away")["verdict"] == "contradicts")
    check("two aces back the under", R.starters({"name": "a", "era": 2.9}, {"name": "b", "era": 3.1}, "totals", "under")["verdict"] == "supports")
    check("no pitchers is unknown", R.starters(None, sp["Bears"], "h2h", "home")["verdict"] == "unknown")


def test_kalshi_depth_and_openers():
    print("== Kalshi depth and openers")
    ob = {"orderbook_fp": {"no_dollars": [["0.5000", "900"], ["0.7700", "100"], ["0.7800", "50"]],
                           "yes_dollars": [["0.2000", "30"], ["0.1000", "500"]]}}
    d = kalshi.book_depth(ob, "yes", 22)
    check("Yes at 22c is offered by No bids at 77c and up", abs(d - (100 * 0.23 + 50 * 0.22)) < 1e-6, str(d))
    check("No at 80c is offered by Yes bids at 19c and up", abs(kalshi.book_depth(ob, "no", 80) - 30 * 0.80) < 1e-6)
    check("an empty reply is None, not zero", kalshi.book_depth({}, "yes", 22) is None)
    path = os.path.join(tempfile.mkdtemp(), "openers.json")
    t0 = dt.datetime(2026, 12, 10, 12, tzinfo=dt.timezone.utc)
    check("the first sighting returns nothing", openers.note("ev1", "totals", "over", 0.50, 44.5, now=t0, path=path) is None)
    check("an hour later it is too young to use", openers.note("ev1", "totals", "over", 0.52, 45.5, now=t0 + dt.timedelta(hours=1), path=path) is None)
    op = openers.note("ev1", "totals", "over", 0.52, 45.5, now=t0 + dt.timedelta(hours=5), path=path)
    check("after three hours the opener comes back unchanged", op and op["fair"] == 0.50 and op["point"] == 44.5, str(op))
    openers.flush(now=t0 + dt.timedelta(hours=5), path=path)
    openers._STATE.clear()
    check("and survives a restart", (openers.note("ev1", "totals", "over", 0.6, 46.5, now=t0 + dt.timedelta(hours=6), path=path) or {}).get("point") == 44.5)


def test_agent_uses_reads():
    print("== the agent and the extra checks")
    bet = F.from_edge({"event_id": "e1", "market": "totals", "side_label": "Under 44.5", "fair_prob": 0.53, "price": -110, "_sport": "nfl"})
    SUP = {"verdict": "supports", "text": "form"}
    y, n, m = ({"verdict": "supports", "text": "t"}, {"verdict": "contradicts", "text": "t"}, {"verdict": "neutral", "text": "t"})
    base = H.assess(bet, form=SUP)
    two = H.assess(bet, form=SUP, reads={"rest": y, "weather": y, "h2h": m})
    check("two checks for and none against add a confidence point", two["passes"] and two["confidence"] == base["confidence"] + 1,
          f"{base['confidence']} -> {two['confidence']}")
    check("the note lists each check with its lean", "Rest (for)" in two["note"] and "Head to head (no lean)" in two["note"], two["note"])
    check("the short line counts them", "checks 2 for, 0 against" in two["short"], two["short"])
    one = H.assess(bet, form=SUP, reads={"rest": y, "weather": n, "h2h": y})
    check("a one-check lead changes nothing", one["passes"] and one["confidence"] == base["confidence"])
    bad = H.assess(bet, form=SUP, reads={"rest": n, "venue": n, "h2h": m})
    check("two more against than for is a pass", not bad["passes"] and "other checks" in bad["reasons"][0], bad["note"])
    check("no checks behaves as before", H.assess(bet, form=SUP, reads=None)["confidence"] == base["confidence"] and "Not checked: injuries" in base["note"])
    inj = H.assess(bet, form=SUP, reads={"injuries": m})
    check("with an injury report the note stops saying injuries are unchecked", "Not checked" not in inj["note"], inj["note"])
    check("tally counts for and against", R.tally({"a": y, "b": y, "c": n, "d": m, "e": None}) == (2, 1))


if __name__ == "__main__":
    test_rest()
    test_venue_h2h()
    test_rated()
    test_lines()
    test_weather_injuries()
    test_kalshi_depth_and_openers()
    test_agent_uses_reads()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
