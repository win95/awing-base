"""Resolve catalog + base_token for MCP tool calls."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any


_BASE_TOKEN_RE = re.compile(r"/base/([A-Za-z0-9]+)")


def awing_repo_root() -> Path:
    env = os.environ.get("AWING_REPO")
    if env:
        return Path(env).resolve()
    # mcp-servers/awing-base/awing_base/resolve.py -> repo root
    return Path(__file__).resolve().parents[3]


def default_catalog_alias() -> str:
    from tools.base_agent.catalog_env import default_catalog_alias_from_env

    return default_catalog_alias_from_env("sales-crm-full")


def ensure_repo_on_path() -> None:
    root = str(awing_repo_root())
    import sys

    if root not in sys.path:
        sys.path.insert(0, root)


def resolve_base_token_from_url(base_url: str, identity: str = "user") -> str:
    from tools.base_agent.lark_io import run_lark
    match = _BASE_TOKEN_RE.search(base_url)
    if match:
        return match.group(1)
    data = run_lark("+url-resolve", "--url", base_url, "--as", identity)
    payload = data.get("data") or {}
    token = payload.get("base_token") or payload.get("app_token")
    if not token:
        raise ValueError(f"Could not resolve base_token from URL: {base_url}")
    return token


def load_catalog_context(
    *,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Load catalog; base target from tool args, env, then catalog JSON."""
    ensure_repo_on_path()
    from tools.base_agent.catalog_env import load_catalog_context_with_env
    from tools.base_agent.catalog_io import load_catalog

    catalog = load_catalog_context_with_env(
        load_catalog,
        catalog_alias=catalog_alias,
        base_token=base_token,
        base_url=base_url,
        resolve_base_token_from_url=resolve_base_token_from_url,
    )
    catalog["_resolved"]["repo"] = str(awing_repo_root())
    return catalog