# Interventions — playbook can thiệp

Mọi can thiệp gồm 5 bước: **bằng chứng → đề xuất → dry-run → xác nhận → xác minh**.
Không có ngoại lệ, kể cả khi người dùng nói "làm luôn" — vẫn phải hiển thị preview thay đổi.

## Ma trận quyết định

| Tín hiệu | Ngưỡng | Hành động | Owner | Thước đo |
|---|---|---|---|---|
| 0 activity | 3 ngày làm việc | Tạo follow-up + nhắc | Sales | Có ≥1 activity trong 24h |
| Activity quá hạn | > 2 ngày | Dời lịch hoặc đóng kèm kết quả | Sales | 0 overdue sau 48h |
| Deal ù | > 14 ngày | Yêu cầu next action | Sales | Có activity tương lai |
| Deal kẹt bước | > 21 ngày | Meeting quyết định | Manager + Sales | Chốt bước tiếp theo |
| KPI < 70% | tháng/quý | Action plan 30 ngày | Manager | KPI ≥ 70% kỳ sau |
| Data thiếu | > 10% | Danh sách bổ sung + owner | Sales/Admin | ≥ 90% đầy đủ |
| Coverage < 1.2× | quý | Kế hoạch tạo cơ hội | Manager | ≥ 1.2× |

---

## 1. Tạo activity follow-up cho một nhân viên

```js
const P = (x) => JSON.parse(x.result);

// 1) tìm ou của staff
const s = P(await tools["awing-base"].base_record_read({
  table: "staff", mode: "search", keyword: "Nguyễn Văn Hoàn",
  catalog_alias: "sales-crm-full",
}));
const staffRec = s.data.records[0];
const ou = staffRec.fields["Nhân viên"][0].id;

// 2) fields
const fields = {
  "Tiêu đề": "Follow-up: chốt next step Q1",
  "Loại": ["Call"],
  "Trạng thái": ["Not Started"],
  "Mức độ ưu tiên": ["Highest"],
  "Bắt đầu": "2026-12-15 09:00",
  "Kết thúc": "2026-12-15 09:30",
  "Mô tả": "Mục tiêu: xác nhận ngân sách và mốc go-live",
  "Người phụ trách": [{ id: ou }],
  "Deal": [{ id: "rec..." }],       // bỏ nếu không gắn deal
  "Contact": [{ id: "rec..." }],    // bỏ nếu không gắn contact
};

// 3) dry-run
P(await tools["awing-base"].base_record_mutate({
  table: "activity", fields_json: JSON.stringify(fields),
  catalog_alias: "sales-crm-full", dry_run: true,
}));

// 4) sau xác nhận
P(await tools["awing-base"].base_record_mutate({
  table: "activity", fields_json: JSON.stringify(fields),
  catalog_alias: "sales-crm-full", dry_run: false,
}));
```

## 2. Tạo việc cho cả nhóm (chỉ sau khi duyệt danh sách)

```js
const plan = [
  { name: "Nguyễn Văn Hoàn", title: "Review pipeline tuần", start: "2026-12-15 09:00" },
  { name: "Trần Phương Thảo", title: "Follow-up top 3 deal", start: "2026-12-15 10:00" },
];

// Resolve tất cả ou trước
const staff = P(await tools["awing-base"].base_record_read({
  table: "staff", mode: "list", limit: 200, catalog_alias: "sales-crm-full",
}));
const ouByName = Object.fromEntries(
  staff.data.records.map(r => [r.fields["Họ tên"], r.fields["Nhân viên"]?.[0]?.id]).filter(([, v]) => v)
);

// Dry-run từng việc, tổng hợp preview
for (const p of plan) {
  const fields = {
    "Tiêu đề": p.title, "Loại": ["Task"], "Trạng thái": ["Not Started"],
    "Mức độ ưu tiên": ["Highest"], "Bắt đầu": p.start, "Kết thúc": p.start,
    "Người phụ trách": [{ id: ouByName[p.name] }],
  };
  // in preview
}
// Chỉ ghi sau khi người dùng duyệt toàn bộ
```

