# Bản đồ dữ liệu — Awing Sales CRM

**Nguồn sự thật:** `base_inventory` + `base_schema` trên Base đang trỏ (env `AWING_BASE_TOKEN` / `AWING_BASE_URL`).

File này là **snapshot tĩnh** (có thể lệch sau khi đổi Base). Cột `Table ID` bên dưới có thể không còn đúng — luôn đối chiếu `base_inventory.tables` hoặc chạy `base_explore({ target: "inventory", refresh: true })`.

Snapshot ghi chú: 2026-12-11 (Base production 18 bảng). Base khác (vd. 14 bảng staging) có `tbl...` khác hẳn.

## Catalog

| Alias | Tên | Scope | Write policy |
|---|---|---|---|
| `sales-crm-full` | Sales CRM (full data plane) | 18 bảng (đọc), 12 bảng ghi | `table_allowlist` |
| `sales-crm-cbc` | Sales CRM phase 1 | 3 bảng: client/brand/contact | không có (chỉ đọc) |

- `sales-crm-full` là catalog nên dùng. `sales-crm-cbc` chỉ để định hướng CBC.
- Write allowlist: `client, brand, contact, brand_category, deal_management, contract, proposals, staff, activity, key_performance_index, sale_pipeline_opp_actual, sale_pipeline_plan`.
- Cluster `sandbox` (các bảng `*_test`) bị chặn ghi/xoá.

## Bảng & cluster

| Key | Table ID | Display | Cluster |
|---|---|---|---|
| `client` | `tblNuN7en0nWgJYL` | Client | master_cbc |
| `brand` | `tbl9aD9tjWSY8UIo` | Brand | master_cbc |
| `contact` | `tblAV5SPONsbiVbt` | Contact | master_cbc |
| `brand_category` | `tbl437SrZUo7h9Tg` | Brand Category | master_cbc |
| `deal_management` | `tblTap3bFsgJTVko` | Deal Management | deal |
| `contract` | `tblDeKj1iSujVF7A` | Contract | contract |
| `proposals` | `tbl9aYuv2ddvh79m` | Proposals | contract |
| `activity` | `tbldjZoBBhqCAbyc` | Activity | activity |
| `staff` | `tblIdCzd5h5Mqgfc` | Staff (mới) | staff |
| `key_performance_index` | `tbler2hgR5TxWKjZ` | Key Performance Index | pipeline_kpi |
| `sale_pipeline_opp_actual` | `tblUCoFPYaLyr8wP` | Sale Pipeline (Opp Actual) | pipeline_kpi |
| `sale_pipeline_plan` | `tbl2Rpt8Pyfr0aWm` | Sale Pipeline (Plan) | pipeline_kpi |
| `deal_management_test` | `tbliFa9xB6WcZPAH` | Deal Management Test | sandbox |
| `sale_pipeline_test` | `tblLKeeBhvRSmpkD` | Sale Pipeline Test | sandbox |
| `kpi_test` | `tblC6xbsx9xMjogw` | KPI Test | sandbox |
| `client_test` | `tbl1xLgmghYscPFW` | Client Test | sandbox |
| `brand_test` | `tblXAsbciruQZiCG` | Brand Test | sandbox |
| `contact_test` | `tblSbRZ4FElnfjom` | Contact Test | sandbox |

## Quan hệ chính

| Từ | Field | Đến | Kiểu |
|---|---|---|---|
| client | `Brand sở hữu` | brand | 1:N |
| client | `Advertisers được đại diện` | brand | 1:N |
| client | `Contact` | contact | 1:N |
| brand | `Client chủ quản` | client | N:1 |
| brand | `Đại lý đại diện` | client | N:1 |
| brand | `Người liên hệ` | contact | 1:N |
| brand | `Ngành hàng` | brand_category | N:1 |
| contact | `Client` | client | N:1 |
| contact | `Nhãn phụ trách` | brand | 1:N |
| deal_management | `Client Name` | client | N:1 |
| deal_management | `Brand Name` | brand | N:1 |
| deal_management | `Contact` | contact | N:M |
| deal_management | `Contract` | contract | 1:1 |
| deal_management | `Hoạt động` | activity | 1:N |
| deal_management | `Proposals` | proposals | 1:N |
| contract | `Client` | client | N:1 |
| contract | `Deal` | deal_management | N:1 |
| activity | `Contact` | contact | N:M |
| activity | `Deal` | deal_management | N:M |
| activity | `Người phụ trách` | user (staff) | N:1 |
| staff | `Dòng chính` | staff | N:1 |
| sale_pipeline_plan | `Client` | client | N:1 |
| sale_pipeline_opp_actual | `Client` / `Brand` / `Deal Name` | client / brand / deal | N:1 |
| key_performance_index | `Nhân viên (Staff mới)` | staff | N:1 |
| proposals | `Khách (ADSBIZ)` | deal_management | N:M |
| brand_category | `Danh sách nhãn` | brand | 1:N |

