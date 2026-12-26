"""The scoring window: where seasons are cut, and that the luck check can tell an edge from none."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import lab as L, window as W  # noqa: E402


def test_seasons_are_cut_on_august_first():
    assert [W.season(d) for d in ("2023-08-01", "2024-07-31", "2024-08-01", "2099-12-01")] == ["2023-24", "2023-24", "2024-25", "2099-00"]
    assert W.in_window("2023-08-01") and not W.in_window("2023-07-31")


def test_by_season_adds_up_on_what_was_staked():
    t = W.by_season(["2024-07-31", "2024-08-01", "2026-01-05", "2025-08-02"], [1.0, -2.0, 3.0, -1.0], [1, 2, 3, 1])
    assert t.season.tolist() == ["2023-24", "2024-25", "2025-26"] and t.bets.tolist() == [1, 1, 2]
    assert t.units.tolist() == [1.0, -2.0, 2.0] and t.roi.tolist() == [100.0, -100.0, 50.0]
    assert t.loc[2, ["first day", "last day"]].tolist() == ["2025-08-02", "2026-01-05"]
    assert not len(W.by_season([], [], []))


def test_luck_check():
    dec = np.full(400, 2.0)
    even = np.tile([1.0, -1.0], 200)
    assert .45 < W.luck(dec, even) < .6
    assert W.luck(dec, np.where(np.arange(400) < 240, 1.0, -1.0)) < .001


def test_card_covers_every_bet(capsys):
    c = W.show("x", ["2024-03-01", "2023-10-10", "2025-01-01"], [2.0, 2.0, 3.0], [1.0, -1.0, 2.0])
    assert (c["from"], c["to"], c["bets"], c["units"], len(c["seasons"])) == ("2023-10-10", "2025-01-01", 3, 2.0, 2)
    assert "2023-24" in capsys.readouterr().out and W.show("none", [], [], [])["bets"] == 0


def test_both_stretches_are_joined_and_each_bet_kept_once(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LAB_DIR", str(tmp_path))
    r = lambda g, d: dict(game_id=g, market="h2h", side="home", point=None, day=d)  # noqa: E731
    L.save("two_years", {"rows": [r("b", "2025-01-01"), r("c", "2025-01-02")]})
    L.save("win_2023", {"rows": [r("old", "2023-07-30"), r("a", "2023-10-10"), r("b", "2025-01-01")]})
    L.save("win_2023_wide", {"rows": [r("wide", "2023-10-10")]})
    assert [x["game_id"] for x in W.us_rows("two_years")] == ["a", "b", "c"]
