# mcp-tools-bot — Lark official MCP (Docker)

MCP server **chính thức** [`@larksuiteoapi/lark-mcp`](https://www.npmjs.com/package/@larksuiteoapi/lark-mcp) (Node), cùng cách triển khai với `agentic_runtime` service `mcp-tools` / container `agentic_runtime-mcp-tools-1`.

Không có Python custom — chỉ Dockerfile + `docker compose`.

**Skill agent:** `mcp-tools-bot/skills/mcp-tools-bot/SKILL.md` · đọc qua awing-base: `mcp_tools_bot_skill()` / resource `awing-base://mcp-tools-bot/skill`.

## Tools (tenant token, snake_case)

| Tool | Nhóm |
|------|------|
| `task_v2_tasklist_list` | Task |
| `task_v2_tasklist_tasks` | Task |
| `task_v2_task_get` | Task |
| `im_v1_chat_get` | IM |
| `im_v1_message_list` | IM |
| `bitable_v1_appTable_list` | Base |
| `bitable_v1_appTableRecord_search` | Base |

## Chạy nhanh

```bash
cd awing-base/mcp-tools-bot
cp config/mcp-tools-bot.env.example config/mcp-tools-bot.env
# Sửa LARK_APP_ID
echo -n 'YOUR_APP_SECRET' > config/secrets/lark_app_secret && chmod 600 config/secrets/lark_app_secret

./scripts/run.sh
# → http://127.0.0.1:3003/mcp
```

```bash
./scripts/stop.sh
docker compose logs -f mcp-tools-bot
```

## Client MCP

```json
{
  "mcpServers": {
    "mcp-tools-bot": {
      "url": "http://127.0.0.1:3003/mcp"
    }
  }
}
```

(Thêm `Authorization: Bearer …` nếu bạn bọc reverse proxy + JWT phía trước — server gốc không JWT.)

## Chạy cùng awing-base

Từ root gói `awing-base`:

```bash
./scripts/start-all.sh        # foreground awing-base + docker tools bot
./scripts/start-all.sh -d     # cả hai nền
./scripts/stop-all.sh
```

Chi tiết: [DEPLOY.md](DEPLOY.md).