#!/usr/bin/env bash
# Build + start mcp_tools_bot container (official lark-mcp).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

ENV_FILE="${MCP_TOOLS_BOT_ENV:-${ROOT}/config/mcp-tools-bot.env}"
SECRET_FILE="${ROOT}/config/secrets/lark_app_secret"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing ${ENV_FILE} — cp config/mcp-tools-bot.env.example config/mcp-tools-bot.env" >&2
  exit 1
fi
if [[ ! -s "${SECRET_FILE}" ]]; then
  echo "Missing ${SECRET_FILE} — store Lark app secret (one line, chmod 600)" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

docker compose --env-file "${ENV_FILE}" up -d --build "$@"
PORT="${MCP_TOOLS_BOT_PORT:-3003}"
echo "mcp_tools_bot → http://127.0.0.1:${PORT}/mcp"
echo "logs: docker compose logs -f mcp-tools-bot"