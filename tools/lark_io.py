"""Thin lark-cli subprocess wrapper."""
from __future__ import annotations

import json
import subprocess
from typing import Any


def run_lark(*args: str) -> dict[str, Any]:
    cmd = ["lark-cli", "base", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    raw = proc.stdout.strip() or proc.stderr.strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(raw) from exc
    if not data.get("ok", True):
        raise RuntimeError(json.dumps(data, ensure_ascii=False))
    return data