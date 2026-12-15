#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "${SCRIPT_DIR}/load-awing-base-env.sh"

SUB="${1:-mcp-client}"
TTL="${AWING_MCP_JWT_TTL_SECONDS:-86400}"
HOST="${AWING_MCP_HOST:-127.0.0.1}"
PORT="${AWING_MCP_PORT:-8008}"
RESOURCE="${AWING_MCP_JWT_AUDIENCE:-http://${HOST}:${PORT}/mcp}"
ISSUER="${AWING_MCP_JWT_ISSUER:-${RESOURCE%/mcp}/}"

"${AWING_REPO}/.venv/bin/python" - <<PY
from awing_base.jwt_auth import _jwt_secret, mint_access_token
secret = _jwt_secret()
if not secret:
    raise SystemExit("Missing JWT secret — run ./scripts/gen-jwt-key.sh")
print(mint_access_token(secret, sub="${SUB}", ttl_seconds=int("${TTL}"), issuer="${ISSUER}", audience="${RESOURCE}"))
PY