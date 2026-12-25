"""The sport and market ranking: no player props, one bet a game, and no peeking."""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import market_combos as M  # noqa: E402


def test_player_props_are_found_and_game_markets_kept():
    for p in ({"market_family": "prop", "market": "x"}, {"market": "player_points"}, {"market": "batter_hits"}, {"player": "A B", "market": "totals"}):
        assert M.is_player_prop(p)
    for m in ("h2h", "totals", "spreads", "btts", "draw_no_bet", "Team Total"):
        assert not M.is_player_prop({"market": m, "market_family": "game", "player": None})


def test_saved_picks_split(tmp_path, monkeypatch):
    p = [dict(status="win", price_american=-110, market="totals", sport="nba", event_id="1"), dict(status="loss", price_american=150, market="player_points", market_family="prop", sport="nba", event_id="1"),
         dict(status="open", price_american=150, market="h2h", sport="nba", event_id="2")]
    (tmp_path / "x.json").write_text(json.dumps(p))
    monkeypatch.setattr(M, "ROOT", str(tmp_path))
    d = M.saved("x.json")
    assert list(d.prop) == [False, True] and np.allclose(d.pl, [100 / 110, -1])


def _offers():
    rng, rows = np.random.default_rng(0), []
    for m in range(14):
        for g in range(80):
            w = rng.random() < .5
            for s, won in (("home", w), ("away", not w)):
                rows.append(dict(sport="nba", market="h2h", side=s, game=f"{m}-{g}", book=2.0 if s == "home" else 1.9, fair=.5, fav=s == "home", m=m, pl=(1.0 if s == "home" else .9) if won else -1.0))
    return pd.DataFrame(rows)


def test_one_bet_a_game():
    t = _offers()
    for i in M.combos(t).values():
        assert t.game.iloc[i].is_unique
    assert (t.side.iloc[M.combos(t)["nba", "h2h", "best price"]] == "home").all()


def test_the_follower_never_uses_the_month_it_bets():
    t = _offers()
    sets, month, pl = M.combos(t), t.m.to_numpy(), t.pl.to_numpy(float) + .1
    a = [q[:2] for q in M.follow(sets, month, pl, 14) if q[1] <= 9]
    wild = np.where(month >= 9, -50 * pl, pl)
    assert a and a == [q[:2] for q in M.follow(sets, month, wild, 14) if q[1] <= 9]
