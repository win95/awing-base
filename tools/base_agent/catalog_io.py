"""Catalog and inventory file I/O."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

def repo_root() -> Path:
    env = __import__("os").environ.get("AWING_REPO", "").strip()
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[2]


ROOT = repo_root()
CATALOG_DIR = ROOT / "config" / "bases"

SKIP_WRITE_TYPES = frozenset(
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


def load_catalog(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_absolute():
        p = CATALOG_DIR / p
    if not p.suffix:
        p = p.with_suffix(".json")
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def load_inventory(catalog: dict[str, Any]) -> dict[str, Any]:
    ref = catalog.get("inventory_file", "sales-crm-inventory.json")
    p = CATALOG_DIR / ref
    with p.open(encoding="utf-8") as f:
        return json.load(f)