# Hướng dẫn nghiệp vụ CRM (tóm tắt cho agent)

Nguồn chính thức trên Base (Docx trong nhóm CRM):

- [Huong dan su dung CRM](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh?table=ldxdFePsJm9no6Zo) · `docx_token` block `ldxdFePsJm9no6Zo`
- Base: `HuPKbXQuEa7DEXsVS50jyLVYpTh` · *Cập nhật tài liệu gốc: 26/11/2026*

Agent **đọc file này** khi user hỏi quy trình CRM, form/view trên Lark, KPI, PIC, phân quyền. Chi tiết cột/ID kỹ thuật: [tables.md](tables.md).

## Luồng dữ liệu (thứ tự bắt buộc)

```text
Client → Brand → Contact → Deal Management → Sale Pipeline → KPI (tự cộng)
```

- Bước sau **liên kết** dữ liệu bước trước — không gõ lại tên khách/brand trên Deal/Pipeline (trừ Contact.`Khách hàng` là text mô tả).
- Chưa có Client/Brand → tạo trước, rồi mới Deal.
- Chưa có Deal → tạo Deal, rồi mới nhập doanh số Sale Pipeline.
- **PIC (Person)** quyết định KPI thuộc ai và ai được xem dòng (phân quyền). Luôn gán PIC sau khi tạo deal (form CREATE DEAL không có ô PIC).
- **Không ghi** cột công thức (**fx**) và cột lookup/tra cứu — MCP `base_schema` đánh dấu `readonly`/`formula`.

## Bảng & key MCP (inventory)

| Nhóm UI | Bảng Lark | Key MCP (thường dùng) |
|---------|-----------|------------------------|
| Client-Brand-Contact | Client, Brand, Contact | `client`, `brand`, `contact` |
| Deal | Deal Management | `deal_management` |
| Pipeline | Sale Pipeline | `sale_pipeline_opp_actual` |
| KPI | Key Performance Index | `key_performance_index` |
| Nhân sự | Staff (mới) | `staff` |

View tên trên Lark khi gọi `base_record_read` / `base_analytics`: truyền `view` đúng tên view (vd. `Trống PIC`, `DEAL BY STAGES`) nếu user/nghiệp vụ yêu cầu.

## Bước 1–3: Client, Brand, Contact

### Client

- View: `Tất cả`, `Client: Agency`, `Client: Doanh nghiệp`, `Client: Cá nhân` (lọc theo Client Type).
- Trước khi thêm: **search** tránh trùng `Tên pháp nhân` / `Mã khách hàng`.
- Cột chính: `Tên pháp nhân`, `Mã khách hàng`, `Mã số thuế`, `Client Type`, `Brand sở hữu` (link).

### Brand

- `name`, `category` (ngành: FMCG, Automotive…), `Client chủ quản`, `Đại lý đại diện`.
- Deal trực tiếp: Client = chủ brand. Deal qua agency: Client trên deal thường là agency; `Client chủ quản` = brand owner thật.

### Contact

- `Họ tên`, `Chức vụ`, `Số điện thoại`, `Email`, `Người phụ trách` (staff AWING).
- View form **Người liên lạc** — user có thể gửi link form (agent không tạo link form qua MCP trừ khi có API riêng).

## Bước 4: Deal Management

### Form CREATE DEAL INFO (view Fill)

Bắt buộc: `Deal Name`, `Deal Information`, `Client Name`, `Brand Name`. Tùy chọn: `Priority`, `Attachments`.

- Đặt tên deal: tiền tố ngành, vd. `[Automotive] Honda – Chiến dịch Tết 2027`.
- **Sau Submit:** mở deal ở `ALL` hoặc `DEAL BY STAGES` → gán **PIC (Person)** (chính mình) + **Followers (Person)** nếu cần. Không PIC → không KPI, Leader không thấy.

### View DEAL BY STAGES (Kanban)

- Nhóm theo **Stage**; kéo thả đổi stage.
- Chuỗi stage chính: `NEW` → `CLIENT QUALIFIED` → `CONTACT QUALIFIED` → `MEETING` → `CONSULTING` → `OPPORTUNITY` → `SUCCESS`; thêm `RENEW`, `IN PROGRESS`, `REVIEW`.
- **Status** (Jira cũ) — nghiệp vụ hiện dùng **Stage**.

### Cột quan trọng (deal)

| Field | Ý nghĩa |
|-------|---------|
| `PIC (Person)` | 1 người phụ trách KPI |
| `Followers (Person)` | Nhiều người xem/hỗ trợ (Member row-scope) |
| `PIC → Mã NV`, `PIC → Dept`, `PIC → Dept (Permission)` | Lookup từ Staff (mới) — KPI & quyền Leader |

