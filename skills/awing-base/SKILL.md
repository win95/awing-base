---
name: awing-base
description: Làm việc với hệ thống quản lý sale Awing trên Lark Base qua MCP awing-base (18 bảng Client, Brand, Contact, Deal, Contract, Proposal, Activity, Staff, Pipeline, KPI). Dùng khi cần tra cứu/tạo/cập nhật khách hàng, brand, contact, deal, hợp đồng, lịch hẹn/hoạt động, nhân viên sale hoặc báo cáo pipeline/KPI; khi người dùng nhắc awing-base, sales CRM, Lark Base, "khách hàng", "deal", "lịch hẹn sale", "pipeline", "KPI".
references:
  - tables
  - tools
  - recipes
  - user-guide-crm
  - user-guide-dashboard
---

# Awing Sales CRM (MCP `awing-base`)

Skill này hướng dẫn agent thao tác trên Base **Sales CRM** của Awing qua MCP server `awing-base`. Server bọc `lark-cli base`; danh tính mặc định là **user** (cần `lark-cli auth login` trên máy chạy server).

## Tự đọc skill qua MCP

Agent kết nối trực tiếp MCP server (không qua skill loader của OpenCode) đọc playbook này bằng:

- resource `awing-base://skill`, hoặc tool `base_skill({})`
- tham khảo thêm `awing-base://skill/tables`, `.../tools`, `.../recipes` (hoặc `base_skill({name:"tables"})`)
- **quy trình & form Lark (chính thức):** `awing-base://skill/user-guide-crm`, dashboard: `.../user-guide-dashboard` — `base_skill({name:"user-guide-crm"})`
- **Lark Task / IM / bitable (MCP riêng `mcp_tools_bot`):** `mcp_tools_bot_skill({})` hoặc `awing-base://mcp-tools-bot/skill` — không thay thế CRM trên server này.

## Phân quyền dữ liệu (server của Agent_CRM)

Khi server bật `AWING_AUTHZ_ENFORCE=1`, mọi tool đọc/ghi dữ liệu (`crm_lookup`,
`base_record_*`, `base_analytics`, `activity_*`, `crm_report`) cần `requester` = email
người dùng hiện tại, và làm đúng theo **role của người đó trên Lark Base** (quyền nâng
cao): bảng nào xem được, dòng nào xem / sửa được, cột nào bị ẩn.

- Tool trả `{"error": "forbidden", "message": …}`: dùng nguyên câu `message`.
- Có `authz_note`: một phần dòng đã bị bỏ vì nằm ngoài phạm vi role.
- Có `hidden_fields`: role không cho xem các cột đó; không suy đoán giá trị.
- `base_analytics` có thể trả `computed_locally: true`: số được tính trên đúng các dòng
  người hỏi xem được.

## Luồng nghiệp vụ CRM (tài liệu Awing)

```text
Client → Brand → Contact → Deal Management → Sale Pipeline → KPI (tự cộng từ Actual)
```

Chi tiết view/form (CREATE DEAL INFO, CREATE SALE VALUE, DEAL BY STAGES, Trống PIC, phân quyền PIC/Leader): [user-guide-crm.md](references/user-guide-crm.md). Giải thích dashboard Opp/Actual: [user-guide-dashboard.md](references/user-guide-dashboard.md).

**Bắt buộc khi agent ghi dữ liệu:** sau tạo deal phải có **PIC (Person)**; pipeline mỗi **tháng một dòng**; KPI chỉ từ **Actual Sale Value**, không từ Opportunity; không sửa cột formula/lookup.

## Nguyên tắc vàng

