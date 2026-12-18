# Triển khai `awing-base` (một thư mục)

Không cần clone monorepo Lark-awing. Toàn bộ catalog + agent nằm trong repo này.

## Yêu cầu

| Thành phần | Ghi chú |
|------------|---------|
| Python | 3.11+ |
| `lark-cli` | `lark-cli auth login` — user có quyền Base CRM |
| Git | `git clone git@github.com:win95/awing-base.git` |

## Cài đặt

```bash
git clone git@github.com:win95/awing-base.git
cd awing-base
cp config/awing-base.env.example config/awing-base.env
# Sửa AWING_BASE_TOKEN hoặc AWING_BASE_URL trong config/awing-base.env

python3 -m venv .venv
.venv/bin/pip install -e .
lark-cli auth login
./scripts/gen-jwt-key.sh    # nếu dùng HTTP + JWT
```

## Chạy

```bash
# CRM + Lark official MCP (task/IM/bitable)
./scripts/start-all.sh

# Chỉ CRM (foreground)
./scripts/run-local-http.sh

# Nền: tools bot (Docker) + CRM
./scripts/start-all.sh -d
./scripts/stop-all.sh

./scripts/mint-mcp-jwt.sh my-laptop   # Bearer cho awing-base HTTP
```

Trước `start-all`: cấu hình `mcp-tools-bot/config/mcp-tools-bot.env` + `config/secrets/lark_app_secret` (hoặc `start-all` bỏ qua bot nếu thiếu).

| Service | Bind | URL (host) | URL (từ container Docker) |
|---------|------|------------|-----------------------------|
| awing-base | `0.0.0.0:8008` | `http://127.0.0.1:8008/mcp` | `http://host.docker.internal:8008/mcp` |
| mcp_tools_bot | `0.0.0.0:3003` | `http://127.0.0.1:3003/mcp` | `http://host.docker.internal:3003/mcp` |

Cả hai publish ra mọi interface trên host (giống `lark-mcp --host 0.0.0.0`). Compose bot có `extra_hosts: host.docker.internal:host-gateway` — không cần proxy `18008` riêng nếu awing-base đang bind `0.0.0.0:8008`.

`docker compose up -d` (thư mục gốc awing-base) = chỉ **mcp_tools_bot**; CRM vẫn `./scripts/run-local-http.sh` hoặc `./scripts/start-all.sh`.

### Cursor (stdio)

```json
{
  "mcpServers": {
    "awing-base": {
      "command": "/path/to/awing-base/.venv/bin/awing-base-mcp",
      "env": {
        "AWING_BASE_CATALOG": "sales-crm-full"
      }
    }
  }
}
```

`config/awing-base.env` được đọc tự động nếu process chạy từ thư mục gói (hoặc set `AWING_ENV_FILE`).

## Cấu trúc trong gói

```text
awing-base/
├── awing_base/          # MCP CRM
├── mcp-tools-bot/       # Docker official lark-mcp
├── tools/base_agent/
├── config/bases/
├── config/awing-base.env
├── skills/
└── scripts/start-all.sh · run-local-http.sh · stop-all.sh
```

## Đổi Lark Base

Sửa `AWING_BASE_TOKEN` / `AWING_BASE_URL` trong `config/awing-base.env`. Base khác schema → `base_explore(refresh=true)` rồi cập nhật file trong `config/bases/`.

## Lỗi thường gặp

| Lỗi | Cách xử lý |
|-----|-----------|
| `No module named tools.base_agent` | Chạy từ đúng thư mục clone; không xóa `tools/` |
| `missing base_token` | Điền token/URL trong `config/awing-base.env` |
| `jwt=off` / 401 | `./scripts/gen-jwt-key.sh` + header Bearer |
| `not_found` table | `base_explore` refresh inventory sau đổi Base |