Agent: khi tạo/sửa deal qua `base_record_mutate`, ưu tiên set PIC ngay trong cùng phiên ghi (sau dry-run).

## Bước 5: Sale Pipeline

- **Một dòng = một deal (hoặc Client·Brand) trong một tháng.**
- Form **CREATE SALE VALUE**: chọn `Deal Name` → Client/Brand/PIC kéo theo deal; bắt buộc `Year of Sale`, `Month of Sale`; `Opportunity Sale Value` (ước tính); `Actual Sale Value` (khách xác nhận — **tính KPI**).
- Deal nhiều tháng → **một dòng mỗi tháng**. Khi chốt tháng: **sửa Actual** trên dòng đó, không tạo dòng trùng kỳ.
- View quan trọng: `CREATE SALE VALUE`, `SALE PIPELINE BY CLIENT`, `ALL`, **`Trống PIC`** (audit dòng thiếu PIC — dùng khi Leader/dashboard lệch).
- Cột: `Year of Sale`, `Month of Sale`, `Quarter` (tự tính), `Opportunity Sale Value (self estimated)`, `Actual Sale Value (client confirmed)` (tên đầy đủ lấy từ `base_schema`).

### Actual vs Opportunity (agent phải nhớ)

| Khái niệm | Field pipeline | Dashboard | KPI |
|-----------|----------------|-----------|-----|
| Cơ hội | Opportunity / Opp | Opp (Million) | **Không** cộng |
| Doanh số chốt | Actual | Actual (Million) | **Có** — `A Pipeline Q*` |

## Bước 6: KPI

- Bảng `key_performance_index`: một dòng / nhân viên / năm.
- **A Pipeline Q1–Q4, A Pipeline Năm** = tổng Actual từ Sale Pipeline (formula — không ghi tay).
- **% Q*** = Actual pipeline / Kế hoạch (KH Q*).
- View: `KPI BY CURRENT STAFFS`, `KPI BY DPT & BU`, `KPI BY OLD STAFFS`.

Điều kiện doanh số vào KPI (khớp tài liệu 7.1):

1. Dòng pipeline có **PIC (Person)** đúng.
2. Có **Actual Sale Value** (không chỉ Opportunity).
3. **Year / Month of Sale** đúng kỳ.
4. Không trùng kỳ (deal + tháng).

## Phân quyền (ảnh hưởng dữ liệu agent đọc được)

- Base: **Advanced permissions**, *Only Custom Roles Can Access*.
- Role: ADMIN, Chung, Member, LeaderSPL_GBP/PBP/SBP/BOM, CEO, …
- **Member — dòng liên quan:** tạo bởi mình hoặc có trong `PIC (Person)` / `Followers (Person)` (Deal & Sale Pipeline tương tự). Member thường **không xóa** dòng.
- **Leader:** dòng có `PIC → Dept (Permission)` = phòng Leader (GBP/PBP/SBP/BOM) hoặc `Dept (đã nghỉ)` khớp phòng. **Dòng không PIC → không thuộc phòng nào → Leader không thấy.**
- **Dashboard:** quyền tab dashboard + quyền dòng (Leader chỉ thấy số trên dòng được phép).
- Onboarding: thêm **Staff (mới)** (Mã NV, Nhân viên, Dept, Mã KPI) → gán role trong UI Lark → PIC/Followers trên deal/pipeline.

**Cảnh báo agent:** Điều kiện quyền dòng dựa lookup **PIC → Dept (Permission)** — **chỉ chỉnh trên UI Lark**; đừng hứa sửa role/permission qua MCP.

## Map tác vụ user → MCP

| User nói | Agent làm |
|----------|-----------|
| "Tạo deal" | `base_schema(deal_management)` → link Client/Brand → `mutate` + **PIC** |
| "Nhập doanh số tháng X" | `sale_pipeline_opp_actual`, một dòng/tháng, Actual khi chốt |
| "Deal không lên KPI" | Kiểm tra PIC, Actual, đúng tháng; Staff Dept |
| "Leader không thấy deal" | PIC trống? Staff Dept? view Trống PIC |
| "Ai làm Automotive?" | `base_record_read` pipeline/deal + filter category/brand |

## Checklist nhanh (đồng bộ tài liệu §9)

- [ ] Client/Brand tồn tại, không trùng
- [ ] Deal có PIC (+ Followers nếu cần chia sẻ)
- [ ] Pipeline: đúng deal, đúng tháng, Actual khi chốt
- [ ] Staff (mới) có Dept cho nhân viên mới
- [ ] Không sửa cột fx/lookup