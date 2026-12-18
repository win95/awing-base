# Tool reference — MCP `awing-base`

Kết nối: `http://127.0.0.1:8008/mcp` (bind `0.0.0.0`, port `AWING_MCP_PORT`). Từ container: `http://host.docker.internal:8008/mcp`. Danh tính: user (`lark-cli auth login`).

**Env (đổi Base):** `AWING_BASE_TOKEN`, `AWING_BASE_URL`, `AWING_BASE_CATALOG`, `AWING_REPO` — xem `config/awing-base.env.example`.

Mọi tool trả về **chuỗi JSON** dạng `{"ok": true, "data": ...}` hoặc `{"ok": false, "error": "..."}`. Khi gọi qua Code Mode, parse `result` bằng `JSON.parse`.

## Bootstrap & tài nguyên

| Resource | Nội dung |
|---|---|
| `awing-base://skill` | Toàn bộ `SKILL.md` (playbook) |
| `awing-base://skill/{name}` | `tables`, `tools`, `recipes` (có/không `.md`) |
| `awing-base://catalog/{alias}` | Catalog JSON (`sales-crm-full`, `sales-crm-cbc`) |
| `awing-base://inventory/sales-crm` | Inventory snapshot (số bảng theo file; có thể ≠ Base live) |
| `awing-base://manager` | Playbook Sales Manager |
| `awing-base://manager/{name}` | `metrics`, `reports`, `interventions` |

Nếu client không hỗ trợ resource, dùng `base_skill` hoặc `base_manager_skill`.

---

## `base_skill` / `base_manager_skill`

Đọc playbook trong MCP server (`awing-base` / `awing-manager`).

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `name` | string | `""` | `""` = SKILL.md; `tables` / `tools` / `recipes` = file tham khảo |

```json
{"name": "tables"}
```

Trả về: `data.name`, `data.content` (markdown).

`base_manager_skill`: `name` = `""` | `metrics` | `reports` | `interventions`.

---

## `base_inventory`

Snapshot catalog + inventory. **Gọi đầu tiên mỗi phiên.**

| Tham số | Kiểu | Mô tả |
|---|---|---|
| `catalog_alias` | string? | `sales-crm-full` / `sales-crm-cbc` |
| `base_token` | string? | override token |
| `base_url` | string? | parse token từ URL Base |

Trả về `data`: `alias`, `name`, `base_url`, `write_policy`, `table_count`, `clusters`, `phase1_managed`, `tables`.

Cách nhận biết catalog:
- `write_policy="table_allowlist"` + `phase1_managed` 9 bảng → `sales-crm-full`.
- `write_policy=null` + `phase1_managed` 3 bảng → `sales-crm-cbc` (chỉ đọc).

---

## `base_cbc_guide`

Định hướng Client–Brand–Contact: bảng, field search, writable count, link map.

| Tham số | Kiểu |
|---|---|
| `catalog_alias` / `base_token` / `base_url` | optional |

Trả về `data`: `phase`, `tools_priority`, `tables` (mỗi bảng: `table_id`, `purpose`, `search_fields`, `writable_count`), `link_map`.

---

## `base_schema`

Field, type, role, link target của một bảng. **Bắt buộc trước khi ghi.**

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `table` | string | — | key (`activity`) hoặc tên hiển thị (`Staff (mới)`) |
| `catalog_alias` | string? | catalog mặc định | nên truyền `sales-crm-full` |
| `sync_from_api` | bool | `true` | lấy schema live từ Lark |

Trả về `data`: `table_key`, `display_name`, `table_id`, `cluster`, `purpose`, `search_fields`, `write_policy`, `writable_count`, `fields[]` (`name`, `role`, `type`, `link_table_id`, `link_table_key`), `synced_from_api`.

`role`: `writable` | `read_only` | `computed` | `link`.
Chỉ ghi field `writable`; `link` chỉ dùng để nối record, không phải field text.

---

## `base_record_read`

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `table` | string | — | bảng |
| `mode` | `list` \| `get` \| `search` | `list` | |
| `record_id` | string? | — | bắt buộc với `get` |
| `keyword` | string? | — | bắt buộc với `search` |
| `search_field` | string? | field ưu tiên tên (Họ tên / Tên pháp nhân / Deal Name / Tiêu đề ...) | |
| `limit` | int | 10 | **1–200** |
| `filter_json` | string | `""` | tuple condition JSON |
| `view_id` | string? | — | đọc theo view |
| `catalog_alias` / `base_token` / `base_url` | optional | | |

Trả về:
- `list`/`get`/`search`: `{mode, table_key, count, records:[{record_id, fields, field_types}]}`
- **Trả lời user:** đọc nhãn từ `fields` (`Tiêu đề`, `Deal Name`, …) — không liệt kê chỉ `record_id`.
- `search` bổ sung `search_field`, `keyword`

`filter_json`:

```json
{"logic":"and","conditions":[
  ["Trạng thái","intersects",["Not Started"]],
  ["Người phụ trách","intersects",[{"id":"ou_xxx"}]],
  ["Bắt đầu",">","ExactDate(2026-12-01 00:00:00)"]
]}
```

Operator: `==`, `!=`, `>`, `>=`, `<`, `<=`, `intersects`, `disjoint`, `empty`, `non_empty`.
Ngày dùng `ExactDate(YYYY-MM-DD HH:mm:ss)`; so sánh ngày không có `>=` — dùng `>` mốc trước đó.

