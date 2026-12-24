"""Client of the CRM authorization center (user-service ``/authz/crm/check``).

awing-base does not decide whose CRM data a requester may touch: it asks
user-service, which holds the Staff snapshot and the rules (crm_authz.py).

Env (config/awing-base.env):
- ``AWING_USER_SERVICE_URL``      e.g. http://127.0.0.1:8001
- ``AWING_USER_SERVICE_API_KEY``  the user-service service key

Decisions are cached AUTHZ_CACHE_SECONDS. When user-service is not set up or
does not answer, ``check`` raises AuthzUnavailable: callers refuse anything
but the requester's own data.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

AUTHZ_CACHE_SECONDS = 60.0
TIMEOUT_SECONDS = 5.0

_cache: dict[str, tuple[float, dict[str, Any]]] = {}
_lock = threading.Lock()


class AuthzUnavailable(RuntimeError):
    """user-service is not configured or did not answer."""


def _config() -> tuple[str, str]:
    url = (os.environ.get("AWING_USER_SERVICE_URL") or "").strip().rstrip("/")
    key = (os.environ.get("AWING_USER_SERVICE_API_KEY") or "").strip()
    return url, key


def _ref(person: dict[str, Any] | None) -> dict[str, str]:
    p = person or {}
    return {"email": str(p.get("email") or "").strip().lower(), "open_id": str(p.get("open_id") or "").strip()}


def check(
    action: str,
    requester: dict[str, Any],
    owner: dict[str, Any] | None = None,
    dept: str | None = None,
) -> dict[str, Any]:
    """-> {allowed, reason, …} from user-service; raises AuthzUnavailable."""
    url, key = _config()
    if not url or not key:
        raise AuthzUnavailable("AWING_USER_SERVICE_URL / AWING_USER_SERVICE_API_KEY chưa cấu hình")
    body = {"action": action, "requester": _ref(requester)}
    if owner is not None:
        body["owner"] = _ref(owner)
    if dept:
        body["dept"] = dept
    cache_key = json.dumps(body, sort_keys=True)
    now = time.time()
    with _lock:
        hit = _cache.get(cache_key)
        if hit and now - hit[0] < AUTHZ_CACHE_SECONDS:
            return hit[1]
    req = urllib.request.Request(
        f"{url}/authz/crm/check",
        data=json.dumps(body).encode("utf-8"),
        headers={"content-type": "application/json", "X-Service-Key": key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise AuthzUnavailable(f"user-service không trả lời: {exc}") from exc
    with _lock:
        _cache[cache_key] = (now, out)
    return out


_scope_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def scope(requester: str) -> dict[str, Any]:
    """-> the requester's CRM data scope (user-service ``/authz/crm/scope``).

    ``requester`` is an email or an ``ou_`` open_id. Cached AUTHZ_CACHE_SECONDS;
    raises AuthzUnavailable when user-service is not set up or does not answer.
    """
    url, key = _config()
    if not url or not key:
        raise AuthzUnavailable("AWING_USER_SERVICE_URL / AWING_USER_SERVICE_API_KEY chưa cấu hình")
    who = (requester or "").strip()
    param = "open_id" if who.startswith("ou_") else "email"
    value = who if param == "open_id" else who.lower()
    now = time.time()
    with _lock:
        hit = _scope_cache.get(value)
        if hit and now - hit[0] < AUTHZ_CACHE_SECONDS:
            return hit[1]
    req = urllib.request.Request(
        f"{url}/authz/crm/scope?{urllib.parse.urlencode({param: value})}",
        headers={"X-Service-Key": key},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            out = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise AuthzUnavailable(f"user-service không trả lời: {exc}") from exc
    with _lock:
        _scope_cache[value] = (now, out)
    return out
