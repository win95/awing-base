# Hướng dẫn Dashboard doanh số (tóm tắt cho agent / manager)

Nguồn: [Huong dan su dung Dashboard](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh?table=ldx5Zz0dlia2S9r1) · block docx `ldx5Zz0dlia2S9r1`

Dashboard **không nhập liệu** — vẽ từ bảng **Sale Pipeline** (`sale_pipeline_opp_actual`). Số đổi khi pipeline thêm/sửa. Nhóm menu **CRM** trên sidebar Base.

> Agent MCP **không mở UI dashboard**. Dùng file này để giải thích số liệu cho user và đối chiếu với `base_analytics` / đọc pipeline. Chi tiết biểu đồ Lark: user dùng View Details / Interact trên UI.

## Danh sách dashboard

| Dashboard | Phạm vi | Đối tượng xem (theo tài liệu) |
|-----------|---------|-------------------------------|
| **Doanh số tổng** | Toàn công ty (GBP, BOM, SBP, PBP) | Theo role §8.6 tài liệu CRM |
| **GBP – Doanh số** | PIC thuộc phòng GBP | Leader GBP |
| **BOM – Doanh số** | Phòng BOM | Leader BOM |
| **SBP – Doanh số** | Phòng SBP | Leader SBP |
| **PBP – Doanh số** | Phòng PBP | Leader PBP |

## Hai chỉ số cốt lõi (từ Sale Pipeline)

| Chỉ số UI | Nguồn field | Ý nghĩa |
|-----------|-------------|---------|
| **Actual (Million)** | `Actual Sale Value` / 10⁶ | Doanh số khách đã xác nhận — **KPI** |
| **Opp (Million)** | Opportunity Sale Value / 10⁶ | Cơ hội đang theo, chưa chốt |

Dashboard **chỉ cộng Actual** cho «Doanh số ghi». Dòng chưa có Actual không lên doanh số ghi. Số liệu **vẫn bị lọc theo quyền dòng** (Leader chỉ thấy dòng được phép).

## Doanh số tổng — khối biểu đồ chính

| Biểu đồ | Loại | Nhóm theo | Giá trị |
|---------|------|-----------|---------|
| Doanh số ghi (triệu) | Chỉ số | — | Tổng Actual (Million) |
| Giá trị trung bình Deal (triệu) | Chỉ số | — | TB Actual / dòng pipeline |
| Doanh số theo tháng | Cột | Year Month | Tổng Actual |
| Phân bổ theo ngành hàng | Donut | Brand Category | Tổng Actual |
| Doanh số theo PIC | Thanh ngang | PIC (Person) | Tổng Actual |
| Top 20 Nhãn hàng | Thanh ngang | Brand | Tổng Actual |
| Top 20 Khách hàng | Thanh ngang | Client | Tổng Actual |
| Cơ hội và Doanh số theo Dept | Radar | Phòng PIC (GBP…) | Actual + Opp |
| Cơ hội và Doanh số theo Thời gian | Cột + đường | Year Month | Actual + Opp |

## Dashboard theo phòng vs tổng

| | Doanh số tổng | Dashboard phòng |
|--|----------------|-----------------|
| Phạm vi | Tất cả phòng | Một phòng (Dept của PIC) |
| Doanh số theo PIC | Toàn công ty | Chỉ PIC trong phòng |
| So sánh Opp vs Actual | Theo **Dept** (radar) | Theo **từng PIC** (thanh ngang) |

**Lưu ý vận hành:** Dòng **không PIC** hoặc PIC chưa có **Dept** trong Staff (mới) → **không lên dashboard phòng**. Audit: view pipeline **`Trống PIC`**.

## Interact (chỉ UI)

- Click slice/cột → **View Details** (mở danh sách dòng pipeline) hoặc **Interact** (lọc tạm các chart khác).
- **Remove Interaction** / reload → trở về full data. Không ảnh hưởng user khác.

## Agent: trả lời câu hỏi kiểu dashboard

| Câu hỏi | Hướng xử lý MCP |
|---------|------------------|
| "Top client tháng này?" | `base_analytics` hoặc `base_record_read` pipeline, filter Year/Month, sum Actual, group Client |
| "Opp vs Actual phòng GBP?" | Filter `PIC → Dept (Permission)` hoặc Staff Dept = GBP; sum Opp & Actual |
| "Số dashboard thấp bất thường?" | Gợi ý Trống PIC, thiếu Actual, quyền dòng Leader |
| "Khác dashboard vs KPI table?" | Dashboard = Actual pipeline live; KPI = bảng `key_performance_index` (cũng từ Actual, có thêm KH & %) |

Field tên để build DSL: luôn `base_schema(sale_pipeline_opp_actual)` + `base_inventory` cho `table_id`.