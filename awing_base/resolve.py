"""Resolve catalog + base_token for MCP tool calls."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any


_BASE_TOKEN_RE = re.compile(r"/base/([A-Za-z0-9]+)")


def awing_package_root() -> Path:
    """Root of this MCP distribution (contains tools/, config/, .venv/)."""
    return Path(__file__).resolve().parents[1]


def load_package_env() -> None:
    """Load config/awing-base.env from package root (stdio clients skip shell scripts)."""
    root = awing_package_root()
    os.environ.setdefault("AWING_REPO", str(root))
    env_path = os.environ.get("AWING_ENV_FILE", "").strip() or str(root / "config" / "awing-base.env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip()
            if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                val = val[1:-1]
            val = os.path.expandvars(val)
            os.environ.setdefault(key, val)


def awing_repo_root() -> Path:
    env = os.environ.get("AWING_REPO", "").strip()
    if env:
        return Path(env).resolve()
    return awing_package_root()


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