## Field map chi tiết

Ký hiệu: `text`, `number`, `select`, `multiSelect`, `datetime`, `checkbox`, `user`, `link`, `formula`, `lookup`, `attachment`, `auto_number`, `created_at`, `updated_at`, `created_by`, `stage`.
Chỉ field **không** thuộc nhóm `formula/lookup/created_at/updated_at/auto_number/button` mới có thể ghi.

### `activity` — Activity
`Tiêu đề` text · `Mô tả` text · `Loại` select [`Task`, `Call`, `Meeting`] · `Trạng thái` select [`Not Started`, `In Progress`, `Completed`] · `Mức độ ưu tiên` select [`Highest`, `Normal`, `Low`] · `Bắt đầu` datetime · `Kết thúc` datetime · `Người phụ trách` user · `Contact` link(contact) · `Deal` link(deal_management).

### `client` — Client
`Tên pháp nhân` text · `Mã khách hàng` text · `Client Type` select [`Agency`, `Cá nhân`, `Doanh nghiệp`] · `Mã số thuế` number · `Client Commission (%)` number · `CLIENT_BUSINESS_POLICY` text · `Ghi chú` text · `AM phụ trách` user · `Brand sở hữu` link(brand) · `Advertisers được đại diện` link(brand) · `Contact` link(contact) · `Deals` link(deal) · `Contracts` link(contract) · `Số hợp đồng` formula · `Tần suất booking (lần/năm)` formula · `Tổng giá trị HĐ đã ký (VND)` formula · `Ngày tạo` created_at.

### `brand` — Brand
`name` text · `info` text · `id` text · `brandid` auto_number · `brand_category_id` text · `customer_id` text · `category` select · `classification_tags` text · `created_date` datetime · `Logo` attachment · `Ngành hàng` link(brand_category) · `Client chủ quản` link(client) · `Đại lý đại diện` link(client) · `Người liên hệ` link(contact) · `Parent items` link(brand) · `Số Deal` formula.

### `contact` — Contact
`Họ tên` text · `Email` text · `Số điện thoại` text · `Chức vụ` text · `Ghi chú` text · `Khách hàng` text · `Người phụ trách` user · `Client` link(client) · `Nhãn phụ trách` link(brand) · `Deal Management` link(deal) · `Hoạt động` link(activity) · `Tạo lúc` datetime.

### `deal_management` — Deal Management
Trường nghiệp vụ: `Deal Name` text · `Summary Desc` text · `Client Name` link(client) · `Brand Name` link(brand) · `Contact` link(contact) · `Contract` link(contract) · `Proposals` link(proposals) · `Hoạt động` link(activity) · `PIC (Person)` user · `Deal Value (VND)` number.
Trạng thái: `Status` select [`(CRM) RENEW`, `(CRM) SUCCESS`, `0. (CRM) RESERVE`, `1. (CRM) CONTACT`, `2. (CRM) Meeting`, `3. (CRM) CONSULTING`, `4. (CRM) Opportunity`, `Done`, `In Progress`, `REVIEW`, `TO DO.`] · `Stage` stage [`NEW`, `CLIENT QUALIFIED`, `CONTACT QUALIFIED`, `MEETING`, `CONSULTING`, `OPPORTUNITY`, `SUCCESS`, `WON`, `CLOSED`] · `Priority` select [`Lowest`, `Low`, `Medium`, `High`, `Highest`] · `Deal Department` select [`GBP`, `SBP`, `PBP`, `BOM`] · `Label` select (mã BU/team) · `Type` select [`Story`, `Sub-task`, `Task`].
Hệ thống (read-only): `Created`, `Modified Date`, `Deal Age (ngày)`, `Mã dòng`, `Rủi ro`, `PIC → Dept`, `PIC → Mã NV`, `Số lần trễ Deadline`, `Attachments`.
> Deal có thể đồng bộ từ hệ thống ngoài (Jira). Hạn chế sửa field hệ thống; chỉ sửa field người dùng yêu cầu.

### `staff` — Staff (mới)
`Họ tên` text · `Nhân viên` user · `Mã NV` text · `Email` text · `SĐT` text · `Mã PIC Excel` text · `Chức danh` text · `Cấp bậc` number · `Team` select · `Phòng` select · `Khối` select · `Trung tâm` select · `Khu vực` select · `Giới tính` select · `Dept` select · `Tình trạng` select · `Ngày vào` datetime · `Ngày sinh` datetime · `Dòng chính` link(staff) · `Mã KPI` formula · `BU Leader` checkbox.

