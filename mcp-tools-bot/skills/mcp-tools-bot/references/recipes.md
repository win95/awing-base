# Recipes — `mcp-tools-bot`

Namespace client: **`mcp-tools-bot`**. Thay `tools["mcp-tools-bot"]` bằng cách gọi tool đúng với client của bạn.

## A. Liệt kê việc trong tất cả tasklist

```text
1) task_v2_tasklist_list → lấy danh sách guid + tên
2) Với mỗi tasklist (hoặc list user chọn):
     task_v2_tasklist_tasks({ tasklist_guid })
3) Gom task theo trạng thái/hạn — trả lời bằng tiêu đề task
```

Không gọi tool list task toàn tenant (không có trên server).

## B. Chi tiết một task

```text
1) Có task_guid từ bước A hoặc user cung cấp link Task
2) task_v2_task_get({ task_guid })
3) Tóm tắt: tiêu đề, hạn, người liên quan (field có trong response)
```

## C. Đọc lịch sử group chat

```text
1) User đưa chat_id (oc_...) hoặc link nhóm
2) im_v1_chat_get({ chat_id }) → xác nhận đúng nhóm (tên)
3) im_v1_message_list({ chat_id, ... }) — lặp trang nếu cần
4) Tóm tắt nội dung theo thời gian; không dump toàn bộ tin nhạy cảm trừ khi user yêu cầu
```

## D. Tìm record trên Base (bitable API)

```text
1) app_token = token Base (vd. HuPKbXQuEa7DEXsVS50jyLVYpTh)
2) bitable_v1_appTable_list({ app_token }) → table_id
3) bitable_v1_appTableRecord_search({ app_token, table_id, filter... })
```

Nếu mục tiêu là **CRM Awing** (deal, client, KPI): chuyển sang **awing-base** `base_record_read` / `base_inventory`.

## E. Chạy cùng CRM trong một phiên

```text
Client cấu hình 2 MCP:
  awing-base      → http://127.0.0.1:8008/mcp  (bind 0.0.0.0; + JWT nếu bật)
  mcp-tools-bot   → http://127.0.0.1:3003/mcp
  # từ Docker:    → http://host.docker.internal:<port>/mcp

Đọc playbook:
  awing-base: base_skill({}) hoặc mcp_tools_bot_skill khi cần Lark Task/IM
```

Host: `./scripts/start-all.sh` từ root gói `awing-base`.