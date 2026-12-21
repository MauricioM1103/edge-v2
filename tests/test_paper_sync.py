"""The agent's paper record is kept beside the ledger in the private GitHub
repo, so a hosted restart does not wipe it. Also: a refused Odds API key is
reported in plain words. In-memory stand-ins; no network.
"""
import base64
import datetime as dt
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apis import odds as odds_api  # noqa: E402
from calc import desk as D  # noqa: E402
from storage import agent_ledger as L  # noqa: E402
from storage import picks as picks_store  # noqa: E402
from storage import remote  # noqa: E402

FAILS = 0
TOKEN = "tok_SECRET_do_not_print"


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


class FakeRepo:
    """GET/PUT /repos/{repo}/contents/{path} for any number of files."""

    def __init__(self, files=None):
        self.files = {k: {"rows": v, "sha": "sha0"} for k, v in (files or {}).items()}
        self.puts = []
        self.fail = False

    def __call__(self, method, url, token, body=None, timeout=12.0):
        if self.fail:
            return 0, {"message": "URLError"}
        name = url.split("/contents/", 1)[1].split("?")[0]
        f = self.files.get(name)
        if method == "GET":
            if f is None:
                return 404, {"message": "Not Found"}
            return 200, {"sha": f["sha"], "content": base64.b64encode(json.dumps(f["rows"]).encode()).decode()}
        if f is not None and body.get("sha") != f["sha"]:
            return 409, {"message": "sha mismatch"}
        self.puts.append(name)
        sha = f"sha{len(self.puts)}"
        self.files[name] = {"rows": json.loads(base64.b64decode(body["content"]).decode()), "sha": sha}
        return 200, {"content": {"sha": sha}}


def edge(event="g1", label="Under 5.5", price=-115, start_in_h=3.0, units=1.0):
    now = dt.datetime(2026, 12, 11, 18, 0, tzinfo=dt.timezone.utc)
    return {"event_id": event, "matchup": "A @ B", "market": "totals", "side_label": label, "point": 5.5,
            "price": price, "book": "Bovada", "fair_prob": 0.55, "book_implied": 0.535, "_sport": "nhl",
            "status_state": "pre", "start_utc": (now + dt.timedelta(hours=start_in_h)).isoformat(), "agent_pick": True,
            "capper": {"units": units, "confidence": 4, "reads": {"rest": "supports"}, "steps": []}}, now


def setup(fake, secrets=None):
    remote._reset_for_tests()
    remote._http = fake
    s = {"ledger_github_repo": "me/edge-data", "ledger_github_token": TOKEN} if secrets is None else secrets
    remote._secret = lambda name: s.get(name)


def stored(i):
    return {"id": f"old{i}", "event_id": f"old-g{i}", "market": "h2h", "selection": f"Team {i}", "status": "win",
            "price_american": -110, "risk_units": 1.0, "source": L.SOURCE, "created_at": "2026-12-01T00:00:00+00:00"}


