# Kế hoạch 1:1 + phân bổ account — 11/12/2026

As-of: 11/12/2026 10:30 (UTC+7) · Catalog: `sales-crm-full` · Base: `DCE0bCzXYapvV0sePoOjk3napKf`
Trạng thái: **đề xuất** — chưa ghi dữ liệu nào vào CRM. 5 activity 1:1 đã `dry_run`, chờ duyệt.

## 1. Kết luận

- 5/5 nhân viên sale có **0 activity, 0 deal, 0 client** được gán trong CRM.
- Nguyên nhân chính là **hệ thống chưa phân công**, không phải hiệu suất: 5 client đều không có `AM phụ trách`, 5 deal đang gán cho 2 PIC đã rời công ty.
- 5 deal hiện tại là **task Jira 2016–2019** (đã `Resolved` 2019), không phải cơ hội bán hàng → không giao cho nhân viên, đề xuất archive.
- Cần quyết trước 1:1: (1) ai sở hữu client nào, (2) chuẩn activity tối thiểu, (3) xử lý 5 deal legacy.

## 2. Phân bổ account (đề xuất)

Nguyên tắc: 1 account = 1 owner chính; account lớn có co-owner để đào tạo; không gán account chưa xác minh.

| Client (`record_id`) | Brand | Owner chính | Co-owner | Lý do |
|---|---|---|---|---|
| Honda (`reczz28jN0mMIWWA`) | HONDA Promotion, HONDA Oto, HONDA Branding | Nguyễn Lê Sang | Trần Đức Hùng Anh | Account lớn nhất (3 brand); Sang chịu trách nhiệm chiến lược, Hùng Anh học qua 2 brand |
| Daiko (`reczz28jN0mMIgTX`) | YAMAHA | Trần Phương Thảo | — | Thâm niên cao nhất (24 tháng), phù hợp account cần độ chín |
| MG (`reczz28jN0mMIeZl`) | MG | Ngô Đặng Bảo Ngọc | — | Account quy mô vừa, phù hợp người mới 1,5 tháng |
| Hakuhodo (`reczz28jN0mMIGWk`) | (chưa có brand) | Nguyễn Văn Hoàn | — | Vai trò đối ngoại; cần mở quan hệ trước khi có brand |
| VIN (brand `reczz28jW4NoO3MI`, chưa có client) | VIN | **chưa gán** | — | Thiếu client chủ quản → tạo client sau khi xác minh |
| [TEST LINK] XYZ (`reczz28jN0mMCwgs`) | — | **không gán** | — | Bản ghi test; đề xuất archive, không xoá |

### Điều kiện trước khi ghi `AM phụ trách`

Cả 5 client được sinh tự động từ hợp đồng, ghi chú còn "cần duyệt", `Tổng giá trị HĐ đã ký = 0`, `Số hợp đồng = 0`. Vì vậy:

1. **Pha 0 (14–15/12):** đối chiếu từng client với hợp đồng GBP thật (tên pháp nhân, MST, trạng thái hoạt động). Không ghi ownership trước bước này.
2. **Pha 1 (16/12):** ghi `AM phụ trách` cho 4 client đã xác minh; tạo `Contact` và gắn `Client`; điền `Client Type`.
3. **Pha 2 (17–18/12):** tạo deal thật từ hợp đồng đang hiệu lực; mỗi deal có PIC, value, next action.

> Không gán hàng loạt khi chưa xác minh — sẽ tạo ownership giả và làm sai báo cáo năng suất.

## 3. Xử lý 5 deal legacy

| Deal (`record_id`) | Tạo | Resolved | PIC hiện tại | Đề xuất |
|---|---|---|---|---|
| WPP master contract renew (`reczz28jN1JWZ3jL`) | 2016 | 2019 | Vu Thanh Cong (đã rời) | Archive / CLOSED, lý do "legacy Jira" |
| Sales Pipeline tracking (`reczz28jN1JWbRTi`) | 2017 | 2019 | Nguyen Ngoc Linh (đã rời) | Archive — đây là task nội bộ, không phải deal |
| Newsletter cho khách hàng QC (`reczz28jN1JWZZzQ`) | 2017 | 2019 | — | Archive — task marketing |
| Thống kê thông tin khách hàng (`reczz28jN1JWbWai`) | 2017 | 2019 | Vu Thanh Cong (đã rời) | Archive — task dọn dữ liệu |
| Tạo mock-up Highlands (`reczz28jN1JWajsh`) | 2017 | 2019 | — | Archive — task thiết kế |

