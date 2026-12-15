#!/usr/bin/env python3
"""Refresh writable_fields hints for Client/Brand/Contact from Lark API."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.base_agent.catalog_io import repo_root

ROOT = repo_root()
CATALOG_PATH = ROOT / "config" / "bases" / "sales-crm-cbc.json"

SKIP = frozenset(
    {
        "formula",
        "lookup",
        "created_time",
        "created_at",
        "modified_time",
        "autonumber",
        "button",
    }
)

# Run as module to avoid import path issues
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from tools.base_agent.catalog_io import load_catalog  # noqa: E402
from tools.base_agent.lark_io import run_lark as _run_lark  # noqa: E402


def sync_writable(catalog_path: Path = CATALOG_PATH) -> dict:
    catalog = load_catalog(catalog_path)
    changes: dict[str, list[str]] = {}
    for key in ("client", "brand", "contact"):
        t = catalog["tables"][key]
        data = _run_lark(
            "+field-list",
            "--base-token",
            catalog["base_token"],
            "--table-id",
            t["table_id"],
            "--as",
            catalog.get("identity_default", "user"),
        )
        writable = []
        readonly = []
        for f in data["data"]["fields"]:
            if f.get("type") in SKIP:
                readonly.append(f["name"])
            else:
                writable.append(f["name"])
        old_w = set(t.get("writable_fields", []))
        new_w = set(writable)
        if old_w != new_w:
            changes[key] = sorted(new_w - old_w) + [f"-{x}" for x in sorted(old_w - new_w)]
        t["writable_fields"] = writable
        t["read_only_fields"] = readonly

    catalog["updated_at"] = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc
    ).strftime("%Y-%m-%d")
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"catalog": str(catalog_path), "field_changes": changes}


if __name__ == "__main__":
    print(json.dumps(sync_writable(), ensure_ascii=False, indent=2))