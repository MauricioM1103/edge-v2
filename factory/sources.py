"""The facts behind a pick, and the scan's pick logic, in one place.

The Board's scan and the factory both read through a Sources object, so a
table is fetched once and both see the same facts. scan_card() is the agent's
card exactly as the scan has always built it; the factory is compared with it.
"""
from __future__ import annotations

import datetime as dt
from typing import Callable, Optional

_CT = dt.timezone(dt.timedelta(hours=-6))
HALF_TAGS = ("_h1", "1h", "_q1")


def is_half(e: dict) -> bool:
    return any(t in (e.get("market") or "").lower() for t in HALF_TAGS)


def _live_fetch() -> dict:
    from apis import splits, form, weather, injuries, openers
    from calc import reads
    return {"splits": splits.fetch, "form": lambda sp: form.results(sp, days=reads.season_days(sp)),
            "injuries": injuries.fetch, "probables": injuries.probables, "weather": weather.for_game,
            "opener": openers.note}


class Sources:
    """Splits, form and the other reads for board rows, fetched once per sport.

    A fetch that raises is not remembered, so the next row tries again. After
    freeze() nothing is fetched: rows the scan read are answered from memory
    and any other row is simply "not read".
    """

    def __init__(self, raw_games: Optional[dict] = None, fetch: Optional[dict] = None,
                 now: Optional[Callable[[], dt.datetime]] = None):
        self.raw_games = raw_games or {}
        self.fetch = fetch if fetch is not None else _live_fetch()
        self.now = now or (lambda: dt.datetime.now(dt.timezone.utc))
        self.frozen = False
        self._splits, self._form, self._rated, self._inj, self._prob = {}, {}, {}, {}, {}
        self._rows = {}          # id(row) -> (row, splits, form, reads)

    @classmethod
    def live(cls, pinnacle_games_by_sport: Optional[dict] = None) -> "Sources":
        raw = {(g.get("home_team"), g.get("away_team")): g
               for gs in (pinnacle_games_by_sport or {}).values() for g in gs or []}
        return cls(raw)

    def freeze(self) -> "Sources":
        self.frozen = True
        return self

    def was_read(self, e: dict) -> bool:
        return id(e) in self._rows

    def facts(self, e: dict, b: dict, spec: dict, trial_look: bool = False) -> tuple:
        """(splits, form, reads) for one row, the way the scan reads them."""
        if id(e) in self._rows:
            return self._rows[id(e)][1:]
        if self.frozen:
            return (None, None, None)
        from apis import splits as _splits, form as _form
        from calc import filters, trial as _trial
        sp = (e.get("_sport") or "").lower()
        sig = fm = reads = None
        # Form and the other checks are full-game reads; a first-half line is
        # not compared with full-game scores, and player props have neither.
        if not e.get("is_prop") and not is_half(e):
            try:
                if sp not in self._splits:
                    self._splits[sp] = self.fetch["splits"](sp)
                sig = _splits.for_pick(self._splits[sp], e.get("home_team"), e.get("away_team"),
                                       b["market"], b["side"], e.get("point"))
            except Exception:
                sig = None
            try:
                if sp not in self._form:
                    self._form[sp] = self.fetch["form"](sp)
                fm = _form.check_pick(_form.recent(self._form[sp], sp), e.get("home_team"), e.get("away_team"),
                                      b["market"], b["side"], e.get("point"))
            except Exception:
                fm = None
            verdict = (fm or {}).get("verdict")
            if (verdict == "supports" and filters.keeps(spec, b)) or (trial_look and _trial.wants_reads(b, verdict)):
                reads = self._extra_reads(e, b, sp, self._form.get(sp) or [])
        self._rows[id(e)] = (e, sig, fm, reads)
        return (sig, fm, reads)

    def _extra_reads(self, e: dict, b: dict, sp: str, all_games: list) -> dict:
        """The agent's other checks for one row (calc/reads.py). Each is
        best-effort: one that cannot be read is simply left out."""
        from apis import weather as _wx, injuries as _inj
        from calc import reads as _rd
        home, away, mk, side, pt = e.get("home_team"), e.get("away_team"), b["market"], b["side"], e.get("point")
        start = e.get("start_utc") or e.get("commence_time")
        if isinstance(start, str):
            try:
                start = dt.datetime.fromisoformat(start.replace("Z", "+00:00"))
            except ValueError:
                start = None
        day8 = (start.astimezone(_CT) if start else self.now().astimezone(_CT)).strftime("%Y%m%d")
        season = [g for g in all_games if g["date"] < day8]
        out = {}

        def _try(name, fn):
            try:
                r = fn()
                if r:
                    out[name] = r
            except Exception:
                pass
        _try("rest", lambda: _rd.rest(season, home, away, sp, day8, mk, side))
        _try("venue", lambda: _rd.venue(season, home, away, mk, side, pt))
        _try("h2h", lambda: _rd.h2h(season, home, away, mk, side, pt))
        if (sp, day8) not in self._rated:
            try:
                self._rated[(sp, day8)] = _rd.ratings(season)
            except Exception:
                self._rated[(sp, day8)] = None
        _try("rated", lambda: _rd.rated(self._rated[(sp, day8)], home, away, sp, mk, side, pt, b["dec"]))
        _try("move", lambda: _rd.move(self.fetch["opener"](e.get("event_id") or e.get("matchup"), mk, side, b["fair"], pt),
                                      {"fair": b["fair"], "point": pt}, mk, side))
        raw = self.raw_games.get((home, away))
        name = _rd.outcome_name(raw or {}, mk, side)
        if raw and name:
            _try("exchange", lambda: _rd.exchange(b["fair"], _rd.book_line(raw, _rd.EXCHANGES, mk, name, pt, same_point=True)))
        if mk == "totals" and sp in _wx.SPORTS and start:
            _try("weather", lambda: _rd.weather(sp, self.fetch["weather"](sp, home, start), mk, side))
        if sp not in self._inj:
            try:
                self._inj[sp] = self.fetch["injuries"](sp)
            except Exception:
                self._inj[sp] = None
        _try("injuries", lambda: _rd.injuries(_inj.for_team(self._inj[sp], home), _inj.for_team(self._inj[sp], away),
                                              sp, mk, side, home, away))
        if sp == "mlb":
            if "mlb" not in self._prob:
                try:
                    self._prob["mlb"] = self.fetch["probables"]("mlb")
                except Exception:
                    self._prob["mlb"] = None
            _try("starters", lambda: _rd.starters(_inj.probable_for(self._prob["mlb"], home),
                                                  _inj.probable_for(self._prob["mlb"], away), mk, side, home, away))
        return out


