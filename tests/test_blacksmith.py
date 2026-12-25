"""The Blacksmith five-check sweep (backtest/blacksmith.py)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import blacksmith as B  # noqa: E402


def test_hits_and_quarter_lines():
    # my score, their score
    assert B.profit("h2h", "home", None, 2.5, 2, 1) == 1.5
    assert B.profit("h2h", "draw", None, 3.4, 1, 1) == 3.4 - 1
    assert B.profit("totals", "over", 2.5, 1.9, 1, 1) == -1
    assert B.profit("totals", "under", 2.0, 1.9, 1, 1) == 0
    assert abs(B.profit("spreads", "home", -0.25, 2.0, 1, 1) + 0.5) < 1e-9     # half pushed, half lost
    assert abs(B.profit("spreads", "away", 0.25, 2.0, 1, 1) - 0.5) < 1e-9


def _hist():
    H = B.History()
    for i in range(6):
        H.add(f"2025-01-{i + 1:02d}", "A", "B", 3, 1)
    return H


def test_history_never_sees_the_same_day_or_later():
    H = _hist()
    assert len(H.last("A", "2025-01-03", 25)) == 2
    assert len(H.meets("A", "B", "2025-01-06")) == 5
    assert H.rest("A", "2025-01-08") == 1          # one full day off


def test_hit_rate_uses_both_teams():
    H = _hist()
    assert H.hit_rate("h2h", "home", None, "A", "B", "2025-02-01", 25) == 1.0
    assert H.hit_rate("h2h", "away", None, "A", "B", "2025-02-01", 25) == 0.0
    assert H.hit_rate("totals", "over", 3.5, "A", "B", "2025-02-01", 25) == 1.0


def test_estimate_favours_the_better_team_and_sums_to_one():
    H = _hist()
    for sport in ("nba", "soccer"):
        h = H.estimate(sport, "h2h", "home", None, 2.0, "A", "B", "2025-02-01")
        a = H.estimate(sport, "h2h", "away", None, 2.0, "A", "B", "2025-02-01")
        d = H.estimate(sport, "h2h", "draw", None, 2.0, "A", "B", "2025-02-01") if sport == "soccer" else 0.0
        assert h > a
        assert abs(h + a + d - 1) < 1e-6


def _table(n=4):
    # two games on one day, two sides each
    rows = []
    for g in range(n // 2):
        for s, (side, dec) in enumerate((("home", 1.8), ("away", 2.1))):
            rows.append(dict(game=f"g{g}", sport="nba", market="h2h", side=side, point=None, day="2025-03-01", dec=dec,
                             pl=dec - 1 if s else -1.0, fair=0.5, fav=s == 0, est=0.55,
                             h2h=1.0, rate25=1.0, rate5=1.0, move=2.0, crowd_ok=s == 1, rest_ok=True))
    return B.Table(rows)


def test_select_one_bet_a_game_and_day_cap():
    T = _table(40)
    idx, checks = B.select(T, dict(B.DEFAULT, need=3))
    assert len(idx) == B.DAY_BETS
    assert len(set(T.game[idx])) == len(idx)
    assert (checks == 5).all() and (T.dec[idx] == 2.1).all()       # the side with more checks wins its game


def test_selection_ignores_results():
    T = _table(40)
    a, _ = B.select(T, dict(B.DEFAULT, need=3))
    T.pl[:] = -T.pl
    b, _ = B.select(T, dict(B.DEFAULT, need=3))
    assert (a == b).all()


def test_unknown_line_does_not_pass():
    T = _table(2)
    T.move[:] = np.nan
    _, c = B.select(T, dict(B.DEFAULT, need=3))
    assert (c == 4).all()


def test_ladder_stakes():
    assert list(B.stakes(np.array([2, 3, 4, 5]), "ladder")) == [1, 1, 2, 3]
    assert list(B.stakes(np.array([2, 5]), "flat")) == [1, 1]


def test_sealed_rows_are_cut_off():
    T = _table(4)
    T.day[2:] = "2026-03-01"
    assert len(T.where(T.day < B.SEALED)) == 2


def test_walk_forward_choice_uses_past_months_only():
    # variant 0 good early then bad, variant 1 the reverse
    net = np.array([[5, 5, -9, -9.0], [-1, -1, 9, 9.0]])
    n = np.full((2, 4), 200)
    pick = B.walk_choice(net, n, first=1, min_past=150)
    assert pick[:2] == [0, 0]
    # at month 3 the past totals are 5+5-9=1 against 7
    assert pick[2] == 1


def test_null_results_match_the_market_chance():
    T = _table(40)
    sim = B.null_results(T, 400, seed=1)
    assert sim.shape == (40, 400)
    assert abs((sim > 0).mean() - 0.5) < 0.03
    assert ((sim[0] > 0) != (sim[1] > 0)).all()                    # one side of a game wins, never both


# --- from the review before the sealed games were opened
def test_soccer_handicap_favourite_is_the_side_giving_goals():
    assert B.gives_goals(-0.5, False) and not B.gives_goals(0.5, True)
    assert B.gives_goals(0.0, True) and not B.gives_goals(0.0, False)      # level line: the likelier winner


def test_quarter_line_counts_half_results_in_the_hit_rate():
    H = B.History()
    for i in range(6):
        H.add(f"2025-01-{i + 1:02d}", "A", "B", 1, 1)
    assert H.hit_rate("spreads", "home", -0.25, "A", "B", "2025-02-01", 25) == 0.25


def test_renamed_teams_share_one_record():
    assert B.canon("Oakland Athletics") == B.canon("Athletics")


def test_preseason_games_are_left_out():
    assert B.preseason("nhl", "2025-09-25") and not B.preseason("nhl", "2025-11-01")
    assert not B.preseason("ncaaf", "2025-08-30")


def test_day_cap_fills_in_kickoff_order():
    T = _table(40)
    T.slot[:] = [20 - int(g[1:]) for g in T.game]                  # later-listed games kick off first
    idx, _ = B.select(T, dict(B.DEFAULT, need=3))
    assert set(T.game[idx]) == {f"g{i}" for i in range(12, 20)}


def test_weeks_without_a_game_still_count():
    T = _table(4)
    T.sport[:] = "soccer"
    T.day[:2] = "2025-01-06"
    T.day[2:] = "2025-01-27"
    assert len(B.week_list(T, "soccer")) == 4


def test_us_line_check_has_one_setting():
    assert {v["line"] for v in B.variations() if v["scope"] in B.US + ("us",)} == {"steady"}
