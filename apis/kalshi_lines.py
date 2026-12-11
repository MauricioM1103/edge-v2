"""Kalshi's both-teams-to-score, spread and total markets, as one more book.

Kalshi lists these beside its game-winner markets:

  KX<LEAGUE>BTTS      one yes/no market per game
  KX<LEAGUE>TOTAL     one market per number: "over 2.5 goals"
  KX<LEAGUE>SPREAD    one market per team and number: "Arsenal wins by more than 1.5"
  KX<LEAGUE>1HTOTAL / 1HSPREAD   the same for the first half

Buying Yes on "over 2.5" is the over; buying No is the under. Buying Yes on
"Arsenal wins by more than 1.5" is Arsenal -1.5; buying No is the other
team +1.5. So each market gives both sides of an ordinary two-way line.

`attach` turns them into a "Kalshi" bookmaker entry on each game, in the
same shape The Odds API uses, so the existing scanner shops Kalshi against
the sharp line together with the other books. The price is what it costs to
buy now: the ask plus Kalshi's taker fee.

A game only receives Kalshi lines when its game-winner event was already
matched (apis/kalshi_match.py checks both names and the date). The line
events share that event's ticker suffix, so no second name match is needed
and a wrong game cannot be attached. For spreads and totals only the number
the sharp book is quoting is used; a different number is a different bet.
"""
from __future__ import annotations

import datetime as dt
from typing import Dict, Iterable, List, Optional

from apis import kalshi

#: Odds API market key -> the suffix that replaces "GAME" in the series ticker.
SUFFIX = {"btts": "BTTS", "totals": "TOTAL", "spreads": "SPREAD", "totals_h1": "1HTOTAL", "spreads_h1": "1HSPREAD"}
MAX_PAGES = 6


def series_for(sport_key: str, market_key: str) -> List[str]:
    suf = SUFFIX.get(market_key)
    if not suf:
        return []
    if market_key == "btts" and sport_key not in kalshi.THREE_WAY_SPORTS:
        return []
    return [t[:-4] + suf for t in kalshi.SERIES_TICKERS.get(sport_key, []) if t.endswith("GAME")]


def _list_all(series_ticker: str) -> List[dict]:
    """Every open market in a series. A slate of totals runs past one page."""
    out, cursor = [], None
    for _ in range(MAX_PAGES):
        params = {"status": "open", "limit": "1000", "series_ticker": series_ticker}
        if cursor:
            params["cursor"] = cursor
        data = kalshi._get("/markets", params)
        if not data:
            break
        out.extend(data.get("markets") or [])
        cursor = data.get("cursor")
        if not cursor:
            break
    return out


def fetch(sport_key: str, market_keys: Iterable[str]) -> Dict[str, List[dict]]:
    """{market_key: [open Kalshi markets]} for the keys Kalshi lists."""
    out: Dict[str, List[dict]] = {}
    for mk in market_keys:
        ms: List[dict] = []
        for s in series_for(sport_key, mk):
            ms.extend(_list_all(s))
        if ms:
            out[mk] = ms
    return out


def event_suffix(event_ticker: str) -> str:
    """"KXEPLBTTS-26DEC06TOTARS" -> "26DEC06TOTARS"."""
    parts = (event_ticker or "").split("-", 1)
    return parts[1] if len(parts) == 2 else ""


def _american(prob: Optional[float]) -> Optional[float]:
    from calc.odds import decimal_to_american
    if prob is None or not (0.0 < prob < 1.0):
        return None
    return decimal_to_american(1.0 / prob)


def _no_ask(m: dict) -> Optional[float]:
    v = kalshi._coerce_price(m.get("no_ask_dollars"))
    if v is None:
        v = kalshi._coerce_price(m.get("no_ask"))
    return v if v is not None and 0.0 < v < 1.0 else None


def _sides(m: dict) -> Optional[dict]:
    """Cost of each side of one market: {"yes": {...}, "no": {...}} or None.

    None when either side has nobody offering, because a line needs both
    prices to be read as a two-way market.
    """
    ya, na = kalshi.market_yes_ask_prob(m), _no_ask(m)
    if ya is None or na is None:
        return None
    mid = kalshi.market_implied_yes_prob(m)
    out = {}
    for side, ask, side_mid in (("yes", ya, mid), ("no", na, None if mid is None else 1.0 - mid)):
        fee = kalshi.taker_fee_prob(ask)
        cost = ask + fee
        price = _american(cost)
        if price is None:
            return None
        out[side] = {"price": price, "ticker": m.get("ticker") or "", "side": side, "ask_cents": int(round(ask * 100)),
                     "fee_cents": round(fee * 100, 2), "mid": side_mid}
    return out


def _strike(m: dict) -> Optional[float]:
    try:
        return float(m.get("floor_strike"))
    except (TypeError, ValueError):
        return None