def test_sync():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "agent_picks.json")
    real = (L.default_path, picks_store._default_path, remote._http, remote._secret)
    L.default_path = lambda: path
    picks_store._default_path = lambda: os.path.join(tmp, "picks.json")
    try:
        print("== where the copy lives")
        setup(FakeRepo())
        check("beside the ledger by default", remote.config(paper=True)["path"] == "agent_picks.json"
              and remote.config()["path"] == "picks.json")
        setup(FakeRepo(), {"ledger_github_repo": "me/r", "ledger_github_token": TOKEN, "ledger_github_path": "edge/picks.json"})
        check("in the ledger's folder when it has one", remote.config(paper=True)["path"] == "edge/agent_picks.json")
        setup(FakeRepo(), {"ledger_github_repo": "me/r", "ledger_github_token": TOKEN, "agent_ledger_github_path": "x/paper.json"})
        check("or wherever the optional secret says", remote.config(paper=True)["path"] == "x/paper.json")

        print("== a restart with a stored record")
        fake = FakeRepo({"agent_picks.json": [stored(1), stored(2)], "picks.json": [{"id": "real"}]})
        setup(fake)
        got = L.list_picks(path)
        check("the stored picks come back", [p["id"] for p in got] == ["old1", "old2"], str(got)[:120])
        check("the real ledger's copy was not read as the paper record", all(p.get("source") == L.SOURCE for p in got))
        e, now = edge()
        check("a new pick is added on top", L.log_card([e], path=path, now=now) == 1 and len(L.list_picks(path)) == 3)
        check("and pushed to the paper file only", fake.puts == ["agent_picks.json"] and len(fake.files["agent_picks.json"]["rows"]) == 3
              and fake.files["picks.json"]["rows"] == [{"id": "real"}], str(fake.puts))
        check("status line says so", "restored 2 picks" in remote.describe_status(paper=True)
              and remote.describe_status(paper=True).startswith("Paper record"), remote.describe_status(paper=True))
        check("the ledger's own status is untouched", remote.STATUS["restored_rows"] is None and remote._state["sha"] is None)
        again, _ = edge()
        n_puts = len(fake.puts)
        L.log_card([again], path=path, now=now + dt.timedelta(minutes=5))
        check("a repeat scan does not write a commit", len(fake.puts) == n_puts, str(fake.puts))

        print("== the stored copy cannot be read at start")
        os.remove(path)
        fake = FakeRepo({"agent_picks.json": [stored(1), stored(2), stored(3)]})
        fake.fail = True
        setup(fake)
        e2, now = edge(event="g9")
        check("nothing is recorded while the answer is unknown", L.log_card([e2], path=path, now=now) == 0 and not os.path.exists(path))
        check("the problem is reported", "PROBLEM" in remote.describe_status(paper=True), remote.describe_status(paper=True))
        fake.fail = False
        check("next scan restores first, then adds", L.log_card([e2], path=path, now=now) == 1 and len(L.list_picks(path)) == 4)
        check("so the stored record only grows", len(fake.files["agent_picks.json"]["rows"]) == 4)

        print("== first run, nothing stored yet")
        os.remove(path)
        fake = FakeRepo()
        setup(fake)
        e3, now = edge(event="g10")
        check("the first pick creates the file in the repo", L.log_card([e3], path=path, now=now) == 1
              and len(fake.files["agent_picks.json"]["rows"]) == 1)

        print("== without the secrets (a local machine)")
        os.remove(path)
        fake = FakeRepo({"agent_picks.json": [stored(1)]})
        setup(fake, {})
        e4, now = edge(event="g11")
        check("picks are recorded locally and nothing is sent", L.log_card([e4], path=path, now=now) == 1 and fake.puts == []
              and len(L.list_picks(path)) == 1 and remote.describe_status(paper=True) == "")

        print("== a file that is not the paper record")
        setup(FakeRepo({"agent_picks.json": [stored(1)]}))
        other = os.path.join(tmp, "scratch.json")
        e5, now = edge(event="g12")
        check("is never synced", L.log_card([e5], path=other, now=now) == 1 and len(L.list_picks(other)) == 1)
        check("the token is not in any status text", TOKEN not in json.dumps(remote.PAPER_STATUS) + remote.describe_status(paper=True))
    finally:
        L.default_path, picks_store._default_path, remote._http, remote._secret = real
        remote._reset_for_tests()
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def test_two_apps():
    print("== merging two copies")
    a = dict(stored(1), id="a", event_id="g1", selection="Over 5.5", market="totals", point=5.5, status="open", created_at="2026-12-11T08:00:00+00:00")
    b = dict(a, id="b", selection="Under 5.5", price_american=120, created_at="2026-12-11T08:20:00+00:00")
    c = dict(stored(2), id="c", created_at="2026-12-10T08:00:00+00:00")
    m = L.merge([b, c], [a])
    check("one row per game market, the first logged wins", [p["id"] for p in m] == ["c", "a"], str([p["id"] for p in m]))
    check("whichever side holds the earlier one", [p["id"] for p in L.merge([a], [b, c])] == ["c", "a"])
    check("a graded copy beats an open copy of the same row", L.merge([a], [dict(a, status="win")])[0]["status"] == "win"
          and L.merge([dict(a, status="win")], [a])[0]["status"] == "win")
    check("nothing else is dropped", len(L.merge([a, c], [stored(3)])) == 3)
    check("merging is stable", L.merge(m, m) == m)

    print("== a hosted app and a local app sharing one record")
    tmp = tempfile.mkdtemp()
    hosted, local = os.path.join(tmp, "hosted.json"), os.path.join(tmp, "local.json")
    real = (L.default_path, picks_store._default_path, remote._http, remote._secret, L.SYNC_EVERY_S)
    picks_store._default_path = lambda: os.path.join(tmp, "picks.json")
    L.SYNC_EVERY_S = 0
    fake = FakeRepo()
    paper_only = {"agent_ledger_github_repo": "me/edge-data", "agent_ledger_github_token": TOKEN}

    def use(path):   # switch which "machine" is running
        L.default_path = lambda: path
        remote._paper_state.update(restored_for=None, sha=None, material=None, last_push=0.0, last_quiet_push=0.0, last_sync=0.0)

    try:
        setup(fake, paper_only)
        check("paper-only secrets turn on the paper sync", remote.config(paper=True) is not None)
        check("and leave the real ledger's sync off", remote.config() is None)
        use(hosted)
        e1, now = edge(event="g1")
        L.log_card([e1], path=hosted, now=now)
        use(local)
        e1b, _ = edge(event="g1", price=+105)       # same game seen later at a better price
        e2, _ = edge(event="g2")
        check("local adds only the game hosted does not have", L.log_card([e1b, e2], path=local, now=now + dt.timedelta(minutes=9)) == 1)
        rows = L.list_picks(local)
        check("local now shows both, with hosted's original price", len(rows) == 2 and
              [p["price_american"] for p in rows if p["event_id"] == "g1"] == [-115], str([(p["event_id"], p["price_american"]) for p in rows]))
        use(hosted)
        check("hosted picks up local's pick on its next scan", len(L.list_picks(hosted)) == 2)
        check("the stored record holds both", len(fake.files["agent_picks.json"]["rows"]) == 2)
        rows = picks_store._load_for_write(hosted)
        rows[0]["status"] = "win"
        picks_store._save(hosted, rows)
        L._sync(hosted, force=True)
        use(local)
        check("a result graded on one app reaches the other", sorted(p["status"] for p in L.list_picks(local)) == ["open", "win"])
        puts = len(fake.puts)
        L.list_picks(local)
        use(hosted)
        L.list_picks(hosted)
        check("once they agree, nothing more is written", len(fake.puts) == puts, str(len(fake.puts) - puts))
    finally:
        L.default_path, picks_store._default_path, remote._http, remote._secret, L.SYNC_EVERY_S = real
        remote._reset_for_tests()
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def test_shipped_backtest():
    print("== backtest copy in the repo")
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    shipped = D.backtest_picks(os.path.join(here, "data", "agent_backtest"))
    r = D.record(shipped)
    check("the shipped copy has graded picks", r["n"] > 300 and r["wins"] + r["losses"] + r["pushes"] == r["n"], str(r["n"]))
    check("each has what the Desk draws", all(p["day"] and p["dec"] > 1 and p["label"] and p["sport"] for p in shipped))
    check("the checks table can be built from it", len(D.checks_table(shipped)) > 5)


