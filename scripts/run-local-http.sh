#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
VENV="${ROOT}/mcp-servers/awing-base/.venv"
# shellcheck disable=SC1091
source "${ROOT}/scripts/load-awing-base-env.sh"
export AWING_BASE_CATALOG="${AWING_BASE_CATALOG:-sales-crm-cbc}"
export AWING_MCP_HOST="${AWING_MCP_HOST:-127.0.0.1}"
export AWING_MCP_PORT="${AWING_MCP_PORT:-8765}"
export PATH="${PATH}:${HOME}/.nvm/versions/node/v24.14.0/bin}"

JWT_KEY_FILE="${AWING_JWT_KEY_FILE:-$ROOT/config/jwt/key}"
if [[ -f "$JWT_KEY_FILE" ]]; then
  export JWT_SECRET="$(tr -d '\n' <"$JWT_KEY_FILE")"
fi
export AWING_MCP_TRANSPORT=streamable-http
export AWING_MCP_JWT_ENABLED="${AWING_MCP_JWT_ENABLED:-1}"

exec "${VENV}/bin/python" -m awing_base.server \
  --transport streamable-http \
  --host "${AWING_MCP_HOST}" \
  --port "${AWING_MCP_PORT}"