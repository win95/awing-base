#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${AWING_LOG_DIR:-/tmp/awing-base}"
PID_FILE="${LOG_DIR}/awing-base-http.pid"

if [[ -f "${PID_FILE}" ]]; then
  pid="$(cat "${PID_FILE}")"
  if kill -0 "${pid}" 2>/dev/null; then
    kill "${pid}" && echo "stopped awing-base HTTP pid ${pid}"
  fi
  rm -f "${PID_FILE}"
fi

if [[ -x "${BASE_DIR}/mcp-tools-bot/scripts/stop.sh" ]]; then
  "${BASE_DIR}/mcp-tools-bot/scripts/stop.sh" 2>/dev/null || true
fi

echo "done"