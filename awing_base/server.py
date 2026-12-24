#!/usr/bin/env python3
"""MCP server: Lark Base via lark-cli + tools/base_agent catalogs."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

from awing_base.jwt_auth import jwt_auth_from_env, jwt_enabled
from awing_base.resolve import (
    awing_repo_root,
    default_catalog_alias,
    ensure_repo_on_path,
    load_catalog_context,
    load_package_env,
)

load_package_env()

ensure_repo_on_path()

from tools.base_agent.catalog_io import CATALOG_DIR  # noqa: E402
from tools.base_agent.cbc import cbc_bundle, cbc_summary  # noqa: E402
from tools.base_agent.cluster_bundle import cluster_bundle  # noqa: E402
from tools.base_agent import activity as act  # noqa: E402
from tools.base_agent import crm_ops  # noqa: E402
from tools.base_agent import guard  # noqa: E402
from tools.base_agent import links  # noqa: E402
from tools.base_agent import local_query  # noqa: E402
from tools.base_agent.records import fetch_record_row  # noqa: E402
from tools.base_agent.table_ref import table_id_to_key  # noqa: E402
from tools.base_agent.core import (  # noqa: E402
    catalog_inventory,
    data_query,
    explore_blocks_refresh,
    explore_refresh,
    graph_slice,
    link_resolve,
    record_delete,
    record_get,
    record_list,
    record_mutate,
    record_search,
    resolve_table_key,
    schema_table,
    view_list,
)

logging.basicConfig(level=logging.INFO, stream=__import__("sys").stderr)
logger = logging.getLogger("awing-base-mcp")

_SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "awing-base"
_SKILL_FILES = {
    "": "SKILL.md",
    "skill": "SKILL.md",
    "tables": "references/tables.md",
    "tools": "references/tools.md",
    "recipes": "references/recipes.md",
    "user-guide": "references/user-guide-crm.md",
    "user-guide-crm": "references/user-guide-crm.md",
    "user-guide-dashboard": "references/user-guide-dashboard.md",
    "activity": "../awing-activity/SKILL.md",
    "lich": "../awing-activity/SKILL.md",
}

_MANAGER_SKILL_DIR = Path(__file__).resolve().parent.parent / "skills" / "awing-manager"
_MANAGER_FILES = {
    "": "SKILL.md",
    "manager": "SKILL.md",
    "playbook": "SKILL.md",
    "metrics": "references/metrics.md",
    "reports": "references/reports.md",
    "interventions": "references/interventions.md",
}

_MCP_TOOLS_BOT_SKILL_DIR = (
    Path(__file__).resolve().parent.parent / "mcp-tools-bot" / "skills" / "mcp-tools-bot"
)
_MCP_TOOLS_BOT_FILES = {
    "": "SKILL.md",
    "skill": "SKILL.md",
    "mcp-tools-bot": "SKILL.md",
    "tools": "references/tools.md",
    "recipes": "references/recipes.md",
    "vs-awing-base": "references/vs-awing-base.md",
}

_JWT_AUTH, _JWT_VERIFIER = jwt_auth_from_env()

mcp = MCPServer(
    "awing-base",
    auth=_JWT_AUTH,
    token_verifier=_JWT_VERIFIER,
    instructions=(
        "Lark Base sales CRM. READ THE PLAYBOOK FIRST: resource awing-base://skill "
        "(or tool base_skill) — tables, user-guide-crm (business process), value formats, recipes. "
        "For management/oversight work (pipeline health, KPIs, activity compliance, stale deals, "
        "weekly/monthly reviews, coaching) read awing-base://manager or call base_manager_skill. "
        "Default catalog may be sales-crm-cbc (read-only); pass catalog_alias='sales-crm-full' for "
        "any write or any table outside client/brand/contact. "
        "Bootstrap: base_inventory, then base_schema before writes. "
        "base_record_read for list/get/search; base_record_relations for graph/cbc/cluster/label; "
        "base_analytics for views/data_query. "
        "Writes: base_record_mutate — always dry_run=true first. "
        "base_record_delete requires confirm=true after explicit user approval. "
        "Swap Lark Base via env AWING_BASE_TOKEN or AWING_BASE_URL (overrides catalog JSON). "
        "Catalog write_policy and write_table_allowlist apply to mutate/delete. "
        "When replying to the user, use record labels (Tiêu đề, Deal Name, Họ tên…) not bare rec IDs. "
        "Results carry a Lark Base link: url (one row) or table_url (lists, totals). End the final answer "
        "with that one link; no link per row unless the user asks (url_template with the row's record_id). "
        "For Lark Task/IM/bitable official MCP (mcp_tools_bot on :3003) call mcp_tools_bot_skill "
        "or resource awing-base://mcp-tools-bot/skill."
    ),
)

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
MUTATE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)
DELETE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=True,
    idempotentHint=True,
    openWorldHint=True,
)
ADMIN = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=False,
)


def _ok(data: Any) -> str:
    return json.dumps({"ok": True, "data": data}, ensure_ascii=False, indent=2)


def _err(message: str) -> str:
    return json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2)


def _forbidden(exc: Exception) -> str:
    return json.dumps({"ok": False, "error": "forbidden", "message": str(exc)}, ensure_ascii=False, indent=2)


def _cat(
    catalog_alias: str | None,
    base_token: str | None,
    base_url: str | None,
) -> dict[str, Any]:
    return load_catalog_context(
        catalog_alias=catalog_alias,
        base_token=base_token,
        base_url=base_url,
    )


@mcp.resource(
    "awing-base://catalog/{alias}",
    mime_type="application/json",
    description="Base agent catalog JSON (tables, write_policy, relations).",
)
def resource_catalog(alias: str) -> str:
    path = CATALOG_DIR / f"{alias.removesuffix('.json')}.json"
    return path.read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://inventory/sales-crm",
    mime_type="application/json",
    description="Table inventory snapshot (18 tables, links, clusters).",
)
def resource_inventory() -> str:
    return json.dumps(_inventory_file("sales-crm-inventory.json"), ensure_ascii=False, indent=2)


def _inventory_file(name: str) -> dict[str, Any]:
    """The table snapshot without its row counts: they date from the scan, maybe
    of another Base, and were reported to users as today's totals."""
    data = json.loads((CATALOG_DIR / name).read_text(encoding="utf-8"))
    for table in (data.get("tables") or {}).values():
        table.pop("records_count", None)
    return data


