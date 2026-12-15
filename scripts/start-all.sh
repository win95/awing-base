#!/usr/bin/env bash
# Khởi động cả awing-base (HTTP) + mcp_tools_bot (Docker).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
DETACH=0
SKIP_TOOLS_BOT=0

for arg in "$@"; do
  case "${arg}" in
    -d | --detach) DETACH=1 ;;
    --no-tools-bot) SKIP_TOOLS_BOT=1 ;;
  esac
done

LOG_DIR="${AWING_LOG_DIR:-/tmp/awing-base}"
mkdir -p "${LOG_DIR}"
PID_FILE="${LOG_DIR}/awing-base-http.pid"

start_mcp_tools_bot() {
  local bot_dir="${BASE_DIR}/mcp-tools-bot"
  local env_f="${bot_dir}/config/mcp-tools-bot.env"
  local secret_f="${bot_dir}/config/secrets/lark_app_secret"
  if [[ "${SKIP_TOOLS_BOT}" -eq 1 ]]; then
    echo "skip mcp_tools_bot (--no-tools-bot)" >&2
    return 0
  fi
  if [[ ! -f "${env_f}" || ! -s "${secret_f}" ]]; then
    echo "skip mcp_tools_bot (thiếu ${env_f} hoặc secret) — chỉ chạy awing-base" >&2
    echo "  ./scripts/setup-local.sh" >&2
    echo "  # rồi: LARK_APP_ID trong mcp-tools-bot.env + secret file" >&2
    return 0
  fi
  echo "starting mcp_tools_bot (Docker)…" >&2
  "${bot_dir}/scripts/run.sh"
}

start_awing_http() {
  if [[ "${DETACH}" -eq 1 ]]; then
    if [[ -f "${PID_FILE}" ]] && kill -0 "$(cat "${PID_FILE}")" 2>/dev/null; then
      echo "awing-base HTTP đã chạy (pid $(cat "${PID_FILE}"))" >&2
      return 0
    fi
    nohup "${SCRIPT_DIR}/run-local-http.sh" >>"${LOG_DIR}/awing-base-http.log" 2>&1 &
    echo $! >"${PID_FILE}"
    echo "awing-base HTTP → pid $(cat "${PID_FILE}") log ${LOG_DIR}/awing-base-http.log" >&2
    return 0
  fi
  exec "${SCRIPT_DIR}/run-local-http.sh"
}

_echo_urls() {
  local port="${AWING_MCP_PORT:-8008}"
  local bot_port
  bot_port="$(grep -E '^MCP_TOOLS_BOT_PORT=' "${BASE_DIR}/mcp-tools-bot/config/mcp-tools-bot.env" 2>/dev/null | cut -d= -f2 || echo 3003)"
  bot_port="${bot_port:-3003}"
  echo "MCP URLs (bind 0.0.0.0 — host: 127.0.0.1; Docker: host.docker.internal):" >&2
  echo "  awing-base:    http://127.0.0.1:${port}/mcp" >&2
  echo "  mcp_tools_bot: http://127.0.0.1:${bot_port}/mcp" >&2
}

start_mcp_tools_bot
_echo_urls
start_awing_http