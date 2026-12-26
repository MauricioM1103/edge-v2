"""Which sports and markets make money, with player props left out. Local files only: no network, no Odds API credits.

    python tools/market_combos.py

1. Records: the saved picks, the Handicapper's two walk-forward runs and the first-pitch record, by sport and market.
2. Prices: every sport and market in the saved price history, the same five simple bets in each, and what a bettor would
   have made who each month backed only the combinations that were ahead so far. The last step is repeated on made-up
   break-even results, to show what luck alone finds. Everything is scored from August 1, 2023 (backtest/window.py), by season.
"""
import collections
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from backtest import walkforward as V1, window as W  # noqa: E402
from backtest.search import data as D  # noqa: E402

OUT = os.path.join(ROOT, ".odds_cache", "market_combos")
START = W.START                          # US prices begin on October 10, 2023; months without any are left out
MIN_PAST, WARMUP, SIMS = 60, 1, 300      # a bet needs MIN_PAST past bets, so one month of history is enough to start
NAMES = {"ML": "h2h", "Total": "totals", "Spread": "spreads"}


def is_player_prop(p):
    return (p.get("market_family") or "") == "prop" or bool(p.get("player")) or bool(re.match(r"(player|batter|pitcher)_", str(p.get("market") or "").lower()))


def spread(pl, game, seed=7, n=3000):
    """90% range of the return, resampling whole games: several bets on one game are not separate evidence."""
    _, g = np.unique(np.asarray(game, str), return_inverse=True)
    s, c = np.bincount(g, pl), np.bincount(g)
    k = np.random.default_rng(seed).integers(0, len(s), (n, len(s)))
    r = s[k].sum(1) / c[k].sum(1)
    return np.percentile(r, 5), np.percentile(r, 95)


def row(name, d):
    lo, hi = spread(d.pl.to_numpy(float), d.game) if d.game.nunique() > 9 else (np.nan, np.nan)
    return dict(name=name, bets=len(d), won=int((d.pl > 0).sum()), lost=int((d.pl < 0).sum()), units=round(d.pl.sum(), 1),
                roi=round(100 * d.pl.mean(), 1), lo=round(100 * lo, 1), hi=round(100 * hi, 1))


def table(d, by):
    return pd.DataFrame([row(" ".join(k) if isinstance(k, tuple) else k, g) for k, g in d.groupby(by)]).sort_values("units", ascending=False)


# ------------------------------------------------------------------ records
def saved(path):
    """Graded saved picks at 1 unit each."""
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        d = json.load(f)
    d = d if isinstance(d, list) else d.get("picks", d)
    out = []
    for p in d.values() if isinstance(d, dict) else d:
        r = p.get("status")
        o = p.get("price_american")
        if r not in ("win", "loss", "push") or not o:
            continue
        o = float(o)
        dec = 1 + (o / 100 if o > 0 else 100 / -o)
        out.append(dict(sport=str(p.get("sport")), market="player prop" if is_player_prop(p) else str(p.get("market")).lower(), prop=is_player_prop(p),
                        game=str(p.get("event_id") or p.get("event_name") or p.get("id")), day=str(p.get("pick_date") or "")[:10],
                        pl=dec - 1 if r == "win" else -1.0 if r == "loss" else 0.0))
    return pd.DataFrame(out)


def handicapper():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "agent_backtest", "*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        for b in next(v for v in d.values() if isinstance(v, list)):
            out.append(dict(sport=b["sport"], market=b["market"], game=b["day"] + b["home_team"], day=b["day"], pl=float(b["pl"]), dec=float(b["dec"]), run=d["start"][:4]))
    return pd.DataFrame(out)


def first_pitch():
    """Priced picks up to 5.00, each pick once."""
    seen, out = set(), []
    for f in sorted(glob.glob(os.path.join(V1.LOGS_DIR, "graded_*.json"))):
        day = re.search(r"(\d{4}-\d{2}-\d{2})", os.path.basename(f)).group(1)
        d = json.load(open(f, encoding="utf-8"))
        for p in (d.get("picks") if isinstance(d, dict) else d) or []:
            res, dec = (p.get("result") or "").lower(), p.get("decimal")
            game = f"{p.get('start_time') or day}|{p.get('home_team')}"
            key = (game, p.get("market"), p.get("pick"))
            if res not in ("w", "l", "p") or not dec or dec > V1.LONGSHOT_DEC or is_player_prop(p) or key in seen:
                continue
            seen.add(key)
            c = V1.market_cat(p.get("market"))
            out.append(dict(sport=p.get("sport_slug") or "", market=NAMES.get(c, c), game=game, day=day,
                            pl=dec - 1 if res == "w" else -1.0 if res == "l" else 0.0))
    return pd.DataFrame(out)


