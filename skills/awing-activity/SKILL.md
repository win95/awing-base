---
name: awing-activity
description: Lịch hẹn sale (bảng Activity) trên CRM Awing qua MCP awing-base (tool crm_lookup, activity_list, activity_upsert) — xem lịch, tạo/sửa lịch gắn Deal/Contact (Client suy ra), đề xuất giờ trống, ghi nhanh nhiều lịch. Dùng khi người dùng hỏi "lịch của tôi", "tuần này gặp ai", "đặt/hẹn meeting/call", "dời lịch", "đánh dấu xong", "khi nào rảnh", "gợi ý giờ gặp khách".
---

# Lịch hẹn sale (Activity)

Ba tool, trả dữ liệu gọn **có tên** (không phải mã `rec…`):

| Tool | Dùng khi | Ghi? |
|---|---|---|
| `crm_lookup` | Tìm Deal / Contact / Client / nhân viên theo tên để gắn vào lịch; `kind:"staff"` không `query` = danh sách nhân viên (lọc `dept`, `leaders_only`) | không |
| `activity_list` | `mode:"list"` (mặc định): xem lịch của mình / của người cùng phòng (Leader) theo ngày, deal, contact, trạng thái. `mode:"free_slots"`: gợi ý khung giờ trống | không |
| `activity_upsert` | Tạo hoặc sửa **một** lịch (các field), hoặc **tới 5 lịch** một lần với `items` (ghi nhanh). Mặc định `dry_run=true` | **có** |

Deal bị bỏ quên và tổng hợp phòng thuộc skill **awing-manager** (tool `crm_report`).

Không dùng `base_record_read` / `base_record_mutate` cho lịch: tool chung trả 47 cột của deal
và không kiểm tra quyền, trùng giờ hay Client.

## Quy tắc bắt buộc

1. **`requester` = email** trong dòng "Người dùng hiện tại" của hướng dẫn. Thiếu email thì
   hỏi người dùng email công ty trước khi gọi tool.
2. **Phạm vi:** người dùng chỉ xem/tạo lịch của chính mình. BU Leader được thêm lịch của
   người cùng phòng. Tool trả `error: "forbidden"` thì giải thích ngắn, không thử lách.
3. **Giờ:** luôn là giờ Việt Nam, định dạng `YYYY-MM-DD HH:mm`. Tự quy đổi "thứ 3 tuần sau",
   "chiều mai" theo ngày hôm nay. Không rõ giờ thì hỏi lại, hoặc đề xuất bằng
   `activity_list(mode:"free_slots")`.
4. **Ghi = 2 bước.** Gọi `activity_upsert` với `dry_run` mặc định (true) và trình bày
   preview. Chỉ gọi lại với `dry_run=false` khi **tin nhắn mới nhất** của người dùng xác
   nhận ("ok", "đặt đi", "đồng ý"). Không coi lịch sử cũ là xác nhận.
5. **Trùng giờ** (`conflicts` không rỗng): nêu lịch bị trùng và đề xuất giờ khác. Chỉ truyền
   `allow_conflict=true` khi người dùng nói rõ vẫn muốn đặt trùng.
6. **Không xoá lịch.** Huỷ thì đổi `status`, hoặc hướng dẫn xoá trên Lark Base.
7. **Liên kết khách hàng:** Activity chỉ link được **Deal** và **Contact**. Client được suy
   ra (Deal → Client Name, nếu không có thì Contact → Client). Người dùng chỉ nêu tên khách
   thì dùng `crm_lookup(kind="deal")` hoặc `crm_lookup(kind="contact")` với tên đó, rồi hỏi
   chọn deal hoặc người liên hệ.

## Luồng 1: Xem lịch

```text
activity_list(requester, from_date?, to_date?, owner?, deal?, contact?, status?, include_completed?)
```
- Mặc định từ hôm nay đến 7 ngày tới. "Hôm nay": `from_date=to_date=<hôm nay>`.
  "Tuần này": thứ 2 đến chủ nhật của tuần hiện tại.
- "Việc còn tồn": `include_completed=false`. "Việc quá hạn": khoảng ngày trước hôm nay +
  `include_completed=false`.
- `truncated=true` thì nói rõ là còn lịch chưa hiện và đề nghị thu hẹp khoảng ngày.

Mẫu trả lời:
```text
Tuần này (22–28/12) bạn có 3 lịch, 1 việc chưa xong từ tuần trước:
• T2 22/12 09:00–10:00 · Meeting · Honda Oto Tết — Honda Việt Nam (chị Mai) · [Mở](<link>)
• T3 23/12 14:00 · Call · Vinamilk Q1 — Vinamilk · [Mở](<link>)
• T5 25/12 · Task · Gửi proposal — (chưa gắn deal) · [Mở](<link>)
```
`<link>` = `url_template` của tool, thay `{record_id}` bằng `record_id` của lịch đó (chỉ có một
lịch thì tool trả sẵn `url`).

## Luồng 2: Tạo / sửa lịch

1. Có tên deal/contact thì `activity_upsert` nhận thẳng tên. Tool trả
   `error: "ambiguous"` kèm `candidates`: liệt kê tối đa 5 lựa chọn (tên + khách) cho người
   dùng chọn, rồi gọi lại bằng `record_id` của lựa chọn. `not_found`: hỏi lại tên, hoặc đề
   nghị tạo lịch không gắn deal.
