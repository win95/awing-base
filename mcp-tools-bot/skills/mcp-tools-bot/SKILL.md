---
name: mcp-tools-bot
description: Lark official MCP (tenant app) — Task, IM chat, Bitable đọc qua MCP server mcp-tools-bot / mcp_tools_bot. Dùng khi cần liệt kê tasklist, task trong list, chi tiết task, thông tin nhóm chat, lịch sử tin nhắn, hoặc tìm record Base theo API bitable; khi người dùng nhắc Lark Task, tasklist, nhắc việc, group chat, lịch sử chat, hoặc cần đọc Base mà không qua awing-base CRM. Không dùng cho ghi CRM sale (deal/pipeline) — dùng awing-base.
references:
  - tools
  - recipes
  - vs-awing-base
---

# Lark official MCP (`mcp-tools-bot`)

Playbook cho MCP server **`mcp-tools-bot`** (package `@larksuiteoapi/lark-mcp@0.5.1`, **tenant access token**). Container Docker: **`mcp_tools_bot`** · URL mặc định: `http://127.0.0.1:3003/mcp`.

## Đọc skill

- File trong repo: `mcp-tools-bot/skills/mcp-tools-bot/`
- Qua MCP **awing-base** (cùng gói): tool `mcp_tools_bot_skill({})` hoặc resource `awing-base://mcp-tools-bot/skill`
- Client kết nối trực tiếp namespace **`mcp-tools-bot`** → gọi `tools/list` rồi áp dụng skill này

## Phân vai với `awing-base`

| Nhu cầu | Server |
|---------|--------|
| CRM Sale (Client, Deal, Pipeline, KPI, activity) | **awing-base** |
| Lark Task / Tasklist (app tenant) | **mcp-tools-bot** |
| IM: group + lịch sử tin (tenant) | **mcp-tools-bot** |
| Bitable: list bảng + search record (API thô) | **mcp-tools-bot** (đọc) hoặc **awing-base** (CRM có policy) |

Chi tiết: [vs-awing-base.md](references/vs-awing-base.md).

## Nguyên tắc

1. **Chỉ đọc.** Server này expose **7 tool read** — không tạo/sửa task, không gửi tin, không ghi Base qua MCP này.
2. **Tenant token.** Dữ liệu theo **quyền app** Lark (LARK_APP_ID/secret trong Docker), không phải `lark-cli auth user` như awing-base.
3. **Không có `task.v2.task.list` toàn cục.** Liệt kê task theo **tasklist** → `task_v2_tasklist_list` rồi `task_v2_tasklist_tasks`.
4. **Tên tool snake_case** đúng như `tools/list` (vd. `task_v2_tasklist_list`, không đổi tên).
5. **Trả lời user bằng tiêu đề/nội dung**, không chỉ `task_guid` / `chat_id` — mã để trong «Tham chiếu».

## Bootstrap

```text
1) tools/list trên server mcp-tools-bot → xác nhận 7 tool (nếu thiếu: container chưa chạy hoặc sai -t khi start).
2) Chọn workflow: Task | IM | Bitable — xem recipes.md.
```

## Bản đồ tool (7)

| Tool | Mục đích |
|------|-----------|
| `task_v2_tasklist_list` | Danh sách tasklist (guid, tên) |
| `task_v2_tasklist_tasks` | Task trong một tasklist |
| `task_v2_task_get` | Chi tiết một task theo guid |
| `im_v1_chat_get` | Metadata nhóm chat theo `chat_id` |
| `im_v1_message_list` | Tin nhắn trong chat (phân trang) |
| `bitable_v1_appTable_list` | Bảng trong một Base (`app_token`) |
| `bitable_v1_appTableRecord_search` | Tìm record (filter API bitable) |

Tham số & lỗi: [tools.md](references/tools.md). Ví dụ: [recipes.md](references/recipes.md).

## Lỗi thường gặp

| Triệu chứng | Gợi ý |
|-------------|--------|
| Không kết nối MCP | `./scripts/start-all.sh` hoặc `mcp-tools-bot/scripts/run.sh`; port 3003 |
| Tool không tồn tại | Đúng namespace client `mcp-tools-bot`, không nhầm `awing-base` |
| 403 / empty | App chưa scope Task/IM/Bitable; kiểm tra Lark Developer Console |
| Task list toàn tenant | **Không hỗ trợ** — dùng tasklist → tasks |
| Cần ghi deal/pipeline | Chuyển sang **awing-base** |

## Tài nguyên

- [tools.md](references/tools.md) — tham số từng tool
- [recipes.md](references/recipes.md) — task / chat / bitable
- [vs-awing-base.md](references/vs-awing-base.md) — chọn server