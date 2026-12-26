"""Files a run leaves behind, the clean reproduction, and the one-time sealed test."""
from __future__ import annotations

import json
import math
import os
from typing import Callable

import numpy as np
import pandas as pd

from backtest import window as W
from backtest.search import engine as E
from backtest.search import evaluate as V
from backtest.search import strategies as S
from backtest.search.config import Config, Targets

WORDS = {
    "value": "price x average fair chance - 1", "sharp": "price x Pinnacle fair chance - 1", "model": "expected return by the goal model",
    "shots": "expected return by the shots-on-target model", "form25": "last-25 hit rate over break-even",
    "form5": "last-5 hit rate over break-even", "cold5": "break-even over last-5 hit rate", "meetings": "head-to-head hit rate over break-even",
    "toward": "points of chance the line moved this way", "away": "points of chance the line moved the other way",
    "crowd": "not the public's usual side", "rest": "the rested side"}


def _path(out, *p):
    return os.path.join(out, *p)


def _dump(path, d):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x))


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def month(m: int) -> str:
    return f"{m // 12}-{m % 12 + 1:02d}"


def rules(f: S.Family) -> list:
    """The method in words."""
    tier = "bet365's" if f.price == "book" else "the best named bookmaker's (backed by a second within 3%)"
    return [f"Scope {f.scope}, market {f.market}, side {f.side}.",
            f"Bet at {tier} {'first saved' if f.when == 'early' else 'closing'} price.",
            "Needs all of: " + "; ".join(f"{s} ({WORDS[s]})" for s in f.signals) + ". Thresholds and price band are set again every period.",
            f"One bet a game, ranked by {f.signals[0]}; stake {f.stake}.",
            f"Settings tuned on {f.tune}, {f.window} window" + (f" of {f.train} months." if f.window == "rolling" else ".")]


def setting(f: S.Family, k: int) -> str:
    if k < 0:
        return "sit out"
    g = S.grid(f)[k]
    return ", ".join(f"{s} >= {t:g}" for s, t in zip(f.signals, g["th"])) + f", price {g['band'][0]:g} to {g['band'][1]:g}"


def bets_table(P: E.Pool, f: S.Family, r: E.Result) -> pd.DataFrame:
    odds = getattr(P, f.price)[r.idx]
    b = P.t.iloc[r.idx][["day", "league", "game", "market", "side", "point", "when"]].reset_index(drop=True)
    b["odds"], b["stake"], b["pnl"] = odds, r.stake, P.pl(f.price)[r.idx] * r.stake
    b["clv"] = odds * P.close_fair[r.idx] - 1
    b["units"] = b.pnl.cumsum()
    return b


