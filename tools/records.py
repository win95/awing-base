"""Record fetch helpers — shared by graph / CBC bundle."""
from __future__ import annotations

from typing import Any

from .lark_io import run_lark as _run_lark
from .table_ref import resolve_table_ref


def fetch_record_row(
    catalog: dict[str, Any], table_key: str, record_id: str
) -> dict[str, Any] | None:
    ref = resolve_table_ref(catalog, table_key)
    data = _run_lark(
        "+record-get",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        ref["table_id"],
        "--record-id",
        record_id,
        "--format",
        "json",
        "--as",
        catalog.get("identity_default", "user"),
    )
    block = data.get("data") or {}
    names = block.get("fields") or []
    types = block.get("field_type_list") or []
    ids = block.get("record_id_list") or []
    rows = block.get("data") or []
    if not ids or not rows:
        return None
    return {
        "record_id": ids[0],
        "fields": dict(zip(names, rows[0])),
        "field_types": dict(zip(names, types)),
    }


def extract_link_ids(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item["id"] for item in value if isinstance(item, dict) and item.get("id")]


def label_from_row(table_key: str, row: dict[str, Any], catalog: dict[str, Any]) -> str:
    ref = resolve_table_ref(catalog, table_key)
    fields = row.get("fields") or row
    if not isinstance(fields, dict):
        return row.get("record_id", "?")
    for name in ref.get("primary_label_fields") or []:
        val = fields.get(name)
        if val not in (None, "", []):
            return str(val)
    for name in ("Tiêu đề", "name", "Deal Name", "Tên pháp nhân", "Họ tên", "Tên ngành"):
        val = fields.get(name)
        if val not in (None, "", []):
            return str(val)
    return row.get("record_id", "?")