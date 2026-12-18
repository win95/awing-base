#!/usr/bin/env python3
"""List Base blocks (dashboard, workflow, folder, ...) via lark-cli."""
from __future__ import annotations

import json
import subprocess
from typing import Any


def _run(cmd: list[str]) -> dict[str, Any]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    raw = proc.stdout.strip() or proc.stderr.strip()
    data = json.loads(raw)
    if not data.get("ok", True):
        raise RuntimeError(raw)
    return data


def explore_blocks(base_token: str, identity: str = "user") -> dict[str, Any]:
    data = _run(
        ["lark-cli", "base", "+base-block-list", "--base-token", base_token, "--as", identity]
    )
    blocks = data.get("data", {}).get("items") or data.get("data", {}).get("blocks") or []
    return {
        "base_token": base_token,
        "block_count": len(blocks),
        "blocks": blocks,
    }


if __name__ == "__main__":
    import sys

    token = sys.argv[1] if len(sys.argv) > 1 else ""
    print(json.dumps(explore_blocks(token), ensure_ascii=False, indent=2))