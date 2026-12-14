# Recipes — Awing Sales CRM

Các ví dụ dưới đây viết theo Code Mode (`execute` + `tools["awing-base"]`). Với client MCP khác, dùng đúng tên tool + tham số tương ứng.

Quy ước: luôn truyền `catalog_alias: "sales-crm-full"` cho công việc thật.

---

## 0. Khảo sát đầu phiên

```js
const inv = JSON.parse((await tools["awing-base"].base_inventory({ catalog_alias: "sales-crm-full" })).result);
const full = inv.data.write_policy === "table_allowlist";
return { alias: inv.data.alias, policy: inv.data.write_policy, tables: inv.data.table_count, full };
```

Nếu `write_policy` là `null` hoặc `tables` thiếu bảng cần dùng → đang ở catalog CBC; tiếp tục truyền `catalog_alias="sales-crm-full"`.

---

## 1. Tìm khách hàng và xem 360°

```js
const s = JSON.parse((await tools["awing-base"].base_record_read({
  table: "client", mode: "search", keyword: "XYZ",
  catalog_alias: "sales-crm-full", limit: 10,
})).result);

// Lấy record đầu tiên rồi xem quan hệ
const id = s.data?.records?.[0]?.record_id;
const rel = id ? JSON.parse((await tools["awing-base"].base_record_relations({
  table: "client", record_id: id, mode: "cbc", catalog_alias: "sales-crm-full",
})).result) : null;
return { search: s.data, relations: rel?.data };
```

Tìm theo nhiều điều kiện:

```js
const f = JSON.stringify({ logic: "and", conditions: [
  ["Client Type", "intersects", ["Doanh nghiệp"]],
  ["Tên pháp nhân", "intersects", "ABC"],
]});
const r = JSON.parse((await tools["awing-base"].base_record_read({
  table: "client", mode: "list", filter_json: f, limit: 50, catalog_alias: "sales-crm-full",
})).result);
```

---

## 2. Tạo contact cho khách hàng

```js
const fields = {
  "Họ tên": "Nguyễn Thị Mai",
  "Email": "mai.nguyen@client.vn",
  "Số điện thoại": "0901234567",
  "Chức vụ": "Marketing Manager",
  "Client": [{ "id": "reczz28jN0mMCwgs" }],
};
// 1) dry-run
await tools["awing-base"].base_record_mutate({
  table: "contact", fields_json: JSON.stringify(fields),
  catalog_alias: "sales-crm-full", dry_run: true,
});
// 2) sau khi người dùng xác nhận
await tools["awing-base"].base_record_mutate({
  table: "contact", fields_json: JSON.stringify(fields),
  catalog_alias: "sales-crm-full", dry_run: false,
});
```

---

## 3. Tạo brand gắn client + ngành hàng

```js
const fields = {
  "name": "Nhãn hàng Mới",
  "category": ["FMCG"],
  "Client chủ quản": [{ "id": "reczz28jN0mMCwgs" }],
  "Ngành hàng": [{ "id": "rec..." }],          // lấy từ brand_category
  "Người liên hệ": [{ "id": "rec..." }],        // contact
};
```

Trước khi ghi, kiểm tra option `category` hiện có:

```js
const schema = JSON.parse((await tools["awing-base"].base_schema({
  table: "brand", catalog_alias: "sales-crm-full", sync_from_api: true,
})).result);
const cat = schema.data.fields.find(f => f.name === "category");
```

Nếu option chưa tồn tại, **không tự tạo option** — báo người dùng hoặc dùng giá trị hợp lệ.

---

## 4. Tạo lịch hẹn (Activity)

```js
const fields = {
  "Tiêu đề": "Meeting kickoff chiến dịch Q1",
  "Loại": ["Meeting"],
  "Trạng thái": ["Not Started"],
  "Mức độ ưu tiên": ["Normal"],
  "Bắt đầu": "2026-12-15 09:00",
  "Kết thúc": "2026-12-15 10:00",
  "Mô tả": "Trao đổi brief, timeline và KPI",
  "Người phụ trách": [{ "id": "ou_d027df20039d80a30bc8812494cfb174" }], // staff
  "Contact": [{ "id": "rec..." }],
  "Deal": [{ "id": "rec..." }],
};
```

Tìm `ou_...` của nhân viên:

```js
const staff = JSON.parse((await tools["awing-base"].base_record_read({
  table: "staff", mode: "search", keyword: "Nguyễn Văn Hoàn",
  catalog_alias: "sales-crm-full",
})).result);
const rec = staff.data?.records?.[0];
const ou = rec?.fields?.["Nhân viên"]?.[0]?.id;
```

> Nhắc trước: `Bắt đầu`/`Kết thúc` dùng giờ local, không kèm timezone.

---

## 5. Cập nhật trạng thái hoạt động