def agent_looks(e: dict, b: dict, spec: dict) -> bool:
    """Does the agent weigh this row at all? It also reads rows priced a
    little worse than the sharp line, so this looks past positive edges."""
    from calc import filters
    return float(e.get("edge") or 0) > 0 or filters.keeps(spec, b)


def scan_card(edges: list, spec: dict, src: Sources) -> dict:
    """The agent's card for these board rows.

    Writes each weighed row's verdict onto it (capper, capper_note,
    capper_short) and the trial's picks (trial_pick), then applies one per game
    and the daily cap. Returns {"units": {id(row): units}} for the rows taken.
    """
    from calc import filters, handicapper as _hc, trial as _trial
    passed, trial_cands = [], []
    for e in edges:
        e.pop("trial_pick", None)
        b = filters.from_edge(e)
        if b is None:
            continue
        # The trial version (calc.trial) weighs a few prices the agent does
        # not. They are assessed for the trial only: nothing below is attached
        # to the row for the agent or the Desk.
        look = agent_looks(e, b, spec)
        trial_look = _trial.looks(b)
        if not (look or trial_look):
            continue
        sig, fm, reads = src.facts(e, b, spec, trial_look)
        a = _hc.assess(b, splits=sig, form=fm, reads=reads)
        if trial_look:
            tr = _trial.takes(b, a["form"], a["checks_for"], a["checks_against"])
            if tr:
                trial_cands.append(dict(b, _rule=tr["name"], _form=a["form"], _reads=dict(a["reads"])))
        if not look:
            continue
        e["capper_note"] = a["note"]
        e["capper_short"] = a["short"]
        # Structured verdict for the Desk and the paper ledger.
        e["capper"] = {k: a[k] for k in ("passes", "confidence", "reasons", "steps", "stopped_at", "checks_for",
                                         "checks_against", "reads", "read_lines", "form", "money")}
        e["capper"].update(units=0.0, taken=False, dec=b["dec"], fair=b["fair"], edge_pp=b["edge_pp"],
                           market=b["market"], side=b["side"])
        if a["passes"]:
            passed.append(dict(b, _units=a["units"]))
    for t in _trial.one_per_game(trial_cands):
        t["_edge"]["trial_pick"] = {"key": _trial.KEY, "rule": t["_rule"], "form": t["_form"], "reads": t["_reads"],
                                    "dec": t["dec"], "fair": t["fair"], "edge_pp": t["edge_pp"]}
    # form and money first, then one per game and eight a day
    return {"units": {id(b["_edge"]): b["_units"] for b in _hc.cap(passed)}}