def _skill_path(name: str) -> Path:
    key = name.strip().removesuffix(".md").strip("/").lower()
    key = key.replace("references/", "")
    if key not in _SKILL_FILES:
        allowed = ", ".join(k for k in _SKILL_FILES if k)
        raise ValueError(f"Unknown skill file: {name!r}. Use one of: {allowed} (or empty for SKILL.md)")
    return _SKILL_DIR / _SKILL_FILES[key]


def _manager_path(name: str) -> Path:
    key = name.strip().removesuffix(".md").strip("/").lower()
    key = key.replace("references/", "").replace("manager/", "")
    if key not in _MANAGER_FILES:
        allowed = ", ".join(k for k in _MANAGER_FILES if k)
        raise ValueError(
            f"Unknown manager skill file: {name!r}. Use one of: {allowed} (or empty for SKILL.md)"
        )
    return _MANAGER_SKILL_DIR / _MANAGER_FILES[key]


def _mcp_tools_bot_path(name: str) -> Path:
    key = name.strip().removesuffix(".md").strip("/").lower()
    key = key.replace("references/", "").replace("mcp-tools-bot/", "")
    if key not in _MCP_TOOLS_BOT_FILES:
        allowed = ", ".join(k for k in _MCP_TOOLS_BOT_FILES if k)
        raise ValueError(
            f"Unknown mcp-tools-bot skill: {name!r}. Use one of: {allowed} (or empty for SKILL.md)"
        )
    return _MCP_TOOLS_BOT_SKILL_DIR / _MCP_TOOLS_BOT_FILES[key]