```js
await tools["awing-base"].base_record_mutate({
  table: "activity",
  record_id: "reczz28jN18g6BEa",
  fields_json: JSON.stringify({ "Trạng thái": ["Completed"] }),
  catalog_alias: "sales-crm-full",
  dry_run: true,
});
```

---

## 6. Tạo deal mới

```js
const fields = {
  "Deal Name": "ABC — Campaign Tết 2027",
  "Summary Desc": "Media + KOL",
  "Client Name": [{ "id": "reczz28jN0mMCwgs" }],
  "Brand Name": [{ "id": "rec..." }],
  "Contact": [{ "id": "rec..." }],
  "Status": ["1. (CRM) CONTACT"],
  "Stage": ["CONTACT QUALIFIED"],
  "Priority": ["Medium"],
  "Deal Department": ["GBP"],
};
```

> `deal_management` có nhiều field đồng bộ từ Jira. Chỉ ghi field người dùng yêu cầu; không sửa `Created`, `Modified Date`, `Mã dòng`, `PIC → ...`, `Rủi ro`.

---

## 7. Báo cáo pipeline theo quý

Đếm số deal theo `Status`:

```js
const dsl = JSON.stringify({
  datasource: { type: "table", table: { tableId: "<table_id từ base_inventory.tables.deal_management>" } },
  dimensions: [{ field_name: "Status", alias: "status" }],
  measures: [{ field_name: "Deal Name", aggregation: "count_all", alias: "n" }],
  filters: { type: 1, conjunction: "and", conditions: [
    { field_name: "Status", operator: "isNotEmpty", value: [] },
  ]},
  sort: [{ field_name: "n", order: "desc" }],
  shaper: { format: "flat" },
});
const r = JSON.parse((await tools["awing-base"].base_analytics({
  mode: "data_query", dsl_json: dsl, catalog_alias: "sales-crm-full",
})).result);
```

Tổng Plan theo quý (`sale_pipeline_plan`, `tbl2Rpt8Pyfr0aWm`):

```js
const dsl = JSON.stringify({
  datasource: { type: "table", table: { tableId: "tbl2Rpt8Pyfr0aWm" } },
  dimensions: [{ field_name: "Year", alias: "year" }, { field_name: "Quarter", alias: "quarter" }],
  measures: [{ field_name: "Plan (VNĐ)", aggregation: "sum", alias: "plan_vnd" }],
  shaper: { format: "flat" },
});
```

Tổng Opportunity/Actual (`sale_pipeline_opp_actual`, `tblUCoFPYaLyr8wP`): thay `datasource.table.tableId` và measure `Opportunity Sale Value (self estimated)` / `Actual Sale Value (client confirmed)`.

---

## 8. Tra KPI nhân viên

1. Tìm `Mã NV` trong `staff` hoặc `key_performance_index`.
2. Đọc KPI:

```js
const f = JSON.stringify({ logic: "and", conditions: [["Họ tên", "intersects", "Nguyễn Văn Hoàn"]] });
const r = JSON.parse((await tools["awing-base"].base_record_read({
  table: "key_performance_index", mode: "list",
  filter_json: f, limit: 5, catalog_alias: "sales-crm-full",
})).result);
```

Các field KPI thường dùng: `Năm`, `KH Q1..Q4`, `KH H1/H2`, `KH KPI cá nhân/Năm`, `TH Q1..Q4 (file)`, `A Pipeline Q1..Q4`, `% Qx (Pipeline)`.

---

## 9. Xoá an toàn

```js
const table = "activity";
const id = "reczz28jN18g6BEa";

// 1) hiển thị record cho người dùng
const cur = JSON.parse((await tools["awing-base"].base_record_read({
  table, mode: "get", record_id: id, catalog_alias: "sales-crm-full",
})).result);

// 2) kiểm tra chốt an toàn (phải fail)
await tools["awing-base"].base_record_delete({
  table, record_ids_json: JSON.stringify([id]), confirm: false,
  catalog_alias: "sales-crm-full",
});

// 3) chỉ sau khi người dùng xác nhận
await tools["awing-base"].base_record_delete({
  table, record_ids_json: JSON.stringify([id]), confirm: true,
  catalog_alias: "sales-crm-full",
});
```

---

## 10. Kiểm tra sức khoẻ MCP

```js
// Liệt kê tool/resource thực tế server đang phục vụ
const r = await tools.opencode.list_mcp_resources({ server: "awing-base" });
const skill = await tools.opencode.read_mcp_resource({
  server: "awing-base", uri: "awing-base://skill",
});
return { resources: r.resources.map(x => x.uri), skillLength: skill.contents[0].text.length };
```

Nếu `awing-base://skill` không đọc được, server đang chạy bản cũ → cần restart (xem `tools.md`).