---

## `base_record_relations`

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `table` | string | — | bảng của record neo |
| `record_id` | string | — | `rec...` |
| `mode` | `graph` \| `cbc` \| `cluster` \| `label` | `graph` | |
| `catalog_alias` / `base_token` / `base_url` | optional | | |

- `graph`: `{mode, table_key, record_id, label, fields, link_fields, inventory_table_ids}`.
- `cbc`: chỉ `client`/`brand`/`contact` → `{mode, anchor, related, unresolved_links}`.
- `cluster`: deal hub 1 hop → `{mode, anchor, related}`.
- `label`: `{mode, table_key, record_id, label}`.

---

## `base_record_mutate`

Tạo (không `record_id`) hoặc cập nhật (có `record_id`).

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `table` | string | — | bảng |
| `fields_json` | string | — | **chuỗi** JSON object field→value |
| `record_id` | string? | — | bỏ trống = tạo mới |
| `dry_run` | bool | `false` | `true` = chỉ preview |
| `catalog_alias` / `base_token` / `base_url` | optional | | |

Trả về `data`:
- dry-run: `{dry_run:true, action:"create"|"update", fields}`
- thật: raw kết quả lark-cli.

Quy tắc:
- Chỉ field `role="writable"`; field không hợp lệ → `Fields not writable: [...]`.
- Mỗi lần tạo **1 record**. Nhiều record → gọi lặp.
- Giá trị đúng kiểu CellValue (xem `tables.md`).

---

## `base_record_delete`

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `table` | string | — | bảng |
| `record_ids_json` | string | — | **chuỗi** JSON array `["rec..."]` |
| `confirm` | bool | `false` | phải `true` mới xoá |
| `catalog_alias` / `base_token` / `base_url` | optional | | |

- `confirm=false` → `{"ok":false,"error":"record_delete requires confirm=true"}`.
- Bảng sandbox bị chặn trước khi gọi API.

---

## `base_analytics`

| Tham số | Kiểu | Mô tả |
|---|---|---|
| `mode` | `views` \| `data_query` | |
| `table` | string? | bắt buộc với `views` |
| `dsl_json` | string | bắt buộc với `data_query` (**chuỗi** JSON) |
| `catalog_alias` / `base_token` / `base_url` | optional | |

- `views`: `{mode, table_key, data:{total, views:[{id,name,type,_meta}]}}`
- `data_query`: `{mode, data:{...main_data...}}`

DSL:

```json
{
  "datasource": {"type":"table","table":{"tableId":"tbl..."}},
  "dimensions": [{"field_name":"Status","alias":"status"}],
  "measures": [{"field_name":"Deal Name","aggregation":"count_all","alias":"n"}],
  "filters": {"type":1,"conjunction":"and","conditions":[{"field_name":"Status","operator":"isNotEmpty","value":[]}]},
  "sort": [{"field_name":"n","order":"desc"}],
  "pagination": {"limit":100},
  "shaper": {"format":"flat"}
}
```

Aggregation: `sum`, `avg`, `min`, `max`, `count`, `count_all`, `distinct_count`.
`dimensions`/`measures` không được cùng rỗng. `field_name` khớp chính xác.

---

## `base_explore`

| Tham số | Kiểu | Mặc định | Mô tả |
|---|---|---|---|
| `target` | `inventory` \| `blocks` | `inventory` | |
| `refresh` | bool | `false` | `true` = gọi Lark và **ghi file** `config/bases/*` |
| `catalog_alias` / `base_token` / `base_url` | optional | | |

Chỉ dùng `refresh=true` khi người dùng yêu cầu cập nhật snapshot; mặc định đọc cache.

---

## Health check

```bash
opencode mcp list                       # ✓ awing-base connected
ss -ltnp | grep 8008                    # server đang listen
tail -50 /tmp/opencode/awing-base.log   # log
```

Restart server (chỉ khi được yêu cầu — sẽ làm rớt session hiện tại):

```bash
cd /home/ductn/Awing/Lark-awing/mcp-servers/awing-base
AWING_REPO=/home/ductn/Awing/Lark-awing AWING_BASE_CATALOG=sales-crm-full \
  nohup .venv/bin/python -m awing_base.server \
  --transport streamable-http --host 127.0.0.1 --port 8008 \
  > /tmp/opencode/awing-base.log 2>&1 &
```

Sau restart, client MCP sẽ báo `Session not found` một lần rồi tự reconnect.

## Mã lỗi → xử lý

| Error | Xử lý |
|---|---|
| `Unknown table: X` | Dùng key từ `base_inventory.tables` |
| `not_found` / 800030104 | Inventory/c `table_id` sai Base → `base_explore` refresh + đúng `AWING_BASE_TOKEN` |
| `Table ... not writable under policy None` | Truyền `catalog_alias="sales-crm-full"` |
| `Fields not writable: [...]` | Field readonly/formula hoặc sai catalog |
| `Input should be a valid string` | `dsl_json`/`filter_json` phải là chuỗi JSON |
| `limit ... between 1 and 200` | Giảm `limit` |
| `Record id must start with "rec"` | Lấy lại `record_id` hợp lệ |
| `record_delete requires confirm=true` | Đúng thiết kế; chỉ `true` sau xác nhận |
| `Session not found` | Chờ reconnect / kiểm tra `opencode mcp list` |