def test_refused_key():
    print("== a refused Odds API key")
    saved = dict(odds_api.FETCH_PROBLEMS)
    try:
        odds_api.FETCH_PROBLEMS.clear()
        check("no problems, no message", odds_api.describe_fetch_problems() == "")
        odds_api.FETCH_PROBLEMS["/sports/x/odds"] = {"age_s": None, "error": "HTTPError 401", "served": False,
                                                    "key_refused": "API key is deactivated."}
        msg = odds_api.describe_fetch_problems()
        check("is said in plain words with the API's reason", "refusing this app's key" in msg and "deactivated" in msg, msg)
        odds_api.FETCH_PROBLEMS["/sports/x/odds"] = {"age_s": 99999.0, "error": "URLError", "served": False, "key_refused": None}
        check("an ordinary outage keeps the old wording", odds_api.describe_fetch_problems().startswith("Odds feed problem."))
    finally:
        odds_api.FETCH_PROBLEMS.clear()
        odds_api.FETCH_PROBLEMS.update(saved)


def test_failed_fetch_not_remembered():
    print("== a failed odds request is retried, not remembered")
    import logging
    logging.disable(logging.CRITICAL)  # Streamlit warns when run outside its server
    from ui import pages
    real_get, real_wait, saved = odds_api.get_odds, pages.ODDS_RETRY_AFTER_S, dict(odds_api.FETCH_PROBLEMS)
    calls = {"n": 0, "ok": False}

    def fake_get(sport, regions="eu", markets="h2h", cache_ttl=0, **kw):
        calls["n"] += 1
        if calls["ok"]:
            odds_api.FETCH_PROBLEMS.pop(f"/sports/{sport}/odds", None)
            return [{"id": "g1"}]
        odds_api.FETCH_PROBLEMS[f"/sports/{sport}/odds"] = {"age_s": None, "error": "HTTPError 401", "served": False, "key_refused": True}
        return []

    try:
        odds_api.FETCH_PROBLEMS.clear()
        pages._ODDS_FAILED_AT.clear()
        odds_api.get_odds = fake_get
        args = ("nhl", "test-region-a", "h2h", 3600)
        check("a refused request gives no games", pages.load_odds(*args) == [] and calls["n"] == 1)
        check("and is not asked again straight away", pages.load_odds(*args) == [] and calls["n"] == 1)
        pages.ODDS_RETRY_AFTER_S = 0
        calls["ok"] = True
        check("once the key works the next load gets odds", pages.load_odds(*args) == [{"id": "g1"}] and calls["n"] == 2)
        check("a good answer is kept", pages.load_odds(*args) == [{"id": "g1"}] and calls["n"] == 2)
        calls["ok"] = False
        odds_api.FETCH_PROBLEMS.clear()
        n = calls["n"]
        odds_api.get_odds = lambda *a, **k: (calls.__setitem__("n", calls["n"] + 1), [])[1]
        args2 = ("nhl", "test-region-b", "h2h", 3600)
        pages.load_odds(*args2)
        pages.load_odds(*args2)
        check("a real no-games answer is still kept (no repeat spend)", calls["n"] == n + 1, str(calls["n"] - n))
    finally:
        odds_api.get_odds, pages.ODDS_RETRY_AFTER_S = real_get, real_wait
        odds_api.FETCH_PROBLEMS.clear()
        odds_api.FETCH_PROBLEMS.update(saved)
        logging.disable(logging.NOTSET)


