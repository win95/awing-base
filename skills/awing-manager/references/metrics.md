# Metrics — định nghĩa và cách đo

Catalog: `sales-crm-full` · Base: env `AWING_BASE_TOKEN` (xác nhận qua `base_inventory`) · Múi giờ: `Asia/Saigon`.
Mọi phép đo phải ghi **as-of** (thời điểm chạy) và **độ phủ** (bao nhiêu record thực sự đọc được).

## 1. Chỉ số kỷ luật hoạt động

### Activity compliance (tuần)
- **Tử số:** số nhân viên có ≥ 3 activity trong 7 ngày gần nhất.
- **Mẫu số:** số nhân viên sale đang làm việc (có `Nhân viên`).
- **Nguồn:** `activity.Người phụ trách`, `activity.Bắt đầu`; `staff.Họ tên`, `staff.Nhân viên`, `staff.Tình trạng`.
- **Ngưỡng:** tốt ≥ 80%, cảnh báo 50–79%, xấu < 50%.

### Overdue activity
- **Định nghĩa:** `Kết thúc` < now **và** `Trạng thái` ≠ `Completed`.
- **Công thức:** overdue / số activity đang mở (`Trạng thái` = `Not Started` hoặc `In Progress`).
- **Ngưỡng:** tốt < 5%, cảnh báo 5–15%, xấu > 15%.

### Next-action coverage
- **Định nghĩa:** deal đang mở (Stage ∉ `WON`, `CLOSED`) có ít nhất 1 activity tương lai (`Bắt đầu` > now, `Trạng thái` ≠ `Completed`) gắn qua `activity.Deal`.
- **Công thức:** deal có next action / deal mở.
- **Ngưỡng:** tốt ≥ 80%, cảnh báo 50–79%, xấu < 50%.

### Activity per deal
- Số activity 14 ngày / số deal mở theo từng PIC.
- Dùng để phát hiện PIC ôm deal nhưng không chăm, hoặc chăm quá mức một deal.

## 2. Chỉ số pipeline

### Pipeline value by stage
- **Nguồn:** `deal_management.Stage`, `deal_management.Deal Value (VND)`.
- **Công thức:** tổng value theo từng Stage; đếm số deal.
- **Lưu ý:** value có thể trống → báo riêng "chưa định giá".

### Stale deal
- **Định nghĩa:** `Modified Date` cũ hơn 14 ngày **và** `Stage` ∉ `WON`, `CLOSED`.
- **Công thức:** stale / deal mở.
- **Ngưỡng:** tốt < 10%, cảnh báo 10–25%, xấu > 25%.
- `Modified Date` là field hệ thống, chỉ đọc.

### Stage aging
- Thời gian ở Stage hiện tại ước tính từ `Modified Date`.
- Cờ đỏ: `MEETING` hoặc `CONSULTING` > 21 ngày.

### Win rate
- **Theo số:** deal `WON` / (deal `WON` + `CLOSED`).
- **Theo giá trị:** tổng value `WON` / tổng value (`WON` + `CLOSED`).
- Chỉ tính trên deal đã kết thúc; nêu rõ kỳ.

### Pipeline coverage
- **Công thức:** tổng `Opportunity Sale Value (self estimated)` / tổng `Plan (VNĐ)` cùng kỳ.
- **Ngưỡng:** tốt ≥ 1.5×, cảnh báo 1.2–1.5×, xấu < 1.2×.

## 3. Chỉ số KPI

### KPI attainment
- **Công thức:** `Actual Sale Value (client confirmed)` / `Plan (VNĐ)` cùng `Year`/`Quarter`/`PIC`.
- Nếu plan trống → "chưa có kế hoạch", không chia cho 0.
- **Ngưỡng:** tốt ≥ 90%, cảnh báo 70–89%, xấu < 70%.

### Forecast accuracy
- **Công thức:** `Actual Sale Value` / `Opportunity Sale Value` (cùng kỳ).
- > 100%: opportunity thấp hơn thực tế (định giá thận trọng).
- < 50%: opportunity lạc quan quá mức.

## 4. Chất lượng dữ liệu

| Kiểm tra | Điều kiện lỗi | Bảng |
|---|---|---|
| Client thiếu loại hình | `Client Type` rỗng | `client` |
| Client thiếu AM | `AM phụ trách` rỗng | `client` |
| Client không có contact | `Contact` rỗng | `client` |
| Brand thiếu chủ quản | `Client chủ quản` rỗng | `brand` |
| Brand thiếu ngành | `Ngành hàng` rỗng | `brand` |
| Contact thiếu kênh liên hệ | `Email` và `Số điện thoại` đều rỗng | `contact` |
| Contact không gắn client | `Client` rỗng | `contact` |
| Deal thiếu PIC | `PIC (Person)` rỗng | `deal_management` |
| Deal thiếu client/brand | `Client Name`/`Brand Name` rỗng | `deal_management` |
| Deal thiếu giá trị | `Deal Value (VND)` rỗng | `deal_management` |
| Activity không có người | `Người phụ trách` rỗng | `activity` |

**Data completeness** = số record đạt tất cả field bắt buộc / tổng record.
Ngưỡng: tốt ≥ 90%, cảnh báo 70–89%, xấu < 70%.

> Tại thời điểm 2026-12-11, cả 5 client hiện có đều để trống `Client Type`. Đừng dùng `Client Type` làm chiều phân tích chính cho đến khi dữ liệu được bổ sung; hãy báo đây là lỗ hổng dữ liệu.

## 5. Cân tải

