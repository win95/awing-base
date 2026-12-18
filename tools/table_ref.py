"""Resolve table names via catalog + inventory."""
from __future__ import annotations

import re
from typing import Any

from tools.base_agent.catalog_io import SKIP_WRITE_TYPES, load_inventory
from tools.base_agent.lark_io import run_lark as _run_lark


def _slug(name: str) -> str:
    s = name.lower().strip()
    s = re.sub(r"\s*\(mới\)\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+test\s*$", "_test", s, flags=re.IGNORECASE)
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def resolve_table_ref(catalog: dict[str, Any], name_or_key: str) -> dict[str, Any]:
    inv = load_inventory(catalog)
    inv_tables = inv.get("tables") or {}
    name = name_or_key.strip()

    if name in catalog.get("tables", {}):
        key = name
    elif name in inv_tables:
        key = name
    else:
        slug = _slug(name)
        if slug in inv_tables:
            key = slug
        else:
            key = None
            for k, row in inv_tables.items():
                if row.get("display_name", "").lower() == name.lower():
                    key = k
                    break
            if key is None:
                for k, row in catalog.get("tables", {}).items():
                    if row.get("display_name", "").lower() == name.lower():
                        key = k
                        break
            if key is None:
                raise KeyError(f"Unknown table: {name_or_key}")

    inv_row = inv_tables.get(key, {})
    cat_row = catalog.get("tables", {}).get(key, {})
    # Inventory is refreshed per base (explore); catalog table_id may be stale after AWING_BASE_TOKEN swap.
    table_id = inv_row.get("table_id") or cat_row.get("table_id")
    if not table_id:
        raise KeyError(f"No table_id for {key}")

    return {
        "table_key": key,
        "table_id": table_id,
        "display_name": cat_row.get("display_name") or inv_row.get("display_name") or name,
        "cluster": inv_row.get("cluster"),
        "purpose": cat_row.get("purpose") or inv_row.get("purpose_hint"),
        "search_fields": cat_row.get("search_fields", []),
        "primary_label_fields": cat_row.get("primary_label_fields", []),
        "writable_fields": cat_row.get("writable_fields", []),
        "read_only_fields": cat_row.get("read_only_fields", []),
        "links": inv_row.get("links", []),
    }


def resolve_table_key(catalog: dict[str, Any], name_or_key: str) -> str:
    return resolve_table_ref(catalog, name_or_key)["table_key"]


def table_id_to_key(catalog: dict[str, Any], table_id: str) -> str | None:
    inv = load_inventory(catalog)
    for key, row in inv.get("tables", {}).items():
        if row.get("table_id") == table_id:
            return key
    return None


def live_fields(catalog: dict[str, Any], table_id: str) -> list[dict[str, Any]]:
    data = _run_lark(
        "+field-list",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        table_id,
        "--as",
        catalog.get("identity_default", "user"),
    )
    return data["data"]["fields"]


def dynamic_writable_fields(fields: list[dict[str, Any]]) -> list[str]:
    return [f["name"] for f in fields if f.get("type") not in SKIP_WRITE_TYPES]


def mutate_allowed(catalog: dict[str, Any], table_ref: dict[str, Any]) -> set[str]:
    policy = catalog.get("write_policy", "catalog_only")
    key = table_ref["table_key"]
    cluster = table_ref.get("cluster")

    if policy == "catalog_only":
        return set(table_ref.get("writable_fields") or [])

    if cluster == "sandbox":
        deny = catalog.get("write_deny_clusters", ["sandbox"])
        if "sandbox" in deny:
            return set()

    if policy == "dynamic":
        return set(dynamic_writable_fields(live_fields(catalog, table_ref["table_id"])))

    if policy == "table_allowlist":
        allow = set(catalog.get("write_table_allowlist", []))
        if key not in allow:
            return set()
        if table_ref.get("writable_fields"):
            return set(table_ref["writable_fields"])
        return set(dynamic_writable_fields(live_fields(catalog, table_ref["table_id"])))

    return set(table_ref.get("writable_fields") or [])


_PREFERRED_SEARCH_FIELDS = (
    "Tên pháp nhân",
    "Họ tên",
    "Deal Name",
    "name",
    "Tiêu đề",
    "Tên HĐ",
    "Mã HĐ",
    "Tên ngành",
    "Mã ngành",
    "Mã bản",
    "Khách hàng",
)


def pick_search_field(catalog: dict[str, Any], table_ref: dict[str, Any]) -> str:
    if table_ref.get("search_fields"):
        return table_ref["search_fields"][0]
    if table_ref.get("primary_label_fields"):
        return table_ref["primary_label_fields"][0]
    fields = live_fields(catalog, table_ref["table_id"])
    by_name = {f.get("name"): f for f in fields}
    for candidate in _PREFERRED_SEARCH_FIELDS:
        found = by_name.get(candidate)
        if found and found.get("type") in ("text", "phone", "url"):
            return candidate
    for f in fields:
        if f.get("type") == "text":
            return f["name"]
    fields = (load_inventory(catalog).get("tables") or {}).get(table_ref["table_key"], {}).get(
        "fields", []
    )
    if fields:
        return fields[0]
    raise ValueError(f"No search field for {table_ref['table_key']}")