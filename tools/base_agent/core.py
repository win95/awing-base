#!/usr/bin/env python3
"""Generic operations for any base catalog; domain lives in config/bases/*.json."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.base_agent.catalog_io import repo_root

ROOT = repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.base_agent.catalog_io import CATALOG_DIR, load_catalog, load_inventory  # noqa: E402  # re-export
from tools.base_agent.cbc import cbc_bundle, cbc_summary  # noqa: E402
from tools.base_agent.cluster_bundle import cluster_bundle  # noqa: E402
from tools.base_agent.lark_io import run_lark as _run_lark  # noqa: E402
from tools.base_agent.records import (  # noqa: E402
    extract_link_ids,
    fetch_record_row,
    label_from_row,
)
from tools.base_agent.table_ref import (  # noqa: E402
    live_fields,
    mutate_allowed,
    pick_search_field,
    resolve_table_key,
    resolve_table_ref,
    table_id_to_key,
)

# re-export for CLI / MCP
__all__ = ["load_catalog", "CATALOG_DIR"]


def catalog_inventory(catalog: dict[str, Any]) -> dict[str, Any]:
    inv = load_inventory(catalog)
    return {
        "alias": catalog.get("alias"),
        "base_url": catalog.get("base_url"),
        "write_policy": catalog.get("write_policy"),
        "table_count": inv.get("table_count"),
        "clusters": inv.get("clusters"),
        "phase1_managed": catalog.get("scope_phase"),
        "tables": {
            k: {
                "display_name": v["display_name"],
                "table_id": v["table_id"],
                "records_count": v.get("records_count"),
                "field_count": v.get("field_count"),
                "cluster": v.get("cluster"),
                "purpose_hint": v.get("purpose_hint"),
                "links": v.get("links"),
            }
            for k, v in inv.get("tables", {}).items()
        },
    }


def catalog_describe(catalog: dict[str, Any]) -> dict[str, Any]:
    tables = {}
    for key, t in catalog.get("tables", {}).items():
        if catalog.get("scope_phase") and key not in catalog["scope_phase"]:
            continue
        tables[key] = {
            "display_name": t["display_name"],
            "table_id": t["table_id"],
            "purpose": t.get("purpose"),
            "primary_label_fields": t.get("primary_label_fields", []),
        }
    return {
        "alias": catalog.get("alias"),
        "name": catalog.get("name"),
        "base_url": catalog.get("base_url"),
        "domain_summary": catalog.get("domain_summary"),
        "relations": catalog.get("relations", []),
        "tables": tables,
    }


def schema_table(
    catalog: dict[str, Any],
    table_key: str,
    *,
    sync_from_api: bool = False,
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    if not sync_from_api and not ref.get("writable_fields"):
        sync_from_api = True

    live: list[dict[str, Any]] = []
    if sync_from_api:
        live = live_fields(catalog, ref["table_id"])

    writable_catalog = set(ref.get("writable_fields") or [])
    read_only_catalog = set(ref.get("read_only_fields") or [])
    allowed = mutate_allowed(catalog, ref) if sync_from_api else writable_catalog

    by_name = {f["name"]: f for f in live} if live else {}

    def classify(name: str) -> str:
        if name in read_only_catalog:
            return "read_only"
        if allowed and name in allowed:
            return "writable"
        if name in writable_catalog:
            return "writable"
        if live and name in by_name and by_name[name].get("type") in {
            "formula",
            "lookup",
            "created_time",
            "created_at",
            "modified_time",
            "autonumber",
            "button",
        }:
            return "computed"
        if live and name in by_name and by_name[name].get("type") == "link":
            return "link"
        return "read_only" if sync_from_api else "unknown"

    all_names = sorted(
        set(writable_catalog)
        | set(read_only_catalog)
        | set(allowed)
        | (set(by_name.keys()) if by_name else set())
    )
    fields_out = []
    for name in all_names:
        entry: dict[str, Any] = {"name": name, "role": classify(name)}
        if name in by_name:
            entry["type"] = by_name[name].get("type")
            if by_name[name].get("link_table"):
                entry["link_table_id"] = by_name[name]["link_table"]
                entry["link_table_key"] = table_id_to_key(catalog, by_name[name]["link_table"])
            if by_name[name].get("description"):
                entry["description"] = by_name[name]["description"]
        fields_out.append(entry)

    return {
        "table_key": ref["table_key"],
        "display_name": ref["display_name"],
        "table_id": ref["table_id"],
        "cluster": ref.get("cluster"),
        "purpose": ref.get("purpose"),
        "search_fields": ref.get("search_fields", []),
        "write_policy": catalog.get("write_policy"),
        "writable_count": len(allowed) if allowed else len(writable_catalog),
        "fields": fields_out,
        "synced_from_api": sync_from_api,
    }


def record_search(
    catalog: dict[str, Any],
    table_key: str,
    *,
    keyword: str,
    limit: int = 20,
    search_field: str | None = None,
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    field = search_field or pick_search_field(catalog, ref)
    data = _run_lark(
        "+record-search",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        ref["table_id"],
        "--keyword",
        keyword,
        "--search-field",
        field,
        "--limit",
        str(limit),
        "--format",
        "json",
        "--as",
        catalog.get("identity_default", "user"),
    )
    block = data.get("data") or {}
    rows = []
    names = block.get("fields") or []
    types = block.get("field_type_list") or []
    for rid, row in zip(block.get("record_id_list") or [], block.get("data") or []):
        rows.append(
            {
                "record_id": rid,
                "fields": dict(zip(names, row)),
                "field_types": dict(zip(names, types)),
            }
        )
    return {
        "table_key": ref["table_key"],
        "search_field": field,
        "keyword": keyword,
        "count": len(rows),
        "records": rows,
    }


def record_list(
    catalog: dict[str, Any],
    table_key: str,
    *,
    limit: int = 10,
    filter_json: str | None = None,
    view_id: str | None = None,
    field_names: list[str] | None = None,
    offset: int | None = None,
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    args = [
        "+record-list",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        ref["table_id"],
        "--limit",
        str(limit),
        "--json",
        "--as",
        catalog.get("identity_default", "user"),
    ]
    if filter_json:
        args.extend(["--filter-json", filter_json])
    if view_id:
        args.extend(["--view-id", view_id])
    if offset:
        args.extend(["--offset", str(int(offset))])
    if field_names:
        for fn in field_names:
            args.extend(["--field-id", fn])
    data = _run_lark(*args)
    block = data["data"]
    rows = []
    names = block.get("fields") or []
    types = block.get("field_type_list") or []
    for rid, row in zip(block.get("record_id_list") or [], block.get("data") or []):
        rows.append(
            {
                "record_id": rid,
                "fields": dict(zip(names, row)),
                "field_types": dict(zip(names, types)),
            }
        )
    return {"table_key": ref["table_key"], "count": len(rows), "records": rows}


def record_get(
    catalog: dict[str, Any],
    table_key: str,
    record_ids: list[str],
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    records = []
    for rid in record_ids:
        row = fetch_record_row(catalog, ref["table_key"], rid)
        if row:
            records.append(row)
    return {"table_key": ref["table_key"], "count": len(records), "records": records}


def record_mutate(
    catalog: dict[str, Any],
    table_key: str,
    fields: dict[str, Any],
    *,
    record_id: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    allowed = mutate_allowed(catalog, ref)
    if not allowed:
        raise ValueError(
            f"Table {ref['table_key']} not writable under policy {catalog.get('write_policy')}"
        )
    bad = [k for k in fields if k not in allowed]
    if bad:
        raise ValueError(f"Fields not writable: {bad}")

    identity = catalog.get("identity_default", "user")
    base_token = catalog["base_token"]
    table_id = ref["table_id"]

    if record_id:
        if dry_run:
            return {"dry_run": True, "action": "update", "record_id": record_id, "fields": fields}
        payload = json.dumps({"fields": fields}, ensure_ascii=False)
        return _run_lark(
            "+record-update",
            "--base-token",
            base_token,
            "--table-id",
            table_id,
            "--record-id",
            record_id,
            "--json",
            payload,
            "--as",
            identity,
        )

    if dry_run:
        return {"dry_run": True, "action": "create", "fields": fields}
    payload = json.dumps({"create_records": [fields]}, ensure_ascii=False)
    return _run_lark(
        "+record-batch-create",
        "--base-token",
        base_token,
        "--table-id",
        table_id,
        "--json",
        payload,
        "--as",
        identity,
    )


def record_delete(
    catalog: dict[str, Any],
    table_key: str,
    record_ids: list[str],
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        raise ValueError("record_delete requires confirm=true")
    ref = resolve_table_ref(catalog, table_key)
    if ref.get("cluster") == "sandbox" and "sandbox" in catalog.get("write_deny_clusters", []):
        raise ValueError("Deleting sandbox rows is denied by catalog")
    payload = json.dumps({"record_id_list": record_ids}, ensure_ascii=False)
    return _run_lark(
        "+record-delete",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        ref["table_id"],
        "--json",
        payload,
        "--as",
        catalog.get("identity_default", "user"),
        "--yes",
    )


def graph_slice(catalog: dict[str, Any], table_key: str, record_id: str) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    hit = fetch_record_row(catalog, ref["table_key"], record_id)
    if not hit:
        return {"error": "record_not_found", "table_key": ref["table_key"], "record_id": record_id}

    id_map = {
        row["table_id"]: k for k, row in load_inventory(catalog).get("tables", {}).items()
    }
    links: dict[str, Any] = {}
    for fname, val in hit["fields"].items():
        lids = extract_link_ids(val)
        if not lids:
            continue
        target_tid = _link_target(ref, fname)
        links[fname] = {
            "record_ids": lids,
            "target_table_id": target_tid,
            "target_table_key": table_id_to_key(catalog, target_tid) if target_tid else None,
        }

    return {
        "table_key": ref["table_key"],
        "record_id": record_id,
        "label": label_from_row(ref["table_key"], hit, catalog),
        "fields": hit["fields"],
        "link_fields": links,
        "inventory_table_ids": id_map,
    }


def _link_target(ref: dict[str, Any], field_name: str) -> str | None:
    for link in ref.get("links") or []:
        if link.get("field") == field_name:
            return link.get("target_table_id")
    return None


def view_list(catalog: dict[str, Any], table_key: str) -> dict[str, Any]:
    ref = resolve_table_ref(catalog, table_key)
    data = _run_lark(
        "+view-list",
        "--base-token",
        catalog["base_token"],
        "--table-id",
        ref["table_id"],
        "--as",
        catalog.get("identity_default", "user"),
    )
    return {"table_key": ref["table_key"], "data": data.get("data")}


def _dsl_table_ids(catalog: dict[str, Any], dsl_json: str) -> str:
    """``datasource.table.tableId`` may name a table (``deal_management``):
    swap in the id of the Base in use, so recipes work on any copy."""
    try:
        dsl = json.loads(dsl_json)
        table = ((dsl.get("datasource") or {}).get("table")) or {}
        ref = str(table.get("tableId") or "")
        if ref and not ref.startswith("tbl"):
            table["tableId"] = resolve_table_ref(catalog, ref)["table_id"]
            return json.dumps(dsl, ensure_ascii=False)
    except (ValueError, KeyError, AttributeError):
        pass
    return dsl_json


def data_query(catalog: dict[str, Any], dsl_json: str) -> dict[str, Any]:
    dsl_json = _dsl_table_ids(catalog, dsl_json)
    data = _run_lark(
        "+data-query",
        "--base-token",
        catalog["base_token"],
        "--dsl",
        dsl_json,
        "--as",
        catalog.get("identity_default", "user"),
    )
    return {"data": data.get("data")}


def explore_refresh(catalog: dict[str, Any]) -> dict[str, Any]:
    inv_path = CATALOG_DIR / catalog.get("inventory_file", "sales-crm-inventory.json")
    script = ROOT / "tools" / "base_agent" / "explore.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            catalog["base_token"],
            str(inv_path),
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or proc.stdout)
    return {"inventory_file": str(inv_path), "ok": True}


def explore_blocks_refresh(catalog: dict[str, Any]) -> dict[str, Any]:
    from tools.base_agent.explore_blocks import explore_blocks

    out = CATALOG_DIR / catalog.get("blocks_inventory_file", "sales-crm-blocks.json")
    payload = explore_blocks(catalog["base_token"])
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"blocks_file": str(out), "block_count": len(payload.get("blocks", []))}


def link_resolve(
    catalog: dict[str, Any], table_key: str, record_id: str
) -> dict[str, Any]:
    row = fetch_record_row(catalog, table_key, record_id)
    if not row:
        raise KeyError(record_id)
    return {
        "table_key": resolve_table_key(catalog, table_key),
        "record_id": record_id,
        "label": label_from_row(resolve_table_key(catalog, table_key), row, catalog),
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if len(argv) < 2:
        print(
            "Usage: base_agent <catalog> inventory|cbc|schema|search|list|get|graph|bundle|cluster-bundle|mutate|delete|views|data-query|explore-refresh ...",
            file=sys.stderr,
        )
        return 2

    from tools.base_agent.catalog_env import apply_env_to_catalog

    def _resolve_url(url: str, identity: str) -> str:
        import re

        m = re.search(r"/base/([A-Za-z0-9]+)", url)
        if m:
            return m.group(1)
        data = _run_lark("+url-resolve", "--url", url, "--as", identity)
        payload = data.get("data") or {}
        token = payload.get("base_token") or payload.get("app_token")
        if not token:
            raise ValueError(f"Could not resolve base_token from URL: {url}")
        return token

    catalog = apply_env_to_catalog(
        load_catalog(argv[0]),
        catalog_alias=argv[0],
        resolve_base_token_from_url=_resolve_url,
    )
    cmd = argv[1]

    handlers: dict[str, Any] = {
        "inventory": lambda: catalog_inventory(catalog),
        "cbc": lambda: cbc_summary(catalog),
        "describe": lambda: catalog_describe(catalog),
    }
    if cmd in handlers:
        print(json.dumps(handlers[cmd](), ensure_ascii=False, indent=2))
        return 0
    if cmd == "schema" and len(argv) >= 3:
        print(
            json.dumps(
                schema_table(
                    catalog,
                    resolve_table_key(catalog, argv[2]),
                    sync_from_api="--no-sync" not in argv,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if cmd == "search" and len(argv) >= 4:
        print(json.dumps(record_search(catalog, argv[2], keyword=argv[3]), ensure_ascii=False, indent=2))
        return 0
    if cmd == "list" and len(argv) >= 3:
        limit = int(argv[3]) if len(argv) >= 4 else 10
        print(json.dumps(record_list(catalog, argv[2], limit=limit), ensure_ascii=False, indent=2))
        return 0
    if cmd == "get" and len(argv) >= 4:
        print(json.dumps(record_get(catalog, argv[2], [argv[3]]), ensure_ascii=False, indent=2))
        return 0
    if cmd == "graph" and len(argv) >= 4:
        print(json.dumps(graph_slice(catalog, argv[2], argv[3]), ensure_ascii=False, indent=2))
        return 0
    if cmd == "bundle" and len(argv) >= 4:
        print(json.dumps(cbc_bundle(catalog, resolve_table_key(catalog, argv[2]), argv[3]), ensure_ascii=False, indent=2))
        return 0
    if cmd == "cluster-bundle" and len(argv) >= 4:
        print(json.dumps(cluster_bundle(catalog, argv[2], argv[3]), ensure_ascii=False, indent=2))
        return 0
    if cmd == "mutate" and len(argv) >= 4:
        body = json.loads(argv[3])
        rid = body.pop("record_id", None)
        print(json.dumps(record_mutate(catalog, argv[2], body, record_id=rid), ensure_ascii=False, indent=2))
        return 0
    if cmd == "explore-refresh":
        print(json.dumps(explore_refresh(catalog), ensure_ascii=False, indent=2))
        return 0

    print("Unknown command or args", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())