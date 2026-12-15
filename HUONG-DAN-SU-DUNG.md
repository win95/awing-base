# Hướng dẫn sử dụng — AI + CRM trên Lark (awing-base)

Tài liệu này dành cho **nhân viên sale**, **quản lý** và người **bật kết nối AI** (Cursor / OpenCode). Chi tiết kỹ thuật: [README.md](README.md), cài server: [DEPLOY.md](DEPLOY.md).

## 1. Đây là gì?

**awing-base** là cầu nối để trợ lý AI (trong Cursor, OpenCode, …) **đọc và (khi được phép) ghi** dữ liệu **Sales CRM** trên Lark Base — khách hàng, deal, doanh số, KPI, lịch hoạt động…

- AI làm việc **bằng tài khoản Lark** đã đăng nhập trên **máy chạy server** (`lark-cli auth login`).
- Bạn chỉ thấy dữ liệu **đúng quyền** của tài khoản đó (giống khi mở Base trên Lark).
- AI trả lời bằng **tên** (Deal Name, tên khách…), không chỉ mã kỹ thuật.

**Base CRM:** [mở trên Lark](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh)

**Tài liệu nghiệp vụ trên Base (nên đọc):**

- [Hướng dẫn sử dụng CRM](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh?table=ldxdFePsJm9no6Zo)
- [Hướng dẫn Dashboard doanh số](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh?table=ldx5Zz0dlia2S9r1)

---

## 2. Quy trình CRM (nhớ 4 ý)

```text
Client → Brand → Contact → Deal → Sale Pipeline (doanh số tháng) → KPI (tự tính)
```

| Ý | Chi tiết ngắn |
|---|----------------|
| Thứ tự | Có khách/nhãn trước, rồi deal, rồi nhập doanh số từng **tháng**. |
| PIC | Mỗi deal / dòng doanh số cần **PIC (Person)** — không có PIC thì không tính KPI, leader có thể không thấy. |
| Doanh số KPI | Chỉ **Actual Sale Value** (khách đã xác nhận). **Opportunity** là cơ hội, chưa tính KPI. |
| Không sửa cột fx | Cột công thức / tra cứu tự tính — chỉ sửa ô nhập tay trên Lark (AI cũng không ghi đè). |

---

## 3. Bạn có thể nhờ AI làm gì?

### Tra cứu (an toàn)

- Tìm khách, brand, contact, deal theo tên.
- Xem deal đang ở stage nào, ai là PIC.
- Liệt kê hoạt động (call/meeting), deal thiếu PIC, pipeline tháng này.
- Tóm tắt pipeline / KPI (theo quyền dữ liệu của bạn).

### Ghi dữ liệu (cần xác nhận)

AI được thiết kế **xem trước (dry-run)** rồi **hỏi bạn đồng ý** trước khi:

- Tạo / sửa client, brand, contact, deal, activity, dòng sale pipeline.
- **Xóa** bản ghi — luôn cần bạn xác nhận rõ ràng.

**Cách nói với AI (ví dụ):**

- «Tìm deal có từ *Honda* trong tên, cho tôi tên deal và PIC.»
- «Deal *Campaign Tết* chưa có PIC — gợi ý việc cần làm.»
- «Tạo activity meeting ngày 20/12 9h với contact X, gắn deal Y» → đọc bản preview trước khi bảo «ghi luôn».
- (Quản lý) «Deal nào không đổi stage quá 2 tuần?» / «So sánh Opp và Actual tháng 11.»

### AI **không** thay bạn

- Đổi **phân quyền** Advanced permissions trên Lark.
- Sửa **Dashboard** (chỉ xem số qua dữ liệu bảng).
- Bảo đảm số khớp 100% biểu đồ Lark nếu bạn không mô tả đủ bộ lọc — khi nghi ngờ, mở đúng view trên Base.

---

## 4. Dùng AI trên máy của bạn (người dùng)

Bạn **không** cần cài Python nếu IT đã chạy server MCP sẵn. Chỉ cần client AI trỏ đúng server.

### Cách A — Cursor trên cùng máy với server (đơn giản)

IT cấu hình MCP tên **`awing-base`** (chạy nền bằng lệnh/local process). Bạn mở chat Cursor và hỏi về CRM như mục 3.

### Cách B — Kết nối qua mạng (HTTP)

IT đưa:

- **URL:** `https://…/mcp` (hoặc `http://127.0.0.1:8008/mcp` nội bộ)
- **Token** (nếu bật bảo mật): header `Authorization: Bearer …`

Bạn dán vào cấu hình MCP của client (phần **headers**). Token hết hạn thì xin IT cấp lại (`mint-mcp-jwt`).

### Kiểm tra đã kết nối chưa

- Cursor: mục MCP / Tools — có **`awing-base`** và các tool `base_record_read`, `base_inventory`, …
- OpenCode: lệnh `opencode mcp list` — trạng thái **connected**

Nếu lỗi **401**: thiếu hoặc sai token Bearer.  
Nếu **không thấy dữ liệu**: tài khoản Lark trên server chưa login hoặc không đủ quyền Base.

---

## 5. Quản lý / Leader

Có thể dùng cùng kết nối MCP; nên hỏi theo **tên nhân viên, phòng, tháng**, ví dụ:

- Deal / pipeline **trống PIC** (view *Trống PIC* trên Lark).
- KPI tháng/quý so với kế hoạch (bảng Key Performance Index).
- Dashboard: Actual vs Opp — giải thích theo [hướng dẫn Dashboard](https://qjpwp72tlaxx.jp.larksuite.com/base/HuPKbXQuEa7DEXsVS50jyLVYpTh?table=ldx5Zz0dlia2S9r1).

Số leader thấy **vẫn bị giới hạn quyền dòng** như trên Lark.

---

## 6. Lỗi thường gặp (người dùng)

| Triệu chứng | Gợi ý |
|-------------|--------|
| AI báo không tìm thấy bảng/deal | Gửi đúng tên tiếng Việt/Deal Name; hoặc mở Base kiểm tra quyền. |
| «Không ghi được» | Field chỉ đọc / thiếu quyền Member; thử thêm mình vào Followers hoặc nhờ PIC. |
| Số KPI không đổi sau khi AI «ghi» | Kiểm tra **Actual**, đúng **tháng**, có **PIC**; KPI cộng chậm theo công thức Base. |
| AI chỉ trả mã `rec...` | Nhắc: «Trả lời bằng tên deal/khách». |
| Mất kết nối sau khi IT restart server | Đợi client tự reconnect hoặc reload MCP trong Cursor. |

---

## 7. Ai cài đặt server? (tóm tắt cho IT)

1. Clone **một repo** `awing-base` (đủ catalog + code).  
2. `config/awing-base.env` + `lark-cli auth login` + `pip install -e .`  
3. `./scripts/run-local-http.sh`

Chi tiết: **[DEPLOY.md](DEPLOY.md)**.

---

## 8. Bảo mật — ghi nhớ

- Không gửi **token Lark / JWT** vào chat công khai.
- Luôn đọc **bản xem trước** trước khi bảo AI ghi hoặc xóa.
- Dữ liệu CRM là dữ liệu công ty; chỉ hỏi AI trên môi trường được IT cho phép.

*Cập nhật theo skill awing-base — đồng bộ tài liệu CRM/Dashboard trên Lark Base.*