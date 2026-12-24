"""Links that open a tool result on Lark Base.

The bot ends its answers with a link to the row or table it worked on. The
host comes from the catalog ``base_url`` and the token from ``base_token``:
the Base in use may be a copy, set by token only. Lark applies the reader's
own Base role when the link is opened.
"""
from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

from tools.base_agent.table_ref import resolve_table_ref

logger = logging.getLogger(__name__)

ROW = "{record_id}"


def table_url(catalog: dict[str, Any], table: str) -> str:
    """URL of a table, "" when the Base address is not known."""
    parts = urlsplit(str(catalog.get("base_url") or ""))
    token = catalog.get("base_token")
    if not (parts.scheme and parts.netloc and token):
        return ""
    return f"{parts.scheme}://{parts.netloc}/base/{token}?table={resolve_table_ref(catalog, table)['table_id']}"


def _missing(payload: dict[str, Any], record_id: str) -> bool:
    """Lark answers an unknown record id with a row whose cells are all empty."""
    rows = payload.get("records") or [payload.get("anchor") or payload]
    row = rows[0] if isinstance(rows[0], dict) else {}
    fields = row.get("fields")
    if isinstance(fields, dict):
        return not any(v not in (None, "", []) for v in fields.values())
    return payload.get("label") == record_id  # mode=label has no fields


def attach(catalog: dict[str, Any], table: str | None, payload: Any, record_id: str | None = None) -> Any:
    """Add the link of a result, first so a long result cannot cut it off:

    - one row -> ``url``; several written rows -> ``url`` on each of ``saved``
    - several rows -> ``url_template`` (once, to keep long lists small)
    - totals -> ``table_url``

    Previews, refused writes and rows not found get none. A link that cannot be built never
    fails the call. ``record_id``: the row the caller asked for, linked only
    when it exists.
    """
    if not table or not isinstance(payload, dict) or payload.get("dry_run") or payload.get("error"):
        return payload
    try:
        base = table_url(catalog, table)
        if not base:
            return payload
        row_url = f"{base}&record={ROW}"
        if record_id and _missing(payload, record_id):
            return payload
        record_id = record_id or payload.get("record_id")
        if record_id:
            return {"url": row_url.replace(ROW, str(record_id)), **payload}
        saved = payload.get("saved")
        if isinstance(saved, list):
            links = [
                {"url": row_url.replace(ROW, str(s["record_id"])), **s} if s.get("record_id") else s for s in saved
            ]
            return {**payload, "saved": links}
        rows = payload.get("records") if "records" in payload else payload.get("items")
        if rows is None:
            return {"table_url": base, **payload}
        ids = [r["record_id"] for r in rows if isinstance(r, dict) and r.get("record_id")]
        if len(ids) == 1:
            return {"url": row_url.replace(ROW, str(ids[0])), **payload}
        return {"url_template": row_url, **payload} if ids else payload
    except Exception:  # noqa: BLE001 — the answer matters more than its link
        logger.warning("no Lark Base link for %s", table, exc_info=True)
        return payload
