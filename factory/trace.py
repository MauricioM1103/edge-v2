"""The record of a run: one step per agent call, gate and phase.

Runs are saved as JSON files under .factory/runs (local, not committed). The
hosted app's disk is wiped on restart and may not be writable, so saving never
raises and the newest runs are also kept in memory.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
import re
from typing import Optional

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(HERE, ".factory", "runs")
MEMORY: list = []          # newest first
MEMORY_KEEP = 20


def digest(obj) -> str:
    """A short fingerprint of any JSON-like value, the same whatever the key order."""
    raw = json.dumps(obj, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


class Trace:
    def __init__(self, run_id: str, started_at: str):
        self.run_id, self.started_at, self.steps = run_id, started_at, []

    def step(self, phase: int, kind: str, name: str, ms: float, input_digest: str, output, error: str = "",
             decision: str = "", retries: int = 0, parent: Optional[int] = None) -> dict:
        rec = {"run_id": self.run_id, "seq": len(self.steps) + 1, "parent": parent, "phase": phase, "kind": kind,
               "name": name, "ms": round(float(ms), 2), "input_digest": input_digest, "output": output,
               "error": error, "decision": decision, "retries": retries, "cost": 0.0}
        self.steps.append(rec)
        return rec


def _name(run: dict) -> str:
    stamp = re.sub(r"[^0-9]", "", str(run.get("started_at") or ""))[:14].ljust(14, "0")
    return f"{stamp}-{re.sub(r'[^A-Za-z0-9_-]', '', str(run.get('run_id') or 'run'))}.json"


def save(run: dict, folder: str = FOLDER, keep: int = 200) -> Optional[str]:
    """Write a run and prune old ones. Returns the path, or None when the disk says no."""
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, _name(run))
        tmp = f"{path}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"   # one per save: sessions are threads of one process
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(run, f, default=str)
        os.replace(tmp, path)
        files = sorted(x for x in os.listdir(folder) if x.endswith(".json"))
        for old in files[:-max(1, int(keep))]:
            os.remove(os.path.join(folder, old))
        return path
    except OSError:
        return None


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def recent(folder: str = FOLDER, n: int = 20) -> list:
    try:
        files = sorted((x for x in os.listdir(folder) if x.endswith(".json")), reverse=True)[:n]
    except OSError:
        return []
    out = []
    for x in files:
        try:
            out.append(load(os.path.join(folder, x)))
        except (OSError, ValueError):
            continue
    return out


def remember(run: dict) -> None:
    MEMORY.insert(0, run)
    del MEMORY[MEMORY_KEEP:]
