"""The runner: outputs, the clean reproduction and the one-time sealed test."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from backtest.search import report as R  # noqa: E402
from backtest.search import engine as E  # noqa: E402
from backtest.search import loop as L  # noqa: E402
from backtest.search.config import Config, Targets  # noqa: E402
from test_search_engine import offers  # noqa: E402

CFG = Config(min_train_bets=20, rounds=2, per_round=5, luck_runs=4, targets=Targets(roi=.02, drawdown=200, streak=40))


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("s"))
    P = E.Pool(offers(edge=.09, n_days=700))
    runs = L.luck(P, CFG, "soccer")
    h = L.search(P, CFG, "soccer", bar=L.bar(runs, CFG))
    R.save(out, P, CFG, "soccer", h, runs)
    return out, P, h


def test_outputs(ran):
    out, P, h = ran
    best = json.load(open(os.path.join(out, "best.json")))
    bets = pd.read_csv(os.path.join(out, "bets.csv"))
    assert best["met"] == h.met and best["stats"]["bets"] == len(bets)
    assert abs(bets.pnl.sum() - best["stats"]["profit"]) < 1e-6 and abs(bets.units.iloc[-1] - best["stats"]["profit"]) < 1e-6
    for f in ("equity.png", "tried.csv", "by_season.csv", "by_period.csv"):
        assert os.path.getsize(os.path.join(out, f)) > 0
    assert len(pd.read_csv(os.path.join(out, "tried.csv"))) == h.count == best["tried"]
    assert best["rules"] and best["now"]


def test_any_family_tried_can_be_written_up(ran, tmp_path):
    out, P, h = ran
    i = next(k for k, c in enumerate(h.tried) if c["stats"]["bets"] > 100)
    b = R.show(out, str(tmp_path), P, i, np.zeros((3, 1)))
    assert b["family"] == h.tried[i]["family"] and not b["met"] and b["tried"] == h.count
    assert R.reproduce(str(tmp_path), P)["same"]


def test_reproduce_needs_only_the_rules_and_the_prices(ran):
    out, P, _ = ran
    assert R.reproduce(out, P)["same"]
    b = pd.read_csv(os.path.join(out, "bets.csv"))
    b.loc[0, "pnl"] += 1
    b.to_csv(os.path.join(out, "bets.csv"), index=False)
    assert not R.reproduce(out, P)["same"]


def test_final_opens_once_and_only_for_a_winner(ran, tmp_path):
    out, P, h = ran
    best = json.load(open(os.path.join(out, "best.json")))
    opened = []

    def sealed():
        opened.append(1)
        assert os.path.exists(tmp_path / "final_record.json")     # what is being tested is on file before looking
        return offers(edge=.09, n_days=700, seed=9)
    json.dump(dict(best, met=False), open(tmp_path / "best.json", "w"))
    with pytest.raises(SystemExit):
        R.final(str(tmp_path), P, sealed, str(tmp_path / "final_record.json"), sealed_games=4200)
    json.dump(dict(best, met=True), open(tmp_path / "best.json", "w"))
    with pytest.raises(SystemExit):
        R.final(str(tmp_path), P, sealed, str(tmp_path / "final_record.json"), sealed_games=5)          # too few games to tell anything
    assert not opened
    r = R.final(str(tmp_path), P, sealed, str(tmp_path / "final_record.json"), sealed_games=4200)
    assert opened == [1] and r["confirmed"] and r["stats"]["bets"] > 300
    with pytest.raises(SystemExit):                              # another folder does not get another look
        R.final(out, P, sealed, str(tmp_path / "final_record.json"), sealed_games=4200)
    assert opened == [1]


def test_the_bar_cannot_be_lowered_afterwards():
    from tools import search_run as T
    a = T.space(Config(), "x")
    assert a == T.space(Config(), "x")
    for c in (Config(luck_pct=50), Config(targets=Targets(roi=0.0)), Config(rank="clv")):
        assert T.space(c, "x") != a
    assert T.space(Config(), "other prices") != a


def test_final_refits_nothing(ran, tmp_path):
    out, P, _ = ran
    best = json.load(open(os.path.join(out, "best.json")))
    from backtest.search.strategies import Family
    t = offers(edge=.09, n_days=700, seed=9)
    a = E.replay(E.Pool(t), Family.from_dict(best["family"]), best["picks"], best["periods"], CFG)
    b = E.replay(E.Pool(t.assign(win=t.lose, lose=t.win)), Family.from_dict(best["family"]), best["picks"], best["periods"], CFG)
    assert np.array_equal(a.idx, b.idx)


def test_the_command_line_end_to_end(tmp_path, monkeypatch, capsys):
    from tools import search_run as T
    monkeypatch.setattr(T, "BASE", str(tmp_path))
    offers(edge=.09, n_days=500).to_pickle(tmp_path / "soccer.pkl")
    conf = tmp_path / "c.json"
    json.dump(dict(rounds=2, per_round=3, luck_runs=2, min_train_bets=20), open(conf, "w"))

    def go(*a):
        monkeypatch.setattr(sys, "argv", ["search_run.py", *a, "--config", str(conf), "--jobs", "1", "--since", "2020-08-01"])
        T.main()
        return capsys.readouterr().out
    with pytest.raises(SystemExit, match="Run `luck` first"):
        go("run")
    assert "bar" in go("luck") and "Scope soccer" in go("run") and "'same': True" in go("reproduce")
    json.dump(dict(rounds=2, per_round=3, luck_runs=2, min_train_bets=20, targets=dict(roi=0.0)), open(conf, "w"))
    with pytest.raises(SystemExit, match="Run `luck` first"):          # a target loosened afterwards needs new luck runs
        go("run")
