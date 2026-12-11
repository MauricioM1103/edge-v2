"""Backtest pick filters on real results, using odds already saved on disk.

    python tools/backtest_filters.py            # table of every filter
    python tools/backtest_filters.py --refresh  # re-download final scores

What it does
  1. Collects every finished game in .odds_cache that has a PRE-GAME odds
     snapshot (the last one saved before the game started).
  2. Gets the final score from ESPN (free; cached in .odds_cache/bt_results.json).
  3. Builds every bet the Board could have shown: moneyline (three-way for
     soccer), spread and total at Pinnacle's own number, priced at the best
     of the shop books, with Pinnacle's no-vig fair value.
  4. Grades each bet and scores each filter with flat 1-unit stakes.

What it cannot test: anything that needs data that was never saved (public
betting percentages, line history, Kalshi prices, player props). Those
strategies are listed as "not testable" rather than guessed at.

Costs no Odds API credits.
"""
from __future__ import annotations

import collections
import datetime as dt
import glob
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from apis import espn  # noqa: E402
from apis.kalshi_match import names_team  # noqa: E402
from calc import filters as F  # noqa: E402
from backtest import archive  # noqa: E402

CACHE = os.path.join(ROOT, ".odds_cache")
RESULTS_FILE = os.path.join(CACHE, "bt_results.json")
SHOP = {"bovada", "lowvig.ag", "betonline.ag", "betus", "mybookie.ag"}
SPORT = {
    "americanfootball_nfl": "nfl", "americanfootball_ncaaf": "ncaaf", "basketball_nba": "nba",
    "basketball_ncaab": "ncaab", "basketball_wnba": "wnba", "icehockey_nhl": "nhl", "soccer_epl": "epl",
    "soccer_spain_la_liga": "la_liga", "soccer_germany_bundesliga": "bundesliga",
    "soccer_italy_serie_a": "serie_a", "soccer_france_ligue_one": "ligue_1", "soccer_usa_mls": "mls",
    "soccer_mexico_ligamx": "liga_mx",
}
SOCCER = {"epl", "la_liga", "bundesliga", "serie_a", "ligue_1", "mls", "liga_mx"}


def _ts(s):
    return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def _imp(american):
    a = float(american)
    return 100.0 / (a + 100.0) if a > 0 else abs(a) / (abs(a) + 100.0)


def _dec(american):
    a = float(american)
    return 1.0 + (a / 100.0 if a > 0 else 100.0 / abs(a))


# --------------------------------------------------------------------------
# 1. games with a pre-game snapshot
# --------------------------------------------------------------------------
def load_games():
    now = dt.datetime.now(dt.timezone.utc)
    best = {}
    sources = []
    for f in glob.glob(os.path.join(CACHE, "*.json")):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        sources.append(d if isinstance(d, list) else ([d] if isinstance(d, dict) and "bookmakers" in d else []))
    # Whatever is in the cache right now goes into the permanent archive
    # first, so it is still there after the cache next overwrites itself.
    try:
        archive.store(g for games in sources for g in games)
    except Exception:
        pass
    sources.append(archive.load_all())
    for games in sources:
        for g in games:
            if not isinstance(g, dict) or g.get("sport_key") not in SPORT or not g.get("bookmakers"):
                continue
            try:
                start = _ts(g["commence_time"])
            except (KeyError, ValueError):
                continue
            if start > now - dt.timedelta(hours=6):
                continue
            stamps = [_ts(m.get("last_update") or b.get("last_update"))
                      for b in g["bookmakers"] for m in b.get("markets") or []
                      if (m.get("last_update") or b.get("last_update"))]
            if not stamps or max(stamps) >= start:
                continue  # no timestamp, or the snapshot was taken in play
            lead = (start - max(stamps)).total_seconds() / 3600.0
            cur = best.get(g["id"])
            if cur is None:
                best[g["id"]] = dict(g, _lead_h=lead, _start=start, _sport=SPORT[g["sport_key"]])
            else:
                # merge markets from other files for the same game (alt markets
                # arrive in separate per-event files); keep the freshest lead
                have = {(b.get("title"), m.get("key")) for b in cur["bookmakers"] for m in b.get("markets") or []}
                for b in g["bookmakers"]:
                    tgt = next((x for x in cur["bookmakers"] if x.get("title") == b.get("title")), None)
                    if tgt is None:
                        cur["bookmakers"].append(b)
                        continue
                    for m in b.get("markets") or []:
                        if (b.get("title"), m.get("key")) not in have:
                            tgt.setdefault("markets", []).append(m)
                cur["_lead_h"] = min(cur["_lead_h"], lead)
    return list(best.values())


