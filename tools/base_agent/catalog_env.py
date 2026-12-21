"""Environment overrides for Lark Base catalog (swap base without editing JSON)."""
from __future__ import annotations

import copy
import os
from collections.abc import Callable
from typing import Any


def _first_env(*names: str) -> str | None:
    for name in names:
        val = os.environ.get(name)
        if val and val.strip():
            return val.strip()
    return None


def default_catalog_alias_from_env(fallback: str = "sales-crm-full") -> str:
    return _first_env("AWING_BASE_CATALOG", "LARK_BASE_CATALOG") or fallback


def apply_env_to_catalog(
    catalog: dict[str, Any],
    *,
    catalog_alias: str,
    base_token: str | None = None,
    base_url: str | None = None,
    resolve_base_token_from_url: Callable[[str, str], str],
) -> dict[str, Any]:
    """
    Apply base targeting on a loaded catalog dict.

    Priority: call args ``base_token`` / ``base_url``, then env ``AWING_*`` / ``LARK_*``,
    then values already in the catalog file.
    """
    out = copy.deepcopy(catalog)
    identity = _first_env("AWING_LARK_IDENTITY", "LARK_IDENTITY") or out.get(
        "identity_default", "user"
    )
    out["identity_default"] = identity

    token_arg = base_token or _first_env("AWING_BASE_TOKEN", "LARK_BASE_TOKEN")
    url_arg = base_url or _first_env("AWING_BASE_URL", "LARK_BASE_URL")

    if token_arg:
        out["base_token"] = token_arg
        if url_arg:
            out["base_url"] = url_arg
    elif url_arg:
        out["base_url"] = url_arg
        out["base_token"] = resolve_base_token_from_url(url_arg, identity)
    elif not out.get("base_token"):
        raise ValueError(
            f"Catalog {catalog_alias} missing base_token; set AWING_BASE_TOKEN or AWING_BASE_URL"
        )

    out["_resolved"] = {
        "catalog_alias": catalog_alias.removesuffix(".json"),
        "base_token": out["base_token"],
        # Base the catalog's table ids were explored from (before env override).
        "catalog_base_token": catalog.get("base_token"),
        "base_url": out.get("base_url"),
        "identity": identity,
        "env_overrides": {
            "catalog": bool(_first_env("AWING_BASE_CATALOG", "LARK_BASE_CATALOG")),
            "token": bool(_first_env("AWING_BASE_TOKEN", "LARK_BASE_TOKEN")),
            "url": bool(_first_env("AWING_BASE_URL", "LARK_BASE_URL")),
        },
    }
    return out


def load_catalog_context_with_env(
    load_catalog_fn,
    *,
    catalog_alias: str | None = None,
    base_token: str | None = None,
    base_url: str | None = None,
    resolve_base_token_from_url: Callable[[str, str], str],
) -> dict[str, Any]:
    alias = (catalog_alias or default_catalog_alias_from_env()).removesuffix(".json")
    catalog = load_catalog_fn(alias)
    return apply_env_to_catalog(
        catalog,
        catalog_alias=alias,
        base_token=base_token,
        base_url=base_url,
        resolve_base_token_from_url=resolve_base_token_from_url,
    )