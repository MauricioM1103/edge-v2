"""Register the research vault with Obsidian (if it is not already) and open it.

    python tools/open_vault.py
"""
import json
import os
import secrets
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.vault_paths import VAULT  # noqa: E402

CFG = os.path.join(os.environ["APPDATA"], "obsidian", "obsidian.json")
EXE = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "Obsidian", "Obsidian.exe")

if __name__ == "__main__":
    os.makedirs(os.path.dirname(CFG), exist_ok=True)
    try:
        with open(CFG, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    vaults = cfg.setdefault("vaults", {})
    if any(os.path.normcase(v.get("path", "")) == os.path.normcase(VAULT) for v in vaults.values()):
        print("vault already registered")
    else:
        for v in vaults.values():
            v.pop("open", None)
        vaults[secrets.token_hex(8)] = {"path": VAULT, "ts": int(time.time() * 1000), "open": True}
        with open(CFG, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        print("vault registered")
    subprocess.Popen([EXE], creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    print("Obsidian started")
