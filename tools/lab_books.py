"""Every book's price for every offer in the saved snapshots (spends nothing).

    python tools/lab_books.py            # writes .odds_cache/lab/books.json

One row per game, market and side that the sharp book (Pinnacle) quotes:
  fair    Pinnacle's win chance with its margin removed
  pin     Pinnacle's own decimal price
  books   {book: decimal price} for every other book quoting the same number
  cons    the other books' average win chance with their margins removed
  n_cons  how many books that average is over
  ex      the same from the betting exchanges only (Betfair, Matchbook), if any
  w       1 won, 0 lost (pushes are left out)
The lab's main dataset keeps only the best price among five US books; this
one keeps them all, so books and the sharp line can be compared directly.
"""
import datetime as dt
import json
import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
logging.disable(logging.CRITICAL)
from backtest import agent_walkforward as W  # noqa: E402
from backtest import filter_backtest as FB  # noqa: E402
from backtest import lab  # noqa: E402
from calc import reads as R  # noqa: E402

EXCHANGES = ("betfair", "matchbook")


def offers(g):
    """[(market, side, point, name, fair, pin_dec, {book: dec}, [other books' no-vig chances], [exchange chances])]."""
    pin = next((b for b in g["bookmakers"] if (b.get("title") or "").lower() == "pinnacle"), None)
    if pin is None:
        return []
    home, away, sport = g["home_team"], g["away_team"], g["_sport"]
    out = []
    for key in ("h2h", "spreads", "totals"):
        pm = FB._market(pin, key)
        outs = (pm or {}).get("outcomes") or []
        if len(outs) < 2 or (key == "h2h" and sport in FB.SOCCER and len(outs) != 3):
            continue
        tot = sum(FB._imp(o["price"]) for o in outs)
        for o in outs:
            name, pt = o.get("name"), o.get("point")
            if key != "h2h" and (pt is None or abs(float(pt) - round(float(pt))) < 0.49):
                continue
            side = ("home" if name == home else "away" if name == away else
                    "draw" if (name or "").lower() == "draw" else (name or "").lower())
            books, cons, ex = {}, [], []
            for b in g["bookmakers"]:
                title = b.get("title") or ""
                if title.lower() == "pinnacle":
                    continue
                bm = FB._market(b, key)
                bouts = (bm or {}).get("outcomes") or []
                mine = next((x for x in bouts if x.get("name") == name and (key == "h2h" or x.get("point") == pt)), None)
                if mine is None or len(bouts) != len(outs):
                    continue
                try:
                    btot = sum(FB._imp(x["price"]) for x in bouts)
                    dec = FB._dec(mine["price"])
                except (KeyError, TypeError, ValueError, ZeroDivisionError):
                    continue
                if not (0.98 <= btot <= 1.2) or dec <= 1.0:
                    continue
                books[title] = round(dec, 4)
                p = FB._imp(mine["price"]) / btot
                (ex if any(e in title.lower() for e in EXCHANGES) else cons).append(p)
            out.append((key, side, pt, name, FB._imp(o["price"]) / tot, FB._dec(o["price"]), books, cons, ex))
    return out


def build(start: dt.date, end: dt.date, log=print) -> dict:
    sports = tuple(W.PLAN)
    look = dt.timedelta(days=R.DEFAULT_SEASON_DAYS + 2)
    fin = {sp: W.finals(sp, start - look, end + dt.timedelta(days=2)) for sp in sports}
    act = W.active_days(fin)
    plan = [x for x in W.snapshots(start, end, sports, 1, act) if W._is_cached(W.espn.ODDS_API_SPORT_KEYS[x[0]], x[1])]
    plan.sort(key=lambda x: (x[1], x[0]))
    games, spent, missing = W.fetch_games(plan, 0, log)
    by_day = {sp: {} for sp in sports}
    for sp, gs in fin.items():
        for g in gs:
            by_day[sp].setdefault(g["date"], []).append(g)
    rows = []
    for g in games:
        base = {"sport": g["_sport"], "home_team": g["home_team"], "away_team": g["away_team"], "start": g["_start"]}
        res = W.result_for(base, by_day[g["_sport"]])
        if res is None:
            continue
        day = g["_start"].astimezone(W.CT).date().isoformat()
        for key, side, pt, name, fair, pin_dec, books, cons, ex in offers(g):
            pl = FB.grade(dict(base, market=key, side=side, point=pt, dec=2.0), res)
            if pl == 0:
                continue
            row = {"game_id": g["id"], "sport": g["_sport"], "market": key, "side": side, "point": pt, "day": day,
                   "lead_h": round(g["_lead_h"], 2), "fair": round(fair, 5), "pin": round(pin_dec, 4), "books": books,
                   "cons": round(sum(cons) / len(cons), 5) if cons else None, "n_cons": len(cons),
                   "ex": round(sum(ex) / len(ex), 5) if ex else None, "w": 1 if pl > 0 else 0,
                   "home": side == "home", "weekday": g["_start"].astimezone(W.CT).weekday()}
            row.update(lab.line_move(dict(row), g))
            rows.append(row)
    rows.sort(key=lambda r: (r["day"], r["game_id"], r["market"], r["side"]))
    return {"start": start.isoformat(), "end": end.isoformat(), "rows": rows, "spent": spent, "games": len(games), "snapshots": len(plan)}


if __name__ == "__main__":
    end = dt.date.today() - dt.timedelta(days=1)
    start = end.replace(year=end.year - 2) + dt.timedelta(days=1)
    t0 = time.time()
    r = build(start, end)
    print(f"{start} to {end}: {r['snapshots']} saved snapshots, spent {r['spent']} credits, {r['games']} games, "
          f"{len(r['rows'])} offers, {time.time() - t0:.0f}s")
    print("  saved", lab.save("books", r))
