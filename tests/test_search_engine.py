"""Families, the walk-forward and the scorecard of the strategy search."""
import os
import random
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.search import data as D  # noqa: E402
from backtest.search import engine as E  # noqa: E402
from backtest.search import evaluate as V  # noqa: E402
from backtest.search import loop as L  # noqa: E402
from backtest.search import strategies as S  # noqa: E402
from backtest.search.config import Config, Targets  # noqa: E402

CFG = Config(min_train_bets=20)


def offers(n_days=900, per_day=6, edge=0.0, seed=0):
    """Two-way games at 1.95. `edge` moves the true chance of the side whose own-model number is high."""
    rng, rows = np.random.default_rng(seed), []
    for d in range(n_days):
        day = str(np.datetime64("2020-01-01") + d)
        for k in range(per_day):
            m = rng.normal(0, .1)
            p = .5 + (edge if m > 0 else -edge)
            home = rng.random() < p
            for side, s in (("home", 1), ("away", -1)):
                w = float(home == (s == 1))
                rows.append(dict(game=f"{day}|{k}", league="E0", sport="soccer", market="h2h", side=side, point=np.nan, when="close",
                                 day=day, slot=12.0 + k % 3, book=1.95, shop=1.98, second=1.95, fair=.5, sharp=.5, fav=side == "home",
                                 win=w, lose=1 - w, move=s * 5 * m, close_fair=np.nan, ew=.5 + s * m, el=.5 - s * m, sw=np.nan, sl=np.nan,
                                 rate25=.5, rate5=.5, h2h=np.nan, crowd=side == "away", rest=side == "home"))
    return pd.DataFrame(rows)


MODEL = S.Family(signals=("model",), when="close", market="h2h")


# ---------------------------------------------------------------- families
def test_every_family_offered_is_allowed():
    rng = random.Random(1)
    pool = S.seeds("soccer")
    fs = pool + [S.random_family(rng, "soccer") for _ in range(400)] + [S.mutate(rng, rng.choice(pool), "soccer") for _ in range(400)] \
        + [S.cross(rng, *rng.sample(pool, 2), "soccer") for _ in range(200)]
    for f in fs:
        assert S.allowed(f), f
        assert S.Family.from_dict(f.to_dict()) == f
        if f.when == "early":
            assert not {"toward", "away"} & set(f.signals)
        if f.tune == "clv":
            assert f.when == "early" and f.market in ("h2h", "totals")
        assert 1 <= len(f.signals) <= 3 and 1 <= len(S.grid(f)) <= 400
    assert all(f.price == "book" and f.when == "close" for f in S.seeds("us") + [S.random_family(rng, "us") for _ in range(100)])


def test_window_options_are_used():
    for cfg in (Config(windows=("expanding",)), Config(windows=("rolling",), trains=(36,)), Config(trains=(6, 18))):
        rng = random.Random(3)
        first = L.first_round(rng, cfg, "soccer")
        fs = first + L.next_round(rng, cfg, "soccer", first, set(first))
        assert len(fs) == len(first) + cfg.per_round
        for f in fs:
            assert f.window in cfg.windows and (f.window == "expanding" or f.train in cfg.trains), f


def test_score_counts_a_weekend_once():
    x = np.array([1.0, 1, 1, 1, -1, -1])
    assert abs(V.z_score(x, np.array([1, 1, 1, 1, 2, 3])) - 2 / 18 ** .5) < 1e-12


def test_same_seed_same_families():
    a, b = ([S.random_family(random.Random(5), "soccer") for _ in range(3)] for _ in range(2))
    assert a == b


# ---------------------------------------------------------------- walk-forward
def test_one_bet_a_game_and_eight_a_day():
    P = E.Pool(offers(per_day=12))
    both = S.Family(("value",), market="h2h", price="shop")               # both sides of every game pass
    r = E.walk(P, both, np.ones(len(P.t)), CFG)
    b = P.t.iloc[r.idx]
    assert len(b) and not b.game.duplicated().any() and b.day.value_counts().max() == 8


def test_later_results_never_change_an_earlier_choice():
    t = offers(edge=.05)
    P = E.Pool(t)
    pl = P.pl("book")
    for w, tr in (("rolling", 12), ("rolling", 24), ("expanding", 12)):
        f = S.Family(signals=("model", "toward"), when="close", market="h2h", window=w, train=tr)
        a = E.walk(P, f, pl, CFG)
        for k, (month, _) in enumerate(a.periods):
            # wild results from this month on, different for each row, would swing any choice that saw them
            wild = np.where(P.month >= month, np.random.default_rng(k).normal(0, 500, len(pl)), pl)
            b = E.walk(P, f, wild, CFG)
            assert b.picks[:k + 1] == a.picks[:k + 1]
    assert a.periods[0][0] == P.month.min() + 12


def test_training_months():
    assert E.train_months("rolling", 12, 0, 30) == (18, 30)
    assert E.train_months("rolling", 24, 10, 30) == (10, 30)
    assert E.train_months("expanding", 12, 0, 30) == (0, 30)


def test_sits_out_when_training_shows_nothing():
    P = E.Pool(offers())
    r = E.walk(P, MODEL, np.full(len(P.t), -1.0), CFG)
    assert len(r.idx) == 0 and set(r.picks) == {-1}


def test_kelly_and_ladder_stakes_stay_in_bounds():
    P = E.Pool(offers(edge=.05))
    for how, top in (("flat", 1), ("ladder", 3), ("kelly", 3)):
        r = E.walk(P, S.Family(signals=("model",), when="close", market="h2h", stake=how), P.pl("book"), CFG)
        assert len(r.stake) and r.stake.min() >= .25 and r.stake.max() <= top


