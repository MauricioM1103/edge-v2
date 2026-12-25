"""Reading archived VSiN betting-splits pages (backtest/splits_archive.py). No network."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backtest import splits_archive as A  # noqa: E402

OLD = ('<table><tr><td>Betting Splits</td></tr><tr><th>MLB - <a href="/mlb/games/?gamedate=2025-04-23">Wed</a></th><th>Money</th><th>Handle</th><th>Bets</th>'
       '<th>Total</th><th>Handle</th><th>Bets</th></tr><tr class=""><td><a data-param2="20250423MLB00901">x</a><a class="t" href="/mlb/teams/new-york-yankees">New York Yankees</a>'
       '<hr><a data-param2="20250423MLB00901">x</a><a class="t" href="/mlb/teams/boston-red-sox">Boston Red Sox </a><div class="collapse">more<hr></div></td>'
       '<td><div>+120</div><hr><div>-140</div></td><td><div>38%</div><hr><div>62%&nbsp;<i></i></div><div class="collapse"><div>-</div></div></td>'
       '<td><div>33%</div><hr><div>67%</div></td><td><div>8.5</div><hr><div>8.5</div></td><td><div>77%</div><hr><div>23%</div></td><td><div>70%</div><hr><div>30%</div></td></tr></table>')


def _new(team, slug, code, cells):
    return (f'<tr class="sp-row"><td><button data-gamecode="{code}">1</button></td><td><a class="sp-team-link" href="/nba/teams/{slug}">{team}</a></td>'
            + "".join(f'<td><span class="b">{c}</span></td>' for c in cells) + "</tr>")


NEW = ('<table><thead><tr><th colspan="2">NBA</th>' + "".join(f"<th><span>{x}</span><span>S</span></th>" for x in
       ("Spread", "Handle", "Bets", "Total", "Handle", "Bets", "Money", "Handle", "Bets")) + "</tr></thead>"
       + _new("Orlando Magic", "orlando-magic", "20260412NBA00064", ["-12.5", "68%", "48%", "222.5", "63%", "66%", "-750", "45%", "51%"])
       + _new("Boston Celtics", "boston-celtics", "20260412NBA00064", ["+12.5", "32%", "52%", "222.5", "37%", "34%", "+525", "55%", "49%"]) + "</table>")


def test_new_page_style():
    g, = A.parse(NEW)
    assert (g["sport"], g["day"], g["away"], g["home"]) == ("nba", "2026-04-12", "Orlando Magic", "Boston Celtics")
    assert g["markets"]["spreads"]["away"] == {"line": -12.5, "handle": 68.0, "bets": 48.0}
    assert g["markets"]["totals"]["over"] == {"line": 222.5, "handle": 63.0, "bets": 66.0}
    assert g["markets"]["h2h"]["home"]["bets"] == 49.0


def test_old_page_style_with_another_column_order():
    g, = A.parse(OLD)
    assert (g["sport"], g["day"], g["away"], g["home"]) == ("mlb", "2025-04-23", "New York Yankees", "Boston Red Sox")
    assert g["markets"]["h2h"]["home"] == {"line": -140.0, "handle": 62.0, "bets": 67.0}
    assert g["markets"]["totals"]["under"]["handle"] == 23.0


def test_missing_numbers_are_left_out():
    g, = A.parse(NEW.replace("68%", "-"))
    assert "spreads" not in g["markets"] and "totals" in g["markets"]


def test_only_the_last_copy_before_kickoff_is_used():
    t = lambda h: dt.datetime(2026, 4, 12, h, tzinfo=dt.timezone.utc)  # noqa: E731
    caps = [(t(10), "a"), (t(16), "b"), (t(20), "c")]
    assert A.last_before(caps, t(19)) == (t(16), "b")
    assert A.last_before(caps, t(9)) is None
    assert A.last_before(caps, t(16)) == (t(10), "a")


def test_2024_page_style_with_the_code_in_the_link():
    g, = A.parse(OLD.replace('data-param2="20250423MLB00901"', 'href="/x.php?modalpage=dksplitsgame&gameid=20241206NHL00102"')
                 .replace("/mlb/teams", "/nhl/teams").replace("<th>Money</th>", "<th>Goal</th>"))
    assert (g["sport"], g["day"]) == ("nhl", "2024-12-06") and set(g["markets"]) == {"spreads", "totals"}


def test_college_names_come_from_the_link():
    g, = A.parse(OLD.replace("MLB", "CFB").replace("/mlb/teams/new-york-yankees", "/college-football/teams/ohio-st-buckeyes")
                 .replace("/mlb/teams/boston-red-sox", "/college-football/teams/notre-dame-fighting-irish"))
    assert (g["away"], g["home"]) == ("Ohio State Buckeyes", "Notre Dame Fighting Irish")
