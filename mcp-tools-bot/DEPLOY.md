# Triển khai `mcp_tools_bot`

Gói tự chứa trong `mcp-servers/mcp-tools-bot` — copy sang máy khác cùng Docker.

## Yêu cầu

- Docker + Docker Compose v2
- Lark **app** có quyền Task, IM, Bitable (tenant access token)
- `LARK_APP_ID` + app secret

## Cài đặt

```bash
cd mcp-servers/mcp-tools-bot
cp config/mcp-tools-bot.env.example config/mcp-tools-bot.env
```

Điền `LARK_APP_ID`. Secret **không** để trong `.env`:

```bash
printf '%s' 'secret-from-lark-developer-console' > config/secrets/lark_app_secret
chmod 600 config/secrets/lark_app_secret
```

## Start / stop

```bash
./scripts/run.sh
./scripts/stop.sh
```

Container: `mcp_tools_bot` · URL: `http://<host>:3003/mcp` (đổi `MCP_TOOLS_BOT_PORT` trong env).

## Nguồn tham chiếu

Logic image + `command` lấy từ:

`~/Desktop/agentic_runtime/services/mcp_tools/` và `docker-compose.yml` service `mcp-tools`.

## Health

Compose healthcheck: `GET /mcp` → **405** = server sống (chuẩn streamable-http).

## Feishu / Lark domain

Mặc định `LARK_DOMAIN=https://open.larksuite.com`. Domain khác → sửa trong `config/mcp-tools-bot.env`.