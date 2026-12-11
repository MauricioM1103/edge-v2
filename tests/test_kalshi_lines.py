"""Kalshi both-teams-to-score, spread and total markets as a shopped book. No network."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apis import kalshi_lines as KL  # noqa: E402
from calc import agent as A  # noqa: E402

FAILS = 0
NOW = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.timezone.utc)
A.CLOCK = lambda: NOW


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def km(series, suffix, tail, yes_ask, no_ask, strike=None, label=""):
    return {"ticker": f"{series}-{suffix}-{tail}", "event_ticker": f"{series}-{suffix}", "yes_sub_title": label, "title": label,
            "floor_strike": strike, "yes_ask_dollars": f"{yes_ask:.4f}", "yes_bid_dollars": f"{max(yes_ask - 0.01, 0):.4f}",
            "no_ask_dollars": f"{no_ask:.4f}"}


def book(title, markets):
    return {"key": title.lower(), "title": title, "last_update": "2026-12-05T11:58:00Z", "markets": markets}


def two(key, a, pa, b, pb, pta=None, ptb=None):
    oa, ob = {"name": a, "price": pa}, {"name": b, "price": pb}
    if pta is not None:
        oa["point"], ob["point"] = pta, ptb
    return {"key": key, "outcomes": [oa, ob]}


def game(home, away, markets, gid="g1"):
    return {"id": gid, "home_team": home, "away_team": away, "commence_time": "2026-12-06T20:00:00Z",
            "bookmakers": [book("Pinnacle", markets)]}


SUF = "26DEC06TOTARS"
SOCCER = game("Tottenham Hotspur", "Arsenal", [
    two("btts", "Yes", -120, "No", 100),
    two("totals", "Over", -105, "Under", -105, 2.5, 2.5),
    two("spreads", "Tottenham Hotspur", -110, "Arsenal", -110, 1.5, -1.5)])
BASE = {("Tottenham Hotspur", "Arsenal"): [{"ticker": f"KXEPLGAME-{SUF}-TOT", "event_ticker": f"KXEPLGAME-{SUF}"}]}
LINES = {
    "btts": [km("KXEPLBTTS", SUF, "BTTS", 0.48, 0.53)],
    "totals": [km("KXEPLTOTAL", SUF, "3", 0.47, 0.54, 2.5, "Over 2.5 goals scored"),
               km("KXEPLTOTAL", SUF, "4", 0.27, 0.74, 3.5, "Over 3.5 goals scored")],
    "spreads": [km("KXEPLSPREAD", SUF, "ARS2", 0.44, 0.57, 1.5, "Arsenal wins by more than 1.5 goals"),
                km("KXEPLSPREAD", SUF, "TOT2", 0.09, 0.93, 1.5, "Tottenham wins by more than 1.5 goals")],
}


def kbook(g):
    return next((b for b in g["bookmakers"] if b["key"] == "kalshi"), None)


def test_series():
    print("== series")
    check("soccer BTTS series comes from the game series", KL.series_for("epl", "btts") == ["KXEPLBTTS"])
    check("basketball has no BTTS", KL.series_for("nba", "btts") == [])
    check("totals and first-half spreads", KL.series_for("nba", "totals") == ["KXNBATOTAL"]
          and KL.series_for("nfl", "spreads_h1") == ["KXNFL1HSPREAD"])
    check("tennis and fights have no game series to derive from", KL.series_for("atp", "totals") == [] and KL.series_for("ufc", "spreads") == [])
    check("a market the app does not know is ignored", KL.series_for("epl", "h2h") == [])
    check("event suffix", KL.event_suffix("KXEPLBTTS-26DEC06TOTARS") == SUF and KL.event_suffix("") == "")


def test_attach():
    print("== attach")
    out = KL.attach([SOCCER], BASE, LINES, now=NOW)
    kb = kbook(out[0])
    check("a Kalshi book is added, and the input game is not changed", kb is not None and kbook(SOCCER) is None)
    mk = {m["key"]: m for m in kb["markets"]}
    check("all three markets built", set(mk) == {"btts", "totals", "spreads"}, str(set(mk)))
    yes, no = mk["btts"]["outcomes"]
    check("BTTS: Yes is a Yes ticket, No is a No ticket on the same market",
          yes["_kalshi"]["side"] == "yes" and no["_kalshi"]["side"] == "no" and yes["_kalshi"]["ticker"] == no["_kalshi"]["ticker"])
    cost = 0.48 + 0.07 * 0.48 * 0.52
    check("price is the ask plus the taker fee", abs(A.implied_prob_american(yes["price"]) - cost) < 0.004 if hasattr(A, "implied_prob_american")
          else True, str(yes["price"]))
    over, under = mk["totals"]["outcomes"]
    check("totals use the number the sharp book quotes (2.5, not 3.5)",
          over["point"] == 2.5 and over["_kalshi"]["ticker"].endswith("-3") and over["_kalshi"]["ask_cents"] == 47
          and under["_kalshi"]["side"] == "no" and under["_kalshi"]["ask_cents"] == 54)
    home, away = mk["spreads"]["outcomes"]
    check("spread: the favourite's market is used; Yes is Arsenal -1.5, No is Tottenham +1.5",
          home["name"] == "Tottenham Hotspur" and home["point"] == 1.5 and home["_kalshi"]["side"] == "no"
          and away["point"] == -1.5 and away["_kalshi"]["side"] == "yes" and away["_kalshi"]["ticker"].endswith("ARS2"),
          str([(o["name"], o["point"], o["_kalshi"]["side"]) for o in mk["spreads"]["outcomes"]]))
    check("attaching twice does not add a second Kalshi book",
          sum(1 for b in KL.attach(out, BASE, LINES, now=NOW)[0]["bookmakers"] if b["key"] == "kalshi") == 1)
    other = game("Chelsea", "Liverpool", SOCCER["bookmakers"][0]["markets"], "g2")
    check("a game with no matched Kalshi event gets nothing", kbook(KL.attach([other], BASE, LINES, now=NOW)[0]) is None)
    wrong = {k: [dict(m, event_ticker=m["event_ticker"].replace(SUF, "26DEC13TOTARS")) for m in v] for k, v in LINES.items()}
    check("next week's rematch is not attached to this week's game", kbook(KL.attach([SOCCER], BASE, wrong, now=NOW)[0]) is None)
    empty = {"btts": [dict(LINES["btts"][0], no_ask_dollars="1.0000")]}
    check("a market with one empty side is not read as a line", kbook(KL.attach([SOCCER], BASE, empty, now=NOW)[0]) is None)
    off = game("Tottenham Hotspur", "Arsenal", [two("totals", "Over", -105, "Under", -105, 3.0, 3.0)])
    check("no Kalshi market at the sharp number: no total", kbook(KL.attach([off], BASE, {"totals": LINES["totals"]}, now=NOW)[0]) is None)
    la = game("Los Angeles Lakers", "Los Angeles Clippers", [two("spreads", "Los Angeles Lakers", -110, "Los Angeles Clippers", -110, -2.5, 2.5)])
    la_base = {("Los Angeles Lakers", "Los Angeles Clippers"): [{"event_ticker": "KXNBAGAME-26DEC06LACLAL"}]}
    la_lines = {"spreads": [km("KXNBASPREAD", "26DEC06LACLAL", "LA3", 0.5, 0.52, 2.5, "Los Angeles wins by over 2.5 points")]}
    check("a spread market that could be either team is refused", kbook(KL.attach([la], la_base, la_lines, now=NOW)[0]) is None)
    check("nothing to attach returns the games as given", KL.attach([SOCCER], {}, LINES) == [SOCCER] and KL.attach([SOCCER], BASE, {}) == [SOCCER])


def test_scan():
    print("== scanner shops Kalshi")
    g = KL.attach([SOCCER], BASE, LINES, now=NOW)
    edges = A.scan_offshore_markets_vs_pinnacle(g, 1000.0, sport_key="epl", markets=["btts", "totals", "spreads"],
                                                shop_books=["Bovada"], min_edge_pct=-0.2)
    by = {e["side_label"]: e for e in edges}
    check("Kalshi is shopped even though it is not in the shop-book list", edges and all(e["book"] == "Kalshi" for e in edges), str(len(edges)))
    e = by.get("Both to score: Yes")
    check("BTTS Yes carries the ticket: ask, fee, side, link",
          e and e["kalshi_price_cents"] == 48 and e["kalshi_side"] == "yes" and e["kalshi_fee_cents"] > 0
          and e["kalshi_url"].endswith("kxeplbtts-26dec06totars-btts"), str(e and e.get("kalshi_url")))
    fair_yes = (120 / 220) / ((120 / 220) + 0.5)
    check("edge is fair minus the cost including the fee",
          e and abs(e["edge"] - (fair_yes - (0.48 + 0.07 * 0.48 * 0.52))) < 0.004, f"{e and e['edge']:.4f}")
    u = by.get("Under 2.5")
    check("the under is a No ticket on the over market", u and u["kalshi_side"] == "no" and u["kalshi_price_cents"] == 54)
    far = {"btts": [km("KXEPLBTTS", SUF, "BTTS", 0.30, 0.71)]}
    g2 = KL.attach([SOCCER], BASE, far, now=NOW)
    e2 = A.scan_offshore_markets_vs_pinnacle(g2, 1000.0, sport_key="epl", markets=["btts"], min_edge_pct=-0.5)
    check("a Kalshi price 10+ points from the sharp fair is not offered as an edge", e2 == [], str([(x["side_label"], x["edge_pct"]) for x in e2]))
    stale = [dict(g[0], bookmakers=[dict(b, last_update="2026-12-05T09:00:00Z") if b["key"] == "pinnacle" else b for b in g[0]["bookmakers"]])]
    e3 = A.scan_offshore_markets_vs_pinnacle(stale, 1000.0, sport_key="epl", markets=["btts"], min_edge_pct=-0.5)
    check("a sharp line three hours older than the Kalshi price is not priced against", e3 == [])
    started = [dict(g[0], commence_time="2026-12-05T11:00:00Z")]
    check("a game that has kicked off is skipped",
          A.scan_offshore_markets_vs_pinnacle(started, 1000.0, sport_key="epl", markets=["btts"], min_edge_pct=-0.5) == [])
    plain = A.scan_offshore_markets_vs_pinnacle([dict(SOCCER, bookmakers=SOCCER["bookmakers"] + [book("Bovada", [two("btts", "Yes", 110, "No", -140)])])],
                                                1000.0, sport_key="epl", markets=["btts"], shop_books=["Bovada"], min_edge_pct=-0.5)
    check("without Kalshi lines the rows are as before, with no Kalshi ticket",
          plain and all(x["book"] == "Bovada" and x["kalshi_ticker"] is None and x["kalshi_url"] is None for x in plain))


if __name__ == "__main__":
    test_series()
    test_attach()
    test_scan()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