Không gán PIC mới cho 5 deal này. Nếu muốn giữ để tra cứu, đổi `Stage = CLOSED` + `Lost Reason = "Legacy Jira 2016–2019"` (cần duyệt trước khi ghi).

## 4. 5 activity 1:1 — dry-run đã chạy, chờ duyệt

Tất cả: `Loại = Meeting`, `Trạng thái = Not Started`, `Mức độ ưu tiên = Highest`, chưa gắn `Deal`/`Contact`.

| # | Nhân viên | Bắt đầu | Kết thúc | Trọng tâm |
|---|---|---|---|---|
| 1 | Nguyễn Lê Sang | 14/12 09:00 | 14/12 10:00 | Vai trò lãnh đạo, mục tiêu team Q1, 5 account trọng điểm |
| 2 | Trần Phương Thảo | 14/12 10:15 | 14/12 11:00 | Khoảng trống hiệu suất, nhận account, chuẩn next action |
| 3 | Nguyễn Văn Hoàn | 14/12 11:15 | 14/12 12:00 | Vai trò đối ngoại, chuyển quan hệ thành cơ hội |
| 4 | Ngô Đặng Bảo Ngọc | 15/12 09:00 | 15/12 09:45 | Onboarding 30–60–90, shadowing, 2 nhóm sản phẩm |
| 5 | Trần Đức Hùng Anh | 15/12 10:00 | 15/12 10:45 | Onboarding, bổ sung hồ sơ KPI, 3 account đầu tiên |

Mô tả chung: `Trọng tâm: <focus>. Chuẩn bị: số liệu activity/deal 30 ngày (hiện 0), 3 cam kết 2 tuần, account ownership. Đầu ra: 3 ưu tiên + deadline + thước đo.`

**Đã ghi thật ngày 11/12/2026 (đã đọc lại xác minh):**

| Nhân viên | `record_id` |
|---|---|
| Nguyễn Lê Sang | `reczz28k5tv2QAFC` |
| Trần Phương Thảo | `reczz28k5txXXtBu` |
| Nguyễn Văn Hoàn | `reczz28k5u0098ll` |
| Ngô Đặng Bảo Ngọc | `reczz28k5u2P6Ipk` |
| Trần Đức Hùng Anh | `reczz28k5u5UO3AQ` |

Tổng `activity` = 7 bản ghi: 5 mới + 2 legacy (`meeting` `reczz28jN18g6BEa` quá hạn 25/11, `thuyết trình` `reczz28jN18g6KOI` thiếu ngày) — cả 2 vẫn chưa có người phụ trách, cần xử lý riêng.

## 5. Thư mời + pre-read

### 5.1 Nguyễn Lê Sang — Giám đốc Phát triển kinh doanh

**Tiêu đề:** 1:1 ngày 14/12 — vai trò, mục tiêu Q1 và account ownership

Anh Sang,

Em muốn dành 60 phút ngày **14/12, 09:00–10:00** để thống nhất vai trò và kế hoạch Q1.

**Chuẩn bị trước:**
1. 3 mục tiêu team Q1 (doanh số, pipeline, năng suất) và cách đo.
2. Danh sách account anh cho là trọng điểm — kèm trạng thái quan hệ và bước tiếp theo.
3. Đề xuất cơ chế review pipeline tuần (ai chủ trì, thứ mấy, đầu ra).

**Dữ liệu em đang thấy (as-of 11/12):** CRM ghi nhận 0 activity, 0 deal, 0 client được gán cho anh và team; 5 deal hiện có là task Jira 2016–2019. Em muốn đối chiếu lại với thực tế anh đang làm, không kết luận từ dữ liệu này.

**Đầu ra buổi:** 3 cam kết 2 tuần, danh sách account owner, lịch review team.

### 5.2 Trần Phương Thảo — Chuyên viên cao cấp QLKH

**Tiêu đề:** 1:1 ngày 14/12 — account ownership và kế hoạch 30 ngày

Chị Thảo,

Em muốn dành 45 phút ngày **14/12, 10:15–11:00** để rà soát vai trò và kế hoạch 30 ngày.

