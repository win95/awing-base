#!/usr/bin/env bash
# Thiết lập một lần trên máy dev (JWT + mẫu env tools bot).
set -euo pipefail
BASE="$(cd "$(dirname "$0")/.." && pwd)"
JWT_LOCAL="${BASE}/config/jwt/key"
JWT_MONO="${BASE}/../../config/jwt/key"

mkdir -p "${BASE}/config/jwt" "${BASE}/mcp-tools-bot/config/secrets"

if [[ ! -f "${JWT_LOCAL}" ]]; then
  if [[ -f "${JWT_MONO}" ]]; then
    cp "${JWT_MONO}" "${JWT_LOCAL}"
    chmod 600 "${JWT_LOCAL}"
    echo "JWT: copied from monorepo config/jwt/key"
  else
    "${BASE}/scripts/gen-jwt-key.sh"
  fi
else
  echo "JWT: OK (${JWT_LOCAL})"
fi

TOOLS_ENV="${BASE}/mcp-tools-bot/config/mcp-tools-bot.env"
if [[ ! -f "${TOOLS_ENV}" ]]; then
  cp "${BASE}/mcp-tools-bot/config/mcp-tools-bot.env.example" "${TOOLS_ENV}"
  echo "Created ${TOOLS_ENV} — sửa LARK_APP_ID"
else
  echo "Tools env: OK"
fi

SECRET="${BASE}/mcp-tools-bot/config/secrets/lark_app_secret"
if [[ ! -s "${SECRET}" ]]; then
  echo "Thiếu app secret → ghi vào ${SECRET} (một dòng, chmod 600)"
  echo "  echo -n 'YOUR_SECRET' > ${SECRET} && chmod 600 ${SECRET}"
else
  echo "Tools secret: OK"
fi