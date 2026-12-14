# Report templates — mẫu báo cáo điều hành

Nguyên tắc chung:
- **BLUF:** kết luận trong 3 dòng đầu.
- **Tên trước, mã sau:** Cột Activity/Deal/Client dùng `Tiêu đề`, `Deal Name`, `Tên pháp nhân` / `Họ tên` — không chỉ `rec...`.
- Mọi số liệu ghi rõ **as-of** và **nguồn**.
- Tối đa 3 ưu tiên; mỗi ưu tiên có owner + deadline + thước đo.
- Không báo cáo số liệu khi độ phủ < 70% mà không cảnh báo.

---

## 1. Daily standup (15 phút)

```markdown
# Standup sale — [Thứ, dd/mm/yyyy]

## Kết luận
- Hôm nay: [số] activity đến hạn, [số] deal cần quyết.
- Rủi ro: [1 câu].
- Cần quyết: [1 việc].

## Việc hôm nay
| # | Nhân viên | Việc | Deal/Client | Giờ | Thước đo |
|---|---|---|---|---|---|
| 1 | | | | | |

## Đang trễ
| Nhân viên | Activity | Hạn | Trễ | Xử lý |
|---|---|---|---|---|
| | | | | Dời / Đóng / Leo thang |

## Chặn (blocker)
- [Blockers cần quản lý gỡ]

## Dữ liệu
As-of: [hh:mm dd/mm/yyyy] · Activity đọc: [n] · Deal mở: [n]
```

---

## 2. Weekly pipeline review (45 phút)

```markdown
# Pipeline review — Tuần [nn] ([dd/mm]–[dd/mm/yyyy])

## Kết luận
- Tổng pipeline mở: [value] VNĐ / [n] deal.
- Thay đổi tuần: +[n] deal mới, [n] tiến bước, [n] ù, [n] won/lost.
- Rủi ro lớn nhất: [deal/client].
- Quyết định cần: [1–3 việc].

## Scorecard
| Chỉ số | Giá trị | Ngưỡng | Trạng thái |
|---|---|---|---|
| Pipeline value | | | |
| Deal mới | | | |
| Deal tiến bước | | | |
| Stale deal | | < 10% | |
| Next-action coverage | | ≥ 80% | |
| Activity compliance | | ≥ 80% | |
| Overdue activity | | < 5% | |
| Data completeness | | ≥ 90% | |

## Pipeline theo Stage
| Stage | Số deal | Giá trị (VNĐ) | Thay đổi tuần |
|---|---|---|---|
| NEW | | | |
| CLIENT QUALIFIED | | | |
| CONTACT QUALIFIED | | | |
| MEETING | | | |
| CONSULTING | | | |
| OPPORTUNITY | | | |
| SUCCESS | | | |
| WON | | | |
| CLOSED | | | |

## Top deal cần can thiệp
| Deal | Client | PIC | Stage | Giá trị | Vấn đề | Next action | Owner | Hạn |
|---|---|---|---|---|---|---|---|---|
| | | | | | ù / kẹt / thiếu info | | | |

## Cam kết tuần tới
| # | Kết quả cam kết | Owner | Thước đo |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |

## Dữ liệu & giới hạn
As-of: [thời điểm] · Nguồn: deal_management, activity, staff · [n] deal chưa định giá · [n] activity chưa gán người.
```

---

## 3. Monthly business review (90 phút)

```markdown
# Business review — Tháng [mm/yyyy]

## 1. Kết luận điều hành
- Doanh số thực tế: [actual] / [plan] VNĐ ([%]).
- Pipeline: [coverage]× plan; [n] deal ù.
- Năng suất: [activity/người/tuần]; [deal mở/PIC].
- Chất lượng dữ liệu: [%] đầy đủ.
- 3 quyết định đề xuất: ...

## 2. Kết quả kinh doanh
| Chỉ tiêu | Plan | Opportunity | Actual | % Plan | % Opp |
|---|---|---|---|---|---|
| Tháng | | | | | |
| Quý đến nay | | | | | |
| Năm đến nay | | | | | |

## 3. Hiệu suất theo nhân viên
| Nhân viên | Mã NV | Plan | Actual | % | Activity/tuần | Deal mở | Stale | Ghi chú |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## 4. Pipeline & rủi ro
- Top 5 deal theo giá trị.
- Deal ù > 14 ngày.
- Deal kẹt MEETING/CONSULTING > 21 ngày.
- Deal thiếu PIC/Client/Brand/Value.

## 5. Chất lượng dữ liệu
| Kiểm tra | Tổng | Lỗi | % đầy đủ | Owner |
|---|---|---|---|---|
| Client | | | | |
| Brand | | | | |
| Contact | | | | |
| Deal | | | | |
| Activity | | | | |

## 6. Năng suất & cân tải
- Activity/người/tuần (median, min, max).
- Deal mở/PIC.
- Client/AM.

## 7. Action plan 30 ngày
| # | Hành động | Owner | Deadline | Thước đo | Tác động kỳ vọng |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

## 8. Phụ lục dữ liệu
As-of, độ phủ, bảng chưa đọc được, field trống nhiều, thay đổi schema.
```

---

## 4. 1:1 coaching

```markdown
# 1:1 — [Nhân viên] — [dd/mm/yyyy]

## Mục tiêu buổi
- [ ] Hiểu chặn lực
- [ ] Thống nhất 3 ưu tiên 2 tuần
- [ ] Cam kết hỗ trợ từ quản lý

## Dữ liệu mở đầu (fact-based)
| Chỉ số | 30 ngày | So với nhóm | Nhận xét |
|---|---|---|---|
| Activity/tuần | | | |
| Overdue | | | |
| Deal mở | | | |
| Stale deal | | | |
| % KPI | | | |

## Deal đang phụ trách
| Deal | Stage | Giá trị | Điểm nghẽn | Next action |
|---|---|---|---|---|
| | | | | |

## Thống nhất
| # | Ưu tiên | Kết quả đo | Deadline |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |

## Hỗ trợ từ quản lý
- [ ] ...

## Theo dõi
- Check-in: [ngày]
- Cập nhật CRM: activity + next action trước [ngày]
```

---

## 5. Mẫu tin nhắn giao việc

**Nhắc lịch (L1):**
> [Tên], activity "[Tiêu đề]" đã quá hạn [n] ngày. Cập nhật kết quả và đặt next action trước [giờ/ngày] giúp anh/chị nhé. Nếu cần hỗ trợ, báo lại trong hôm nay.

**Yêu cầu next action cho deal ù (L1):**
> [Tên], deal "[Deal]" đứng [n] ngày ở [Stage]. Trước [ngày], cập nhật: (1) next action cụ thể, (2) người liên hệ, (3) mốc quyết định. Nếu chưa có cơ sở, đề xuất đóng deal.

**Mời họp pipeline (L2):**
> [Tên], anh/chị muốn review [Deal] trong [buổi/ngày]. Chuẩn bị: tình hình hiện tại, 3 phương án, đề xuất và rủi ro. Mục tiêu: chốt bước tiếp theo.

**Escalation (L3):**
> Deal "[Deal]" đã ù [n] ngày, giá trị [value], PIC [tên]. Đề xuất: [đổi PIC / đóng / tăng nguồn lực]. Cần quyết trước [ngày].
