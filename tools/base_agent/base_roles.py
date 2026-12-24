"""Advanced-permission roles of a Base: rules + members (crm_lookup kind=roles).

The roles set on Lark Base are the source of the CRM row rules. This module
only reads them; lark-frame copies the result into user-service, which
decides. Needs the app scopes ``base:role:read`` (role rules) and
``bitable:app`` (role members, collaborators).

Members:
- custom roles: ``GET /bitable/v1/apps/{token}/roles/{id}/members``.
- system roles (Editor / Reader): the Base collaborators with ``edit`` /
  ``view``; ``full_access`` collaborators (Base admins) get the synthetic
  role ``full_access``.
Each member is ``{type, id, name}``; type is user | chat | department |
workspace | app | other, id the open_id / chat_id / open_department_id.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from tools.base_agent.lark_io import run_lark_cli

FULL_ACCESS = "full_access"
_COLLAB_ROLE = {"edit": "editor", "view": "reader"}
_COLLAB_TYPE = {
    "openid": "user",
    "userid": "user",
    "unionid": "user",
    "email": "user",
    "openchat": "chat",
    "opendepartmentid": "department",
    "baseworkspaceid": "workspace",
    "appid": "app",
}
_WORKERS = 6
_PAGE = 100
_MAX_PAGES = 50
_TRIES = 3


def _retry(fn, *args):
    """Lark answers some parallel role reads with a transient server error
    (code 2200); try again before reporting the role as unreadable."""
    for attempt in range(_TRIES):
        try:
            return fn(*args)
        except Exception:  # noqa: BLE001
            if attempt == _TRIES - 1:
                raise
            time.sleep(1.0 + attempt)
    return None


def _inner(data: dict[str, Any]) -> Any:
    """lark-cli base +role-* wrap the API answer as a JSON string in data.data."""
    raw = (data.get("data") or {}).get("data")
    return json.loads(raw) if isinstance(raw, str) else raw


def _api_pages(path: str, params: dict[str, Any], identity: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    token = ""
    for _ in range(_MAX_PAGES):
        p = dict(params)
        if token:
            p["page_token"] = token
        data = run_lark_cli("api", "GET", path, "--params", json.dumps(p), "--as", identity).get("data") or {}
        items.extend(data.get("items") or [])
        token = data.get("page_token") or ""
        if not data.get("has_more") or not token:
            break
    return items


def _role_member(m: dict[str, Any]) -> dict[str, str]:
    kind = str(m.get("member_type") or "").lower()
    if kind == "user":
        mid = m.get("open_id") or m.get("union_id") or m.get("user_id")
    elif kind == "chat":
        mid = m.get("chat_id")
    elif kind == "department":
        mid = m.get("open_department_id") or m.get("department_id")
    else:
        kind, mid = "other", m.get("member_id") or m.get("open_id") or ""
    return {"type": kind, "id": str(mid or ""), "name": str(m.get("member_name") or "")}


def _collaborator(m: dict[str, Any]) -> dict[str, str]:
    kind = _COLLAB_TYPE.get(str(m.get("member_type") or "").lower(), "other")
    return {"type": kind, "id": str(m.get("member_id") or ""), "name": str(m.get("name") or "")}


def roles_snapshot(catalog: dict[str, Any]) -> dict[str, Any]:
    """-> {base_token, fetched_at, count, items: [{role_id, name, role_type,
    config, members}], errors}. A role whose rules cannot be read is left
    out and named in ``errors`` (the caller must not treat it as removed)."""
    base = catalog["base_token"]
    identity = catalog.get("identity_default", "bot")
    listed = _inner(run_lark_cli("base", "+role-list", "--base-token", base, "--as", identity)) or {}
    roles = [json.loads(r) if isinstance(r, str) else r for r in listed.get("base_roles") or []]
    errors: list[str] = []

    def rules(role: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return _inner(
                _retry(
                    run_lark_cli,
                    "base", "+role-get", "--base-token", base, "--role-id", role["role_id"], "--as", identity,
                )
            )
        except Exception as exc:  # noqa: BLE001 — reported, role skipped
            errors.append(f"rules {role.get('role_name')}: {str(exc)[:160]}")
            return None

    def members(role: dict[str, Any]) -> list[dict[str, str]] | None:
        if role.get("role_type") != "custom_role":
            return []  # system roles: filled from the collaborators below
        try:
            path = f"/open-apis/bitable/v1/apps/{base}/roles/{role['role_id']}/members"
            return [_role_member(m) for m in _retry(_api_pages, path, {"page_size": _PAGE}, identity)]
        except Exception as exc:  # noqa: BLE001
            errors.append(f"members {role.get('role_name')}: {str(exc)[:160]}")
            return None

    with ThreadPoolExecutor(_WORKERS) as pool:
        configs = list(pool.map(rules, roles))
        member_lists = list(pool.map(members, roles))

    collab: dict[str, list[dict[str, str]]] = {"editor": [], "reader": [], FULL_ACCESS: []}
    try:
        path = f"/open-apis/drive/v1/permissions/{base}/members"
        for m in _retry(_api_pages, path, {"type": "bitable"}, identity):
            perm = str(m.get("perm") or "")
            target = FULL_ACCESS if perm == "full_access" else _COLLAB_ROLE.get(perm)
            if target:
                collab[target].append(_collaborator(m))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"collaborators: {str(exc)[:160]}")
        collab = {}

    items: list[dict[str, Any]] = []
    for role, config, mem in zip(roles, configs, member_lists):
        if config is None or mem is None:
            continue
        rtype = role.get("role_type") or ""
        if rtype in ("editor", "reader"):
            if not collab:
                continue  # collaborators unreadable: do not report the role as empty
            mem = collab[rtype]
        items.append(
            {
                "role_id": role["role_id"],
                "name": role.get("role_name") or "",
                "role_type": rtype,
                "config": config,
                "members": mem,
            }
        )
    if collab:
        items.append(
            {
                "role_id": FULL_ACCESS,
                "name": "Quản trị Base (full access)",
                "role_type": FULL_ACCESS,
                "config": {},
                "members": collab[FULL_ACCESS],
            }
        )
    return {
        "base_token": base,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(items),
        "items": items,
        "errors": errors,
    }