### `contract` — Contract
`Tên HĐ` text · `Mã HĐ` text · `Giá trị HĐ` number · `Tỷ lệ khả thi` number · `Mô tả` text · `note` text · `order_no` text · `file_url` text · `contract_id` text · `ID HĐ cha` text · `ID Cơ hội` number · `ID KH` text · `ID brand` text · `ID Sale` number · `ID Staff vận hành` number · `ID Media Plan` number · `booking_id` text · `Tên KH` text · `Tên KH (khác)` text · `Tên brand` text · `Phân loại HĐ` text · `Phân loại Phụ lục` text · `Ngày ký` datetime · `Ngày hiệu lực` datetime · `Ngày hết hạn` datetime · `created_at` datetime · `updated_at` datetime · `Trạng thái hợp đồng` select [`Draft`, `Signed`, `Active`, `Terminated`] · `Kênh bán hàng` select [`Trực tiếp`, `Đại lý`] · `Loại KH` select [`Nhà nước`, `Tư nhân`] · `Đơn vị tiền tệ` select [`VND`, `USD`] · `Thị trường` select [`Việt Nam`, `Quốc tế`] · `Client` link(client) · `Deal` link(deal).

### `proposals` — Proposals
`Mã bản` text · `ADSBIZ (mã dòng)` text · `Khách hàng` text · `Ngành` text · `Loại đầu ra` text · `Brief đầy đủ` text · `Dàn ý` text · `Mục tiêu proposal` text · `Ngân sách / thời hạn` text · `Tài liệu tham khảo` text · `Góp ý` text · `Cảnh báo` text · `Mã người tạo` text · `Phiên bản playbook` text · `Số trang` number · `Đánh giá` select [`Hữu ích`, `Tạm được`, `Chưa tốt`] · `Trạng thái` select [`Chờ xác nhận brief`, `Chờ file / gom nguyên liệu`, `Đã gom nguyên liệu`, `Đã xuất tài liệu, chờ hoàn thành`, `Chờ duyệt dàn ý`, `Đã duyệt dàn ý`, `Đã hoàn thành`] · `Người tạo` user · `Khách (ADSBIZ)` link(deal) · `Hoàn thành lúc`, `Phản hồi lúc`, `Tạo lúc`, `Cập nhật lúc` datetime.

### `sale_pipeline_plan` — Sale Pipeline (Plan)
`Year` number · `Quarter` select [`Q1`, `Q2`, `Q3`, `Q4`] · `Client` link(client) · `PIC (Person)` user · `Deal Department` select [`GBP`, `SBP`, `PBP`, `BOM`] · `Plan (VNĐ)` number · còn lại là formula (`O/A tháng`, `A quý`, `% đạt Plan`, `Còn thiếu`, `Plan Summary`...).

### `sale_pipeline_opp_actual` — Sale Pipeline (Opp Actual)
`Year of Sale` select [`2026`, `2027`] · `Month of Sale` select [`1`..`8`] · `Client` link(client) · `Brand` link(brand) · `Deal Name` link(deal) · `PIC (Person)` user · `Followers (Person)` user · `Deal Department` select [`GBP`, `SBP`, `PBP`, `BOM`] · `Nguồn` select [`Deal`, `Sale Pipeline 2026`] · `Opportunity Sale Value (self estimated)` number · `Actual Sale Value (client confirmed)` number · `Mã NV (dự phòng)` text · `Mã PIC (Excel)` text · còn lại là formula/lookup.

### `key_performance_index` — Key Performance Index
`Họ tên` text · `Mã NV` formula · `Năm` number · `BU` select · `Phòng` select · `Chức danh` text · `Tình trạng` select [`Đang làm việc`, `Sắp nghỉ việc`, `Đã nghỉ việc`] · `Loại HĐ` text · `KH Q1..Q4`, `KH H1/H2`, `KH KPI cá nhân/Năm`, `KH KPI BU/H2`, `KH Offer - KPI cá nhân`, `KH Offer - KPI BU` number · `TH Q1..Q4 (file)`, `TH KPI năm (file)`, `TH KPI BU/H2 (file)` number · `A Pipeline Q1..Q4`, `A Pipeline Năm`, `% Qx (Pipeline)`, `% Năm (Pipeline)` formula · `Nhân viên (Staff mới)` link(staff) · `Ngày onboard`, `Ngày chính thức`, `Ngày nghỉ việc` datetime.

### `brand_category` — Brand Category
`Tên ngành` text · `Mã ngành` text · `Mô tả` text · `Thẻ ADSBIZ tương ứng` text · `Danh sách nhãn` link(brand) · `Số nhãn` formula.

## Giá trị mẫu (từ dữ liệu thật)

- User: `[{"id":"ou_5624b417f07bc5200139656a72039760","name":"Tran Phuong Thao"}]`
- Link: `[{"id":"reczz28jN0mMCwgs"}]`
- Datetime khi ghi: `"2026-12-15 09:00"`
- Select: `["Meeting"]`
- Export/read datetime có thể ở ISO `2026-11-22T08:50:00.000+07:00`; khi **ghi** dùng `YYYY-MM-DD HH:mm`.