1. **Khảo sát trước, ghi sau.** Luôn gọi `base_inventory` ở đầu phiên để biết catalog đang dùng, `write_policy`, và danh sách bảng. Trước khi ghi bất kỳ bảng nào, gọi `base_schema` để lấy field `role="writable"`.
2. **Cẩn thận catalog mặc định.** Server có thể chạy với `sales-crm-cbc` (chỉ 3 bảng, **không có write policy**). Khi cần bảng ngoài `client/brand/contact`, hoặc **bất kỳ thao tác ghi nào**, truyền `catalog_alias="sales-crm-full"`.
3. **Đọc → dry-run → xác nhận → ghi.** Mọi lệnh ghi phải chạy `dry_run=true` trước, trình bày field thay đổi cho người dùng, chỉ ghi thật sau khi được xác nhận (trừ khi người dùng đã yêu cầu rõ "tạo luôn").
4. **Không ghi field hệ thống.** Chỉ ghi field có `role="writable"` trong `base_schema`. Không ghi `formula`, `lookup`, `created_at`, `modified`, `auto_number`, `button`, field link read-only.
5. **Xoá là nguy hiểm.** `base_record_delete` bắt buộc `confirm=true`. Luôn đọc và hiển thị tên + `record_id` trước, gọi thử `confirm=false`, và chỉ `confirm=true` sau khi người dùng xác nhận rõ ràng.
6. **Đúng định dạng giá trị.** Select là **mảng** (`["Meeting"]`), datetime là chuỗi `"YYYY-MM-DD HH:mm"`, link/user là `[{"id": "rec..."/"ou..."}]`. Sai định dạng sẽ bị API từ chối hoặc ghi rỗng.
7. **Trả lời bằng tên, không bằng mã `rec...`.** Với người dùng cuối: luôn dùng **nhãn nghiệp vụ** (vd. `Tiêu đề`, `Deal Name`, `Tên pháp nhân`, `Họ tên`). `record_id` chỉ đưa vào ngoặc phụ hoặc mục «Tham chiếu» — **không** liệt kê danh sách việc chờ chỉ gồm mã record. Xem mục **Nhãn hiển thị** bên dưới.
8. **Kèm link mở trên Lark Base.** Kết quả tool có sẵn link: `url` (một bản ghi, hoặc vừa ghi xong), `url_template` (nhiều bản ghi: thay `{record_id}` bằng `record_id` của dòng), `table_url` (số tổng hợp). Đưa vào câu trả lời dạng `[Mở](link)` ở cuối dòng hoặc cột cuối của bảng (không bọc tên bản ghi: tên có dấu `[ ]` làm hỏng link). Không tự ghép link; tool không trả link (dry-run, bị từ chối, không có kết quả) thì bỏ qua.

## Bootstrap (làm 1 lần mỗi phiên)

```text
1) base_inventory({ catalog_alias: "sales-crm-full" })
   → alias, write_policy, table_count, phase1_managed, clusters, tables[].table_id
2) base_cbc_guide({ catalog_alias: "sales-crm-full" })   # chỉ khi làm Client/Brand/Contact
3) base_schema({ table: "<key>", catalog_alias: "sales-crm-full", sync_from_api: true })
```

**Base token trên server:** từ env `AWING_BASE_TOKEN` / `AWING_BASE_URL` (`config/awing-base.env`) — ưu tiên hơn token trong catalog JSON. Sau khi **đổi Base**, chạy `base_explore({ target: "inventory", refresh: true })` rồi restart MCP; nếu không sẽ lỗi `not_found` (table_id cũ).

Dấu hiệu cần đổi catalog: `write_policy=null`, `phase1_managed` chỉ có 3 bảng, hoặc `base_schema` trả `writable_count=0` cho bảng cần ghi → thêm `catalog_alias="sales-crm-full"`.

## Bản đồ tool (9)