# ---------------------------------------------------------------- scorecard
def test_scorecard_by_hand():
    pnl = np.array([1.0, -1, -1, 0, -1, 2, .5])
    s = V.stats(pnl, np.ones(7), np.array([2.0, 2, 2, 2, 2, 3, 1.5]))
    assert (s["bets"], s["won"], s["lost"], s["pushed"]) == (7, 3, 3, 1)
    assert s["profit"] == .5 and abs(s["roi"] - .5 / 7) < 1e-12 and s["win_rate"] == .5
    assert s["drawdown"] == 3 and s["losing_streak"] == 3            # the push neither adds to nor ends the streak
    assert abs(s["profit_factor"] - 3.5 / 3) < 1e-12
    assert V.stats(np.array([]), np.array([]), np.array([]))["bets"] == 0
    assert V.stats(np.array([-1.0, 1.0]), np.ones(2), np.full(2, 2.0))["drawdown"] == 1      # a loss at the start counts


def test_targets():
    s = dict(bets=400, profit=30, roi=.075, profit_factor=1.2, drawdown=20, losing_streak=9, second_profit=3)
    assert V.misses(s, Targets()) == []
    assert V.misses(dict(s, bets=299, second_profit=-1), Targets()) == ["bets", "second_profit"]


# ---------------------------------------------------------------- the search
def test_search_finds_a_planted_edge_and_not_noise():
    cfg = Config(min_train_bets=20, rounds=3, per_round=6, luck_runs=12, targets=Targets(bets=300, roi=.03, drawdown=80, streak=30))
    P = E.Pool(offers(edge=.09, n_days=700))
    bar = L.bar(L.luck(P, cfg, "soccer"), cfg)
    h = L.search(P, cfg, "soccer", bar=bar)
    assert h.met and "model" in h.best["family"]["signals"] or "toward" in h.best["family"]["signals"]
    keys = [str(c["family"]) for c in h.tried]
    assert len(keys) == len(set(keys)) == h.count
    N = E.Pool(offers(edge=0, n_days=700, seed=4))
    n = L.search(N, cfg, "soccer", bar=L.bar(L.luck(N, cfg, "soccer"), cfg))
    assert not n.met and n.rounds == 3


def early(shift, seed=0, n_days=700):
    """Early offers whose closing fair price moves `shift` towards the side our model likes. Results are pure chance."""
    t = offers(edge=0.0, n_days=n_days, seed=seed).assign(when="early", move=np.nan)
    rng = np.random.default_rng(seed + 50)
    noise = np.repeat(rng.normal(0, .02, len(t) // 2), 2) * np.where(t.side == "home", 1, -1)
    return t.assign(close_fair=.5 + noise + np.where(t.ew > .5, shift, -shift))


def test_ranking_on_the_close_finds_a_better_price_and_not_noise():
    cfg = Config(min_train_bets=20, rounds=3, per_round=8, luck_runs=12, rank="clv", targets=Targets(roi=-1, profit=-1e9, profit_factor=0, drawdown=1e9, streak=99))
    P = E.Pool(early(.03))
    h = L.search(P, cfg, "soccer", bar=L.bar(L.luck(P, cfg, "soccer"), cfg))
    assert h.met and h.best["stats"]["clv"] > 0 and h.best["family"]["when"] == "early"
    N = E.Pool(early(0, seed=3))
    assert not L.search(N, cfg, "soccer", bar=L.bar(L.luck(N, cfg, "soccer"), cfg)).met


def test_made_up_closing_prices_favour_nobody():
    t = early(.03, n_days=300)
    P = E.Pool(t)
    x = np.stack([D.null_clv(t, "book", s, P.group) for s in range(800)])
    liked = (t.ew > .5).to_numpy()
    assert abs(x[:, liked].mean()) < .001 and .01 < x[0].std() < .1


def test_closest_miss_is_one_that_met_the_profit_targets():
    a = dict(stats=dict(score=9.0, bets=150), misses=["bets"])
    b = dict(stats=dict(score=2.0, bets=500), misses=[])
    assert L.closest([a, b]) is b and L.closest([a]) is a


def test_luck_runs_ignore_real_results():
    cfg = Config(min_train_bets=20, rounds=2, per_round=4, luck_runs=3)
    t = offers(n_days=500)
    u = t.assign(win=t.lose, lose=t.win)
    a, b = L.luck(E.Pool(t), cfg, "soccer"), L.luck(E.Pool(u), cfg, "soccer")
    assert a.shape == (3, 2) and np.allclose(a, b) and (np.diff(a, axis=1) >= 0).all()


def test_nothing_is_scored_before_the_window():
    P = E.Pool(offers(edge=.09))
    a, b = (E.walk(P, MODEL, P.pl("book"), Config(min_train_bets=20, score_from=x)) for x in ("", "2021-08-01"))
    assert P.t.day.iloc[a.idx].min() < "2021-08-01" <= P.t.day.iloc[b.idx].min() < "2021-09-01"
    assert b.periods[0][0] == 2021 * 12 + 7 and len(b.idx) > 50


def test_empty_months_are_quiet_not_lost():
    t = offers(edge=.09)
    P = E.Pool(t[(t.day < "2020-06-01") | (t.day >= "2021-06-01")])
    r = E.walk(P, MODEL, P.pl("book"), Config(min_train_bets=20, first_train=1))
    days = P.t.day.iloc[r.idx]
    assert len(r.idx) and not days.between("2020-06-01", "2021-05-31").any() and (days >= "2021-06-01").any()