def carry_over(h):
    """Back the combinations that won in the first run, on the second run's games."""
    a, b = sorted(h.run.unique())
    old = h[h.run == a].groupby(["sport", "market"]).pl.sum()
    keep = set(old[old > 0].index)
    new, on = h[h.run == b], [k in keep for k in zip(h.sport[h.run == b], h.market[h.run == b])]
    on = np.array(on, bool)
    return pd.DataFrame([row(f"{b}: combinations that won in {a}", new[on]), row(f"{b}: all the others", new[~on])])


def lucky_pair(h, sims=4000, seed=7):
    """Units of the best two combinations, and how often break-even bets at the same prices do as well."""
    cell = pd.factorize(h.sport + h.market)[0]
    top = lambda x: np.sort(np.bincount(cell, x))[-2:].sum()  # noqa: E731
    rng, dec = np.random.default_rng(seed), h.dec.to_numpy(float)
    real = top(h.pl.to_numpy(float))
    return real, np.mean([top(np.where(rng.random(len(h)) < 1 / dec, dec - 1, -1.0)) >= real for _ in range(sims)])


# ------------------------------------------------------------------ prices
BETS = {"best price": None, "favourite": ("fav", True), "underdog": ("fav", False), "home": ("side", "home"), "away": ("side", "away"),
        "over": ("side", "over"), "under": ("side", "under")}
FITS = {"h2h": ("best price", "favourite", "underdog", "home", "away"), "spreads": ("best price", "favourite", "underdog", "home", "away"),
        "totals": ("best price", "over", "under")}


def offers(soccer=True):
    us, so = (pd.read_pickle(os.path.join(ROOT, ".odds_cache", "search", f + ".pkl")) for f in ("us", "soccer"))
    t = pd.concat([us, so[so.when == "close"]], ignore_index=True)       # bet365's closing price for soccer, the one saved price for US games
    t = t[(t.day >= START) & (soccer | (t.sport != "soccer"))].reset_index(drop=True)
    t["real"], t["month"] = t.win * (t.book - 1) - t.lose, t.day.str[:7]
    return t


def combos(t):
    """{(sport, market, bet): row numbers}, one bet a game."""
    out, value = {}, t.book * t.fair
    for (sp, mk), g in t.groupby(["sport", "market"]):
        for b in FITS[mk]:
            if b == "best price":
                i = value[g.index].groupby(g.game).idxmax().to_numpy()
            else:
                c, v = BETS[b]
                x = g[(g[c] == v) & (g.side != "draw")] if mk == "h2h" else g[g[c] == v]
                i = x.drop_duplicates("game").index.to_numpy()
            out[sp, mk, b] = np.sort(i)
    return out


def follow(sets, month, pl, n_m):
    """Each month back, in every sport and market, the bet with the best past units per bet (shrunk), if it is ahead."""
    S = {k: (np.r_[0, np.cumsum(np.bincount(month[i], pl[i], n_m))], np.r_[0, np.cumsum(np.bincount(month[i], None, n_m))]) for k, i in sets.items()}
    cells, got = collections.defaultdict(list), []
    for k in sets:
        cells[k[:2]].append(k)
    for m in range(WARMUP, n_m):
        for ks in cells.values():
            best = max(ks, key=lambda k: S[k][0][m] / (S[k][1][m] + 200))
            if S[best][1][m] >= MIN_PAST and S[best][0][m] / (S[best][1][m] + 200) > 0.01:
                got.append((best, m, S[best][0][m + 1] - S[best][0][m], S[best][1][m + 1] - S[best][1][m]))
    return got


