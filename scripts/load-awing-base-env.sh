#!/usr/bin/env bash
# Chỉ đọc env trong thư mục awing-base (không phụ thuộc monorepo bên ngoài).
set -euo pipefail
_BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export AWING_REPO="${AWING_REPO:-${_BASE}}"
_ENV="${AWING_ENV_FILE:-${_BASE}/config/awing-base.env}"
if [[ -f "${_ENV}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${_ENV}"
  set +a
fi
export AWING_REPO="${AWING_REPO:-${_BASE}}"
if [[ -n "${AWING_JWT_KEY_FILE:-}" && "${AWING_JWT_KEY_FILE}" != /* ]]; then
  export AWING_JWT_KEY_FILE="${AWING_REPO}/${AWING_JWT_KEY_FILE}"
fi
unset _BASE _ENV