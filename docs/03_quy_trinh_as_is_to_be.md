# 03 — Quy trình as-is / to-be và trigger

## 1. As-is: xử lý hóa đơn đầu vào
```mermaid
flowchart LR
  A[Email hóa đơn về hộp thư kế toán] --> B[Kế toán mở PDF/XML]
  B --> C[Nhập tay vào Excel: số HĐ, MST, tiền]
  C --> D[Tự chọn danh mục chi phí]
  D --> E{Số tiền lớn?}
  E -- Có --> F[Nhắn tin xin giám đốc duyệt]
  F --> G[Chờ trả lời, không có vết]
  E -- Không --> H[Lưu file]
  G --> H
  H --> I[Cuối tuần dò sao kê để biết đã trả chưa]
```
Điểm nghẽn: C (nhập tay, dễ sai), D (phân loại không thống nhất), F–G (duyệt không vết), I (dò tay, chậm).

## 2. To-be: phân vai AI – Bot – Người duyệt
```mermaid
flowchart TB
  subgraph Trigger
    T1[File hóa đơn mới trong inbox<br/>mô phỏng email]
    T2[Lệnh /hoadon trên bot]
  end
  subgraph Bot["Bot / tiến trình tự động"]
    B1[Đọc nội dung, loại bỏ dữ liệu cá nhân]
    B3[Ghi bản ghi vào Base hoa_don]
    B4{BR-01: ≥ 5 triệu<br/>hoặc tin cậy < 0,8<br/>hoặc thiếu MST?}
    B5[Tạo phiếu Lark Approval]
    B6[Đánh dấu Không cần duyệt]
    B7[Nhận sự kiện kết quả duyệt<br/>cập nhật Base]
  end
  subgraph AI["AI (Claude)"]
    A1[Trích xuất trường hóa đơn<br/>+ phân loại + độ tin cậy<br/>JSON theo schema]
  end
  subgraph Nguoi["Người"]
    N1[Giám đốc duyệt / từ chối trên Lark]
    N2[Kế toán kiểm tra bản ghi Cần kiểm tra]
  end
  T1 --> B1
  T2 --> B1
  B1 --> A1 --> B3 --> B4
  B4 -- Có --> B5 --> N1 --> B7
  B4 -- Không --> B6
  A1 -. lỗi / tin cậy thấp .-> N2
```

## 3. To-be: đối soát và báo cáo
```mermaid
flowchart LR
  G1[Giao dịch ngân hàng mới] --> R1{Thu hay Chi?}
  R1 -- Thu --> R2[Ghép mã đơn trong nội dung CK + số tiền]
  R1 -- Chi --> R3[Ghép MST/NCC + số tiền với hóa đơn đã duyệt]
  R2 --> R4{Khớp chắc chắn?}
  R3 --> R4
  R4 -- Có --> R5[Khớp + liên kết]
  R4 -- Không --> R6[Lệch / Không tìm thấy → /doisoat]
  R5 --> C1[Cập nhật công nợ phải trả]
  O1[Đơn chuyển Hoàn tất / Hủy / Hoàn] --> K1[Tính lại KPI ngày-kênh]
  S1[08:00 hằng ngày] --> K1 --> K2[Đối chiếu file kế toán và file sàn] --> K3[Gửi thẻ báo cáo vào nhóm]
```

## 4. Bảng trigger và lịch chạy
| Mã | Trigger | Cách mô phỏng | Tần suất | Hành động | User story |
|---|---|---|---|---|---|
| TR-01 | Có email hóa đơn | File mới trong `data/inbox/` | Quét 5 phút | Trích xuất AI → Base → BR-01 | US-01 |
| TR-02 | Người dùng yêu cầu | Lệnh bot `/hoadon`, `/baocao`, `/doisoat`, `/gopy`, `/trogiup` | Tức thời (long connection) | Theo lệnh | US-02, 09, 11, 12 |
| TR-03 | Có tiền vào / ra | Bản ghi mới trong `giao_dich_ngan_hang` | Quét 1 phút | Đối soát | US-06, 07 |
| TR-04 | Đơn hàng hoàn tất / hủy / hoàn | Đổi `trang_thai` trong `don_hang` | Quét 1 phút | Tính lại KPI ngày-kênh | US-08 |
| TR-05 | Kết quả phê duyệt | Sự kiện thay đổi trạng thái phiếu duyệt | Tức thời | Cập nhật `trang_thai_duyet` | US-05 |
| SC-01 | Lịch định kỳ | APScheduler | 08:00 hằng ngày | Báo cáo + đối chiếu + gửi thẻ | US-08, 10 |
| SC-02 | Lịch định kỳ | APScheduler | 08:05 hằng ngày | Cập nhật công nợ, số ngày quá hạn | US-07 |

## 5. Menu bot
| Lệnh | Ai dùng | Kết quả |
|---|---|---|
| `/baocao [yyyy-mm-dd]` | Quản lý | Thẻ KPI ngày (mặc định hôm qua) |
| `/doisoat` | Kế toán | Danh sách giao dịch Lệch/Không tìm thấy, công nợ quá hạn |
| `/hoadon` + văn bản/file | Mọi người | Thẻ kết quả đọc hóa đơn + trạng thái duyệt |
| `/gopy <mô tả>` | Mọi người | Mã hạng mục mới trong backlog |
| `/trogiup` | Mọi người | Hướng dẫn ngắn |

---

## 6. [Phân hệ Mua hàng – Kho] Sơ đồ BPMN As-Is & To-Be
- Tài liệu phân tích đầy đủ (BRD, User Story, `BR-MK-01..10`, Data Dictionary, Ma trận truy vết, Câu hỏi mở): [docs/08_phan_he_mua_hang_kho.md](./08_phan_he_mua_hang_kho.md).
- Trình xem BPMN 2.0 (5 swimlane: Hệ thống/Bot, Mua hàng, Quản lý duyệt, Thủ kho, Kế toán; đánh dấu Điểm số hóa / Tự động / Tích hợp bảng cũ): [docs/bpmn/mua_hang_kho_bpmn.html](./bpmn/mua_hang_kho_bpmn.html).
