"""The scan's pick logic, shared with the factory: same card as the old inline block. No network."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import factory_fixtures as FX

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def reference(edges, _filter_spec, fetch, raw_games=None):
    """The handicapper block of ui/pages.py as it stood at commit 1204d83,
    with its fetches replaced by `fetch`. Kept here only as the yardstick."""
    from calc import filters as pick_filters, handicapper as _hc, reads as _rd, trial as _trial
    from apis import splits as _splits, form as _form, weather as _wx, injuries as _inj
    import datetime as _dt
    _split_games, _form_games = {}, {}
    _rated, _inj_tab, _prob_tab = {}, {}, {}
    _raw_games = raw_games or {}
    _ct = _dt.timezone(_dt.timedelta(hours=-6))

    def _extra_reads(e, _b, _sp, _all):
        home, away, mk, side, pt = e.get("home_team"), e.get("away_team"), _b["market"], _b["side"], e.get("point")
        start = e.get("start_utc") or e.get("commence_time")
        if isinstance(start, str):
            try:
                start = _dt.datetime.fromisoformat(start.replace("Z", "+00:00"))
            except ValueError:
                start = None
        day8 = (start.astimezone(_ct) if start else FX.NOW.astimezone(_ct)).strftime("%Y%m%d")
        season = [g for g in _all if g["date"] < day8]
        out = {}

        def _try(name, fn):
            try:
                r = fn()
                if r:
                    out[name] = r
            except Exception:
                pass
        _try("rest", lambda: _rd.rest(season, home, away, _sp, day8, mk, side))
        _try("venue", lambda: _rd.venue(season, home, away, mk, side, pt))
        _try("h2h", lambda: _rd.h2h(season, home, away, mk, side, pt))
        if (_sp, day8) not in _rated:
            try:
                _rated[(_sp, day8)] = _rd.ratings(season)
            except Exception:
                _rated[(_sp, day8)] = None
        _try("rated", lambda: _rd.rated(_rated[(_sp, day8)], home, away, _sp, mk, side, pt, _b["dec"]))
        _try("move", lambda: _rd.move(fetch["opener"](e.get("event_id") or e.get("matchup"), mk, side, _b["fair"], pt),
                                      {"fair": _b["fair"], "point": pt}, mk, side))
        raw = _raw_games.get((home, away))
        name = _rd.outcome_name(raw or {}, mk, side)
        if raw and name:
            _try("exchange", lambda: _rd.exchange(_b["fair"], _rd.book_line(raw, _rd.EXCHANGES, mk, name, pt, same_point=True)))
        if mk == "totals" and _sp in _wx.SPORTS and start:
            _try("weather", lambda: _rd.weather(_sp, fetch["weather"](_sp, home, start), mk, side))
        if _sp not in _inj_tab:
            try:
                _inj_tab[_sp] = fetch["injuries"](_sp)
            except Exception:
                _inj_tab[_sp] = None
        _try("injuries", lambda: _rd.injuries(_inj.for_team(_inj_tab[_sp], home), _inj.for_team(_inj_tab[_sp], away),
                                              _sp, mk, side, home, away))
        if _sp == "mlb":
            if "mlb" not in _prob_tab:
                try:
                    _prob_tab["mlb"] = fetch["probables"]("mlb")
                except Exception:
                    _prob_tab["mlb"] = None
            _try("starters", lambda: _rd.starters(_inj.probable_for(_prob_tab["mlb"], home),
                                                  _inj.probable_for(_prob_tab["mlb"], away), mk, side, home, away))
        return out
    _passed = []
    _trial_cands = []
    for e in edges:
        e.pop("trial_pick", None)
        _b = pick_filters.from_edge(e)
        if _b is None:
            continue
        _agent_look = float(e.get("edge") or 0) > 0 or pick_filters.keeps(_filter_spec, _b)
        _trial_look = _trial.looks(_b)
        if not (_agent_look or _trial_look):
            continue
        _sp = (e.get("_sport") or "").lower()
        _sig = _fm = _reads = None
        _half = any(t in (e.get("market") or "").lower() for t in ("_h1", "1h", "_q1"))
        if not e.get("is_prop") and not _half:
            try:
                if _sp not in _split_games:
                    _split_games[_sp] = fetch["splits"](_sp)
                _sig = _splits.for_pick(_split_games[_sp], e.get("home_team"), e.get("away_team"),
                                        _b["market"], _b["side"], e.get("point"))
            except Exception:
                _sig = None
            try:
                if _sp not in _form_games:
                    _form_games[_sp] = fetch["form"](_sp)
                _fm = _form.check_pick(_form.recent(_form_games[_sp], _sp), e.get("home_team"), e.get("away_team"),
                                       _b["market"], _b["side"], e.get("point"))
            except Exception:
                _fm = None
            if ((_fm or {}).get("verdict") == "supports" and pick_filters.keeps(_filter_spec, _b)) or (
                    _trial_look and _trial.wants_reads(_b, (_fm or {}).get("verdict"))):
                _reads = _extra_reads(e, _b, _sp, _form_games.get(_sp) or [])
        _a = _hc.assess(_b, splits=_sig, form=_fm, reads=_reads)
        if _trial_look:
            _tr = _trial.takes(_b, _a["form"], _a["checks_for"], _a["checks_against"])
            if _tr:
                _trial_cands.append(dict(_b, _rule=_tr["name"], _form=_a["form"], _reads=dict(_a["reads"])))
        if not _agent_look:
            continue
        e["capper_note"] = _a["note"]
        e["capper_short"] = _a["short"]
        e["capper"] = {k: _a[k] for k in ("passes", "confidence", "reasons", "steps", "stopped_at", "checks_for",
                                           "checks_against", "reads", "read_lines", "form", "money")}
        e["capper"].update(units=0.0, taken=False, dec=_b["dec"], fair=_b["fair"], edge_pp=_b["edge_pp"],
                           market=_b["market"], side=_b["side"])
        if _a["passes"]:
            _passed.append(dict(_b, _units=_a["units"]))
    for _t in _trial.one_per_game(_trial_cands):
        _t["_edge"]["trial_pick"] = {"key": _trial.KEY, "rule": _t["_rule"], "form": _t["_form"], "reads": _t["_reads"],
                                     "dec": _t["dec"], "fair": _t["fair"], "edge_pp": _t["edge_pp"]}
    return {id(b["_edge"]): b["_units"] for b in _hc.cap(_passed)}


def _both(fail=()):
    from calc import handicapper as H
    from factory import sources as SRC
    a, b = FX.rows(), FX.rows()
    ca, cb = FX.Calls(), FX.Calls()
    with FX.patched():
        ua = reference(a, H.SPEC, FX.fetchers(ca, fail))
        src = SRC.Sources(fetch=FX.fetchers(cb, fail), now=lambda: FX.NOW)
        ub = SRC.scan_card(b, H.SPEC, src)["units"]
    return a, b, ua, ub, ca, cb, src


def test_same_card():
    print("== the shared scan makes the card the old block made")
    a, b, ua, ub, ca, cb, src = _both()
    ia = sorted((a.index(next(e for e in a if id(e) == k)), v) for k, v in ua.items())
    ib = sorted((b.index(next(e for e in b if id(e) == k)), v) for k, v in ub.items())
    check("the fixture card has picks and passes", len(ia) >= 3 and len(ia) < 8, str(ia))
    check("same picks at the same stakes", ia == ib, f"{ia} vs {ib}")
    check("every row carries the same verdict, note and trial mark", a == b)
    check("the same data was fetched, no more", ca.n == cb.n, f"{ca.n} vs {cb.n}")
    check("one pick per game", sorted(i for i, _ in ib) == [1, 2, 6, 10], str(ib))
    check("a row with no price is left alone", "capper" not in b[8])
    check("a row priced too far off the sharp line is not assessed", "capper" not in b[9])


def test_failing_feeds():
    print("== feeds that fail")
    a, b, ua, ub, ca, cb, src = _both(fail=("splits", "form", "injuries"))
    check("a failing feed gives the same (empty) card", ua == {} or len(ua) == len(ub))
    check("rows match when feeds fail", a == b)
    check("a failed fetch is tried again on the next row, as before", ca.n == cb.n and cb.n.get("form", 0) > 1, str(cb.n))


def test_frozen():
    print("== a frozen source reads nothing new")
    from calc import filters, handicapper as H
    from factory import sources as SRC
    a, b, ua, ub, ca, cb, src = _both()
    before = dict(cb.n)
    src.freeze()
    with FX.patched():
        bet = filters.from_edge(b[1])
        again = src.facts(b[1], bet, H.SPEC)
        fresh = FX.rows()[1]
        other = src.facts(fresh, filters.from_edge(fresh), H.SPEC)
    check("a row the scan read is answered from memory", (again[1] or {}).get("verdict") == "supports" and src.was_read(b[1]))
    check("a row the scan did not read is not read", other == (None, None, None) and not src.was_read(fresh))
    check("nothing was fetched after the freeze", cb.n == before, f"{cb.n} vs {before}")


def test_peek():
    print("== reading an opener without writing one")
    import tempfile
    from apis import openers as O
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "openers.json")
        then = FX.NOW
        check("nothing stored reads as nothing", O.peek("e1", "h2h", "home", now=then, path=path) is None)
        check("and peeking stored nothing", O.note("e1", "h2h", "home", 0.5, now=then, path=path) is None
              and O._table(path)["e1|h2h|home"]["fair"] == 0.5)
        import datetime as dt
        later = then + dt.timedelta(hours=4)
        got = O.peek("e1", "h2h", "home", now=later, path=path)
        check("an old enough opener is returned", got and got["fair"] == 0.5 and got["age_h"] >= 4)
        check("a young one is not", O.peek("e1", "h2h", "home", now=then + dt.timedelta(hours=1), path=path) is None)
        n = len(O._table(path))
        O.peek("e2", "h2h", "away", now=later, path=path)
        check("peeking a new line does not record it", len(O._table(path)) == n)


if __name__ == "__main__":
    test_same_card()
    test_failing_feeds()
    test_frozen()
    test_peek()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
