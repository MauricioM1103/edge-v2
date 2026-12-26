"""Does modelling how uncertain a score is make better bets? Fall 2023 to now, every prediction from earlier games only.

    python -m backtest.volatility.run            # everything; about two minutes. Results in .odds_cache/volatility/results.json
    python -m backtest.volatility.run check      # the made-up seasons only

Bet methods:
    model    the model's own mean and spread
    market   the winner price's mean, with the model's spread to price the handicap: a bet on volatility alone
Each is run with the spread that changes by game and with one fixed spread. The difference is what volatility adds.
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from backtest.volatility import games as G, model as M, prices as X
from backtest.volatility.implied import Margins

START = "2023-08-01"
OUT = os.path.join(G.ROOT, ".odds_cache", "volatility", "results.json")
EDGES = (.02, .05, .10)
MIN_BETS, SIMS = 100, 400
KEY = ["day", "home", "away"]


# ------------------------------------------------------------------ chances
def mean_for(k, p, sd, line):
    """The expected margin that gives chance p (pushes left out) of beating `line`."""
    a, b = line - 4 * sd, line + 4 * sd
    for _ in range(22):
        m = (a + b) / 2
        w, _, l = k.chances(m, sd, line)
        up = w / np.maximum(w + l, 1e-12) < p
        a, b = np.where(up, m, a), np.where(up, b, m)
    return (a + b) / 2


def shapes(d, apart=False):
    """{month: how often each whole-number margin comes up}, from earlier games' predictions."""
    d = d[d.m_fixed.notna()]
    month = d.day.str[:7]
    return {m: Margins.fit(d.margin[month < m], d.m_mean[month < m], d.m_fixed[month < m], apart=apart) for m in sorted(month.unique()) if (month < m).sum() >= 300}


