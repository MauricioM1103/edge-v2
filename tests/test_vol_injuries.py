"""The injury rule: nothing published at or after midnight of game day may reach a game's features."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest.volatility import injuries as I  # noqa: E402


def _move(day, text, player=1, team="San Diego Padres"):
    return dict(date=day, player=player, team=team, text=text)


ON = "San Diego Padres placed RHP Joe Musgrove on the 15-day injured list retroactive to May 29, 2024. Right elbow inflammation."
OFF = "San Diego Padres activated RHP Joe Musgrove from the 15-day injured list."


def test_mlb_uses_the_day_it_was_published_not_the_retroactive_day():
    m = I.Mlb([_move("2024-06-01", ON)])
    assert m.features("San Diego Padres", "2024-05-31")["out_pitch"] == 0
    assert m.features("San Diego Padres", "2024-06-01")["out_pitch"] == 0          # published that day, maybe after the game began
    assert m.features("San Diego Padres", "2024-06-02")["out_pitch"] == 1


def test_mlb_placed_twice_counts_once_and_never_goes_below_zero():
    m = I.Mlb([_move("2024-06-01", ON), _move("2024-06-03", ON.replace("placed", "transferred").replace("on the 15-day", "from the 15-day injured list to the 60-day")), _move("2024-07-01", OFF),
               _move("2024-07-02", OFF, player=2)])
    assert [m.features("San Diego Padres", d)["out_pitch"] for d in ("2024-06-05", "2024-07-01", "2024-07-02", "2024-07-03")] == [1, 1, 0, 0]
    assert m.features("San Diego Padres", "2025-04-02")["out_pitch"] == 0


def _nfl(rows, qb=None):
    r = pd.DataFrame(rows, columns=["season", "week", "team", "gsis_id", "position", "report_status", "date_modified"])
    g = pd.DataFrame([(2024, 1, "2024-09-08", "SF", "NYJ", "a", "b"), (2024, 2, "2024-09-15", "SF", "NYJ", "c", "b")],
                     columns=["season", "week", "gameday", "home_team", "away_team", "home_qb_id", "away_qb_id"])
    return I.Nfl(r, g)


def test_nfl_stamp_after_midnight_is_ignored_and_no_stamp_means_the_day_before():
    n = _nfl([(2024, 2, "SF", "x", "WR", "Out", "2024-09-13T18:00:00Z"), (2024, 2, "SF", "y", "T", "Out", "2024-09-15T12:00:00Z"),
              (2024, 2, "SF", "z", "CB", "Out", "2024-09-16T03:00:00Z"), (2024, 2, "NYJ", "w", "CB", "Doubtful", None)])
    assert n.features("SF", "2024-09-15")["out_attack"] == 1 and n.features("SF", "2024-09-15")["out_defence"] == 0
    assert n.features("NYJ", "2024-09-15")["out_defence"] == 1
    assert I.known_day_before("2024-09-15") < I.cut("2024-09-15")


def test_nfl_quarterback_is_last_games_starter_not_this_games():
    rows = lambda who: [(2024, 2, "SF", who, "QB", "Out", "2024-09-13T18:00:00Z")]  # noqa: E731
    assert _nfl(rows("a")).features("SF", "2024-09-15")["qb_out"] == 1              # started week 1
    assert _nfl(rows("c")).features("SF", "2024-09-15")["qb_out"] == 0              # week 2's starter is not known yet


def _box(n=12, out_last=("s",)):
    days = [f"2024-11-{d:02d}" for d in range(1, n + 1)]
    return [(d, "Celtics", {"s": 0.0 if d == days[-1] and "s" in out_last else 36.0, "b": 5.0}) for d in days]


def test_nba_absence_counts_only_from_the_next_game_day():
    f = I.Absent.box(_box())
    assert f.features("Celtics", "2024-11-12")["missing"] == 0                      # missing today is not known this morning
    assert np.isclose(f.features("Celtics", "2024-11-13")["missing"], 36 / 240)


def test_nba_box_scores_put_coachs_decision_next_to_everyone():
    who = [["a", 35.0, False, "COACH'S DECISION"], ["b", 0.0, True, "COACH'S DECISION"], ["c", 0.0, True, "LEFT KNEE SORENESS"]]
    m = I.minutes(who)
    assert m["a"] == 35 and m["b"] > 0 and m["c"] == 0                            # b was fit but not used, c was hurt


def _everything(change=False):
    """Both kinds of source; with `change`, everything published from June 10 (or November 10) on is rewritten."""
    r = np.random.default_rng(3)
    late = lambda d: change and d >= ("2024-11-10" if d >= "2024-09" else "2024-06-10")  # noqa: E731
    moves = [_move(f"2024-06-{d:02d}", ON if late(f"2024-06-{d:02d}") or r.random() < .6 else OFF, player=int(r.integers(9)) + (100 if late(f"2024-06-{d:02d}") else 0)) for d in range(1, 21) for _ in range(3)]
    box = [(d, t, {k: (0.0 if late(d) else v) for k, v in w.items()}) for d, t, w in _box(14, ())]
    return I.Mlb(moves), I.Absent.box(box)


def test_rewriting_the_future_changes_nothing_before_it():
    a, b = _everything(), _everything(True)
    for i, (team, days) in enumerate((("San Diego Padres", [f"2024-06-{d:02d}" for d in range(1, 11)]), ("Celtics", [f"2024-11-{d:02d}" for d in range(1, 11)]))):
        assert [a[i].features(team, d) for d in days] == [b[i].features(team, d) for d in days]


def test_that_check_catches_a_cheat(monkeypatch):
    monkeypatch.setattr(I, "cut", lambda day: I.midnight(day) + 86400)              # reads game day itself
    a, b = _everything(), _everything(True)
    assert a[1].features("Celtics", "2024-11-10") != b[1].features("Celtics", "2024-11-10")
    assert a[0].features("San Diego Padres", "2024-06-10") != b[0].features("San Diego Padres", "2024-06-10")


def test_moved_teams_keep_their_reports():
    from backtest.volatility import games as G
    r = pd.DataFrame([(2018, 3, "OAK", "x", "WR", "Out", "2018-09-21T18:00:00Z")], columns=["season", "week", "team", "gsis_id", "position", "report_status", "date_modified"])
    g = pd.DataFrame([(2018, 3, "2018-09-23", "MIA", "OAK", "a", "b")], columns=["season", "week", "gameday", "home_team", "away_team", "home_qb_id", "away_qb_id"])
    assert G.nfl_source(r, g).features("Las Vegas Raiders", "2018-09-23")["out_attack"] == 1