def _plot(out, b, title, runs_z=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=140)
    d = pd.to_datetime(b.day)
    ax.plot(d, b.units, color="#2a78d6", lw=2)
    ax.axhline(0, color="#8a8a85", lw=1)
    ax.set_title(title, loc="left", fontsize=11)
    ax.set_ylabel("Units won")
    ax.grid(axis="y", color="#e5e5e0", lw=.7)
    ax.spines[["top", "right", "left"]].set_visible(False)
    if len(b):
        ax.annotate(f"{b.units.iloc[-1]:+.1f}u", (d.iloc[-1], b.units.iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def _tables(out, b, prefix=""):
    b = b.assign(season=b.day.map(W.season), quarter=b.day.str[:4] + "Q" + ((b.day.str[5:7].astype(int) + 2) // 3).astype(str))
    for by, name in (("season", "by_season"), ("quarter", "by_period"), ("league", "by_league"), ("market", "by_market")):
        V.table(b, by).to_csv(_path(out, f"{prefix}{name}.csv"))


def save(out: str, P: E.Pool, cfg: Config, pool: str, h, runs: np.ndarray, log: bool = True):
    """Write everything about a run. The best family is the winner, or the closest miss when h.met is False."""
    os.makedirs(out, exist_ok=True)
    f = S.Family.from_dict(h.best["family"])
    r = E.walk(P, f, P.pl(f.price), cfg)
    b = bets_table(P, f, r)
    lo, hi = V.roi_range(b.day, b.pnl, b.stake) if len(b) else (0.0, 0.0)
    best = dict(met=h.met, pool=pool, family=f.to_dict(), rules=rules(f), now=setting(f, r.latest), latest=r.latest, picks=r.picks, periods=r.periods,
                schedule=[dict(start=month(a), end=month(z - 1), setting=setting(f, k)) for k, (a, z) in zip(r.picks, r.periods)],
                stats=h.best["stats"], misses=h.best["misses"], roi_low=lo, roi_high=hi, tried=h.count, rounds=h.rounds,
                bar=float(np.percentile(runs[:, -1], cfg.luck_pct)), luck_share=float((runs[:, -1] >= h.best["stats"]["score"]).mean()),
                luck_runs=len(runs), games=int(P.t.game.nunique()), config=cfg.to_dict())
    _dump(_path(out, "best.json"), best)
    b.to_csv(_path(out, "bets.csv"), index=False)
    if log:
        pd.DataFrame([dict(round=c["round"], **{k: "+".join(v) if k == "signals" else v for k, v in c["family"].items()}, **c["stats"],
                           misses=" ".join(c["misses"])) for c in h.tried]).to_csv(_path(out, "tried.csv"), index=False)
    if len(b):
        _tables(out, b)
    _plot(_path(out, "equity.png"), b, f"Walk-forward units, {'met the targets' if h.met else 'not confirmed'}: {' + '.join(f.signals)}")
    return best


def show(src: str, out: str, P: E.Pool, row: int, runs: np.ndarray) -> dict:
    """Write up any family from tried.csv (row counted from 0). It is a look, never a pass: met is always False."""
    from backtest.search import loop as L
    d, t = _read(_path(src, "best.json")), pd.read_csv(_path(src, "tried.csv"))
    cfg, x = _config(d["config"]), t.iloc[row]
    f = S.Family(**{**{k: x[k] for k in ("scope", "market", "side", "when", "price", "stake", "tune", "window")},
                    "signals": tuple(x["signals"].split("+")), "train": int(x["train"])})
    h = L.History(tried=[None] * len(t), best=L.judge(P, f, cfg), met=False, rounds=int(t["round"].max()))
    return save(out, P, cfg, d["pool"], h, runs, log=False)


def _config(d) -> Config:
    d = dict(d)
    return Config(**{**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items() if k != "targets"}, "targets": Targets(**d["targets"])})


def reproduce(out: str, P: E.Pool) -> dict:
    """Rebuild every bet from best.json and the prices, with no search and no tuning, and compare with bets.csv."""
    d = _read(_path(out, "best.json"))
    f = S.Family.from_dict(d["family"])
    b = bets_table(P, f, E.replay(P, f, d["picks"], d["periods"], _config(d["config"])))
    old = pd.read_csv(_path(out, "bets.csv"))
    same = len(old) == len(b) and list(old.game) == list(b.game) and list(old.side) == list(b.side) and np.allclose(old.pnl, b.pnl)
    return dict(same=bool(same), stats=V.stats(b.pnl, b.stake, b.odds))


def final(out: str, P: E.Pool, load: Callable[[], pd.DataFrame], rec: str, sealed_games: int, roi: float = 0.05) -> dict:
    """The one look at the sealed games: same family, same settings in the same periods, nothing chosen.
    `rec` is one fixed file for all searches, so a second search does not get a second look."""
    if os.path.exists(rec):
        raise SystemExit("The sealed games were already opened: " + rec)
    d = _read(_path(out, "best.json"))
    if not d["met"]:
        raise SystemExit("No candidate met the targets, so the sealed games stay closed.")
    f, cfg = S.Family.from_dict(d["family"]), _config(d["config"])
    if f.scope != "soccer":
        raise SystemExit("The sealed games are soccer; this candidate has to wait for new games.")
    r = E.replay(P, f, d["picks"], d["periods"], cfg)
    x = P.pl(f.price)[r.idx] * r.stake / max(r.stake.mean(), 1e-9) if len(r.idx) else np.ones(1)
    n = len(r.idx) * sealed_games / max(d["games"], 1)
    power = 0.5 * (1 + math.erf((roi / (x.std() / max(n, 1) ** .5) - 1.645) / 2 ** .5))
    if power < 0.5:
        raise SystemExit(f"About {n:.0f} bets expected: only a {power:.0%} chance to confirm a true {roi:.0%} return. Not opened.")
    _dump(rec, dict(family=d["family"], picks=d["picks"], periods=d["periods"], expected_bets=n, chance_if_true_5pct=power,
                    rule="confirmed if the 90% range of ROI (resampled weeks) is wholly above zero"))
    Q = E.Pool(load())
    b = bets_table(Q, f, E.replay(Q, f, d["picks"], d["periods"], cfg))
    s = V.stats(b.pnl, b.stake, b.odds)
    lo, hi = V.roi_range(b.day, b.pnl, b.stake) if len(b) else (0.0, 0.0)
    res = dict(confirmed=bool(len(b) and lo > 0), stats=s, roi_low=lo, roi_high=hi, expected_bets=n, chance_if_true_5pct=power)
    _dump(_path(out, "final.json"), res)
    b.to_csv(_path(out, "final_bets.csv"), index=False)
    if len(b):
        _tables(out, b, "final_")
    _plot(_path(out, "final_equity.png"), b, "Sealed leagues, opened once")
    return res