def test_two_sessions_saving_at_once():
    """The hosted app runs every open tab as a thread of one process. Two saves at the same moment must each
    leave a whole file: sharing one temp file between them wrote one copy over the other (Dec 21 2026)."""
    import threading
    print("\n== two sessions saving the record at the same moment ==")
    folder = tempfile.mkdtemp(prefix="race_")
    path = os.path.join(folder, "agent_picks.json")

    def rows(pad):
        return [{"id": f"{i:05d}", "status": "open", "pad": "x" * pad} for i in range(300)]
    json.dump(rows(50), open(path, "w", encoding="utf-8"))

    def writer(pad):
        for _ in range(25):
            picks_store._save(path, rows(pad))
    threads = [threading.Thread(target=writer, args=(pad,)) for pad in (50, 900, 200, 1500)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    try:
        got, problem = json.load(open(path, encoding="utf-8")), ""
    except ValueError as ex:
        got, problem = None, str(ex)[:60]
    check("the file is still whole", got is not None and len(got) == 300, problem)
    check("no temp files are left behind", [f for f in os.listdir(folder) if f.endswith(".tmp")] == [], str(os.listdir(folder)))


def test_corrupt_file_is_repaired():
    """A paper record file that is no longer JSON blocked every write and failed silently on the hosted app
    (Dec 21 2026). With a good stored copy it is set aside and restored; without one it is left alone and said."""
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "agent_picks.json")
    real = (L.default_path, picks_store._default_path, remote._http, remote._secret)
    L.default_path = lambda: path
    picks_store._default_path = lambda: os.path.join(tmp, "picks.json")
    broken = json.dumps([stored(1)], indent=2) + "\n  }\n]"
    try:
        print("\n== the paper record file here is corrupt")
        fake = FakeRepo({"agent_picks.json": [stored(1), stored(2)]})
        setup(fake)
        open(path, "w", encoding="utf-8").write(broken)
        got = L.list_picks(path)
        check("the stored picks come back", [p["id"] for p in got] == ["old1", "old2"], str(got)[:120])
        check("the file is whole again", len(json.load(open(path, encoding="utf-8"))) == 2)
        kept = [f for f in os.listdir(tmp) if f.startswith("agent_picks.backup-corrupt-")]
        check("the broken file is kept beside it, unchanged",
              len(kept) == 1 and open(os.path.join(tmp, kept[0]), encoding="utf-8").read() == broken, str(os.listdir(tmp)))
        check("nothing was sent to the stored copy for it", fake.puts == [], str(fake.puts))
        check("the status line says picks were restored", "restored 2 picks" in remote.describe_status(paper=True),
              remote.describe_status(paper=True))
        e, now = edge()
        check("and picks are recorded again", L.log_card([e], path=path, now=now) == 1 and len(L.list_picks(path)) == 3)

        print("== corrupt here and nothing stored to restore from")
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))
        setup(FakeRepo({"agent_picks.json": []}))
        open(path, "w", encoding="utf-8").write(broken)
        e2, now = edge(event="g7")
        check("nothing is recorded", L.log_card([e2], path=path, now=now) == 0)
        check("the file is left exactly as it was", open(path, encoding="utf-8").read() == broken and os.listdir(tmp) == ["agent_picks.json"],
              str(os.listdir(tmp)))
        check("and the Desk is told", "PROBLEM" in remote.describe_status(paper=True) and "cannot be read" in remote.describe_status(paper=True),
              remote.describe_status(paper=True))
    finally:
        L.default_path, picks_store._default_path, remote._http, remote._secret = real
        remote._reset_for_tests()


if __name__ == "__main__":
    test_corrupt_file_is_repaired()
    test_two_sessions_saving_at_once()
    test_failed_fetch_not_remembered()
    test_sync()
    test_two_apps()
    test_shipped_backtest()
    test_refused_key()
    print(f"\n{'ALL PASS' if FAILS == 0 else f'{FAILS} FAILED'}")
    sys.exit(1 if FAILS else 0)
