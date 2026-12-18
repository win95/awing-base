#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"
ENV_FILE="${MCP_TOOLS_BOT_ENV:-${ROOT}/config/mcp-tools-bot.env}"
docker compose --env-file "${ENV_FILE}" down "$@"