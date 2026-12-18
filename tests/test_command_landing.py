"""The station landing page inside the app: the card it is handed and the page it is embedded as. No network."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from ui import command as K  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


CARD = [{"side_label": "Jazz win", "_sport": "nba", "matchup": "Jazz at Cavs", "book": "Kalshi", "market": "h2h",
         "capper": {"units": 0.5, "dec": 6.29, "edge_pp": 1.7, "taken": True}}]
PLAYING = [{"selection": "Hawks win", "sport": "nba", "event_name": "Hawks @ Nuggets", "book": "BetUS", "price_american": 155.0, "risk_units": 0.31}]
LIVE = {"wins": 8, "losses": 7, "net": 0.63, "staked": 17.0}


def test_payload():
    print("== the card handed to the station")
    d = K.desk_payload(CARD, PLAYING, LIVE, 0.81, "Thursday, Dec 17", 15.0)
    check("in-play picks come first, then the card", [c["label"] for c in d["card"]] == ["Hawks win", "Jazz win"])
    check("a pick whose game started is in play", [c["in_play"] for c in d["card"]] == [True, False])
    check("price, stake and edge carry over", (d["card"][1]["price"], d["card"][1]["units"], d["card"][1]["edge"]) == (6.29, 0.5, 1.7))
    check("an American-only price becomes decimal", d["card"][0]["price"] == 2.55, str(d["card"][0]["price"]))
    check("the record is the app's own", d["record"] == {"w": 8, "l": 7, "units": 0.63, "risked": 17.0})
    check("date, risk and unit size", (d["date"], d["at_risk"], d["unit"]) == ("Thursday, Dec 17", 0.81, 15.0))
    e = K.desk_payload([], [], {}, 0, "", 0)
    check("nothing on the card: empty, no crash", e["card"] == [] and e["record"] == {"w": 0, "l": 0, "units": 0.0, "risked": 0.0})
    check("a row with nothing in it does not crash", K.desk_payload([{}], [{}], LIVE, 0, "", 0)["card"][0]["price"] == 0.0)


def test_page():
    print("== the page the app embeds")
    d = K.desk_payload([{"side_label": "</script><b>x", "capper": {}}], [], LIVE, 0, "", 0)
    page = K.station_html(d)
    check("one self-contained page: no outside script files", 'src="data.js"' not in page and 'src="desk.js"' not in page)
    check("the roster data is inlined", "window.COMMAND" in page)
    check("it is told it is embedded", "window.EMBED" in page)
    check("a pick's text cannot close the script tag", "</script><b>x" not in page)
    check("the card is inside", "window.DESK" in page and "x" in page)


if __name__ == "__main__":
    test_payload()
    test_page()
    print("FAILED" if FAILS else "OK")
    sys.exit(1 if FAILS else 0)