def _sharp_points(game: dict, market_key: str, sharp: str = "pinnacle"):
    """(home point, total point) the sharp book quotes for this market."""
    from calc.agent import _side_of
    from apis.team_mapping import same_team
    for b in game.get("bookmakers") or []:
        if (b.get("title") or b.get("key") or "").lower() != sharp:
            continue
        for mk in b.get("markets") or []:
            if mk.get("key") != market_key:
                continue
            home_pt = total_pt = None
            for o in mk.get("outcomes") or []:
                name = (o.get("name") or "").lower()
                if name in ("over", "under"):
                    total_pt = o.get("point")
                elif _side_of(o.get("name"), game.get("home_team"), game.get("away_team"), same_team) == "home":
                    home_pt = o.get("point")
            return home_pt, total_pt
    return None, None


def _outcome(name: str, side: dict, point=None) -> dict:
    o = {"name": name, "price": side["price"], "_kalshi": side}
    if point is not None:
        o["point"] = point
    return o


def _spread_team(m: dict, home: str, away: str) -> Optional[str]:
    """Which team a "X wins by more than N" market is about, or None if unclear."""
    from apis.kalshi_match import names_team
    label = (m.get("yes_sub_title") or m.get("title") or "")
    cut = label.lower().find(" wins by")
    if cut <= 0:
        return None
    team = label[:cut].strip()
    is_home, is_away = names_team(team, home), names_team(team, away)
    if is_home == is_away:      # names neither, or could be either (two clubs from one city)
        return None
    return "home" if is_home else "away"


def _market_for(game: dict, market_key: str, markets: List[dict]) -> Optional[dict]:
    """One Odds-API-shaped market dict from this game's Kalshi markets, or None."""
    home, away = game.get("home_team") or "", game.get("away_team") or ""
    if market_key == "btts":
        if len(markets) != 1:
            return None
        s = _sides(markets[0])
        return s and {"key": market_key, "outcomes": [_outcome("Yes", s["yes"]), _outcome("No", s["no"])]}
    home_pt, total_pt = _sharp_points(game, market_key)
    if market_key.startswith("totals"):
        try:
            want = float(total_pt)
        except (TypeError, ValueError):
            return None
        for m in markets:
            k = _strike(m)
            if k is not None and abs(k - want) < 1e-9:
                s = _sides(m)
                return s and {"key": market_key, "outcomes": [_outcome("Over", s["yes"], want), _outcome("Under", s["no"], want)]}
        return None
    if market_key.startswith("spreads"):
        try:
            hp = float(home_pt)
        except (TypeError, ValueError):
            return None
        if hp == 0:
            return None
        fav = "home" if hp < 0 else "away"     # the team giving points
        for m in markets:
            k = _strike(m)
            if k is None or abs(k - abs(hp)) > 1e-9 or _spread_team(m, home, away) != fav:
                continue
            s = _sides(m)
            if not s:
                return None
            # Yes = the favourite covers; No = the other team with the points
            h, a = (s["yes"], s["no"]) if fav == "home" else (s["no"], s["yes"])
            return {"key": market_key, "outcomes": [_outcome(home, h, hp), _outcome(away, a, -hp)]}
    return None


def attach(odds_games: List[dict], kalshi_by_game: dict, line_markets: Dict[str, List[dict]],
           now: Optional[dt.datetime] = None) -> List[dict]:
    """Copies of `odds_games` with a "Kalshi" bookmaker added where it has lines.

    kalshi_by_game is {(home, away): [game-winner markets]}, the matched map
    the moneyline scanner already uses. Games it does not cover are returned
    unchanged.
    """
    if not odds_games or not kalshi_by_game or not line_markets:
        return odds_games
    stamp = (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds")
    by_suffix: Dict[str, Dict[str, List[dict]]] = {}
    for mk, ms in line_markets.items():
        for m in ms:
            by_suffix.setdefault(mk, {}).setdefault(event_suffix(m.get("event_ticker")), []).append(m)
    out = []
    for g in odds_games:
        base = kalshi_by_game.get((g.get("home_team"), g.get("away_team"))) or []
        suffixes = {event_suffix(m.get("event_ticker")) for m in base} - {""}
        built = []
        if len(suffixes) == 1:
            suf = next(iter(suffixes))
            for mk, groups in by_suffix.items():
                try:
                    one = _market_for(g, mk, groups.get(suf) or [])
                except Exception:
                    one = None
                if one:
                    one["last_update"] = stamp
                    built.append(one)
        if not built:
            out.append(g)
            continue
        g2 = dict(g)
        g2["bookmakers"] = [b for b in (g.get("bookmakers") or []) if (b.get("key") or "") != "kalshi"]
        g2["bookmakers"].append({"key": "kalshi", "title": "Kalshi", "last_update": stamp, "markets": built})
        out.append(g2)
    return out