| Tool | Dùng để | Ghi? |
|---|---|---|
| `base_inventory` | Snapshot bảng + `table_id` (số lượng theo Base thật), write policy | không |
| `base_cbc_guide` | Scope + quan hệ + writable count của Client/Brand/Contact | không |
| `base_schema` | Field, type, role, link_table của 1 bảng | không |
| `base_record_read` | `mode=list` (filter/view/limit), `get` (record_id), `search` (keyword) | không |
| `base_record_relations` | `graph` / `cbc` / `cluster` / `label` cho 1 record | không |
| `base_analytics` | `mode=views` liệt kê view; `mode=data_query` chạy DSL tổng hợp | không |
| `base_record_mutate` | Tạo (không `record_id`) / cập nhật (có `record_id`) | **có**, ưu tiên `dry_run` |
| `base_record_delete` | Xoá record, cần `confirm=true` | **có**, nguy hiểm |
| `base_explore` | Đọc/refresh snapshot inventory & blocks trong repo | admin (refresh ghi file) |

Tham số chi tiết + shape trả về: [tools.md](references/tools.md).

## Workflow

### Nhãn hiển thị (bắt buộc khi trả lời user)

Lấy nhãn từ `fields` trong `base_record_read` (`list`/`get`/`search`), hoặc `base_record_relations({ mode: "label" })`.

| Bảng (`table`) | Field ưu tiên gọi tên |
|---|---|
| `activity` | `Tiêu đề` |
| `deal_management` | `Deal Name` |
| `client` | `Tên pháp nhân` (hoặc `Mã khách hàng`) |
| `brand` | `name` |
| `contact` | `Họ tên` |
| `staff` | `Họ tên` |
| `contract` | `Tên HĐ` |
| `proposals` | `Tên proposal` / field tiêu đề tương ứng |

**Ví dụ đúng:** «Hoạt động *Gọi lại báo giá ABC* và Deal *Campaign Tết 2026* chưa có người phụ trách.»  
**Ví dụ sai:** «reczz28jN18g6BEa và reczz28jN1JWZZzQ chưa có PIC.»

Khi batch list: map mỗi `record_id` → nhãn trước khi viết câu trả lời; thiếu field thì `mode="get"` từng dòng hoặc `mode="label"`.

### A. Tìm và đọc dữ liệu

1. `base_record_read({ table, mode: "search", keyword })` — tìm nhanh theo field search mặc định.
2. Nếu cần lọc chính xác: `mode="list"` + `filter_json` (tuple condition) + `limit ≤ 200`.
3. `mode="get"` khi đã có `record_id`.

```json
{"table":"client","mode":"list","limit":20,
 "filter_json":"{\"logic\":\"and\",\"conditions\":[[\"Client Type\",\"intersects\",[\"Doanh nghiệp\"]]]}"}
```

> Lưu ý: `mode="search"` trả `records` đã chuẩn hoá (`record_id`, `fields`, `field_types`) giống `mode="list"`. Nếu tìm theo tên người/khách hàng mà kết quả rỗng, kiểm tra `search_field` — có thể chỉ định `search_field` đúng (vd. `"Họ tên"`, `"Tên pháp nhân"`).

### B. Tạo / cập nhật bản ghi

1. `base_schema` → chỉ giữ field `role="writable"`.
2. Map giá trị theo bảng định dạng bên dưới.
3. `base_record_mutate({ table, fields_json, dry_run: true })` → trình bày preview.
4. Người dùng đồng ý → gọi lại `dry_run: false`.
5. Đọc lại record để xác minh.

### C. Lịch hẹn / hoạt động sale (bảng `activity`)

**Dùng skill riêng `base_skill({name:"activity"})` và 4 tool chuyên dụng**
`crm_lookup`, `activity_list` (kể cả `mode:"free_slots"`), `activity_upsert` (kể cả `items`); báo cáo deal bị bỏ quên / tổng hợp phòng: `crm_report` (skill awing-manager). Các tool này kiểm
tra quyền (bản thân / Leader cùng phòng), trùng giờ, suy ra Client từ Deal/Contact và trả
tên thay vì mã. Bảng Activity chỉ có link **Deal** và **Contact** (không có link Client).
Phần dưới chỉ để tham khảo định dạng khi bắt buộc dùng `base_record_mutate`:

```json
{
  "Tiêu đề": "Meeting kickoff chiến dịch Q1",
  "Loại": ["Meeting"],
  "Trạng thái": ["Not Started"],
  "Mức độ ưu tiên": ["Normal"],
  "Bắt đầu": "2026-12-15 09:00",
  "Kết thúc": "2026-12-15 10:00",
  "Mô tả": "Trao đổi brief và timeline",
  "Người phụ trách": [{"id": "ou_..."}],
  "Contact": [{"id": "rec..."}],
  "Deal": [{"id": "rec..."}]
}
```

- `Loại`: `Task` / `Call` / `Meeting`.
- `Trạng thái`: `Not Started` / `In Progress` / `Completed`.
- `Mức độ ưu tiên`: `Highest` / `Normal` / `Low`.
- `Người phụ trách` là field **user** → lấy `ou_...` từ bảng `staff`, field `Nhân viên`.
- `Contact` / `Deal` là field **link** → lấy `rec_...` từ `contact` / `deal_management`.

### D. Xem quan hệ 360°

- `base_record_relations({ table:"deal_management", record_id, mode:"graph" })` → field + link của deal.
- `mode:"cluster"` cho deal hub (1 hop: client, brand, contact, contract, activity).
- `mode:"cbc"` chỉ cho `client`/`brand`/`contact`.
- `mode:"label"` lấy nhãn hiển thị nhanh của record.

### E. Báo cáo pipeline / KPI

1. Lấy `table_id` từ `base_inventory`.
2. `base_analytics({ mode:"data_query", dsl_json:"<JSON string>" })`.

Ví dụ đếm deal theo `Status`:

```json
{
  "datasource": {"type":"table","table":{"tableId":"deal_management"}},
  "dimensions": [{"field_name":"Status","alias":"status"}],
  "measures": [{"field_name":"Deal Name","aggregation":"count_all","alias":"n"}],
  "filters": {"type":1,"conjunction":"and","conditions":[{"field_name":"Status","operator":"isNotEmpty","value":[]}]},
  "sort": [{"field_name":"n","order":"desc"}],
  "shaper": {"format":"flat"}
}
```

- Aggregation: `sum`, `avg`, `min`, `max`, `count`, `count_all`, `distinct_count`.
- `dsl_json` và `filter_json` phải là **chuỗi JSON** (không phải object).
- `field_name` phải khớp **chính xác** tên field (phân biệt hoa/thường).

### F. Xoá bản ghi

1. Đọc record, hiển thị tên + `record_id` + bảng.
2. Gọi `base_record_delete({ ..., confirm: false })` → phải bị từ chối.
3. Chỉ sau khi người dùng xác nhận: `confirm: true`.
4. Không xoá bảng sandbox (`*_test`) — policy chặn.

## Định dạng CellValue khi ghi

| Loại field | Giá trị đúng | Ví dụ |
|---|---|---|
| text / phone / url | chuỗi | `"Công ty ABC"` |
| number / currency / percent | số | `125000000` |
| select (đơn) | mảng 1 phần tử | `["Meeting"]` |
| select (nhiều) | mảng nhiều phần tử | `["A","B"]` |
| datetime | `"YYYY-MM-DD HH:mm"` | `"2026-12-15 09:00"` |
| checkbox | boolean | `true` |
| user | mảng object `id` | `[{"id":"ou_xxx"}]` |
| link | mảng object `id` | `[{"id":"rec_xxx"}]` |
| null | xoá ô (nếu cho phép) | `null` |

## Field quan trọng

Gọi tool bằng **key** bảng; server tự tra mã bảng (`tbl…`) của Base đang dùng (thật hoặc sandbox). Không dùng mã bảng cố định.

