"""Run every test file with one command.

    python run_tests.py            # everything, including the live ESPN check
    python run_tests.py --offline  # no network (what CI and the pre-push check use)

Most tests/test_*.py files are standalone scripts that exit non-zero on failure.
A file with no __main__ block is a pytest file and is run with pytest. A file
that ends without running a single check counts as a failure.
"""
import glob
import os
import re
import subprocess
import sys
import time


def is_script(path: str) -> bool:
    with open(path, encoding="utf-8") as fh:
        return "__main__" in fh.read()


def main() -> int:
    offline = "--offline" in sys.argv[1:]
    here = os.path.dirname(os.path.abspath(__file__))
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    if offline:
        env["EDGE_OFFLINE"] = "1"
    files = sorted(glob.glob(os.path.join(here, "tests", "test_*.py")))
    if not files:
        print("no test files found")
        return 1
    failed = []
    total_pass = total_fail = 0
    for f in files:
        t0 = time.time()
        script = is_script(f)
        cmd = [sys.executable, f] if script else [sys.executable, "-m", "pytest", "-q", f]
        r = subprocess.run(cmd, cwd=here, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = r.stdout or ""
        if script:
            p, x = out.count("[PASS]"), out.count("[FAIL]")
        else:
            p, x = (sum(map(int, re.findall(rf"(\d+) {w}", out))) for w in ("passed", "(?:failed|error)"))
        total_pass += p
        total_fail += x
        ok = r.returncode == 0 and p + x > 0
        print(f"{'ok  ' if ok else 'FAIL'}  {os.path.basename(f):28s} {p:3d} passed {x:2d} failed  {time.time() - t0:4.1f}s")
        if not ok:
            failed.append(f)
            for line in out.splitlines():
                if "[FAIL]" in line or line.startswith(("FAILED ", "ERROR ")):
                    print("      " + line.strip())
            if p + x == 0:
                print("      ran no checks")
            if r.stderr:
                print("      " + r.stderr.strip().splitlines()[-1])
    mode = "offline" if offline else "with live checks"
    print(f"\n{total_pass} checks passed, {total_fail} failed across {len(files)} files ({mode})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