@mcp.resource(
    "awing-base://skill",
    mime_type="text/markdown",
    description="Agent playbook (SKILL.md): tables, value formats, write safety, workflows.",
)
def resource_skill() -> str:
    return (_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://skill/{name}",
    mime_type="text/markdown",
    description="Skill reference: tables | tools | recipes.",
)
def resource_skill_ref(name: str) -> str:
    return _skill_path(name).read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://manager",
    mime_type="text/markdown",
    description="Management playbook (SKILL.md): operating cadence, audits, scorecard, interventions.",
)
def resource_manager() -> str:
    return (_MANAGER_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://manager/{name}",
    mime_type="text/markdown",
    description="Manager reference: metrics | reports | interventions.",
)
def resource_manager_ref(name: str) -> str:
    return _manager_path(name).read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://mcp-tools-bot/skill",
    mime_type="text/markdown",
    description="Playbook for official Lark MCP mcp_tools_bot (Task, IM, bitable read).",
)
def resource_mcp_tools_bot_skill() -> str:
    return (_MCP_TOOLS_BOT_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")


@mcp.resource(
    "awing-base://mcp-tools-bot/{name}",
    mime_type="text/markdown",
    description="mcp-tools-bot reference: tools | recipes | vs-awing-base.",
)
def resource_mcp_tools_bot_ref(name: str) -> str:
    return _mcp_tools_bot_path(name).read_text(encoding="utf-8")


@mcp.tool(
    name="base_manager_skill",
    annotations=READ_ONLY,
    description=(
        "Read the awing-manager playbook for running the sales system as a manager: pipeline health, "
        "KPI review, activity compliance, stale deals, reports and interventions. name='' returns "
        "SKILL.md; 'metrics' / 'reports' / 'interventions' return the matching reference."
    ),
)
def base_manager_skill(name: str = "") -> str:
    try:
        path = _manager_path(name)
        return _ok(
            {
                "name": path.name if path.name != "SKILL.md" else "manager",
                "format": "markdown",
                "content": path.read_text(encoding="utf-8"),
            }
        )
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="mcp_tools_bot_skill",
    annotations=READ_ONLY,
    description=(
        "Read mcp-tools-bot playbook (official Lark MCP: Task, IM, bitable). "
        "name='' returns SKILL.md; 'tools' / 'recipes' / 'vs-awing-base' return references. "
        "Server runs separately on :3003 (mcp_tools_bot container)."
    ),
)
def mcp_tools_bot_skill(name: str = "") -> str:
    try:
        path = _mcp_tools_bot_path(name)
        return _ok(
            {
                "name": path.name if path.name != "SKILL.md" else "mcp-tools-bot",
                "format": "markdown",
                "content": path.read_text(encoding="utf-8"),
            }
        )
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_skill",
    annotations=READ_ONLY,
    description=(
        "Read the awing-base playbook. name='' (or 'skill') returns SKILL.md; "
        "'tables' / 'tools' / 'recipes' / 'user-guide-crm' / 'user-guide-dashboard' return references; "
        "'activity' returns the calendar playbook (view/create/suggest Activity with Deal/Contact/Client)."
    ),
)
def base_skill(name: str = "") -> str:
    try:
        path = _skill_path(name)
        return _ok(
            {
                "name": path.name if path.name != "SKILL.md" else "skill",
                "format": "markdown",
                "content": path.read_text(encoding="utf-8"),
            }
        )
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_inventory",
    annotations=READ_ONLY,
    description=(
        "Snapshot 18 tables, clusters, and link map from catalog + inventory file. "
        "No row counts: count with base_analytics (count_all)."
    ),
)
def base_inventory(
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        return _ok(catalog_inventory(_cat(catalog_alias, base_token, base_url)))
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_inventory")
        return _err(str(exc))


@mcp.tool(
    name="base_cbc_guide",
    annotations=READ_ONLY,
    description="Client–Brand–Contact scope, relations, and writable fields for CBC phase.",
)
def base_cbc_guide(
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        return _ok(cbc_summary(_cat(catalog_alias, base_token, base_url)))
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_cbc_guide")
        return _err(str(exc))


@mcp.tool(
    name="base_schema",
    annotations=READ_ONLY,
    description="Table fields and writable set; sync_from_api=true fetches live schema from Lark.",
)
def base_schema(
    table: str,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
    sync_from_api: bool = True,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        return _ok(schema_table(catalog, resolve_table_key(catalog, table), sync_from_api=sync_from_api))
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_record_read",
    annotations=READ_ONLY,
    description=(
        "Read records: mode=list (limit, filter_json, view_id), mode=get (record_id), "
        "mode=search (keyword, search_field, limit). field_names = only these columns "
        "(deal_management has 47; pass the ones you need to keep results small)."
        + " requester = current user's email (required on the Agent_CRM server: only what the user's Lark Base role shows — other rows are left out, hidden columns listed in hidden_fields)."
    ),
)
def base_record_read(
    table: str,
    requester: str = "",
    mode: Literal["list", "get", "search"] = "list",
    record_id: str | None = None,
    keyword: str | None = None,
    limit: int = 10,
    filter_json: str = "",
    view_id: str | None = None,
    search_field: str | None = None,
    field_names: list[str] | None = None,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        key = resolve_table_key(catalog, table)
        gate = guard.Gate(catalog, requester)
        gate.table(key)
        wanted = [f for f in (field_names or []) if f]
        if gate.on and wanted:
            # the columns the role rules read decide what may be shown: always fetch them
            fetch_names = wanted + [c for c in gate.needed_fields(key) if c not in wanted]
        else:
            fetch_names = wanted
        if mode == "get":
            if not record_id:
                raise ValueError("mode=get requires record_id")
            payload = record_get(catalog, key, [record_id])
        elif mode == "search":
            if not keyword:
                raise ValueError("mode=search requires keyword")
            payload = record_search(
                catalog,
                key,
                keyword=keyword,
                limit=limit,
                search_field=search_field,
            )
        else:
            pushed = gate.list_filter(key, filter_json or None)
            try:
                payload = record_list(
                    catalog, key, limit=limit, filter_json=pushed, view_id=view_id, field_names=fetch_names or None
                )
            except RuntimeError:
                if pushed == (filter_json or None):
                    raise
                # Lark refused the role filter: read unfiltered, rows are checked below
                payload = record_list(
                    catalog, key, limit=limit, filter_json=filter_json or None, view_id=view_id,
                    field_names=fetch_names or None,
                )
        if gate.on and isinstance(payload, dict):
            if mode == "get":
                payload["records"] = [gate.one(key, r) for r in payload.get("records") or []]
            else:
                payload["records"], hidden = gate.rows(key, payload.get("records") or [])
                payload["count"] = len(payload["records"])
                if hidden:
                    payload["authz_note"] = gate.note(hidden)
        # before the projection: a row is "missing" only when all its cells are empty
        payload = links.attach(catalog, key, payload, record_id=record_id if mode == "get" else None)
        if wanted and isinstance(payload, dict):
            # Same projection for get/search (list already asked Lark for it).
            for rec in payload.get("records") or []:
                if isinstance(rec, dict) and isinstance(rec.get("fields"), dict):
                    rec["fields"] = {k: v for k, v in rec["fields"].items() if k in wanted}
                    rec.pop("field_types", None)
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
    except guard.Denied as exc:
        return _forbidden(exc)
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_record_read")
        return _err(str(exc))


@mcp.tool(
    name="base_record_relations",
    annotations=READ_ONLY,
    description=(
        "Linked context for one record: mode=graph (slice), cbc (CBC bundle), "
        "cluster (deal hub 1-hop), label (link_resolve primary labels)."
        + " requester = current user's email (required on the Agent_CRM server: only what the user's Lark Base role shows — other rows are left out, hidden columns listed in hidden_fields)."
    ),
)
def base_record_relations(
    table: str,
    record_id: str,
    requester: str = "",
    mode: Literal["graph", "cbc", "cluster", "label"] = "graph",
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        key = resolve_table_key(catalog, table)
        gate = guard.Gate(catalog, requester)
        gate.table(key)
        if gate.on and mode in ("label", "graph"):
            row = fetch_record_row(catalog, key, record_id)
            if row:
                gate.one(key, row)
        if mode == "cbc":
            payload = gate.bundle(cbc_bundle(catalog, key, record_id))
        elif mode == "cluster":
            payload = gate.bundle(cluster_bundle(catalog, key, record_id))
        elif mode == "label":
            payload = link_resolve(catalog, key, record_id)
        else:
            payload = graph_slice(catalog, key, record_id)
            if gate.on and isinstance(payload, dict) and "fields" in payload:
                seen = gate.one(key, {"record_id": record_id, "fields": payload["fields"]})
                payload["fields"] = seen["fields"]
        payload = links.attach(catalog, key, payload, record_id=record_id)
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
    except guard.Denied as exc:
        return _forbidden(exc)
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_record_relations")
        return _err(str(exc))


@mcp.tool(
    name="base_record_mutate",
    annotations=MUTATE,
    description=(
        "Create (no record_id) or update Lark rows. Use dry_run=true to preview; "
        "only fields allowed by catalog write_policy."
        " requester = current user's email (required on the Agent_CRM server: only rows and columns the user's Lark Base role lets them edit)."
    ),
)
def base_record_mutate(
    table: str,
    fields_json: str,
    requester: str = "",
    record_id: str | None = None,
    dry_run: bool = False,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        fields = json.loads(fields_json)
        if not isinstance(fields, dict):
            raise ValueError("fields_json must be a JSON object")
        key = resolve_table_key(catalog, table)
        gate = guard.Gate(catalog, requester)
        if gate.on:
            existing = fetch_record_row(catalog, key, record_id) if record_id else None
            if record_id and existing is None:
                raise ValueError(f"record {record_id} not found")
            gate.write(key, existing, fields)
        payload = record_mutate(
            catalog,
            key,
            fields,
            record_id=record_id,
            dry_run=dry_run,
        )
        if not dry_run:
            payload = links.attach(catalog, key, payload, record_id=record_id or act._created_id(payload))
        return _ok(payload)
    except guard.Denied as exc:
        return _forbidden(exc)
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_record_delete",
    annotations=DELETE,
    description=(
        "Delete records on Lark. Requires confirm=true after explicit user approval."
        " requester = current user's email (required on the Agent_CRM server: only rows and columns the user's Lark Base role lets them edit)."
    ),
)
def base_record_delete(
    table: str,
    record_ids_json: str,
    requester: str = "",
    confirm: bool = False,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        ids = json.loads(record_ids_json)
        if not isinstance(ids, list):
            raise ValueError("record_ids_json must be a JSON array")
        key = resolve_table_key(catalog, table)
        gate = guard.Gate(catalog, requester)
        if gate.on:
            for rid in ids:
                existing = fetch_record_row(catalog, key, str(rid))
                if existing is None:
                    raise ValueError(f"record {rid} not found")
                gate.write(key, existing, None)
        return _ok(
            record_delete(
                catalog,
                key,
                ids,
                confirm=confirm,
            )
        )
    except guard.Denied as exc:
        return _forbidden(exc)
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_analytics",
    annotations=READ_ONLY,
    description=(
        "mode=views lists table views; mode=data_query runs aggregate DSL (dsl_json). "
        "datasource.table.tableId may be the table key (e.g. \"deal_management\"): the "
        "server swaps in the id of the Base in use (real or sandbox copy)."
        " requester = current user's email (required on the Agent_CRM server): counts only the rows"
        " the user's Lark Base role shows (computed_locally=true when awing-base had to compute it)."
    ),
)
def base_analytics(
    mode: Literal["views", "data_query"],
    table: str | None = None,
    dsl_json: str = "",
    requester: str = "",
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        gate = guard.Gate(catalog, requester)
        if mode == "data_query":
            if not dsl_json:
                raise ValueError("mode=data_query requires dsl_json (JSON string)")
            dsl_key = None
            if gate.on:
                dsl = json.loads(dsl_json)
                ref = str((((dsl.get("datasource") or {}).get("table")) or {}).get("tableId") or "")
                if not ref:
                    raise ValueError("dsl_json needs datasource.table.tableId")
                dsl_key = table_id_to_key(catalog, ref) if ref.startswith("tbl") else resolve_table_key(catalog, ref)
                if not dsl_key:
                    raise guard.Denied("Bảng này không xem được qua bot.")
                # limited to the rows the requester's roles read: role filters
                # added to the query, or the query run here over those rows
                dsl, local = gate.analytics(dsl_key, dsl)
                if local:
                    try:
                        local_query.check(dsl)
                    except local_query.Unsupported as exc:
                        raise guard.Denied(guard.ANALYTICS_LOCAL.format(what=exc)) from exc
                    rows = crm_ops.list_all(guard.guarded_lark(catalog, gate), dsl_key, [], cap=LOCAL_QUERY_ROWS)
                    payload = {"data": local_query.run(dsl, rows, gate.local_match(dsl_key))}
                    if len(rows) >= LOCAL_QUERY_ROWS:
                        payload["authz_note"] = f"Chỉ tính trên {LOCAL_QUERY_ROWS} dòng đầu trong phạm vi của bạn."
                    return _ok({"mode": mode, **links.attach(catalog, dsl_key, payload)})
                dsl_json = json.dumps(dsl, ensure_ascii=False)
            payload = links.attach(catalog, dsl_key or _dsl_table(catalog, dsl_json), data_query(catalog, dsl_json))
        else:
            if not table:
                raise ValueError("mode=views requires table")
            key = resolve_table_key(catalog, table)
            gate.table(key)
            payload = view_list(catalog, key)
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
    except guard.Denied as exc:
        return _forbidden(exc)
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_analytics")
        return _err(str(exc))


@mcp.tool(
    name="base_explore",
    annotations=ADMIN,
    description=(
        "Repo metadata snapshots: target=inventory|blocks. refresh=false reads cached JSON; "
        "refresh=true regenerates from Lark (writes config/bases/*)."
    ),
)
def base_explore(
    target: Literal["inventory", "blocks"] = "inventory",
    refresh: bool = False,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        if target == "inventory":
            if refresh:
                return _ok(explore_refresh(catalog))
            path = CATALOG_DIR / catalog.get("inventory_file", "sales-crm-inventory.json")
            if path.is_file():
                return _ok(_inventory_file(path.name))
            return _ok(explore_refresh(catalog))

        if refresh:
            return _ok(explore_blocks_refresh(catalog))
        path = CATALOG_DIR / catalog.get("blocks_inventory_file", "sales-crm-blocks.json")
        if path.is_file():
            return _ok(json.loads(path.read_text(encoding="utf-8")))
        return _ok(explore_blocks_refresh(catalog))
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_explore")
        return _err(str(exc))


def _dsl_table(catalog: dict[str, Any], dsl_json: str) -> str | None:
    """Table key a data_query reads, None when unknown (only used for its link)."""
    try:
        ref = str(json.loads(dsl_json)["datasource"]["table"]["tableId"])
        return table_id_to_key(catalog, ref) if ref.startswith("tbl") else resolve_table_key(catalog, ref)
    except Exception:  # noqa: BLE001
        return None


ACTIVITY_CATALOG = "sales-crm-full"
# data_query run in awing-base over the requester's readable rows: row cap
LOCAL_QUERY_ROWS = 20000
LOOKUP_TABLES = {"deal": act.T_DEAL, "contact": act.T_CONTACT, "client": act.T_CLIENT, "staff": act.T_STAFF}


def _act_call(
    fn,
    catalog_alias: str | None,
    _gate_staff: bool = False,
    _service: bool = False,
    _table: str | None = None,
    **kwargs: Any,
) -> str:
    """Run an activity/report tool. On the Agent_CRM server (AWING_AUTHZ_ENFORCE=1)
    its reads and writes go through the requester's Base role rules
    (guard.guarded_lark); Staff stays readable to resolve people unless
    ``_gate_staff`` (crm_lookup kind=staff). ``_service``: a sync call
    without requester, read as is (crm_lookup kind=staff/roles).
    ``_table``: the table the result links to on Lark Base."""
    try:
        catalog = _cat(catalog_alias or ACTIVITY_CATALOG, None, None)
        gate = guard.Gate(catalog, kwargs.get("requester") or "")
        if gate.on and not _service:
            gate.require()
            exempt = () if _gate_staff else (act.T_STAFF,)
            lark = guard.guarded_lark(catalog, gate, exempt=exempt)
        else:
            lark = act.Lark(catalog)
        return _ok(links.attach(catalog, _table, fn(lark, **kwargs)))
    except act.LookupError_ as exc:
        return json.dumps({"ok": False, **exc.as_dict()}, ensure_ascii=False, indent=2)
    except (act.ScopeError, guard.Denied) as exc:
        return json.dumps({"ok": False, "error": "forbidden", "message": str(exc)}, ensure_ascii=False, indent=2)
    except ValueError as exc:
        return json.dumps({"ok": False, "error": "invalid", "message": str(exc)}, ensure_ascii=False, indent=2)
    except Exception as exc:  # noqa: BLE001
        logger.exception("activity tool")
        return _err(str(exc))


@mcp.tool(
    name="crm_lookup",
    annotations=READ_ONLY,
    description=(
        "Compact lookup with names: kind=deal|contact|client|staff, query=name (staff also by "
        "email or ou_ open_id). Returns record_id + name + client name (+stage/PIC for deals, "
        "title/email for contacts, dept/BU Leader for staff); limit up to 20, has_more=true means "
        "the list is cut: never report count as the total then. kind=staff with empty query lists "
        "active staff (optional dept, leaders_only). Use instead of base_record_read to pick a "
        "Deal/Contact for an activity or to find people. requester = current user's email "
        "(required on the Agent_CRM server: only rows the user's Lark Base role shows). "
        "kind=roles (service sync, not for answers): the Base permission roles with their "
        "rules and members; query is ignored."
    ),
)
def crm_lookup(
    kind: Literal["deal", "contact", "client", "staff", "roles"],
    query: str = "",
    limit: int = 10,
    dept: str | None = None,
    leaders_only: bool = False,
    requester: str = "",
    catalog_alias: str | None = None,
) -> str:
    if guard.enforced() and not (requester or "").strip() and kind in ("staff", "roles"):
        # service sync (lark-frame StaffSync): no requester, nothing is filtered
        return _act_call(
            crm_ops.lookup, catalog_alias, _service=True, kind=kind, query=query, limit=limit, dept=dept,
            leaders_only=leaders_only,
        )
    return _act_call(
        crm_ops.lookup, catalog_alias, _gate_staff=True, _table=LOOKUP_TABLES.get(kind), requester=requester, kind=kind, query=query, limit=limit,
        dept=dept, leaders_only=leaders_only,
    )


@mcp.tool(
    name="activity_list",
    annotations=READ_ONLY,
    description=(
        "Activities (lịch hẹn: Task/Call/Meeting) of one owner in a date range. "
        "mode=list (default): items with names: deal, contact, client derived from Deal or "
        "Contact; filters deal, contact (name or rec id), status, include_completed. "
        "mode=free_slots: free working-hour slots (Mon–Fri 08:30–12:00 / 13:30–17:30 Vietnam "
        "time, never in the past; duration_min, count) ready for activity_upsert, minus Lark "
        "Calendar busy time when the server enables it (see note). "
        "requester = current user's email (required; on the Agent_CRM server the activities the "
        "user's Lark Base role shows). owner = email/open_id/name, default requester. Dates 'YYYY-MM-DD' or "
        "'YYYY-MM-DD HH:mm'; default today..+7 days."
    ),
)
def activity_list(
    requester: str,
    mode: Literal["list", "free_slots"] = "list",
    owner: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    deal: str | None = None,
    contact: str | None = None,
    status: Literal["Not Started", "In Progress", "Completed"] | None = None,
    include_completed: bool = True,
    limit: int = 50,
    duration_min: int = 60,
    count: int = 3,
    catalog_alias: str | None = None,
) -> str:
    if mode == "free_slots":
        return _act_call(
            act.activity_suggest_slots,
            catalog_alias,
            requester=requester,
            owner=owner,
            from_date=from_date,
            to_date=to_date,
            duration_min=duration_min,
            count=count,
        )
    return _act_call(
        act.activity_list,
        catalog_alias,
        _table=act.T_ACTIVITY,
        requester=requester,
        owner=owner,
        from_date=from_date,
        to_date=to_date,
        deal=deal,
        contact=contact,
        status=status,
        include_completed=include_completed,
        limit=limit,
    )


@mcp.tool(
    name="activity_upsert",
    annotations=MUTATE,
    description=(
        "Create (no record_id) or update an activity linked to a Deal and/or Contact (name or "
        "rec id; ambiguous names return candidates). One activity via the fields, or up to 5 in "
        "one preview via items=[{title, type, start, end, duration_min, owner, deal, contact, "
        "priority, status, description, record_id}, …] (quick capture: a Call done now + the "
        "Meeting it set up). dry_run=true (default) returns named previews + time conflicts + "
        "warnings and writes nothing; dry_run=false only after the user confirms in their latest "
        "message. start/end 'YYYY-MM-DD HH:mm' Vietnam time; end defaults to start+duration_min "
        "(60). type Task|Call|Meeting, status Not Started|In Progress|Completed, priority "
        "Highest|Normal|Low. requester = current user's email (required). Conflicting writes are "
        "refused unless allow_conflict=true. No delete."
    ),
)
def activity_upsert(
    requester: str,
    title: str | None = None,
    type: Literal["Task", "Call", "Meeting"] | None = None,  # noqa: A002
    start: str | None = None,
    end: str | None = None,
    duration_min: int | None = None,
    owner: str | None = None,
    deal: str | None = None,
    contact: str | None = None,
    priority: Literal["Highest", "Normal", "Low"] | None = None,
    status: Literal["Not Started", "In Progress", "Completed"] | None = None,
    description: str | None = None,
    record_id: str | None = None,
    items: list[dict[str, Any]] | None = None,
    dry_run: bool = True,
    allow_conflict: bool = False,
    catalog_alias: str | None = None,
) -> str:
    if items:
        return _act_call(
            crm_ops.activity_batch,
            catalog_alias,
            _table=act.T_ACTIVITY,
            requester=requester,
            items=items,
            dry_run=dry_run,
            allow_conflict=allow_conflict,
        )
    return _act_call(
        act.activity_upsert,
        catalog_alias,
        _table=act.T_ACTIVITY,
        requester=requester,
        title=title,
        type=type,
        start=start,
        end=end,
        duration_min=duration_min,
        owner=owner,
        deal=deal,
        contact=contact,
        priority=priority,
        status=status,
        description=description,
        record_id=record_id,
        dry_run=dry_run,
        allow_conflict=allow_conflict,
    )


@mcp.tool(
    name="crm_report",
    annotations=READ_ONLY,
    description=(
        "Follow-up reports with names. kind=stale_deals: one owner's open deals not updated for "
        ">= days (default 14), oldest first, with stage, days and client (owner default = "
        "requester; a BU leader may pass a same-dept owner; limit). kind=dept_summary: a BU "
        "leader's dept — deals per stage, open and stale deals per person, activities logged in "
        "the last 7 days, people with none (only own dept). requester = current user's email."
    ),
)
def crm_report(
    kind: Literal["stale_deals", "dept_summary"],
    requester: str,
    owner: str | None = None,
    days: int = 14,
    limit: int = 10,
    dept: str | None = None,
    catalog_alias: str | None = None,
) -> str:
    if kind == "dept_summary":
        return _act_call(crm_ops.pipeline_summary, catalog_alias, _table=act.T_DEAL, requester=requester, dept=dept, stale_days=days)
    return _act_call(crm_ops.deal_stale, catalog_alias, _table=act.T_DEAL, requester=requester, owner=owner, days=days, limit=limit)


def main() -> None:
    import argparse
    import os

    parser = argparse.ArgumentParser(description="Awing Lark Base MCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "sse", "streamable-http"),
        default=os.environ.get("AWING_MCP_TRANSPORT", "stdio"),
    )
    parser.add_argument("--host", default=os.environ.get("AWING_MCP_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("AWING_MCP_PORT", "8765")))
    args = parser.parse_args()

    logger.info(
        "Starting awing-base MCP transport=%s catalog=%s repo=%s jwt=%s",
        args.transport,
        default_catalog_alias(),
        awing_repo_root(),
        "on" if jwt_enabled() and args.transport != "stdio" else "off",
    )
    if args.transport != "stdio" and jwt_enabled() and not _JWT_VERIFIER:
        logger.warning("AWING_MCP_JWT enabled but secret missing — MCP HTTP is open")

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    elif args.transport == "sse":
        mcp.run(transport="sse", host=args.host, port=args.port)
    else:
        mcp.run(
            transport="streamable-http",
            host=args.host,
            port=args.port,
            streamable_http_path="/mcp",
        )


if __name__ == "__main__":
    main()