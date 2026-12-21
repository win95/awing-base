#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# shellcheck disable=SC1091
source "${SCRIPT_DIR}/load-awing-base-env.sh"

export AWING_REPO="${AWING_REPO:-${BASE_DIR}}"
export AWING_BASE_CATALOG="${AWING_BASE_CATALOG:-sales-crm-full}"
# 0.0.0.0 — cùng pattern với mcp_tools_bot (lark-mcp --host 0.0.0.0); container gọi qua IP host / host.docker.internal
export AWING_MCP_HOST="${AWING_MCP_HOST:-0.0.0.0}"
export AWING_MCP_PORT="${AWING_MCP_PORT:-8008}"
export AWING_MCP_TRANSPORT=streamable-http
export AWING_MCP_JWT_ENABLED="${AWING_MCP_JWT_ENABLED:-1}"

# lark-cli cài qua nvm: systemd/nohup không nạp nvm, nên thêm bản node mới nhất.
if ! command -v lark-cli >/dev/null 2>&1; then
  _nvm_bin="$(ls -d "${HOME}"/.nvm/versions/node/*/bin 2>/dev/null | sort -V | tail -1)"
  if [[ -n "${_nvm_bin}" ]]; then
    export PATH="${PATH}:${_nvm_bin}"
  fi
fi

_resolve_jwt_key() {
  local key="${AWING_JWT_KEY_FILE:-${BASE_DIR}/config/jwt/key}"
  if [[ "${key}" != /* ]]; then
    key="${BASE_DIR}/${key}"
  fi
  if [[ -f "${key}" ]]; then
    printf '%s' "${key}"
    return
  fi
  local mono="${BASE_DIR}/../../config/jwt/key"
  if [[ -f "${mono}" ]]; then
    printf '%s' "${mono}"
    return
  fi
  printf '%s' "${key}"
}

JWT_KEY="$(_resolve_jwt_key)"
if [[ -f "${JWT_KEY}" ]]; then
  export JWT_SECRET="$(tr -d '\n' <"${JWT_KEY}")"
fi

if [[ -z "${AWING_MCP_JWT_AUDIENCE:-}" ]]; then
  _aud_host="${AWING_MCP_JWT_AUDIENCE_HOST:-127.0.0.1}"
  if [[ "${AWING_MCP_HOST}" != "0.0.0.0" && "${AWING_MCP_HOST}" != "::" ]]; then
    _aud_host="${AWING_MCP_HOST}"
  fi
  export AWING_MCP_JWT_AUDIENCE="http://${_aud_host}:${AWING_MCP_PORT}/mcp"
fi

VENV="${BASE_DIR}/.venv"
if [[ ! -x "${VENV}/bin/python" ]]; then
  echo "Missing venv: ${VENV}" >&2
  echo "  cd ${BASE_DIR} && python3 -m venv .venv && .venv/bin/pip install -e ." >&2
  exit 1
fi

echo "awing-base HTTP: http://${AWING_MCP_HOST}:${AWING_MCP_PORT}/mcp | root=${AWING_REPO} | catalog=${AWING_BASE_CATALOG} | jwt=$([[ -n "${JWT_SECRET:-}" ]] && echo on || echo off)" >&2

exec "${VENV}/bin/python" -m awing_base.server \
  --transport streamable-http \
  --host "${AWING_MCP_HOST}" \
  --port "${AWING_MCP_PORT}"