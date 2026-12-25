"""Offers and signals for the strategy search: what a bet may know, and when."""
import csv
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.search import data as D  # noqa: E402

TEAMS = ["A", "B", "C", "D"]


def games(n=60, seed=1):
    """A tiny made-up league: two games every four days, all prices sane."""
    rng, out = np.random.default_rng(seed), []
    for i in range(n):
        h, a = [("A", "B"), ("C", "D"), ("B", "C"), ("D", "A"), ("A", "C"), ("B", "D")][i % 6]
        d = np.datetime64("2021-01-01") + (i // 2) * 4
        y, m, dd = str(d).split("-")
        hs, as_ = int(rng.integers(0, 4)), int(rng.integers(0, 3))
        r = {"Date": f"{dd}/{m}/{y}", "Time": "15:00", "HomeTeam": h, "AwayTeam": a, "FTHG": hs, "FTAG": as_,
             "HST": hs + 2, "AST": as_ + 2, "AHh": -0.25, "AHCh": -0.25}
        for c in ("", "C"):
            for b, k in (("B365", 1.0), ("Avg", 1.0), ("PS", 1.02), ("WH", 1.03)):
                for s, p in zip("HDA", (2.1, 3.4, 3.5)):
                    r[f"{b}{c}{s}"] = round(p * k, 2)
            for b in ("B365", "Avg", "P"):
                for s in (">2.5", "<2.5", "AHH", "AHA"):
                    r[f"{b}{c}{s}"] = 1.92
        out.append(r)
    return out


def write(folder, rows, name="E0_2021.csv"):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", newline="") as f:
        w = csv.DictWriter(f, sorted({k for r in rows for k in r}))
        w.writeheader()
        w.writerows(rows)
    return str(folder)


def build(tmp_path, rows, tag="x"):
    return D.soccer_offers(write(tmp_path / tag, rows), start="2021-01-01")


KNOWN = ["book", "shop", "fair", "sharp", "ew", "el", "sw", "sl", "rate25", "rate5", "h2h", "crowd", "rest", "point"]


def same(a, b, cols):
    return all(np.allclose(a[c].astype(float), b[c].astype(float), equal_nan=True) for c in cols)


def test_an_early_bet_knows_no_closing_price(tmp_path):
    g = games()
    a = build(tmp_path, g, "a")
    for r in g:
        r.update({"B365CH": 1.9, "AvgCH": 1.95, "PSCH": 1.97, "AvgCA": 4.0, "AHCh": -0.5, "AvgC>2.5": 1.8, "AvgC<2.5": 2.05})
    b = build(tmp_path, g, "b")
    ea, eb = a[a.when == "early"].reset_index(drop=True), b[b.when == "early"].reset_index(drop=True)
    assert len(ea) == len(eb) > 0 and same(ea, eb, KNOWN)
    assert ea.move.isna().all()


def test_signals_ignore_results_from_the_day_on(tmp_path):
    g = games()
    a = build(tmp_path, g, "a")
    cut = np.datetime64("2021-03-02")
    for r in g:
        d, m, y = r["Date"].split("/")
        if np.datetime64(f"{y}-{m}-{d}") >= cut:
            r.update(FTHG=9, FTAG=0, HST=20, AST=0)
    b = build(tmp_path, g, "b")
    ia, ib = a[a.day <= str(cut)], b[b.day <= str(cut)]
    assert len(ia) and same(ia, ib, KNOWN)
    assert not same(a, b, ["win"])


def test_an_early_bet_does_not_see_the_last_three_days(tmp_path):
    """Weekend prices are saved up to three days ahead, so a result from two days before was not known."""
    g = games()
    for i, r in enumerate(g):
        d = np.datetime64("2021-01-01") + (i // 2) * 2
        y, m, dd = str(d).split("-")
        r["Date"] = f"{dd}/{m}/{y}"
    a = build(tmp_path, g, "a")
    day = "2021-02-10"
    for r in g:
        if r["Date"] == "08/02/2021":
            r.update(FTHG=9, FTAG=0)
    b = build(tmp_path, g, "b")
    pick = lambda t, w: t[(t.day == day) & (t.when == w)]  # noqa: E731
    assert len(pick(a, "early")) and same(pick(a, "early"), pick(b, "early"), KNOWN)
    assert not same(pick(a, "close"), pick(b, "close"), ["ew"])


def test_shop_is_the_best_price_another_bookmaker_backs(tmp_path):
    g = games()
    g[40]["WHCH"] = 2.4                             # nobody else is near it
    t = build(tmp_path, g)
    assert (t.shop >= t.book).all() and (t.second <= t.shop).all()
    h = t[(t.market == "h2h") & (t.side == "home")]
    assert h.shop.value_counts().to_dict() == {2.16: 119, 2.14: 1}      # WH 2.16, else Pinnacle 2.14
    assert set(h.second.round(2)) == {2.14}


def test_a_price_nobody_backs_is_not_bettable(tmp_path):
    """bet365 alone at 2.3 while everyone else is near 2.1: stale or mistyped, so the average price is used."""
    g = games()
    for k, v in (("B365H", 2.3), ("AvgH", 2.12)):
        g[40][k] = v
    t = build(tmp_path, g)
    d, m, y = g[40]["Date"].split("/")
    r = t[(t.day == f"{y}-{m}-{d}") & (t.when == "early") & (t.side == "home") & (t.market == "h2h") & t.game.str.endswith(g[40]["HomeTeam"])].iloc[0]
    assert r.book == 2.12 and r.shop == 2.16


def test_fair_price_takes_more_off_longshots():
    p = D.no_vig([1.25, 6.0, 12.0])
    plain = np.array([1 / 1.25, 1 / 6, 1 / 12]) / (1 / 1.25 + 1 / 6 + 1 / 12)
    assert abs(sum(p) - 1) < 1e-9 and p[0] > plain[0] and p[2] < plain[2]
    assert D.no_vig([2.0, None]) is None


def test_pinnacle_is_missing_not_replaced(tmp_path):
    g = games()
    for r in g:
        r["PSCH"] = ""
    t = build(tmp_path, g)
    h = t[t.market == "h2h"]
    assert h[h.when == "close"].sharp.isna().all() and h[h.when == "early"].sharp.notna().all()


def test_a_mistyped_price_drops_the_market(tmp_path):
    g = games()
    g[40]["B365CH"] = 21.0
    g[41]["WHCH"] = 21.0                            # another bookmaker's typo is left out of `shop`
    t = build(tmp_path, g)
    c = t[(t.market == "h2h") & (t.when == "close")]
    ids = sorted(c.game.unique())
    assert len(ids) == 59
    assert c.shop.max() < 5


def test_profit_from_win_and_lose_shares(tmp_path):
    g = games()
    g[50].update(FTHG=1, FTAG=1)
    t = build(tmp_path, g)
    d, m, y = g[50]["Date"].split("/")
    s = t[(t.day == f"{y}-{m}-{d}") & (t.market == "spreads") & (t.when == "close") & t.game.str.endswith(g[50]["HomeTeam"])].set_index("side")
    assert (s.win["home"], s.lose["home"]) == (0.0, 0.5)     # -0.25 at a draw loses half
    assert (s.win["away"], s.lose["away"]) == (0.5, 0.0)


def test_made_up_results_are_a_break_even_game(tmp_path):
    t = build(tmp_path, games())
    for tier in ("book", "shop"):
        runs = np.stack([D.null_pl(t, tier, seed) for seed in range(3000)])
        assert abs(runs.mean(0) / (runs.std(0) / 3000 ** .5)).max() < 5         # every single offer is worth zero
        won = (runs[0] > 0).astype(int)
        assert (np.bincount(D.groups(t), won) == 1).all()                         # one winner a market


def test_us_rows_need_both_sides_and_a_sane_total():
    base = dict(sport="nba", market="h2h", point=None, day="2025-01-01", fair=.5, slot=24.0, fav=False, move=None, h2h=None,
                rate25=.5, rate5=.5, est=.5, crowd_ok=True, rest_ok=False)
    rows = [dict(base, game="a", side="home", dec=1.9, pl=.9), dict(base, game="a", side="away", dec=1.9, pl=-1.0),
            dict(base, game="b", side="home", dec=1.9, pl=.9),
            dict(base, game="c", side="home", dec=3.2, pl=2.2), dict(base, game="c", side="away", dec=3.2, pl=-1.0)]
    t = D.us_offers(rows)
    assert list(t.game.unique()) == ["a"] and t.shop.isna().all() and (t.when == "close").all()
    s = t.set_index("side")
    assert abs(s.win["home"] - 1) < 1e-9 and s.win["away"] == 0 and s.lose["away"] == 1 and s.lose["home"] == 0
