"""Made-up rows and fake data sources for the factory tests. No network."""
import contextlib
import datetime as dt

NOW = dt.datetime(2026, 12, 21, 18, 0, tzinfo=dt.timezone.utc)
START = "2026-12-22T01:10:00Z"


def _row(sport, eid, home, away, market, side, label, point, fair, price, **kw):
    dec = 1.0 + (price / 100.0 if price > 0 else 100.0 / abs(price))
    return dict({"_sport": sport, "event_id": eid, "matchup": f"{away} @ {home}", "home_team": home, "away_team": away,
                 "market": market, "picked_side_key": side, "side_label": label, "point": point, "fair_prob": fair,
                 "price": price, "edge": fair - 1.0 / dec, "book": "Bovada", "start_utc": START, "is_prop": False,
                 "status_state": "pre"}, **kw)


def rows():
    """Eleven rows that between them hit every branch of the agent's checklist."""
    return [
        _row("nba", "e1", "Harbor", "Dunes", "totals", "", "Over 221.5", 221.5, 0.54, -110),       # 0 passes, loses its game to row 1
        _row("nba", "e1", "Harbor", "Dunes", "spreads", "home", "Harbor -3.5", -3.5, 0.53, -105),   # 1 passes, best in game
        _row("nhl", "e2", "Northmen", "Lakers", "h2h", "home", "Northmen", None, 0.55, -115),      # 2 passes, sharp money
        _row("epl", "e3", "Mills", "Rovers", "h2h", "away", "Rovers", None, 0.49, 102),            # 3 form against
        _row("mlb", "e4", "Pilots", "Owls", "totals", "", "Under 8.5", 8.5, 0.57, -125),           # 4 public side
        _row("nfl", "e5", "Kings", "Foxes", "h2h", "home", "Kings", None, 0.42, 150),              # 5 price too long
        _row("nba", "e7", "Comets", "Bears", "player_points", "", "A. Smith Over 24.5", 24.5, 0.55, -110,
             is_prop=True, player="A. Smith"),                                                      # 6 prop, no form needed
        _row("nfl", "e5", "Kings", "Foxes", "spreads_h1", "home", "Kings -1.5 1H", -1.5, 0.52, -105),  # 7 first half: no form read
        dict(_row("nba", "e9", "Aces", "Jets", "h2h", "home", "Aces", None, 0.5, -110), price=None),  # 8 no price
        _row("nhl", "e8", "Storm", "Pines", "h2h", "away", "Pines", None, 0.47, 105),              # 9 priced too far off the sharp line
        _row("nba", "e10", "Aces", "Jets", "h2h", "home", "Aces", None, 0.56, -120),               # 10 passes, line moved its way
    ]


FORM = {("Harbor", "totals", "over"): "supports", ("Harbor", "spreads", "home"): "supports",
        ("Northmen", "h2h", "home"): "supports", ("Mills", "h2h", "away"): "contradicts",
        ("Pilots", "totals", "under"): "supports", ("Kings", "h2h", "home"): "neutral",
        ("Aces", "h2h", "home"): "supports"}
SPLITS = {("Northmen", "h2h", "home"): {"read": "sharp", "bets": 41.0, "handle": 63.0},
          ("Pilots", "totals", "under"): {"read": "public", "bets": 71.0, "handle": 48.0}}
OPENERS = {("e10", "h2h", "home"): {"fair": 0.52, "point": None, "age_h": 5.0}}


class Calls:
    """Counts what was fetched, so a test can see that nothing extra was."""
    def __init__(self):
        self.n = {}

    def hit(self, name, value=None):
        self.n[name] = self.n.get(name, 0) + 1
        return value


def fetchers(calls=None, fail=()):
    calls = calls or Calls()

    def mk(name, value):
        def f(*a):
            calls.hit(name)
            if name in fail:
                raise OSError(name)
            return value(*a) if callable(value) else value
        return f
    return {"splits": mk("splits", lambda sp: {"sport": sp}), "form": mk("form", lambda sp: []),
            "injuries": mk("injuries", lambda sp: None), "probables": mk("probables", lambda sp: None),
            "weather": mk("weather", lambda *a: None),
            "opener": mk("opener", lambda ev, mk_, side, fair, pt: OPENERS.get((ev, mk_, side)))}


@contextlib.contextmanager
def patched():
    """apis.form and apis.splits answer from FORM and SPLITS instead of parsing real feeds."""
    from apis import form as F, splits as S
    keep = (F.recent, F.check_pick, S.for_pick)
    F.recent = lambda games, sp: games
    F.check_pick = lambda recent, home, away, market, side, point: (
        {"verdict": FORM[(home, market, side)], "text": f"{home} form {FORM[(home, market, side)]}"}
        if (home, market, side) in FORM else None)
    S.for_pick = lambda table, home, away, market, side, point: SPLITS.get((home, market, side))
    try:
        yield
    finally:
        F.recent, F.check_pick, S.for_pick = keep