| Bảng (key) | Field chính |
|---|---|
| `client` | `Tên pháp nhân`, `Mã khách hàng`, `Client Type`, `AM phụ trách`, `Brand sở hữu`, `Contact` |
| `brand` | `name`, `category`, `Ngành hàng`, `Client chủ quản`, `Người liên hệ` |
| `contact` | `Họ tên`, `Email`, `Số điện thoại`, `Chức vụ`, `Client`, `Nhãn phụ trách` |
| `deal_management` | `Deal Name`, `Client Name`, `Brand Name`, `Status`, `Stage`, `PIC (Person)` |
| `activity` | `Tiêu đề`, `Loại`, `Bắt đầu`, `Kết thúc`, `Trạng thái`, `Người phụ trách`, `Contact`, `Deal` |
| `staff` | `Họ tên`, `Nhân viên` (user), `Mã NV`, `Email`, `Team`, `Phòng` |
| `contract` | `Tên HĐ`, `Mã HĐ`, `Client`, `Deal`, `Giá trị HĐ`, `Trạng thái hợp đồng` |
| `proposals` | `Mã bản`, `Trạng thái`, `Khách (ADSBIZ)`, `Ngành` |
| `sale_pipeline_plan` | `Year`, `Quarter`, `Client`, `PIC (Person)`, `Plan (VNĐ)` |
| `sale_pipeline_opp_actual` | `Year`, `Quarter`, `Deal Name`, `Client`, `Brand`, `Opportunity Sale Value (self estimated)` |
| `key_performance_index` | `Mã NV`, `Họ tên`, `Năm`, `KH Q1..Q4`, `A Pipeline Q1..Q4` |
| `brand_category` | `Tên ngành`, `Mã ngành`, `Danh sách nhãn` |

Bản đồ đầy đủ 18 bảng, quan hệ và select options: [tables.md](references/tables.md).

## Lỗi thường gặp

| Lỗi | Nguyên nhân / cách xử lý |
|---|---|
| `Unknown table: X` | Dùng key (slug) hoặc tên hiển thị đúng; xem `base_inventory.tables` |
| `not_found` (800030104) | `table_id` inventory lệch Base mới → `base_explore` refresh inventory + kiểm tra `AWING_BASE_TOKEN` |
| `Fields not writable: [...]` | Field readonly/formula, hoặc catalog chưa có write policy → truyền `catalog_alias="sales-crm-full"` + kiểm tra `base_schema` |
| `Table ... not writable under policy None` | Đang dùng catalog CBC → đổi sang `sales-crm-full` |
| `Input should be a valid string` (dsl_json/filter_json) | Truyền **chuỗi** JSON, không truyền object |
| `limit ... between 1 and 200` | `base_record_read` giới hạn 1–200 |
| `Record id must start with "rec"` | `record_id` sai format; lấy lại từ `base_record_read` |
| `requires confirm=true` | Gọi `confirm=false` là đúng để kiểm tra; chỉ `true` sau khi người dùng xác nhận |
| `Session not found` / `Connection closed` | Server vừa restart. Chờ OpenCode reconnect hoặc chạy `opencode mcp list`; **không restart server khi đang chạy phiên** trừ khi được yêu cầu |

## Checklist trước khi ghi

- [ ] Đã `base_inventory` và biết catalog/write policy.
- [ ] Đã `base_schema` và chỉ dùng field `role="writable"`.
- [ ] Giá trị đúng định dạng (select mảng, datetime chuỗi, link/user `[{id}]`).
- [ ] Đã chạy `dry_run=true` và hiển thị preview.
- [ ] Người dùng đã xác nhận trước khi ghi thật/xoá.
- [ ] Đã đọc lại record để xác minh sau khi ghi.

## Tài nguyên tham khảo

- [user-guide-crm.md](references/user-guide-crm.md) — luồng CBC→Deal→Pipeline→KPI, form/view, PIC, quyền (từ doc Base).
- [user-guide-dashboard.md](references/user-guide-dashboard.md) — dashboard doanh số, Actual vs Opp, audit Trống PIC.
- [tables.md](references/tables.md) — bảng, ID, cluster, field map, quan hệ, select options.
- [tools.md](references/tools.md) — tham số/return của từng tool, resource, health check.
- [recipes.md](references/recipes.md) — công thức end-to-end cho các tác vụ thường gặp.