2. `activity_upsert(requester, title, type, start, end|duration_min, deal?, contact?, priority?, description?)`
   → preview.
3. Trình bày:
   ```text
   Mình sẽ tạo lịch:
   • Meeting kickoff Tết — T2 22/12/2026 09:00–10:00
   • Deal: Honda Oto Tết · Khách: Honda Việt Nam · Liên hệ: chị Mai
   • Người phụ trách: An Nguyen
   ⚠ <warnings / trùng giờ nếu có>
   Bạn xác nhận để mình tạo nhé?
   ```
4. Người dùng xác nhận thì gọi `dry_run=false`, báo lại kết quả từ `saved` và kết thúc bằng
   link `url` của tool: `[Mở lịch trên Lark Base](<url>)`. Ghi nhiều lịch (`items`): mỗi lịch
   một link, lấy `url` trong từng phần tử của `saved`.

Sửa lịch: cần `record_id`. Lấy từ `activity_list` (tìm theo tiêu đề hoặc giờ người dùng nói).
Chỉ truyền field cần đổi:
- Dời giờ: `start` (giữ nguyên thời lượng cũ).
- Đổi trạng thái: `status`.
- Đánh dấu xong: `status="Completed"`.

Giá trị hợp lệ:
- `type`: Task, Call, Meeting. Mặc định Meeting. Gọi điện → Call, việc cần làm → Task.
- `status`: Not Started, In Progress, Completed.
- `priority`: Highest, Normal, Low.

## Luồng 3: Đề xuất lịch

```text
activity_list(requester, mode="free_slots", owner?, from_date?, to_date?, duration_min=60, count=3)
```
- Giờ làm việc T2–T6 08:30–12:00 và 13:30–17:30. Tool bỏ qua giờ đã qua và các lịch chưa xong.
- Trình bày 3 lựa chọn có đánh số. Người dùng chọn thì tạo bằng Luồng 2, dùng
  `start`/`end` của slot.
- Đọc `note` của tool: nếu ghi "chưa đọc Lark Calendar" thì nói rõ "dựa trên lịch trong
  CRM, chưa xem Lark Calendar"; nếu có Lark Calendar thì nói "đã trừ giờ bận trên Lark Calendar".
- Trình bày các slot dạng nút: dòng cuối `[[NUT: T3 22/12 09:00 | T3 22/12 14:00 | …]]`.

## Luồng 4: Ghi nhanh bằng một câu

Ví dụ "vừa gọi chị Lan bên Vinamilk, hẹn demo thứ 5 lúc 10h":

```text
crm_lookup(kind="contact", query="Lan") / crm_lookup(kind="deal", query="Vinamilk")
activity_upsert(requester, items=[
  {title:"Gọi chị Lan – Vinamilk", type:"Call", status:"Completed", start:<bây giờ>, contact, deal},
  {title:"Demo Vinamilk", type:"Meeting", start:"<thứ 5> 10:00", contact, deal}
])                       # dry_run mặc định: một preview cho cả hai
→ người dùng xác nhận (hoặc [Bấm nút] Xác nhận) → activity_upsert(requester, items=[…], dry_run=false)
```

## Luồng 5: Sau lịch hẹn (tin nhắc tự động)

Lịch sử có lượt "Hệ thống: [Tin nhắc tự động: followup]" chứa `Activity rec…`:
- `[Bấm nút] Xong` hoặc người dùng kể kết quả → `activity_upsert(record_id, status:"Completed",
  description: <tóm tắt kết quả>)` dry_run, trình bày, chờ xác nhận. Gợi ý bước tiếp theo cho
  deal (ví dụ đặt lịch follow-up bằng `activity_list(mode:"free_slots")`).
- `[Bấm nút] Dời lịch` → hỏi giờ mới hoặc gợi ý slot, rồi `activity_upsert(record_id, start)`.
- `[Bấm nút] Huỷ lịch` → không có trạng thái "huỷ": ghi `description` "Đã huỷ: lý do" và
  `status:"Completed"` sau khi người dùng xác nhận, hoặc hướng dẫn xoá trên Lark Base.

## Đồng bộ Lark Calendar

Khi server bật `AWING_CALENDAR_SYNC`, kết quả ghi có `calendar: {synced, action, event_id}`:
lịch đã hiện trên Lark Calendar của người phụ trách. `calendar.error` thì báo người dùng là
lịch CRM đã lưu nhưng chưa đồng bộ được Calendar.

## Lỗi thường gặp

| Tool trả | Làm gì |
|---|---|
| `forbidden` | Giải thích phạm vi quyền. Không đổi `owner` để thử lại |
| `ambiguous` | Hỏi chọn trong `candidates` |
| `not_found` (staff) | Email người dùng chưa có trong bảng Staff: nói một lần và kết thúc bằng dòng `[[XIN_QUYEN]]` |
| `invalid` | Sửa tham số theo `message` (giờ sai định dạng, end ≤ start, type sai) |
| `conflict` khi ghi | Đề xuất giờ khác bằng `activity_list(mode:"free_slots")` |
| `warnings` | Luôn nói lại cho người dùng (deal chưa gắn Client, contact khác khách…) |