Quy tắc: nếu một nhân viên không resolve được `ou`, **dừng** và báo; không ghi phần còn lại rồi bỏ quên.

## 3. Dời activity quá hạn

```js
const fields = {
  "Bắt đầu": "2026-12-16 09:00",
  "Kết thúc": "2026-12-16 09:30",
  "Mô tả": "Dời từ 12/12 do khách bận; đã xác nhận qua Zalo",
};
P(await tools["awing-base"].base_record_mutate({
  table: "activity", record_id: "rec...", fields_json: JSON.stringify(fields),
  catalog_alias: "sales-crm-full", dry_run: true,
}));
```

Không dời quá 2 lần cho cùng một activity; lần thứ 3 phải có quyết định của quản lý.

## 4. Đóng activity kèm kết quả

```js
const fields = {
  "Trạng thái": ["Completed"],
  "Mô tả": "Đã gọi 15'. Khách xác nhận ngân sách 800tr, cần proposal trước 20/12.",
};
```

Không đánh `Completed` nếu không có kết quả ghi lại.

## 5. Cập nhật Stage/Status của deal

Chỉ khi:
- có bằng chứng bước tiến (biên bản, email, xác nhận của khách);
- người dùng đã xác nhận;
- field nằm trong `role="writable"`.

```js
const fields = {
  "Stage": ["OPPORTUNITY"],
  "Status": ["4. (CRM) Opportunity"],
};
```

Không sửa `Created`, `Modified Date`, `Mã dòng`, `PIC → ...`, `Rủi ro` — đây là field hệ thống/Jira.

## 6. Đổi PIC deal

```js
const fields = { "PIC (Person)": [{ id: "ou_..." }] };
```

Trước khi đổi:
1. Kiểm tra activity đang mở của PIC cũ.
2. Thông báo và bàn giao context (top deal, next action).
3. Không xoá activity cũ; tạo activity bàn giao nếu cần.

## 7. Bổ sung dữ liệu thiếu

Ví dụ thêm contact cho client:

```js
const fields = {
  "Họ tên": "Nguyễn Thị Mai",
  "Email": "mai@client.vn",
  "Số điện thoại": "0901234567",
  "Chức vụ": "Marketing Manager",
  "Client": [{ id: "rec..." }],
};
```

Ví dụ điền `Client Type` (kiểm tra option trước):

```js
const schema = P(await tools["awing-base"].base_schema({
  table: "client", catalog_alias: "sales-crm-full", sync_from_api: true,
}));
// kiểm tra options của "Client Type" trước khi ghi
```

Không tự tạo option select mới. Nếu option chưa có, báo người dùng.

## 8. Ghi log can thiệp

Sau mỗi lần ghi, tổng hợp:

```text
| Thời điểm | Bảng | Record | Hành động | Trước | Sau | Người duyệt |
```

Không có chức năng rollback tự động. Nếu cần hoàn tác, cập nhật lại giá trị cũ (không xoá record).

---

## Checklist can thiệp

- [ ] Có bằng chứng (tên bản ghi cho user; record_id/số liệu nội bộ).
- [ ] Đã nêu tác động kỳ vọng và rủi ro.
- [ ] Đã `base_schema` và chỉ dùng field writable.
- [ ] Đã `dry_run=true` và hiển thị đúng field thay đổi.
- [ ] Người dùng xác nhận rõ (không suy diễn từ im lặng).
- [ ] Đã ghi thật và đọc lại record.
- [ ] Đã log và nêu bước theo dõi.
- [ ] Không xoá record, không sửa field hệ thống.

## Mẫu thông báo kết quả

```text
Đã tạo 3 activity follow-up:
- Nguyễn Văn Hoàn — "Review pipeline tuần" — 15/12 09:00 (rec...)
- Trần Phương Thảo — "Follow-up top 3 deal" — 15/12 10:00 (rec...)
- Ngô Đặng Bảo Ngọc — "Cập nhật contact" — 15/12 14:00 (rec...)

Theo dõi: kiểm tra hoàn thành trước 17/12. Ai chưa cập nhật → nhắc L1.
```