**Chuẩn bị trước:**
1. Các khách hàng chị đang thực tế phụ trách (kể cả chưa có trên CRM).
2. 3 việc lớn nhất đang làm và chỗ đang bị chặn.
3. Đề xuất account chị muốn nhận trong đợt phân bổ tới.

**Dữ liệu em đang thấy (as-of 11/12):** CRM ghi nhận 0 activity và 0 client được gán cho chị; 5 client hiện có đều chưa có `AM phụ trách`. Đây có thể là lỗ hổng ghi nhận, em cần đối chiếu với thực tế.

**Đầu ra buổi:** kế hoạch 30 ngày, danh sách account nhận bàn giao, chuẩn ghi activity.

### 5.3 Nguyễn Văn Hoàn — Trưởng Ban đối ngoại

**Tiêu đề:** 1:1 ngày 14/12 — chuyển quan hệ đối ngoại thành cơ hội

Anh Hoàn,

Em muốn dành 45 phút ngày **14/12, 11:15–12:00** để thống nhất cách đưa các quan hệ đối ngoại vào pipeline.

**Chuẩn bị trước:**
1. 5 quan hệ/đối tác tiềm năng nhất và mức độ sẵn sàng.
2. Đề xuất cơ chế phối hợp với team sale (ai làm gì, bàn giao thế nào).
3. 3 hoạt động cụ thể dự kiến trong 2 tuần tới.

**Dữ liệu em đang thấy (as-of 11/12):** CRM ghi nhận 0 activity, 0 deal, 0 client dưới tên anh; chưa có brand nào gắn Hakuhodo.

**Đầu ra buổi:** 3 cam kết 2 tuần, 5 account tiềm năng, cơ chế phối hợp.

### 5.4 Ngô Đặng Bảo Ngọc — Chuyên viên QLKH

**Tiêu đề:** 1:1 ngày 15/12 — lộ trình 30–60–90 ngày

Chị Ngọc,

Em muốn dành 45 phút ngày **15/12, 09:00–09:45** để chốt lộ trình 30–60–90 ngày.

**Chuẩn bị trước:**
1. Những gì đã học được về sản phẩm/dịch vụ và quy trình.
2. Đã shadow ai, tham gia call/task nào.
3. Cần gì để tự chạy một deal từ đầu đến cuối.

**Dữ liệu em đang thấy (as-of 11/12):** chưa có activity nào ghi nhận dưới tên chị; chưa có client được gán. Em sẽ bố trí buddy và account đầu tiên trong buổi này.

**Đầu ra buổi:** lộ trình 30–60–90, buddy, 2 activity/tuần, account đầu tiên.

### 5.5 Trần Đức Hùng Anh — Chuyên viên QLKH

**Tiêu đề:** 1:1 ngày 15/12 — onboarding và hồ sơ KPI

Anh Hùng Anh,

Em muốn dành 45 phút ngày **15/12, 10:00–10:45** để hoàn tất onboarding và bổ sung hồ sơ KPI.

**Chuẩn bị trước:**
1. Tiến độ nắm sản phẩm/dịch vụ và công cụ.
2. Những việc đã tham gia trong 5 tuần qua.
3. Câu hỏi/vướng mắc cần gỡ.

**Dữ liệu em đang thấy (as-of 11/12):** chưa có activity ghi nhận; **chưa có dòng KPI 2026** trong `key_performance_index` — em sẽ bổ sung trong buổi này.

**Đầu ra buổi:** lộ trình onboarding, hồ sơ KPI, 3 account đầu tiên (co-owner Honda).

## 6. Theo dõi sau 1:1

| Mốc | Kiểm tra | Ngưỡng đạt |
|---|---|---|
| 18/12 | Có activity được gán cho từng người | 5/5 |
| 18/12 | Client đã xác minh có `AM phụ trách` | 4/4 |
| 25/12 | Activity compliance tuần | ≥ 80% (≥4/5 người có ≥3 activity) |
| 25/12 | Deal mở có next action | 100% |
| 31/12 | Hồ sơ KPI + account đầy đủ | 5/5 |

Nếu sau 25/12 vẫn 0 activity: chuyển L3 — xem lại phân công, workload và vai trò, không tiếp tục nhắc L1.
