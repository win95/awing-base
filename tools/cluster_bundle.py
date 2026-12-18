"""Bundle record + 1-hop links using inventory link map."""
from __future__ import annotations

from typing import Any

from tools.base_agent.records import extract_link_ids, fetch_record_row, label_from_row
from tools.base_agent.table_ref import resolve_table_ref, resolve_table_key


def cluster_bundle(
    catalog: dict[str, Any], table_key: str, record_id: str, *, depth: int = 1
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    root = fetch_record_row(catalog, ref["table_key"], record_id)
    if not root:
        return {"error": "record_not_found", "table_key": ref["table_key"], "record_id": record_id}

    related: dict[str, list[dict[str, Any]]] = {}
    seen: dict[str, set[str]] = {}

    def add(key: str, rid: str) -> None:
        seen.setdefault(key, set())
        if rid in seen[key]:
            return
        row = fetch_record_row(catalog, key, rid)
        if not row:
            return
        seen[key].add(rid)
        related.setdefault(key, []).append(
            {
                "record_id": rid,
                "label": label_from_row(key, row, catalog),
                "fields": row["fields"],
            }
        )

    add(ref["table_key"], record_id)

    if depth >= 1:
        for link in ref.get("links") or []:
            fname = link["field"]
            target_name = link.get("target_table_name") or link.get("target_table_id")
            try:
                target_key = resolve_table_key(catalog, target_name)
            except KeyError:
                continue
            for lid in extract_link_ids(root["fields"].get(fname)):
                add(target_key, lid)

    return {
        "anchor": {
            "table_key": ref["table_key"],
            "cluster": ref.get("cluster"),
            "record_id": record_id,
            "label": label_from_row(ref["table_key"], root, catalog),
            "fields": root["fields"],
        },
        "related": related,
    }