# --------------------------------------------------------------------------
# 2. final scores
# --------------------------------------------------------------------------
def load_results(games, refresh=False):
    try:
        store = {} if refresh else json.load(open(RESULTS_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        store = {}
    need = collections.defaultdict(set)
    for g in games:
        if g["id"] in store:
            continue
        for off in (-1, 0, 1):
            need[g["_sport"]].add((g["_start"] + dt.timedelta(days=off)).strftime("%Y%m%d"))
    boards = collections.defaultdict(list)
    for sp, days in need.items():
        for d8 in sorted(days):
            try:
                boards[sp].extend(espn.get_scoreboard(sp, date=d8) or [])
            except Exception:
                continue
    for g in games:
        if g["id"] in store:
            continue
        hit = None
        for ev in boards.get(g["_sport"], []):
            if not ev.get("is_final") or not ev.get("start_utc"):
                continue
            if abs((ev["start_utc"] - g["_start"]).total_seconds()) > 36 * 3600:
                continue
            h, a = (ev.get("home") or {}), (ev.get("away") or {})
            if names_team(h.get("name") or "", g["home_team"]) and names_team(a.get("name") or "", g["away_team"]):
                if hit is not None and hit.get("id") != ev.get("id"):
                    hit = "ambiguous"
                    break
                hit = ev
        if isinstance(hit, dict):
            try:
                store[g["id"]] = {"home": int((hit["home"] or {}).get("score")), "away": int((hit["away"] or {}).get("score")),
                                  "detail": hit.get("status_detail")}
            except (TypeError, ValueError):
                pass
    os.makedirs(CACHE, exist_ok=True)
    json.dump(store, open(RESULTS_FILE, "w", encoding="utf-8"))
    return store


# --------------------------------------------------------------------------
# 3. candidate bets
# --------------------------------------------------------------------------
def _market(book, key):
    return next((m for m in book.get("markets") or [] if m.get("key") == key), None)


def candidates(g):
    """Every (market, side) the Board could have offered for this game."""
    pin = next((b for b in g["bookmakers"] if (b.get("title") or "").lower() == "pinnacle"), None)
    if pin is None:
        return []
    home, away, sport = g["home_team"], g["away_team"], g["_sport"]
    out = []
    for key in ("h2h", "spreads", "totals"):
        pm = _market(pin, key)
        if not pm or len(pm.get("outcomes") or []) < 2:
            continue
        outs = pm["outcomes"]
        if key == "h2h" and sport in SOCCER and len(outs) != 3:
            continue  # soccer moneyline needs the draw price to be fair
        tot = sum(_imp(o["price"]) for o in outs)
        for o in outs:
            name, pt = o.get("name"), o.get("point")
            side = ("home" if name == home else "away" if name == away else
                    "draw" if (name or "").lower() == "draw" else (name or "").lower())
            if key != "h2h" and (pt is None or abs(float(pt) - round(float(pt))) < 0.49):
                continue  # whole-number lines can push; the Board skips them too
            fair = _imp(o["price"]) / tot
            best = None
            for b in g["bookmakers"]:
                if (b.get("title") or "").lower() not in SHOP:
                    continue
                bm = _market(b, key)
                if not bm:
                    continue
                for bo in bm.get("outcomes") or []:
                    if bo.get("name") == name and (key == "h2h" or bo.get("point") == pt):
                        if best is None or _dec(bo["price"]) > best[0]:
                            best = (_dec(bo["price"]), b.get("title"), bo["price"])
            if best is None:
                continue
            dec, book, american = best
            is_fav = None
            if key in ("h2h", "spreads") and side in ("home", "away"):
                is_fav = fair > 0.5 if key == "h2h" else float(pt) < 0
            out.append({
                "game_id": g["id"], "sport": sport, "market": key, "side": side, "point": pt,
                "home_team": home, "away_team": away, "team": home if side == "home" else away if side == "away" else None,
                "start": g["_start"], "day": g["_start"].astimezone(dt.timezone(dt.timedelta(hours=-6))).date().isoformat(),
                "lead_h": g["_lead_h"], "fair": fair, "dec": dec, "implied": 1.0 / dec, "book": book, "price": american,
                "edge_pp": (fair - 1.0 / dec) * 100.0, "ev_pct": (fair * dec - 1.0) * 100.0, "is_fav": is_fav,
            })
    return out


def grade(c, res):
    """Profit in units for a 1-unit stake: +dec-1, -1, or 0 for a push."""
    h, a = res["home"], res["away"]
    if c["market"] == "h2h":
        if h == a:
            win = c["side"] == "draw"
            if c["sport"] not in SOCCER and c["side"] != "draw":
                return 0.0
        else:
            win = (c["side"] == "home") == (h > a) if c["side"] in ("home", "away") else False
    elif c["market"] == "spreads":
        margin = (h - a) if c["side"] == "home" else (a - h)
        v = margin + float(c["point"])
        if v == 0:
            return 0.0
        win = v > 0
    else:
        total = h + a
        if total == float(c["point"]):
            return 0.0
        win = (total > float(c["point"])) == (c["side"] == "over")
    return c["dec"] - 1.0 if win else -1.0


# --------------------------------------------------------------------------
# 4. scoring
# --------------------------------------------------------------------------
def score(bets):
    n = len(bets)
    if not n:
        return None
    pl = [b["pl"] for b in bets]
    roi = sum(pl) / n
    sd = math.sqrt(sum((x - roi) ** 2 for x in pl) / (n - 1)) if n > 1 else 0.0
    se = sd / math.sqrt(n) if n else 0.0
    rnd = random.Random(7)
    boots = sorted(sum(rnd.choice(pl) for _ in range(n)) / n for _ in range(600)) if n >= 10 else None
    wins = sum(1 for x in pl if x > 0)
    losses = sum(1 for x in pl if x < 0)
    return {"n": n, "wins": wins, "losses": losses, "units": sum(pl), "roi": roi * 100,
            # under ten bets a range is noise dressed up as a number
            "lo": boots[int(0.025 * len(boots))] * 100 if boots else None,
            "hi": boots[min(len(boots) - 1, int(0.975 * len(boots)))] * 100 if boots else None,
            "t": (roi / se) if se else 0.0, "exp_roi": sum(b["ev_pct"] for b in bets) / n,
            "avg_dec": sum(b["dec"] for b in bets) / n}


def run(refresh=False, quiet=False):
    games = load_games()
    results = load_results(games, refresh=refresh)
    bets = []
    for g in games:
        res = results.get(g["id"])
        if not res:
            continue
        for c in candidates(g):
            c["pl"] = grade(c, res)
            bets.append(c)
    bets.sort(key=lambda b: (b["start"], b["game_id"], b["market"], b["side"]))
    days = sorted({b["day"] for b in bets})
    split = days[len(days) // 2] if days else ""
    rows = []
    for name, spec in F.STRATEGIES.items():
        picked = F.apply_strategy(spec, bets)
        s = score(picked)
        if not s:
            rows.append({"name": name, "spec": spec, "n": 0})
            continue
        first = score([b for b in picked if b["day"] < split])
        second = score([b for b in picked if b["day"] >= split])
        rows.append(dict(s, name=name, spec=spec,
                         h1=(first or {}).get("roi"), n1=(first or {}).get("n", 0),
                         h2=(second or {}).get("roi"), n2=(second or {}).get("n", 0)))
    meta = {"games_with_odds": len(games), "games_graded": len({b["game_id"] for b in bets}), "bets": len(bets),
            "first_day": days[0] if days else None, "last_day": days[-1] if days else None, "split_day": split,
            "by_sport": dict(collections.Counter(b["sport"] for b in bets))}
    if not quiet:
        print(f"games with pre-game odds: {meta['games_with_odds']}, graded: {meta['games_graded']}, "
              f"candidate bets: {meta['bets']}  ({meta['first_day']} to {meta['last_day']})")
        print("by sport:", meta["by_sport"])
        print(f"\n{'filter':44s} {'bets':>5s} {'W-L':>9s} {'units':>8s} {'ROI':>8s} {'95% range':>17s} {'expected':>9s} "
              f"{'1st half':>10s} {'2nd half':>10s}")
        for r in rows:
            if not r.get("n"):
                print(f"{r['name']:44s}     0")
                continue
            h1 = f"{r['h1']:+.1f}%/{r['n1']}" if r.get("h1") is not None else "-"
            h2 = f"{r['h2']:+.1f}%/{r['n2']}" if r.get("h2") is not None else "-"
            print(f"{r['name']:44s} {r['n']:5d} {str(r['wins']) + '-' + str(r['losses']):>9s} {r['units']:+8.1f} "
                  f"{r['roi']:+7.1f}% {(('%+.0f%% to %+.0f%%' % (r['lo'], r['hi'])) if r['lo'] is not None else 'too few bets'):>17s} "
                  f"{r['exp_roi']:+8.1f}% {h1:>10s} {h2:>10s}")
    return meta, rows, bets


if __name__ == "__main__":
    run(refresh="--refresh" in sys.argv[1:])
