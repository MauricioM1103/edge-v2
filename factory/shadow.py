"""The factory running beside the current card: same rows, same facts, its own record. Never raises."""
from __future__ import annotations

import datetime as dt
from typing import Callable, Optional

from factory import approvals as AP, compare, config as C, learn, run as R, trace as T


def _peek(game_id, market, side):
    from apis import openers
    return openers.peek(game_id, market, side)


def shadow(rows: Optional[list], sources, store: Optional[dict] = None, demo: bool = False,
           now: Optional[dt.datetime] = None, ledger_path: Optional[str] = None, runs_folder: Optional[str] = None,
           config_path: Optional[str] = None, opener: Optional[Callable] = None) -> dict:
    """Run the factory on the scan's rows and compare. Returns {run, compare, new, error, config}.

    `new` is how many picks were added to the paper record (as trial rows; the caller sends the stored copy).
    A demo slate, a halted run and a cached run record nothing.
    """
    out = {"run": None, "compare": None, "new": 0, "error": "", "config": None}
    try:
        cfg = C.load(config_path) if config_path else C.load()
        out["config"] = cfg
        now = now or dt.datetime.now(dt.timezone.utc)
        from storage import agent_ledger as AL
        ledger = []
        if not demo:
            try:
                ledger = AL.list_picks(ledger_path) if ledger_path else AL.list_picks()
            except Exception:
                ledger = []
        run = R.run_cached(rows or [], cfg, sources, clock=now, store=store, opener=opener or _peek,
                           approvals=AP.load(), scorecards=learn.scorecards(ledger))
        cmp = compare.diff(run, rows or [])
        out.update(run=run, compare=cmp)
        if run.get("cached"):
            if not demo:
                AL.touch_closing(rows or [], path=ledger_path, now=now)
            return out
        keep = dict(run, compare=cmp, demo=bool(demo))
        T.remember(keep)
        if not demo:
            T.save(keep, runs_folder or T.FOLDER, keep=int(cfg["trace_keep"]))
            if cfg["mode"] in ("shadow", "live"):
                out["new"] = AL.log_factory(learn.picks_to_log(run, rows or []), path=ledger_path, now=now, push=False)
                AL.touch_closing(rows or [], path=ledger_path, now=now)
    except C.ConfigError as ex:
        out["error"] = str(ex)
    except Exception as ex:  # the page that called this must still draw
        out["error"] = f"The factory could not run ({type(ex).__name__}: {ex})"[:300]
    return out
