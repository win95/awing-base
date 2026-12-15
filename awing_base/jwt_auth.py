"""HS256 Bearer JWT for MCP streamable-http (shared secret)."""
from __future__ import annotations

import os
import time
from typing import Any

import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings


class Hs256JwtVerifier:
    """Verify Authorization: Bearer <JWT> signed with AWING_MCP_JWT_SECRET."""

    def __init__(
        self,
        secret: str,
        *,
        issuer: str | None = None,
        audience: str | None = None,
    ) -> None:
        self._secret = secret
        self._issuer = issuer
        self._audience = audience

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                issuer=self._issuer,
                audience=self._audience,
                options={
                    "verify_aud": bool(self._audience),
                    "verify_iss": bool(self._issuer),
                },
            )
        except jwt.PyJWTError:
            return None

        scopes: list[str] = []
        if isinstance(payload.get("scope"), str):
            scopes = payload["scope"].split()
        elif isinstance(payload.get("scopes"), list):
            scopes = [str(s) for s in payload["scopes"]]

        exp = payload.get("exp")
        client_id = str(payload.get("client_id") or payload.get("sub") or "jwt-client")
        subject = str(payload["sub"]) if payload.get("sub") is not None else None

        return AccessToken(
            token=token,
            client_id=client_id,
            scopes=scopes,
            expires_at=int(exp) if exp is not None else None,
            subject=subject,
            claims=dict(payload),
        )


def _jwt_secret() -> str | None:
    for key in ("AWING_MCP_JWT_SECRET", "JWT_SECRET"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    path = os.environ.get("AWING_JWT_KEY_FILE", "").strip()
    if not path:
        from awing_base.resolve import awing_repo_root

        default = awing_repo_root() / "config" / "jwt" / "key"
        if default.is_file():
            path = str(default)
    elif not os.path.isabs(path):
        from awing_base.resolve import awing_repo_root

        path = str(awing_repo_root() / path)
    if path and os.path.isfile(path):
        return open(path, encoding="utf-8").read().strip()
    return None


def jwt_enabled() -> bool:
    flag = os.environ.get("AWING_MCP_JWT_ENABLED", "").lower()
    if flag in ("1", "true", "yes", "on"):
        return bool(_jwt_secret())
    if flag in ("0", "false", "no", "off"):
        return False
    transport = os.environ.get("AWING_MCP_TRANSPORT", "stdio")
    return transport == "streamable-http" and bool(_jwt_secret())


def jwt_auth_from_env() -> tuple[AuthSettings | None, Hs256JwtVerifier | None]:
    """Build MCP OAuth resource-server settings for Bearer JWT."""
    if not jwt_enabled():
        return None, None

    secret = _jwt_secret()
    if not secret:
        return None, None

    bind_host = os.environ.get("AWING_MCP_HOST", "0.0.0.0")
    port = os.environ.get("AWING_MCP_PORT", "8765")
    aud_host = os.environ.get("AWING_MCP_JWT_AUDIENCE_HOST", "127.0.0.1")
    if bind_host not in ("0.0.0.0", "::"):
        aud_host = bind_host
    default_resource = f"http://{aud_host}:{port}/mcp"
    resource = os.environ.get("AWING_MCP_JWT_AUDIENCE", default_resource).strip()
    issuer = os.environ.get("AWING_MCP_JWT_ISSUER", resource.rsplit("/mcp", 1)[0] + "/").strip()

    auth = AuthSettings(
        issuer_url=issuer,  # type: ignore[arg-type]
        resource_server_url=resource,  # type: ignore[arg-type]
        validate_token_resource=False,
    )
    audience = os.environ.get("AWING_MCP_JWT_VERIFY_AUDIENCE", "").lower() in ("1", "true", "yes")
    verifier = Hs256JwtVerifier(
        secret,
        issuer=issuer if os.environ.get("AWING_MCP_JWT_VERIFY_ISSUER", "1").lower() not in ("0", "false") else None,
        audience=resource if audience else None,
    )
    return auth, verifier


def mint_access_token(
    secret: str,
    *,
    sub: str = "mcp-client",
    client_id: str | None = None,
    ttl_seconds: int = 86400,
    issuer: str | None = None,
    audience: str | None = None,
    extra: dict[str, Any] | None = None,
) -> str:
    """Issue HS256 JWT for MCP clients (Authorization: Bearer …)."""
    now = int(time.time())
    payload: dict[str, Any] = {
        "sub": sub,
        "client_id": client_id or sub,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    if issuer:
        payload["iss"] = issuer
    if audience:
        payload["aud"] = audience
    if extra:
        payload.update(extra)
    return jwt.encode(payload, secret, algorithm="HS256")