- **Deals per PIC:** đếm deal mở theo `PIC (Person)`.
- **Activities per PIC:** đếm activity 7 ngày theo `Người phụ trách`.
- **Clients per AM:** đếm client theo `AM phụ trách`.
- So với median nhóm; cờ > 1.5× (quá tải) hoặc < 0.5× (thiếu việc).

## 6. Cách chạy

### Bootstrap

```js
const P = (x) => JSON.parse(x.result);
const inv = P(await tools["awing-base"].base_inventory({ catalog_alias: "sales-crm-full" }));
// inv.data.write_policy phải là "table_allowlist"
```

### Tổng hợp pipeline theo Stage

```js
const dsl = JSON.stringify({
  datasource: { type: "table", table: { tableId: "<deal_management.table_id từ base_inventory>" } },
  dimensions: [{ field_name: "Stage", alias: "stage" }],
  measures: [
    { field_name: "Deal Name", aggregation: "count_all", alias: "deals" },
    { field_name: "Deal Value (VND)", aggregation: "sum", alias: "value_vnd" },
  ],
  shaper: { format: "flat" },
});
const r = P(await tools["awing-base"].base_analytics({
  mode: "data_query", dsl_json: dsl, catalog_alias: "sales-crm-full",
}));
// r.data.data.main_data
```

### Tổng plan theo quý

```js
const dsl = JSON.stringify({
  datasource: { type: "table", table: { tableId: "sale_pipeline_plan" } },
  dimensions: [
    { field_name: "Year", alias: "year" },
    { field_name: "Quarter", alias: "quarter" },
  ],
  measures: [{ field_name: "Plan (VNĐ)", aggregation: "sum", alias: "plan_vnd" }],
  shaper: { format: "flat" },
});
```

### Tổng opportunity/actual theo quý

```js
const dsl = JSON.stringify({
  datasource: { type: "table", table: { tableId: "sale_pipeline_opp_actual" } },
  dimensions: [
    { field_name: "Year of Sale", alias: "year" },
    { field_name: "Month of Sale", alias: "month" },
  ],
  measures: [
    { field_name: "Opportunity Sale Value (self estimated)", aggregation: "sum", alias: "opp_vnd" },
    { field_name: "Actual Sale Value (client confirmed)", aggregation: "sum", alias: "actual_vnd" },
  ],
  shaper: { format: "flat" },
});
```

### Lọc activity quá hạn (record list)

`filter_json` là **chuỗi** JSON, condition dạng tuple:

```js
const f = JSON.stringify({
  logic: "and",
  conditions: [
    ["Trạng thái", "intersects", ["Not Started", "In Progress"]],
    ["Kết thúc", "<", "ExactDate(2026-12-11 23:59:59)"],
  ],
});
const r = P(await tools["awing-base"].base_record_read({
  table: "activity", mode: "list", limit: 200, filter_json: f,
  catalog_alias: "sales-crm-full",
}));
```

### Lọc deal ù (record list)

```js
const f = JSON.stringify({
  logic: "and",
  conditions: [
    ["Stage", "disjoint", ["WON", "CLOSED"]],
    ["Modified Date", "<", "ExactDate(2026-11-27 00:00:00)"],
  ],
});
```

### Lấy toàn bộ để tính agent-side

Khi cần join nhiều bảng (activity ↔ deal ↔ staff) hoặc tính median, đọc tối đa 200 record/lần rồi xử lý trong Code Mode. Kiểm tra `has_more`/`count`; không giả định đã đủ dữ liệu.

## 7. Bẫy dữ liệu thường gặp

- **Deal cũ từ Jira:** có `PIC (Person)` nhưng `PIC → Mã NV` rỗng. Join theo `ou_...`, đừng join theo `Mã NV`.
- **Deal thiếu value diện rộng:** `Deal Value (VND)` có thể null ở deal migrate. Không kết luận hiệu suất theo giá trị nếu tỷ lệ thiếu > 20%; báo là lỗ hổng dữ liệu.
- **Field liên kết null nhưng có text tương ứng:** ví dụ `contact.Client` null nhưng `contact.Khách hàng` có tên. Dùng text để đối chiếu thủ công, không tự gán link hàng loạt.
- **`Stage` vs `Status`:** `Stage` là pipeline stage; `Status` là trạng thái CRM/Jira. Không trộn hai field khi tính win rate.
- **Activity thiếu `Kết thúc`:** không tính được overdue. Đưa vào danh sách lỗi dữ liệu thay vì coi là đúng hạn.
- **`Client Type` rỗng toàn bộ (2026-12-11):** không dùng làm chiều phân tích chính.
- **PIC ngoài danh sách staff:** `PIC (Person)` có thể chứa người đã nghỉ/không còn trong `staff`. Báo riêng nhóm này, không gộp vào năng suất nhân viên hiện tại.
- **`Modified Date`:** field hệ thống, chỉ đọc; dùng để tính deal ù.

## 8. Lưu ý kỹ thuật

- `dsl_json` và `filter_json` phải là **chuỗi JSON**, không phải object.
- `field_name` phân biệt hoa/thường, khớp chính xác tên field.
- Aggregation hỗ trợ: `sum`, `avg`, `min`, `max`, `count`, `count_all`, `distinct_count`.
- `base_record_read` giới hạn `limit` 1–200.
- Datetime đọc về có thể ở ISO; khi ghi dùng `YYYY-MM-DD HH:mm`.
- Select ghi dạng mảng: `["Meeting"]`.
- User/link ghi dạng `[{"id":"ou_..."}]` / `[{"id":"rec_..."}]`.
- Không tính chỉ số từ mẫu chưa đầy đủ; nếu `count` = 200 và `has_more` = true, phải đọc tiếp.
