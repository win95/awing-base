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
    return (CATALOG_DIR / "sales-crm-inventory.json").read_text(encoding="utf-8")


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
        "'tables' / 'tools' / 'recipes' / 'user-guide-crm' / 'user-guide-dashboard' return references."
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
    description="Snapshot 18 tables, clusters, and link map from catalog + inventory file.",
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
        "mode=search (keyword, search_field, limit)."
    ),
)
def base_record_read(
    table: str,
    mode: Literal["list", "get", "search"] = "list",
    record_id: str | None = None,
    keyword: str | None = None,
    limit: int = 10,
    filter_json: str = "",
    view_id: str | None = None,
    search_field: str | None = None,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        key = resolve_table_key(catalog, table)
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
            payload = record_list(
                catalog,
                key,
                limit=limit,
                filter_json=filter_json or None,
                view_id=view_id,
            )
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_record_read")
        return _err(str(exc))


@mcp.tool(
    name="base_record_relations",
    annotations=READ_ONLY,
    description=(
        "Linked context for one record: mode=graph (slice), cbc (CBC bundle), "
        "cluster (deal hub 1-hop), label (link_resolve primary labels)."
    ),
)
def base_record_relations(
    table: str,
    record_id: str,
    mode: Literal["graph", "cbc", "cluster", "label"] = "graph",
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        key = resolve_table_key(catalog, table)
        if mode == "cbc":
            payload = cbc_bundle(catalog, key, record_id)
        elif mode == "cluster":
            payload = cluster_bundle(catalog, key, record_id)
        elif mode == "label":
            payload = link_resolve(catalog, key, record_id)
        else:
            payload = graph_slice(catalog, key, record_id)
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
    except Exception as exc:  # noqa: BLE001
        logger.exception("base_record_relations")
        return _err(str(exc))


@mcp.tool(
    name="base_record_mutate",
    annotations=MUTATE,
    description=(
        "Create (no record_id) or update Lark rows. Use dry_run=true to preview; "
        "only fields allowed by catalog write_policy."
    ),
)
def base_record_mutate(
    table: str,
    fields_json: str,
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
        return _ok(
            record_mutate(
                catalog,
                resolve_table_key(catalog, table),
                fields,
                record_id=record_id,
                dry_run=dry_run,
            )
        )
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_record_delete",
    annotations=DELETE,
    description="Delete records on Lark. Requires confirm=true after explicit user approval.",
)
def base_record_delete(
    table: str,
    record_ids_json: str,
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
        return _ok(
            record_delete(
                catalog,
                resolve_table_key(catalog, table),
                ids,
                confirm=confirm,
            )
        )
    except Exception as exc:  # noqa: BLE001
        return _err(str(exc))


@mcp.tool(
    name="base_analytics",
    annotations=READ_ONLY,
    description="mode=views lists table views; mode=data_query runs aggregate DSL (dsl_json).",
)
def base_analytics(
    mode: Literal["views", "data_query"],
    table: str | None = None,
    dsl_json: str = "",
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> str:
    try:
        catalog = _cat(catalog_alias, base_token, base_url)
        if mode == "data_query":
            if not dsl_json:
                raise ValueError("mode=data_query requires dsl_json (JSON string)")
            payload = data_query(catalog, dsl_json)
        else:
            if not table:
                raise ValueError("mode=views requires table")
            payload = view_list(catalog, resolve_table_key(catalog, table))
        return _ok({"mode": mode, **payload} if isinstance(payload, dict) else payload)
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
                return _ok(json.loads(path.read_text(encoding="utf-8")))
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


def main() -> None:
    import argparse
    import os

    parser = argparse.ArgumentParser(description="Awing Lark Base MCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "sse", "streamable-http"),
        default=os.environ.get("AWING_MCP_TRANSPORT", "stdio"),
    )
    parser.add_argument("--host", default=os.environ.get("AWING_MCP_HOST", "127.0.0.1"))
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