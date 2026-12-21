# `mcp-tools-bot` — tools (official lark-mcp)

Server: **streamable HTTP** `POST /mcp` · token mode: **tenant_access_token** · naming: **snake** (`-c snake`).

Luôn gọi đúng tên dưới đây (khớp `tools/list`).

---

## Task

### `task_v2_tasklist_list`

Liệt kê tasklist mà app tenant được phép xem.

- **Output:** mảng tasklist (thường có `guid`, tên hiển thị).
- **Tiếp theo:** chọn `guid` → `task_v2_tasklist_tasks`.

### `task_v2_tasklist_tasks`

Task thuộc **một** tasklist.

| Tham số (typical) | Bắt buộc | Ghi chú |
|-------------------|----------|---------|
| `tasklist_guid` / path tương đương | có | Từ `task_v2_tasklist_list` |

- Phân trang: theo schema MCP (cursor/page token nếu có trong response).
- **Không** thay cho `task.v2.task.list` global (tool đó không có trên server tenant).

### `task_v2_task_get`

Chi tiết một task.

| Tham số | Bắt buộc |
|---------|----------|
| `task_guid` (hoặc id theo schema) | có |

---

## IM (nhóm & tin nhắn)

### `im_v1_chat_get`

Thông tin nhóm chat (tên, mô tả, …) theo `chat_id`.

| Tham số | Bắt buộc |
|---------|----------|
| `chat_id` | có (`oc_...`) |

### `im_v1_message_list`

Lịch sử tin trong chat (đọc).

| Tham số | Ghi chú |
|---------|---------|
| `container_id` / `chat_id` | ID chat |
| `start_time` / `end_time` | Lọc thời gian (nếu hỗ trợ) |
| page size / cursor | Lặp đến hết nếu cần |

**Lưu ý:** Chỉ đọc; không gửi tin qua MCP này.

---

## Bitable (đọc API thô)

### `bitable_v1_appTable_list`

Danh sách bảng trong Base.

| Tham số | Bắt buộc |
|---------|----------|
| `app_token` | `base_token` của Base |

### `bitable_v1_appTableRecord_search`

Tìm record theo filter Open API bitable.

| Tham số | Ghi chú |
|---------|---------|
| `app_token` | Base |
| `table_id` | `tbl...` |
| `filter` / `field_names` | Theo schema tool (JSON) |

CRM Awing đã có catalog + `base_record_read` trên **awing-base** — ưu tiên awing-base khi làm sale; dùng tool này khi cần API bitable trực tiếp hoặc Base không nằm trong catalog CRM.

---

## Health

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3003/mcp
# 405 = server up (GET không được phép trên /mcp)

docker logs mcp_tools_bot
```