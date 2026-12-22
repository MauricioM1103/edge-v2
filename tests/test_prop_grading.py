"""End-to-end check for player-prop grading from ESPN box scores.

Run from the repo root (no UI, no API key):

    python tests/test_prop_grading.py

1. Pure-function checks: Over/Under rule, name normalization, stat parsing.
2. Live check: pull a recent final NBA game from the ESPN scoreboard, read
   its box score, and grade synthetic agent prop rows through
   storage.picks.auto_settle against a temp picks file:
     - an Over that hit            -> win
     - an Under that missed        -> loss
     - a player who did not play   -> void
     - a first-initial player name -> still matches and grades
   plus a manual prop row and a game-line row on the same event: the manual
   row must be left open, the game line must still grade from the scoreboard.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from apis import espn, espn_boxscore as bx  # noqa: E402
from storage import picks as picks_store  # noqa: E402

FAILS = 0


def check(label, cond, detail=""):
    global FAILS
    mark = "PASS" if cond else "FAIL"
    if not cond:
        FAILS += 1
    print(f"  [{mark}] {label}{(' -- ' + str(detail)) if detail else ''}")


def unit_tests():
    print("== pure functions")
    check("over hits", picks_store.grade_prop(27, 26.5, "over") == "win")
    check("over misses", picks_store.grade_prop(26, 26.5, "over") == "loss")
    check("under hits", picks_store.grade_prop(26, 26.5, "under") == "win")
    check("under misses", picks_store.grade_prop(27, 26.5, "under") == "loss")
    check("equal is push", picks_store.grade_prop(27, 27, "under") == "push")
    check("missing stat -> None", picks_store.grade_prop(None, 27, "over") is None)
    check("accents stripped", bx.normalize_name("Luka Dončić") == "luka doncic")
    check("initials/periods", bx.normalize_name("T.J. McConnell") == "tj mcconnell")
    check("suffix dropped", bx.normalize_name("Labaron Philon Jr.") == "labaron philon")
    check("hyphen -> space", bx.normalize_name("Kentavious Caldwell-Pope") == "kentavious caldwell pope")
    cands = [{"id": "1", "name": "LeBron James", "short": "L. James"},
             {"id": "2", "name": "Jabari Walker", "short": "J. Walker"},
             {"id": "3", "name": "Jalen Williams", "short": "J. Williams"},
             {"id": "4", "name": "Jaylin Williams", "short": "J. Williams"}]
    check("exact match", bx.match_player("Lebron James", cands)[0]["id"] == "1")
    check("initial fallback", bx.match_player("L. James", cands)[0]["id"] == "1")
    check("ambiguous initials refused", bx.match_player("J. Williams", cands) == (None, "ambiguous"))
    check("unknown player", bx.match_player("Stephen Curry", cands) == (None, ""))
    check("made-att split", bx._part("7-11", 0) == 7 and bx._part("10/21", 1) == 21)
    check("innings -> outs", bx._outs_from_ip("5.2") == 17 and bx._outs_from_ip("7") == 21)
    check("total-bases text", [bx._bases_from_text(t) for t in (
        "Turang doubled to center.", "Chourio singled to left.", "X tripled to right.",
        "Y homered to left (412 feet).", "Z grounded into double play.")] == [2, 1, 3, 4, 0])
    check("side parsed from selection",
          picks_store._prop_side({"selection": "Devin Booker Under 26.5"}) == "under")
    check("player parsed from selection",
          picks_store._prop_player({"selection": "Devin Booker Under 26.5"}) == "Devin Booker")
    check("game line has no prop side", picks_store._prop_side({"selection": "Lakers -3.5"}) is None)

    print("== moneyline labels")
    final = {"home_won": True, "home_name": "Phoenix Suns", "away_name": "Orlando Magic",
             "home_score": 117, "away_score": 104}

    def h2h(selection, fin=final):
        row = {"selection": selection, "status": "open"}
        picks_store._settle_h2h(row, fin)
        return row["status"]

    check("'Team wins' label, home winner", h2h("Phoenix Suns wins") == "win")
    check("'Team wins' label, away loser", h2h("Orlando Magic wins") == "loss")
    check("bare team name still grades", h2h("Phoenix Suns") == "win")
    check("'to win' / 'ML' tails stripped",
          h2h("Orlando Magic to win") == "loss" and h2h("Phoenix Suns ML") == "win")
    la_final = {"home_won": False, "home_name": "Los Angeles Clippers", "away_name": "Denver Nuggets"}
    check("Odds API vs ESPN naming via same_team", h2h("LA Clippers wins", la_final) == "loss")
    check("unknown team stays open", h2h("Boston Celtics wins") == "open")
    check("no winner yet stays open", h2h("Phoenix Suns wins", {"home_won": None}) == "open")

    print("== spread labels")
    sp_final = {"home_name": "Arizona Wildcats", "away_name": "Cal Poly Mustangs",
                "home_score": 100, "away_score": 60}

    def spread(selection, point, fin=sp_final):
        row = {"selection": selection, "point": point, "status": "open"}
        picks_store._settle_spreads(row, fin)
        return row["status"]

    check("spread label strip",
          picks_store._spread_team("Arizona Wildcats -31") == "Arizona Wildcats"
          and picks_store._spread_team("Celtics +3.5") == "Celtics")
    check("home spread covers", spread("Arizona Wildcats -31", -31) == "win")
    check("home spread misses", spread("Arizona Wildcats -45.5", -45.5) == "loss")
    check("away spread with plus line", spread("Cal Poly Mustangs +45.5", 45.5) == "win")
    check("whole-number line pushes", spread("Arizona Wildcats -40", -40) == "push")
    clip_final = {"home_name": "Los Angeles Clippers", "away_name": "Denver Nuggets",
                  "home_score": 110, "away_score": 100}
    check("Odds API vs ESPN naming on spreads", spread("LA Clippers -3.5", -3.5, clip_final) == "win")
    check("unknown team spread stays open", spread("Boston Celtics -2.5", -2.5) == "open")

    print("== BTTS labels")

    def btts(selection, fin):
        row = {"selection": selection, "status": "open"}
        picks_store._settle_btts(row, fin)
        return row["status"]

    both_scored = {"home_score": 2, "away_score": 1}
    one_blank = {"home_score": 3, "away_score": 0}
    goalless = {"home_score": 0, "away_score": 0}
    check("BTTS side parse: Yes", picks_store._btts_side("Both to score: Yes") == "yes")
    check("BTTS side parse: No", picks_store._btts_side("BTTS No") == "no")
    check("BTTS side parse: ambiguous -> None", picks_store._btts_side("yes or no") is None)
    check("BTTS Yes wins when both score", btts("Both to score: Yes", both_scored) == "win")
    check("BTTS Yes loses on a blank sheet", btts("Both to score: Yes", one_blank) == "loss")
    check("BTTS No wins when one is blank", btts("Both to score: No", one_blank) == "win")
    check("BTTS No wins on 0-0", btts("Both to score: No", goalless) == "win")
    check("BTTS without score stays open",
          btts("Both to score: Yes", {"home_score": None, "away_score": 2}) == "open")

    print("== Draw No Bet labels")

    def dnb(selection, fin):
        row = {"selection": selection, "status": "open"}
        picks_store._settle_dnb(row, fin)
        return row["status"]

    # Simulated soccer finals (ESPN fields).
    arsenal_win = {"home_name": "Arsenal", "away_name": "Chelsea",
                   "home_score": 2, "away_score": 1, "home_won": True}
    chelsea_win = {"home_name": "Arsenal", "away_name": "Chelsea",
                   "home_score": 0, "away_score": 1, "home_won": False}
    draw = {"home_name": "Arsenal", "away_name": "Chelsea",
            "home_score": 1, "away_score": 1, "home_won": None}
    check("DNB label strip: '(DNB)'", picks_store._dnb_team("Arsenal (DNB)") == "Arsenal")
    check("DNB label strip: 'DNB' tail", picks_store._dnb_team("Arsenal DNB") == "Arsenal")
    check("DNB home win", dnb("Arsenal (DNB)", arsenal_win) == "win")
    check("DNB home loss", dnb("Arsenal (DNB)", chelsea_win) == "loss")
    check("DNB away win", dnb("Chelsea (DNB)", chelsea_win) == "win")
    check("DNB draw -> push (either side)",
          dnb("Arsenal (DNB)", draw) == "push" and dnb("Chelsea (DNB)", draw) == "push")
    # Naming drift still resolves through same_team.
    man_city_draw = {"home_name": "Manchester City", "away_name": "Liverpool",
                     "home_score": 1, "away_score": 1, "home_won": None}
    check("DNB Odds API vs ESPN naming on draw",
          dnb("Man City (DNB)", man_city_draw) == "push")
    man_city_win = {"home_name": "Manchester City", "away_name": "Liverpool",
                    "home_score": 2, "away_score": 1, "home_won": True}
    check("DNB Odds API vs ESPN naming on win",
          dnb("Man City (DNB)", man_city_win) == "win")
    check("DNB unknown team stays open",
          dnb("Real Madrid (DNB)", arsenal_win) == "open")

    print("== tier-A gate")
    check("is_tier_a: 2.1% edge is A", picks_store.is_tier_a({"projected_prob": 0.521, "implied_prob": 0.500}))
    check("is_tier_a: exactly 2% edge is A", picks_store.is_tier_a({"projected_prob": 0.520, "implied_prob": 0.500}))
    check("is_tier_a: 1.9% edge is not A", not picks_store.is_tier_a({"projected_prob": 0.519, "implied_prob": 0.500}))
    check("is_tier_a: missing data -> not A",
          not picks_store.is_tier_a({}) and not picks_store.is_tier_a({"projected_prob": None, "implied_prob": None}))

    # auto_log_agent_edges: only A-tier funded edges enter the ledger.
    fd, path = tempfile.mkstemp(prefix="picks_tier_a_", suffix=".json")
    os.close(fd)
    try:
        edges = [
            {"_sport": "nba", "event_id": "ev_a", "matchup": "A @ B", "market": "h2h",
             "side_label": "Team A wins", "price": -110, "book": "Bovada",
             "book_implied": 0.524, "fair_prob": 0.56, "edge": 0.036,  # A-tier (3.6%)
             "stake_dollars": 10.0, "start_utc": "2026-11-05T00:00:00+00:00"},
            {"_sport": "nba", "event_id": "ev_b", "matchup": "C @ D", "market": "h2h",
             "side_label": "Team C wins", "price": -110, "book": "Bovada",
             "book_implied": 0.524, "fair_prob": 0.54, "edge": 0.016,  # B-tier (1.6%)
             "stake_dollars": 10.0, "start_utc": "2026-11-05T00:00:00+00:00"},
            {"_sport": "nba", "event_id": "ev_c", "matchup": "E @ F", "market": "h2h",
             "side_label": "Team E wins", "price": -110, "book": "Bovada",
             "book_implied": 0.524, "fair_prob": 0.529, "edge": 0.005,  # C-tier
             "stake_dollars": 10.0, "start_utc": "2026-11-05T00:00:00+00:00"},
        ]
        n = picks_store.auto_log_agent_edges(edges, {"kalshi_cash": 500.0, "unit_pct": 0.01}, path=path)
        stored = picks_store.list_picks(path)
        check("auto_log gate: only tier-A rows recorded", n == 1 and len(stored) == 1)
        check("auto_log gate: it's the A-tier row",
              stored[0]["event_id"] == "ev_a")
        check("new rows stamp first_seen_on_board and last_seen_on_board",
              "first_seen_on_board" in stored[0] and "last_seen_on_board" in stored[0])
    finally:
        try: os.remove(path)
        except OSError: pass

    print("== board-presence tracking")
    # Second scan of the same A-tier edge: no new row, but last_seen is refreshed.
    import time as _time
    fd, path = tempfile.mkstemp(prefix="picks_board_", suffix=".json")
    os.close(fd)
    try:
        edge = {"_sport": "nba", "event_id": "ev_a", "matchup": "A @ B", "market": "h2h",
                "side_label": "Team A wins", "price": -110, "book": "Bovada",
                "book_implied": 0.524, "fair_prob": 0.56, "edge": 0.036,
                "stake_dollars": 10.0, "start_utc": "2026-11-05T00:00:00+00:00"}
        n1 = picks_store.auto_log_agent_edges([edge], {"kalshi_cash": 500.0, "unit_pct": 0.01}, path=path)
        stored = picks_store.list_picks(path)
        first_seen_1 = stored[0]["first_seen_on_board"]
        last_seen_1 = stored[0]["last_seen_on_board"]
        check("insert sets first_seen = last_seen", first_seen_1 == last_seen_1)
        _time.sleep(1.1)
        # Second scan with same edge: no new row, but last_seen bumps.
        n2 = picks_store.auto_log_agent_edges([edge], {"kalshi_cash": 500.0, "unit_pct": 0.01}, path=path)
        stored = picks_store.list_picks(path)
        check("second scan inserts nothing new", n2 == 0 and len(stored) == 1)
        check("second scan refreshes last_seen_on_board",
              stored[0]["last_seen_on_board"] > last_seen_1, f"before={last_seen_1} after={stored[0]['last_seen_on_board']}")
        check("first_seen_on_board stays put",
              stored[0]["first_seen_on_board"] == first_seen_1)

        # Stale check: force last_seen into the past, expect was_removed_from_board = True.
        from datetime import datetime as _dt, timezone as _tz, timedelta as _tdlt
        stored = picks_store.list_picks(path)
        stored[0]["last_seen_on_board"] = (_dt.now(_tz.utc) - _tdlt(minutes=15)).isoformat(timespec="seconds")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(stored, f)
        p = picks_store.list_picks(path)[0]
        check("open pick with 15-min-old last_seen is removed from board",
              picks_store.was_removed_from_board(p))
        # Now the same pick after settling must NOT be flagged.
        p["status"] = "win"
        check("settled pick never flagged as removed",
              not picks_store.was_removed_from_board(p))
        # A fresh last_seen is not stale.
        p["status"] = "open"
        p["last_seen_on_board"] = _dt.now(_tz.utc).isoformat(timespec="seconds")
        check("fresh last_seen is NOT stale",
              not picks_store.was_removed_from_board(p))
        # Legacy rows with no last_seen aren't retroactively flagged.
        del p["last_seen_on_board"]
        check("legacy row without last_seen is NOT flagged",
              not picks_store.was_removed_from_board(p))
    finally:
        try: os.remove(path)
        except OSError: pass

    print("== alt-prop (one-sided) scanner")
    from calc import agent as agent_calc
    # Fake pinnacle_game with only alt-market Over-side data across four
    # books: three reference (DraftKings, FanDuel, Caesars) + one shop
    # (BetOnline.ag) priced better than the consensus.
    def _mk_outcome(desc, pt, price):
        return {"description": desc, "name": "Over", "point": pt, "price": price}
    def _mk_book(title, outs):
        return {"title": title, "markets": [{"key": "player_receptions_alternate", "outcomes": outs}]}
    g = {
        "id": "ev_alt", "home_team": "Giants", "away_team": "Commanders",
        "commence_time": "2026-11-13T01:15:00+00:00",
        "bookmakers": [
            _mk_book("DraftKings", [_mk_outcome("Malik Nabers", 4.5, -288)]),  # imp ~74.2%
            _mk_book("FanDuel",    [_mk_outcome("Malik Nabers", 4.5, -260)]),  # imp ~72.2%
            _mk_book("Caesars",    [_mk_outcome("Malik Nabers", 4.5, -275)]),  # imp ~73.3%
            _mk_book("BetOnline.ag", [_mk_outcome("Malik Nabers", 4.5, -150)]),  # imp 60.0%
        ],
    }
    out = agent_calc.scan_player_props_vs_pinnacle(
        [g], bankroll_cash=500.0, sport_key="nfl",
        prop_markets=["player_receptions_alternate"],
        shop_books=["BetOnline.ag"],
        min_edge_pct=0.01,
        consensus_min_edge_pct=0.03,
        alt_min_edge_pct=0.05,
    )
    check("alt-market scanner surfaces the mis-priced shop side",
          len(out) == 1 and out[0]["prop_player"] == "Malik Nabers",
          f"got {len(out)} edges")
    if out:
        row = out[0]
        check("alt-market is_prop + market key preserved",
              row["is_prop"] and row["market"] == "player_receptions_alternate")
        check("alt-market fair_source names '-book alt consensus'",
              "alt consensus" in (row.get("fair_source") or ""),
              f"got {row.get('fair_source')!r}")
        check("alt-market side is Over (no Under on one-sided markets)",
              row["side_label"].endswith("Over 4.5"),
              row["side_label"])
        check("alt-market edge clears the alt floor (>=5 pts)",
              row["edge"] >= 0.05, f"edge={row['edge']:.4f}")
    # No qualifying shop beats the floor -> emits nothing
    g2 = {
        "id": "ev_alt2", "home_team": "Giants", "away_team": "Commanders",
        "commence_time": "2026-11-13T01:15:00+00:00",
        "bookmakers": [
            _mk_book("DraftKings", [_mk_outcome("Player X", 4.5, -200)]),
            _mk_book("FanDuel",    [_mk_outcome("Player X", 4.5, -210)]),
            _mk_book("Caesars",    [_mk_outcome("Player X", 4.5, -195)]),
            _mk_book("BetOnline.ag", [_mk_outcome("Player X", 4.5, -210)]),  # worse, no edge
        ],
    }
    out2 = agent_calc.scan_player_props_vs_pinnacle(
        [g2], bankroll_cash=500.0, sport_key="nfl",
        prop_markets=["player_receptions_alternate"],
        shop_books=["BetOnline.ag"],
        alt_min_edge_pct=0.05,
    )
    check("alt-market scanner rejects shop at parity", len(out2) == 0)

    # Market-key normalization: a primary pick and an alt pick at the same
    # (player, line) collapse to the same storage slot.
    primary = {"sport": "nfl", "event_id": "ev_alt", "market": "player_receptions",
               "selection": "Malik Nabers Over 4.5", "point": 4.5, "player": "Malik Nabers"}
    alt = {"sport": "nfl", "event_id": "ev_alt", "market": "player_receptions_alternate",
           "selection": "Malik Nabers Over 4.5", "point": 4.5, "player": "Malik Nabers"}
    check("primary + alt same-line share one market slot",
          picks_store._market_slot(primary) == picks_store._market_slot(alt))


def find_recent_final_nba():
    today = datetime.now(timezone.utc).date()
    for n in range(0, 8):
        d = (today - timedelta(days=n)).strftime("%Y%m%d")
        for ev in espn.get_scoreboard("nba", date=d):
            if ev.get("is_final"):
                return ev, d
    return None, None


def live_test():
    print("== live: recent final NBA game")
    ev, date = find_recent_final_nba()
    if not ev:
        check("found a final NBA game in the last 7 days", False, "no finals on ESPN")
        return
    print(f"  game: {ev['name']} (event {ev['id']}, {date}) -- {ev['away']['score']}-{ev['home']['score']}")
    summary = bx.fetch_summary("nba", ev["id"])
    check("summary fetched", bool(summary))
    rows = bx._rows_from_boxscore(summary or {})
    played = [r for r in rows if not r["dnp"]]
    dnp = [r for r in rows if r["dnp"]]
    check("box score has players", len(played) > 5, f"{len(played)} played, {len(dnp)} DNP")
    if not played:
        return
    # Highest scorer -> Over that hit / Under that missed at (pts - 0.5).
    top = max(played, key=lambda r: bx._num(r["stats"].get("points")) or 0)
    pts = bx._num(top["stats"].get("points"))
    line = pts - 0.5
    print(f"  top scorer: {top['name']} {pts:g} pts -> synthetic line {line:g}")
    if dnp:
        print(f"  DNP player: {dnp[0]['name']} ({dnp[0]['raw'].get('reason') or 'no stats'})")

    created = datetime.strptime(date, "%Y%m%d").replace(tzinfo=timezone.utc).isoformat(timespec="seconds")

    def row(selection, player, market="player_points", point=None, **extra):
        base = {
            "sport": "nba", "event_id": ev["id"], "event_name": ev["name"],
            "market": market, "market_family": "prop", "player": player,
            "selection": selection, "point": point,
            "price_american": -110, "implied_prob": 0.524, "projected_prob": 0.58,
            "risk_units": 1.0, "win_units": 0.91, "source": "agent-auto",
            "created_at": created, "pick_date": created[:10], "status": "open",
        }
        base.update(extra)
        return base

    fd, path = tempfile.mkstemp(prefix="picks_test_", suffix=".json")
    os.close(fd)
    try:
        picks_store.add_pick(row(f"{top['name']} Over {line:g}", top["name"], point=line, id="over_hit"), path=path)
        picks_store.add_pick(row(f"{top['name']} Under {line:g}", top["name"], point=line, id="under_miss"), path=path)
        if dnp:
            picks_store.add_pick(row(f"{dnp[0]['name']} Over 0.5", dnp[0]["name"], point=0.5, id="dnp_void"), path=path)
        # A first-initial name (how some books abbreviate) should still match.
        toks = top["name"].split()
        short = f"{toks[0][0]}. {' '.join(toks[1:])}"
        picks_store.add_pick(row(f"{short} Over {line:g}", short, point=line, id="initial_match"), path=path)
        # Manual prop row: must be left open.
        picks_store.add_pick(row(f"{top['name']} Over {line:g}", top["name"], point=line,
                                 id="manual_prop", source="manual"), path=path)
        # Game-line row on the same event: grades via the scoreboard as before.
        hs, as_ = ev["home"]["score"], ev["away"]["score"]
        picks_store.add_pick({
            "id": "game_total", "sport": "nba", "event_id": ev["id"], "event_name": ev["name"],
            "market": "totals", "market_family": "game", "selection": "Over", "point": (hs + as_) - 0.5,
            "price_american": -110, "projected_prob": 0.55, "risk_units": 1.0, "win_units": 0.91,
            "source": "agent-auto", "created_at": created, "pick_date": created[:10], "status": "open",
        }, path=path)

        n = picks_store.auto_settle(path=path)
        print(f"  auto_settle settled {n} row(s)")
        by_id = {p["id"]: p for p in picks_store.list_picks(path)}

        def rp(i):
            return (by_id[i].get("result_payload") or {})

        check("Over that hit -> win", by_id["over_hit"]["status"] == "win",
              f"stat={rp('over_hit').get('stat')} vs {rp('over_hit').get('point')} ({rp('over_hit').get('stat_label')})")
        check("Under that missed -> loss", by_id["under_miss"]["status"] == "loss",
              f"stat={rp('under_miss').get('stat')} vs {rp('under_miss').get('point')}")
        check("result_payload carries stat/point/side/settled_at",
              all(k in rp("over_hit") for k in ("stat", "point", "side", "settled_at")),
              json.dumps(rp("over_hit"))[:160])
        if dnp:
            check("DNP -> void", by_id["dnp_void"]["status"] == "void", rp("dnp_void").get("reason"))
        check("first-initial name still grades", by_id["initial_match"]["status"] == "win",
              f"{short!r} -> {rp('initial_match').get('player')!r}")
        check("manual prop left open", by_id["manual_prop"]["status"] == "open")
        check("game total still grades from scoreboard", by_id["game_total"]["status"] == "win",
              f"{as_}+{hs} vs {by_id['game_total']['point']}")
        # Idempotent: a second sweep changes nothing.
        before = json.dumps(picks_store.list_picks(path), sort_keys=True, default=str)
        picks_store.auto_settle(path=path)
        after = json.dumps(picks_store.list_picks(path), sort_keys=True, default=str)
        check("second sweep is a no-op", before == after)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _pin_clock():
    """Fixture games carry fixed dates; run the scanners as if it were
    before all of them, so 'has this game started' depends on the test."""
    import datetime as _dt
    from calc import agent as _agent
    _agent.CLOCK = lambda: _dt.datetime(2026, 10, 1, tzinfo=_dt.timezone.utc)


def sweep_test():
    """One grading sweep reads each scoreboard once. It used to read up to nine for every open pick whose game
    the scores feed could not match, which took minutes on the hosted app (Dec 21 2026)."""
    print("== one grading sweep reads each scoreboard once")
    folder = tempfile.mkdtemp(prefix="sweep_")
    path = os.path.join(folder, "picks.json")
    rows = [{"id": f"r{i}", "status": "open", "sport": "nba", "event_id": f"unknown-{i}", "market": "h2h",
             "selection": "Team", "price_american": -110, "risk_units": 1.0, "created_at": "2026-12-18T20:00:00+00:00"}
            for i in range(6)]
    json.dump(rows, open(path, "w", encoding="utf-8"))
    seen = []
    real = espn._fetch
    espn._fetch = lambda url, timeout=10: (seen.append(url), {"events": []})[1]
    try:
        n = picks_store.auto_settle(path=path)
        check("nothing is graded from empty scoreboards", n == 0)
        check("each scoreboard is read once for the six picks", len(seen) == len(set(seen)) and len(seen) <= 9,
              f"{len(seen)} reads, {len(set(seen))} different")
        before = len(seen)
        picks_store.auto_settle(path=path)
        check("the next sweep reads them afresh", len(seen) > before, str(len(seen) - before))
    finally:
        espn._fetch = real


def paper_test():
    """Paper picks grade too: props under the paper sources, and games saved without an ESPN id."""
    print("== paper picks: props, and games with no ESPN id")
    start = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc)

    def game(eid, away, home, a, h, at=start, final=True):
        return {"id": eid, "start_utc": at, "is_final": final,
                "home": {"name": home, "score": h, "winner": h > a}, "away": {"name": away, "score": a, "winner": a > h}}

    board = {("nba", "20261218"): [
        game("401", "LA Clippers", "Miami Heat", 100, 105),
        game("402", "Utah Jazz", "Boston Celtics", 129, 144),
        game("403", "Phoenix Suns", "Milwaukee Bucks", 60, 50, final=False),
        game("404", "Chicago Bulls", "Orlando Magic", 90, 80),
        game("405", "Chicago Bulls", "Orlando Magic", 70, 99, at=start + timedelta(hours=2)),
        game("406", "Denver Nuggets", "Dallas Mavericks", 90, 99, at=start + timedelta(hours=12))],
        ("ncaab", "20261218"): [game("501", "LSU Tigers", "Mississippi State Bulldogs", 70, 60),
                                game("502", "San José State Spartans", "Boise State Broncos", 70, 60)]}

    def row(rid, name, sel, market="spreads", point=None, **kw):
        return {"id": rid, "status": "open", "sport": "nba", "event_id": "KX-" + rid, "event_name": name, "market": market,
                "selection": sel, "point": point, "price_american": -110, "risk_units": 1.0, "market_family": "game",
                "source": "handicapper-paper", "start_utc": "2026-12-19T00:10:00Z",
                "created_at": "2026-12-18T04:00:00+00:00", **kw}

    prop = {"market": "player_points", "point": 10.5, "market_family": "prop", "event_id": "402"}
    rows = [
        row("clip", "Los Angeles Clippers @ Miami Heat", "Los Angeles Clippers +10.5", point=10.5),
        row("trial", "Utah Jazz @ Boston Celtics", "Utah Jazz +12.5", point=12.5, source="handicapper-trial"),
        row("live", "Phoenix Suns @ Milwaukee Bucks", "Milwaukee Bucks wins", "h2h"),
        row("twice", "Chicago Bulls @ Orlando Magic", "Orlando Magic wins", "h2h"),
        row("moved", "Denver Nuggets @ Dallas Mavericks", "Dallas Mavericks wins", "h2h"),
        row("swap", "Boston Celtics @ Utah Jazz", "Utah Jazz wins", "h2h"),
        row("nostart", "Utah Jazz @ Boston Celtics", "Utah Jazz wins", "h2h", start_utc=None),
        row("college", "Auburn Tigers @ Georgia Bulldogs", "Auburn Tigers wins", "h2h", sport="ncaab"),
        row("accent", "San Jose State Spartans @ Boise State Broncos", "San Jose State Spartans wins", "h2h", sport="ncaab"),
        row("mine", "Utah Jazz @ Boston Celtics", "Boston Celtics wins", "h2h", source="manual"),
        row("p1", "x", "Al Paper Over 10.5", **prop),
        row("p2", "x", "Al Paper Under 10.5", **dict(prop), source="handicapper-trial"),
        row("p3", "Utah Jazz @ Boston Celtics", "Al Paper Over 10.5", **dict(prop, event_id="abc")),
        row("p4", "x", "Al Paper Over 10.5", **dict(prop), source="manual")]
    path = os.path.join(tempfile.mkdtemp(prefix="paper_"), "picks.json")
    json.dump(rows, open(path, "w", encoding="utf-8"))
    asked = []
    real_board, real_stat = espn._read_scoreboard, bx.lookup_player_stat
    espn._read_scoreboard = lambda sport, date=None: board.get((sport, date), [])
    bx.lookup_player_stat = lambda sport, eid, player, market: (
        asked.append(eid), {"status": "ok", "value": 14, "player": player})[1]
    try:
        n = picks_store.auto_settle(path=path)
    finally:
        espn._read_scoreboard, bx.lookup_player_stat = real_board, real_stat
    after = {r["id"]: r for r in json.load(open(path, encoding="utf-8"))}
    got = {k: r["status"] for k, r in after.items()}
    check("no ESPN id: found by teams and start, names spelled differently", got["clip"] == "win", got["clip"])
    check("no ESPN id: trial row grades", got["trial"] == "loss", got["trial"])
    check("game not final stays open", got["live"] == "open")
    check("two games that fit: left open, not guessed", got["twice"] == "open", got["twice"])
    check("same teams at another time stay open", got["moved"] == "open", got["moved"])
    check("home and away reversed stays open", got["swap"] == "open", got["swap"])
    check("college teams sharing a nickname are not mixed up", got["college"] == "open", got["college"])
    check("accents do not stop a match", got["accent"] == "win", got["accent"])
    check("no start time stays open", got["nostart"] == "open", got["nostart"])
    check("the user's own row is not matched by name", got["mine"] == "open", got["mine"])
    check("paper prop grades", got["p1"] == "win", got["p1"])
    check("trial prop grades", got["p2"] == "loss", got["p2"])
    check("prop with no ESPN id reads the matched game's box score", got["p3"] == "win" and set(asked) == {"402"}, asked)
    check("the user's own prop is never graded", got["p4"] == "open", got["p4"])
    check("the saved game id is not changed", after["p3"]["event_id"] == "abc" and after["clip"]["event_id"] == "KX-clip")
    check("count matches", n == 6, n)


if __name__ == "__main__":
    _pin_clock()
    paper_test()
    sweep_test()
    unit_tests()
    # The live section calls ESPN. EDGE_OFFLINE=1 (set by run_tests.py --offline
    # and by CI) skips it so the suite can run with no network.
    if os.environ.get("EDGE_OFFLINE") == "1":
        print("== live section skipped (EDGE_OFFLINE=1)")
    else:
        live_test()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
