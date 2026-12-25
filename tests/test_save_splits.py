"""The daily splits saver (tools/save_splits.py). No network."""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import save_splits as S  # noqa: E402

NOW = dt.datetime(2026, 12, 30, 11, 0, tzinfo=dt.timezone.utc)


def _page(names, pages=1, junk=0):
    body = "".join(
        f'<div class="tb-se x"><h5><a>{a} @ {h}</a></h5><span>Fri 1/2 · 7:30 PM ET</span><div>Selection</div><div>Odds</div>'
        f'<div>Handle</div><div>Bets</div><div>Moneyline</div><div>{h}</div><div>-110</div><div>60%</div><div>40%</div></div>'
        for a, h in names)
    body += '<div class="tb-se x"><h5>something new</h5></div>' * junk
    return body + "".join(f'<a href="?tb_eg=1&#038;tb_page={i}">{i}</a>' for i in range(1, pages + 1))


def test_reads_every_page():
    pages = {1: _page([("A", "B")], 3), 2: _page([("C", "D")], 3), 3: _page([("E", "F")], 3)}
    r = S.read_sport("nhl", NOW, get=lambda sport, n: pages[n])
    assert [g["home"] for g in r["games"]] == ["B", "D", "F"] and r["error"] is None


def test_a_game_on_two_pages_is_saved_once():
    r = S.read_sport("nhl", NOW, get=lambda sport, n: _page([("A", "B")], 2))
    assert len(r["games"]) == 1


def test_start_time_gets_the_right_year():
    assert S.starts("Fri 1/2 · 7:30 PM ET", NOW) == "2027-01-02T19:30"
    assert S.starts("Tue 12/29 · 12:00 PM ET", NOW) == "2026-12-29T12:00"
    assert S.starts("Tue 12/29 · 12:15 AM ET", NOW) == "2026-12-29T00:15"
    assert S.starts("soon", NOW) is None


def test_a_failed_page_is_recorded_and_the_rest_kept():
    def get(sport, n):
        if n == 2:
            raise OSError("down")
        return _page([("A", "B")], 2)
    r = S.read_sport("nhl", NOW, get=get, wait=0)
    assert len(r["games"]) == 1 and "page 2" in r["error"]


def test_a_layout_change_is_reported():
    assert "could not be read" in S.read_sport("nhl", NOW, get=lambda s, n: _page([], junk=3))["error"]


def test_each_run_keeps_its_own_file(tmp_path):
    get = lambda s, n: _page([("A", "B")])  # noqa: E731
    a = S.save(str(tmp_path), NOW, ("nhl",), get)
    b = S.save(str(tmp_path), NOW, ("nhl",), get)
    assert a != b and len([f for f in os.listdir(tmp_path) if f.endswith(".json")]) == 2
    d = json.load(open(a, encoding="utf-8"))
    assert d["saved_at"].startswith("2026-12-30T11:00") and d["sports"]["nhl"]["games"][0]["starts"] == "2027-01-02T19:30"
