"""Your yes or no on picks the factory held for review. A local file; a decided pick is gated again."""
from __future__ import annotations

import json
import os
from typing import Optional

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(HERE, ".factory", "approvals.json")


def load(path: str = PATH) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if v in ("approved", "rejected")} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def decide(pick_key: str, verdict: str, path: str = PATH) -> Optional[dict]:
    """Record "approved" or "rejected". Returns the table, or None when the disk cannot be written."""
    if verdict not in ("approved", "rejected"):
        raise ValueError("verdict must be approved or rejected")
    d = load(path)
    d[pick_key] = verdict
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        return None
    return d