def chances(b, mean, sd, shape):
    """(win, push, lose) for every bet, from its game's mean and spread."""
    out = np.full((len(b), 3), np.nan)
    month, tot = b.day.str[:7].to_numpy(), (b.stat == "total").to_numpy()
    ok = np.isfinite(mean) & np.isfinite(sd)
    for m in np.unique(month):
        i = np.nonzero((month == m) & ~tot & ok)[0]
        if len(i) and m in shape:
            w, p, l = shape[m].chances(mean[i], sd[i], b.line.to_numpy()[i])
            out[i] = np.column_stack([w, p, l])
    i = np.nonzero(tot & ok)[0]
    for part in np.array_split(i, max(len(i) // 2000, 1)):
        if len(part):
            d = M.totals(mean[part], sd[part])
            k, line = np.arange(d.shape[1]), b.line.to_numpy()[part][:, None]
            out[part] = np.column_stack([(d * (k > line)).sum(1), (d * (k == line)).sum(1), (d * (k < line)).sum(1)])
    flip = (b.sign == -1).to_numpy()
    out[flip] = out[flip][:, ::-1]
    return out


# ------------------------------------------------------------------ betting
def bets(b, pr, edge):
    """Rows bet: the best offer in each game and market whose expected return clears `edge`."""
    ev = pr[:, 0] * (b.dec.to_numpy() - 1) - pr[:, 2]
    i = np.nonzero(ev > edge)[0]
    i = i[np.argsort(-ev[i], kind="stable")]
    key = b.game.to_numpy()[i] * 3 + b.kind.map(dict(ml=0, spread=1, total=2)).to_numpy()[i]
    return np.sort(i[np.unique(key, return_index=True)[1]])


def draws(game, stat, sign, fair, push, dec, n, r):
    """Results in worlds where the market's fair chances are exactly right: (n worlds, bets). One draw a game settles its
    margin bets and one its total, so bets on the same game move together."""
    u = r.random((n, int(game.max()) + 1, 2))[:, game, (stat == "total").astype(int)]
    up = np.where(sign == 1, fair, 1 - fair) * (1 - push)                 # chance the over or home side wins
    res = np.where(u < up, 1, np.where(u < up + push, 0, -1)) * sign
    return np.where(res > 0, dec - 1, np.where(res < 0, -1.0, 0.0))


def score(pl, weeks2):
    n = len(pl)
    if n == 0:
        return dict(bets=0, units=0.0, roi=0.0, t=0.0, low=0.0, high=0.0, per2w=0.0)
    s = pl.std() / n ** .5 if n > 1 else 1.0
    return dict(bets=n, units=float(pl.sum()), roi=float(pl.mean()), t=float(pl.mean() / max(s, 1e-9)), low=float(pl.mean() - 1.645 * s), high=float(pl.mean() + 1.645 * s), per2w=float(pl.sum() / weeks2))


def two_weeks(days):
    d = pd.to_datetime(pd.Series(days))
    return max((d.max() - d.min()).days / 14, 1)


# ------------------------------------------------------------------ one sport
def predict(sport, late=0):
    """Every game with both sets of predictions: x0 without injuries, x1 with."""
    src, f = G.injury(sport, late), G.finals(sport)
    d = G.features(f, sport, src)
    base = d[["day", "home", "away", "margin", "total", "double"]].copy()
    for k in (0, 1):
        ok = [c for c in d if k or "_i_" not in c]
        for s, target, pre in (("m", "margin", "x_"), ("t", "total", "t_")):
            p = M.walk(d, target, [c for c in ok if c.startswith(pre)], [c for c in ok if c.startswith("v_")])
            for c in p:
                base[f"{s}_{c}" + ("_i" if k else "")] = p[c]
    return base


def join(b, d):
    """Bets joined to their game's predictions; games played twice in a day are dropped, since the price cannot say which."""
    d = d[~d["double"] & (d.day >= START)].reset_index(drop=True)
    d["game"] = np.arange(len(d))
    b = b.merge(d, on=KEY, how="inner")
    b["stat"], b["sign"], b["line"] = X.normal(b)
    b["pl"] = X.settle(b.sign.to_numpy(), b.line.to_numpy(), np.where(b.stat == "total", b.total, b.margin).astype(float), b.dec.to_numpy())
    return b


def market(b, shape):
    """The margin each game's winner price expects, and how much closer that is than the model's (learned month by month)."""
    h = b[(b.kind == "ml") & (b.side == "home")].drop_duplicates("game").copy()
    h["mk"] = np.nan
    for m, i in h.groupby(h.day.str[:7]).groups.items():
        if m in shape:
            x = h.loc[i]
            h.loc[i, "mk"] = mean_for(shape[m], x.fair.to_numpy(), x.m_fixed.to_numpy(), np.zeros(len(x)))
    h = h[h.mk.notna()].sort_values("day")
    month, e1, e2 = h.day.str[:7].to_numpy(), ((h.margin - h.mk) ** 2).to_numpy(), ((h.margin - h.m_mean) ** 2).to_numpy()
    h["shrink"] = [np.sqrt(e1[month < m].mean() / e2[month < m].mean()) if (month < m).sum() >= 150 else 1.0 for m in month]
    return h.set_index("game")[["mk", "shrink", "fair"]]


def methods(b, shape, injuries=True):
    """{name: (win, push, lose) for every bet}."""
    out, tot = {}, (b.stat == "total").to_numpy()
    mk = market(b, shape).reindex(b.game.to_numpy())
    for inj in ("", "_i") if injuries else ("",):
        mean = np.where(tot, b["t_mean" + inj], b["m_mean" + inj])
        for sd in ("sd", "fixed"):
            s = np.where(tot, b[f"t_{sd}{inj}"], b[f"m_{sd}{inj}"])
            tag = ("injuries " if inj else "") + ("changing" if sd == "sd" else "fixed")
            out["model " + tag] = chances(b, mean, s, shape)
            if inj and sd == "fixed":
                continue                                            # the market's mean with a fixed spread is the same with or without injuries
            sc = s * mk.shrink.to_numpy()
            anchor = np.full(len(b), np.nan)
            month = b.day.str[:7].to_numpy()
            for m in shape:
                i = np.nonzero((month == m) & (b.kind == "spread").to_numpy() & np.isfinite(mk.fair.to_numpy()) & np.isfinite(sc))[0]
                if len(i):
                    anchor[i] = mean_for(shape[m], mk.fair.to_numpy()[i], sc[i], np.zeros(len(i)))
            out["market " + tag] = chances(b, anchor, sc, shape)
    return out


def quality(d, shape):
    """How well the spread fits: log loss of the exact margin or total, and how often results land in the middle 80%."""
    d = d[(d.day >= START) & d.m_sd.notna()]
    rows, month = [], d.day.str[:7].to_numpy()
    for s, stat in (("m", "margin"), ("t", "total")):
        y, loss = d[stat].to_numpy(), {}
        for inj in ("", "_i"):
            for sd in ("fixed", "sd"):
                mean, sig = d[f"{s}_mean{inj}"].to_numpy(), d[f"{s}_{sd}{inj}"].to_numpy()
                if s == "m":
                    part = [(shape[m].dist(mean[month == m], sig[month == m]), shape[m].place(y[month == m])) for m in np.unique(month)]
                else:
                    part = [(M.totals(mean[i], sig[i], 400), y[i]) for i in np.array_split(np.arange(len(y)), max(len(y) // 2000, 1))]
                p = np.concatenate([q[np.arange(len(at)), at] for q, at in part])
                below = np.concatenate([q.cumsum(1)[np.arange(len(at)), at] for q, at in part])
                pit = below - p / 2
                loss[sd + inj] = -np.log(np.maximum(p, 1e-12))
                rows.append(dict(stat=stat, spread=("changing" if sd == "sd" else "fixed") + (" + injuries" if inj else ""), games=len(y), loss=float(loss[sd + inj].mean()),
                                 inside80=float(((pit > .1) & (pit < .9)).mean()), error=float(np.sqrt(np.mean((y - mean) ** 2)))))
        for r, a, z in ((rows[-3], "sd", "fixed"), (rows[-1], "sd_i", "fixed_i"), (rows[-2], "fixed_i", "fixed")):
            g = loss[z] - loss[a]
            r["gain"], r["gain_t"] = float(g.mean()), float(g.mean() / g.std() * len(g) ** .5) if g.std() else 0.0
    return rows


def by_line(d, sport, shape):
    """Same mean from the market, three spreads: fixed, the model's, and the one the market itself implies."""
    if sport == "nfl":
        b = X.nfl_close()
    else:
        b, _ = X.kalshi(sport, d.assign(margin=d.margin))
    if not len(b):
        return None
    b = join(b, d)
    mk, rows = market(b, shape), []
    for g, x in b[b.stat == "margin"].groupby("game"):
        m = x.day.iloc[0][:7]
        if g not in mk.index or m not in shape or not np.isfinite(x.m_sd.iloc[0]):
            continue
        q = x[(x.kind == "spread") & (x.sign == 1)]
        if not len(q) or (sport != "nfl" and len(q) < 2):
            continue
        s0, k = x.m_fixed.iloc[0] * mk.shrink[g], shape[m]
        mu, own = k.implied([(0, mk.fair[g])] + list(zip(q.line, q.fair)), (mk.mk[g], s0))
        if np.isfinite(own):
            rows.append((x.day.iloc[0], int(x.margin.iloc[0]), m, mk.fair[g], s0, x.m_sd.iloc[0] * mk.shrink[g], x.m_sd_i.iloc[0] * mk.shrink[g], own))
    if len(rows) < 100:
        return None
    r = pd.DataFrame(rows, columns=["day", "margin", "month", "p", "fixed", "model", "injuries", "implied"])
    loss = {}
    for c in ("fixed", "model", "injuries", "implied"):
        v = np.zeros(len(r))
        for m, i in r.groupby("month").indices.items():
            s = r[c].to_numpy()[i]
            mu = mean_for(shape[m], r.p.to_numpy()[i], s, np.zeros(len(i)))
            v[i] = -np.log(np.maximum(shape[m].dist(mu, s)[np.arange(len(i)), shape[m].place(r.margin.to_numpy()[i])], 1e-12))
        loss[c] = v
    out = dict(games=len(r), implied_mid=float(r.implied.median()), implied_low=float(r.implied.quantile(.1)), implied_high=float(r.implied.quantile(.9)), model_mid=float(r.model.median()),
               agree=float(np.corrcoef(np.log(r.implied), np.log(r.model))[0, 1]))
    for c in loss:
        g = loss["fixed"] - loss[c]
        out[c] = dict(loss=float(loss[c].mean()), gain_t=float(g.mean() / g.std() * len(g) ** .5) if g.std() else 0.0)
    return out


def sport_run(sport, late=0):
    d = predict(sport, late)
    shape = shapes(d, sport == "mlb")
    if late:
        return dict(sport=sport, quality=quality(d, shape))
    fin = d[~d["double"]]
    src = [X.us().query("sport == @sport")]
    if sport == "nfl":
        src.append(X.nfl_close())
    k, lost = X.kalshi(sport, fin)
    if len(k):
        src.append(k)
    close, cells = X.close(sport, fin), []
    for b in src:
        b = join(b, d)
        if not len(b):
            continue
        name, pr = b.src.iloc[0], methods(b, shape, sport != "ncaaf")
        pay = b.dec.notna().to_numpy()
        c2w = two_weeks(b.day)
        ck = np.array([close.get(x, np.nan) for x in zip(b.day, b.home, b.away)])
        ck = np.where(b.side == "home", ck, 1 - ck)
        # how often each whole-number line pushes, for the luck worlds
        push = np.nan_to_num(pr["model fixed"][:, 1])
        for meth, p in pr.items():
            for kind in ("ml", "spread", "total"):
                sel = pay & (b.kind == kind).to_numpy() & np.isfinite(p[:, 0])
                if not sel.any():
                    continue
                y, q, f = b.pl.to_numpy()[sel], p[sel], b.fair.to_numpy()[sel]
                z = y != 0
                pw = q[:, 0] / np.maximum(q[:, 0] + q[:, 2], 1e-12)
                won = (y > 0).astype(float)
                ll = lambda v: float(-np.mean(np.log(np.clip(np.where(won[z] > 0, v[z], 1 - v[z]), 1e-6, 1))))  # noqa: E731
                cal = dict(brier=float(np.mean((pw[z] - won[z]) ** 2)), brier_market=float(np.mean((f[z] - won[z]) ** 2)), loss=ll(pw), loss_market=ll(f))
                for e in EDGES:
                    i = np.nonzero(sel)[0][bets(b[sel].reset_index(drop=True), q, e)]
                    x = b.iloc[i]
                    v = ck[i] * x.dec.to_numpy() - 1 if kind == "ml" else np.array([np.nan])
                    v = v[np.isfinite(v)]
                    cells.append(dict(src=name, sport=sport, method=meth, kind=kind, edge=e, **score(x.pl.to_numpy(), c2w), **cal, clv=float(v.mean()) if len(v) else None, clv_n=len(v),
                                      rows=x[["sport", "day", "home", "away", "game", "stat", "sign", "side", "point", "dec", "fair", "pl"]].assign(push=push[i], p=p[i, 0], lose=p[i, 2])))
    return dict(sport=sport, shape=list(shape[max(shape)].w), usual=float(d.m_fixed.dropna().iloc[-1]), games=int((d.day >= START).sum()), quality=quality(d, shape), line=by_line(d, sport, shape), stamped=quality(d[d.day < "2025-03-01"], shape) if sport == "nfl" else None, cells=cells, kalshi=lost)


def pooled(cells):
    """The same method across all sports. College football has no injury source, so its plain version stands in."""
    by, out = {}, []
    for c in cells:
        names = [c["method"]] + ([c["method"].replace(" ", " injuries ", 1)] if c["sport"] == "ncaaf" else [])
        for m in names:
            for kind in (c["kind"], "all"):
                by.setdefault((c["src"], m, kind, c["edge"]), []).append(c)
    for (src, m, kind, e), cs in by.items():
        if len({c["sport"] for c in cs}) > 1 or (kind == "all" and len(cs) > 1):
            x = pd.concat([c["rows"] for c in cs], ignore_index=True)
            v = [(c["clv"], c["clv_n"]) for c in cs if c["clv_n"]]
            n = sum(k for _, k in v)
            out.append(dict(src=src, sport="all" if len({c["sport"] for c in cs}) > 1 else cs[0]["sport"], method=m, kind=kind, edge=e, **score(x.pl.to_numpy(), two_weeks(x.day)), clv=sum(a * k for a, k in v) / n if n else None, clv_n=n, rows=x))
    return out


# ------------------------------------------------------------------ luck
def luck(cells, n=SIMS, seed=11):
    """The best t score among methods with enough bets, in worlds where the market is exactly right."""
    keep = [c for c in cells if c["bets"] >= MIN_BETS]
    if not keep:
        return np.zeros(n)
    ids, r, best = {}, np.random.default_rng(seed), np.full(n, -np.inf)
    rows = []
    for c in keep:
        x = c["rows"]
        rows.append((np.array([ids.setdefault(k, len(ids)) for k in zip(x.sport, x.game)]), x))
    u = r.random((n, len(ids), 2)).astype(np.float32)
    for g, x in rows:
        sign, fair, push = x.sign.to_numpy(), x.fair.to_numpy(), x.push.to_numpy()
        up = np.where(sign == 1, fair, 1 - fair) * (1 - push)
        v = u[:, g, (x.stat == "total").to_numpy().astype(int)]
        res = np.where(v < up, 1, np.where(v < up + push, 0, -1)) * sign
        pl = np.where(res > 0, x.dec.to_numpy() - 1, np.where(res < 0, -1.0, 0.0))
        best = np.maximum(best, pl.mean(1) / np.maximum(pl.std(1), 1e-9) * len(x) ** .5)
    return best


def verdict(cells, best):
    ok = [c for c in cells if c["bets"] >= MIN_BETS]
    top = max(ok, key=lambda c: c["t"]) if ok else None
    p = float((best >= top["t"]).mean()) if top else 1.0
    return top, p, bool(top and p <= .05 and top["low"] > 0)


# ------------------------------------------------------------------ made-up seasons
def made_up(edge, r, n):
    """Games whose spread truly varies, and a bookmaker taking a 4.5% cut. With `edge` it prices every game with one spread;
    without, it knows the truth exactly, so every bet loses the cut on average."""
    x, v = r.normal(size=n), r.normal(size=n)
    mu, sd = 6 * x, 12 * np.exp(.25 * v)
    flat = Margins(np.r_[0.0, np.ones(100)])
    m = flat.k[np.minimum((flat.dist(mu, sd).cumsum(1) < r.random((n, 1))).sum(1), len(flat.k) - 1)]       # drawn from the same whole-number curve the bookmaker uses
    book, offers = np.full(n, float(np.sqrt(np.mean(sd ** 2)))) if edge else sd, []
    for s, off in ((1, 8), (-1, 8), (1, 0), (-1, 0)):
        line = np.rint(mu) + .5 + s * off
        w, _, l = flat.chances(mu, book, line)
        f = w if s == 1 else l
        offers.append(pd.DataFrame(dict(game=np.arange(n), stat="margin", kind="spread", sign=s, line=line, fair=f, dec=1 / (f * 1.045), margin=m, pl=X.settle(np.full(n, s), line, m, 1 / (f * 1.045)))))
    return x, v, m, offers


def self_check(edge, seed, n=6000):
    """One made-up history through the same walk-forward, betting and luck check as the real games."""
    r = np.random.default_rng(1000 + seed)
    x, v, m, offers = made_up(edge, r, n)
    day = np.sort(r.choice(pd.date_range("2021-08-01", "2026-06-01").strftime("%Y-%m-%d"), n))
    d = pd.DataFrame(dict(day=day, home="H", away="A", margin=m.astype(int), total=50, x_a=x, v_a=v))
    p = M.walk(d, "margin", ["x_a"], ["v_a"])
    d["m_mean"], d["m_sd"], d["m_fixed"] = p["mean"], p.sd, p.fixed
    shape = shapes(d)
    k = (d.day >= START).to_numpy()
    b = pd.concat([o.assign(day=d.day, mean=d.m_mean, sd=d.m_sd, fixed=d.m_fixed)[k] for o in offers], ignore_index=True)
    cells = []
    for name in ("sd", "fixed"):
        q = chances(b, b["mean"].to_numpy(), b[name].to_numpy(), shape)
        for e in EDGES:
            i = bets(b, q, e)
            cells.append(dict(sport="made up", method=name, edge=e, **score(b.pl.to_numpy()[i], two_weeks(b.day)), rows=b.iloc[i].assign(push=0.0, sport="made up")))
    top, pv, ok = verdict(cells, luck(cells, 200, seed))
    return dict(passed=ok and top["method"] == "sd", method=top and top["method"], bets=top and top["bets"], roi=top and top["roi"], luck=pv)


def main():
    if sys.argv[1:] == ["check"]:
        for e in (True, False):
            with ProcessPoolExecutor(5) as ex:
                r = list(ex.map(self_check, [e] * 20, range(20)))
            print("planted edge" if e else "no edge", sum(x["passed"] for x in r), "of 20 passed; mean return", round(float(np.mean([x["roi"] for x in r])), 3))
        return
    with ProcessPoolExecutor(5) as ex:
        late = [ex.submit(sport_run, s, 1) for s in ("mlb", "nba", "nhl")]
        res = list(ex.map(sport_run, G.SPORTS))
        late = [x.result() for x in late]
    cells = [c for r in res for c in r["cells"]]
    cells += pooled(cells)
    best = luck(cells)
    top, p, ok = verdict(cells, best)
    pd.to_pickle(dict(res=res, best=best, late=late), OUT.replace(".json", ".pkl"))
    flat = [{k: v for k, v in c.items() if k != "rows"} for c in cells]
    json.dump({r["sport"]: dict(shape=r["shape"], usual=r["usual"]) for r in res}, open(OUT.replace("results", "shapes"), "w"))
    json.dump(dict(cells=flat, luck=[float(x) for x in best], luck_share=p, passed=ok, sports=[{k: v for k, v in r.items() if k not in ("cells", "shape")} for r in res], late=late), open(OUT, "w"), default=float)
    for r in res:
        print("\n==", r["sport"], r["games"], "games;", "kalshi", r["kalshi"])
        print(pd.DataFrame(r["quality"]).round(4).to_string(index=False))
        print(r["line"])
        if r["stamped"]:
            print("only the seasons whose reports carry a time stamp")
            print(pd.DataFrame(r["stamped"]).round(4).to_string(index=False))
    for r in late:
        print("\n== injury facts used a day later:", r["sport"])
        print(pd.DataFrame(r["quality"]).round(4).to_string(index=False))
    print("\nmethods tried:", len(cells), " with", MIN_BETS, "or more bets:", sum(c["bets"] >= MIN_BETS for c in cells), " luck t 95%:", round(float(np.quantile(best, .95)), 2))
    t = pd.DataFrame(flat)
    t = t[t.bets >= MIN_BETS].sort_values("t", ascending=False)
    print(t.drop(columns=["loss", "loss_market"]).head(12).round(3).to_string(index=False))
    print("best beaten by luck", p, "passed", ok)


if __name__ == "__main__":
    main()