def prices(soccer=True):
    t = offers(soccer)
    sets, (month, months) = combos(t), pd.factorize(t.month, sort=True)
    pl, n_m = t.real.to_numpy(), len(months)
    rows = []
    for k, i in sets.items():
        d = pd.DataFrame(dict(pl=pl[i], game=t.game.to_numpy()[i]))
        half = month[i] < n_m // 2
        rows.append(dict(row(" ".join(k), d), first_half=round(100 * pl[i][half].mean(), 1), second_half=round(100 * pl[i][~half].mean(), 1)))
    tab = pd.DataFrame(rows).sort_values("units", ascending=False)
    got = follow(sets, month, pl, n_m)
    g = D.groups(t)
    luck_best, luck_follow = [], []
    for s in range(SIMS):
        x = D.null_pl(t, "book", s, g)
        luck_best.append(sorted((x[i].sum() for i in sets.values()), reverse=True)[:3])
        luck_follow.append(sum(q[2] for q in follow(sets, month, x, n_m)))
    return t, tab, got, np.array(luck_best), np.array(luck_follow), months, sets


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    pd.set_option("display.width", 200)
    for name, d in (("Handicapper's saved picks", saved("agent_picks.json")), ("Your saved picks", saved("picks.json"))):
        print("\n==", name)
        print(pd.DataFrame([row("with props", d), row("player props only", d[d.prop]), row("no player props", d[~d.prop])]).to_string(index=False))
        if name.startswith("Hand"):
            print(table(d[~d.prop], ["sport", "market"]).to_string(index=False))
    h = handicapper()
    print("\n== Handicapper walk-forward,", h.day.min(), "to", h.day.max(), "\n", pd.DataFrame([row("all", h)]).to_string(index=False))
    print(table(h, ["sport", "market"]).to_string(index=False), "\n", table(h, ["run", "sport", "market"]).to_string(index=False))
    print("\n", carry_over(h).to_string(index=False), "\n\n" + W.by_season(h.day, h.pl, 1.0).to_string(index=False), "\nbest two together: %+.1fu; luck did as well in %.0f%%" % (lambda r: (r[0], 100 * r[1]))(lucky_pair(h)))
    f = first_pitch()
    print("\n== First-pitch record,", f.day.min(), "to", f.day.max(), "\n", pd.DataFrame([row("all", f)]).to_string(index=False))
    x = table(f, ["sport", "market"])
    print(x[x.bets >= 10].to_string(index=False))
    for name, soccer in (("us", False), ("all", True)):
        t, tab, got, lb, lf, months, sets = prices(soccer)
        tab.to_csv(os.path.join(OUT, name + "_3y.csv"), index=False)
        print(f"\n== Price history, {name}, {t.day.min()} to {t.day.max()}, {t.game.nunique()} games, {len(tab)} combinations, {(tab.units > 0).sum()} in profit")
        print(tab.head(14).to_string(index=False), "\n...\n", tab.tail(4).to_string(index=False))
        print("best combination by luck alone: middle %.1f, top 5%% %.1f; luck beat the real best in %.0f%%" % (np.median(lb[:, 0]), np.percentile(lb[:, 0], 95), 100 * (lb[:, 0] >= tab.units.max()).mean()))
        u, n = sum(q[2] for q in got), sum(q[3] for q in got)
        print(f"month-by-month follower: {n:.0f} bets, {u:+.1f}u, ROI {u / max(n, 1):+.1%}, {len(months) - WARMUP} months, {u / ((len(months) - WARMUP) * 30.4 / 14):+.2f}u per two weeks; luck did as well in {(lf >= u).mean():.0%}")
        month = pd.factorize(t.month, sort=True)[0]
        i = np.concatenate([sets[k][month[sets[k]] == m] for k, m, _, _ in got])
        W.show("the follower", t.day.to_numpy(str)[i], t.book.to_numpy()[i], t.real.to_numpy()[i])
        for k in tab.name.head(3):
            i = sets[tuple(k.split(" ", 2))]
            W.show(k + " (picked with hindsight)", t.day.to_numpy(str)[i], t.book.to_numpy()[i], t.real.to_numpy()[i])
        c = collections.defaultdict(lambda: [0.0, 0, 0])
        for k, _, a, b in got:
            c[" ".join(k)][0] += a; c[" ".join(k)][1] += b; c[" ".join(k)][2] += 1  # noqa: E702
        for k, v in sorted(c.items(), key=lambda z: -z[1][0]):
            print(f"   {k:28s} {v[2]:2d} months {v[1]:5.0f} bets {v[0]:+7.1f}u")
