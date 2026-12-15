"""Client–Brand–Contact: domain tools on top of generic record helpers."""
from __future__ import annotations

from typing import Any

from .records import extract_link_ids, fetch_record_row, label_from_row
from .table_ref import mutate_allowed, resolve_table_ref

CBC_KEYS = ("client", "brand", "contact")

# link field on source table -> target table_key
CBC_LINK_MAP: dict[str, dict[str, str]] = {
    "client": {
        "Brand sở hữu": "brand",
        "Advertisers được đại diện": "brand",
        "Contact": "contact",
    },
    "brand": {
        "Client chủ quản": "client",
        "Đại lý đại diện": "client",
        "Người liên hệ": "contact",
    },
    "contact": {
        "Client": "client",
        "Nhãn phụ trách": "brand",
    },
}


def cbc_summary(catalog: dict[str, Any]) -> dict[str, Any]:
    """Compact orientation for agents (phase 1 tools)."""
    tables = {}
    for k in CBC_KEYS:
        ref = resolve_table_ref(catalog, k)
        tables[k] = {
            "table_id": ref["table_id"],
            "purpose": ref.get("purpose"),
            "search_fields": ref.get("search_fields", []),
            "writable_count": len(mutate_allowed(catalog, ref)),
        }
    return {
        "phase": "client_brand_contact",
        "tools_priority": [
            "cbc_summary",
            "schema <client|brand|contact> --sync",
            "list / search",
            "bundle <table> <record_id>",
            "mutate (writable only)",
        ],
        "tables": tables,
        "link_map": CBC_LINK_MAP,
    }


def cbc_bundle(
    catalog: dict[str, Any], table_key: str, record_id: str, *, depth: int = 1
) -> dict[str, Any]:
    """
    Load one CBC record and resolve linked client/brand/contact (1 hop).
    Does not traverse Deal/Contract.
    """
    if table_key not in CBC_KEYS:
        raise ValueError(f"bundle only for {CBC_KEYS}, got {table_key}")

    root = fetch_record_row(catalog, table_key, record_id)
    if not root:
        return {"error": "record_not_found", "table_key": table_key, "record_id": record_id}

    entities: dict[str, list[dict[str, Any]]] = {k: [] for k in CBC_KEYS}
    seen = {k: set() for k in CBC_KEYS}

    def add_entity(key: str, rid: str) -> None:
        if rid in seen[key]:
            return
        row = fetch_record_row(catalog, key, rid)
        if not row:
            return
        seen[key].add(rid)
        entities[key].append(
            {
                "record_id": rid,
                "label": label_from_row(key, row, catalog),
                "fields": row["fields"],
            }
        )

    add_entity(table_key, record_id)

    if depth >= 1:
        link_spec = CBC_LINK_MAP.get(table_key, {})
        for fname, target_key in link_spec.items():
            for lid in extract_link_ids(root["fields"].get(fname)):
                add_entity(target_key, lid)

    return {
        "anchor": {
            "table_key": table_key,
            "record_id": record_id,
            "label": label_from_row(table_key, root, catalog),
            "fields": root["fields"],
        },
        "related": entities,
        "unresolved_links": _other_links(root, table_key),
    }


def _other_links(root: dict[str, Any], table_key: str) -> dict[str, list[str]]:
    """Link fields pointing outside CBC cluster (informational)."""
    known = set(CBC_LINK_MAP.get(table_key, {}))
    out: dict[str, list[str]] = {}
    for fname, val in root["fields"].items():
        if fname in known:
            continue
        ids = extract_link_ids(val)
        if ids:
            out[fname] = ids
    return out