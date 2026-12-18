"""The Handicapper Desk vault: its folders, the fields every note carries, and that no link is broken. No network."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import vault_paths as V  # noqa: E402

FAILS = 0


def check(name, cond, detail=""):
    global FAILS
    if not cond:
        FAILS += 1
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def notes():
    out = {}
    for root, dirs, files in os.walk(V.VAULT):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.endswith(".md"):
                rel = os.path.relpath(os.path.join(root, f), V.VAULT).replace("\\", "/")
                with open(os.path.join(root, f), encoding="utf-8") as fh:
                    out[rel] = fh.read()
    return out


def front(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    return dict(re.findall(r"^([A-Za-z_]+):\s*(.*)$", m.group(1), re.M)) if m else {}


def test_structure(N):
    print("== the desk's folders")
    for d in (V.DESK, V.STRAT_MM, V.STRAT_SB, V.BACKTESTS, V.RESEARCH, V.MODELS, V.JOURNAL, V.RESULTS, V.ARCHIVE, V.TEMPLATES, V.META):
        check(f"{d} exists", os.path.isdir(os.path.join(V.VAULT, d)))
    top = sorted(d for d in os.listdir(V.VAULT) if not d.startswith("."))
    check("nothing sits outside the ten folders", top == sorted({x.split("/")[0] for x in (V.DESK, V.STRAT_MM, V.BACKTESTS, V.RESEARCH, V.MODELS, V.JOURNAL, V.RESULTS, V.ARCHIVE, V.TEMPLATES, V.META)}), str(top))
    for f in (f"{V.DESK}/Dashboard.md", f"{V.DESK}/Active Focus.md", f"{V.DESK}/Daily Brief.md", f"{V.META}/How to work at this desk.md",
              f"{V.META}/Taxonomy.md", f"{V.META}/Maintenance.md", f"{V.TEMPLATES}/Strategy.md", f"{V.TEMPLATES}/Backtest Run.md",
              f"{V.TEMPLATES}/Research Insight.md", f"{V.TEMPLATES}/Daily Journal.md", f"{V.TEMPLATES}/Model.md"):
        check(f"{f} is there", f in N)
    agents = [k for k in N if k.startswith(f"{V.META}/Agents/")]
    check("four agent briefs", len(agents) == 4, str(agents))
    check("at least 25 market-making strategies", sum(k.startswith(V.STRAT_MM + "/") for k in N) >= 25)
    check("at least 16 sportsbook approaches", sum(k.startswith(V.STRAT_SB + "/") for k in N) >= 16)
    check("six or more model notes", sum(k.startswith(V.MODELS + "/") for k in N) >= 6)


def test_fields(N):
    print("== what every note carries")
    models = {os.path.basename(k)[:-3] for k in N if k.startswith(V.MODELS + "/")}
    bad, nomodel = [], []
    for k, t in N.items():
        if k.startswith(V.TEMPLATES + "/"):
            continue
        fm = front(t)
        if "type" not in fm and not k.endswith("README.md"):
            bad.append(k)
        if k.startswith("02 Strategies/"):
            fam = "market-making" if k.startswith(V.STRAT_MM) else "sportsbook"
            if fm.get("type", "").strip('"') != "strategy" or fm.get("family", "").strip('"') != fam or not fm.get("status"):
                bad.append(k)
            if fam == "market-making" and fm.get("status", "").strip('"') != "idea":
                m = re.search(r"\[\[([^\]|]+)", fm.get("model", ""))
                if not m or m.group(1) not in models:
                    nomodel.append(k)
    check("every note has a type; every strategy a family and a status", not bad, str(bad[:4]))
    check("every tested market-making strategy names a note in 05 Models", not nomodel, str(nomodel[:4]))
    stat = {front(t).get("status", "").strip('"') for k, t in N.items() if k.startswith("02 Strategies/")}
    check("statuses come from the taxonomy", stat <= set(V.STATUSES), str(stat))


def test_links(N):
    print("== links")
    count = {}
    for k in N:
        count[os.path.basename(k)[:-3]] = count.get(os.path.basename(k)[:-3], 0) + 1
    dup = sorted(n for n, c in count.items() if c > 1 and n != "README")
    check("no two notes share a name", not dup, str(dup))
    broken, total = [], 0
    for k, t in N.items():
        if k.startswith(V.TEMPLATES + "/"):
            continue
        t = re.sub(r"```.*?```", "", t, flags=re.S)
        for target in re.findall(r"\[\[([^\]|#\\]+)", t):
            total += 1
            if target.strip() not in count:
                broken.append((k, target))
    check(f"all {total} links land on a note", not broken, str(broken[:5]))
    lone = [k for k in N if k.startswith(("02 ", "03 ", "05 ")) and f"[[{V.DASHBOARD}" not in N[k]]
    check("strategies, runs and models link back to the desk", not lone, str(lone[:4]))
    old = [k for k, t in N.items() if re.search(r'FROM "(Strategies|Backtests|Sportsbook|Journal|Results|Research)"', t)]
    check("no live table still reads an old folder", not old, str(old))


if __name__ == "__main__":
    N = notes()
    test_structure(N)
    test_fields(N)
    test_links(N)
    print(f"\n{'OK' if not FAILS else str(FAILS) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
