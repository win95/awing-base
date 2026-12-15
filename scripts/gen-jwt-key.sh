#!/usr/bin/env bash
set -euo pipefail
BASE="$(cd "$(dirname "$0")/.." && pwd)"
KEY_FILE="${AWING_JWT_KEY_FILE:-${BASE}/config/jwt/key}"
mkdir -p "$(dirname "$KEY_FILE")"
openssl rand -base64 32 | tr -d '\n' >"$KEY_FILE"
chmod 600 "$KEY_FILE"
echo "JWT key: $KEY_FILE"