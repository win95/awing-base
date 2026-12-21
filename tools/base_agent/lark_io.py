"""Thin lark-cli subprocess wrapper."""
from __future__ import annotations

import json
import subprocess
from typing import Any


def run_lark(*args: str) -> dict[str, Any]:
    return run_lark_cli("base", *args)


def run_lark_cli(*args: str, timeout: float | None = None) -> dict[str, Any]:
    """Any lark-cli domain (base, calendar, contact, ...) -> parsed JSON."""
    cmd = ["lark-cli", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)
    raw = proc.stdout.strip() or proc.stderr.strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(raw) from exc
    if isinstance(data, dict) and not data.get("ok", True):
        raise RuntimeError(json.dumps(data, ensure_ascii=False))
    return data