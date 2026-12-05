# 05 — Kế hoạch kiểm thử và nghiệm thu

## 1. Kiểm tra tự động (`scripts/verify_all.py` phải chạy đủ, đúng mã)
Mỗi mục gọi API Lark thật hoặc chạy trên dữ liệu thật của dự án; in `PASS <mã> <mô tả ngắn>` hoặc `FAIL <mã> <lý do>`.

| Mã | Kiểm tra | Ngưỡng đạt |
|---|---|---|
| TC-ENV-01 | Biến môi trường trong `.env.example` đều SET (không in giá trị) | 100% |
| TC-BASE-01 | Base "Mẫu Xanh – AI Ops" tồn tại; có đúng 11 bảng theo schema | Đúng tên, đủ bảng |
| TC-BASE-02 | Mỗi bảng có đủ trường theo schema (tên + kiểu) | 100% |
| TC-BASE-03 | View và dashboard trong schema tồn tại | 100% |
| TC-DATA-01 | Số bản ghi mỗi bảng dữ liệu nền = số dòng file nguồn | Bằng nhau |
| TC-AI-01 | Trích xuất số HĐ, MST, tổng tiền trên 60 hóa đơn | ≥ 95% mỗi trường |
| TC-AI-02 | Phân loại danh mục | ≥ 90% |
| TC-AI-03 | Hóa đơn "khó" (thiếu MST, mờ, sai định dạng) được gắn cần kiểm tra | 100% hóa đơn có nhãn `hard=true` |
| TC-AI-04 | Mỗi lần gọi AI có 1 dòng `nhat_ky_ai` | Số dòng = số lần gọi |
| TC-AI-05 | Mã nguồn không dùng thư viện `anthropic` hay API key; mọi lời gọi AI đi qua `claude_runner.py` | Quét mã: 0 vi phạm |
| TC-REC-01 | Giao dịch Thu khớp đúng đơn | ≥ 90% tự khớp; 0 khớp sai |
| TC-REC-02 | Giao dịch gộp nhiều đơn được liên kết đủ | 100% ca cài sẵn |
| TC-REC-03 | Giao dịch Chi khớp hóa đơn; công nợ đúng | 100% ca cài sẵn |
| TC-RPT-01 | KPI trong `bao_cao_ngay` = KPI tính lại độc lập bằng pandas từ file nguồn | Sai số 0 đ |
| TC-RPT-02 | Phát hiện chênh lệch so với file kế toán | 100% ca trong `data/expected/accounting_diffs.json`, 0 báo sai |
| TC-RPT-03 | Phát hiện chênh lệch so với file sàn | 100% ca trong `data/expected/marketplace_diffs.json`, 0 báo sai |
| TC-RPT-04 | ROAS, CPO để trống khi mẫu số = 0 | 100% |
| TC-APV-01 | Định nghĩa phê duyệt "Mẫu Xanh – Duyệt chi hóa đơn" tồn tại | Có |
| TC-APV-02 | Hóa đơn thỏa BR-01 có mã phiếu; hóa đơn không thỏa thì không | 100% |
| TC-APV-03 | Ít nhất 1 phiếu Đã duyệt và 1 phiếu Từ chối được phản ánh đúng trên Base | Có |
| TC-BOT-01..05 | `/trogiup`, `/baocao <ngày>`, `/doisoat` trả lời ≤ 30 giây; `/hoadon`, `/gopy` (có gọi AI qua `claude -p`) ≤ 90 giây; nội dung đúng | 5/5 |
| TC-BKL-01 | `/gopy` tạo hạng mục nguồn "Góp ý bot" có đủ trường bắt buộc | Có |
| TC-SCH-01 | Scheduler đăng ký đủ TR-01, TR-03, TR-04, SC-01, SC-02 | Đủ |
| TC-E2E-01 | Kịch bản E2E mục 3 chạy hết, mọi bước PASS | 100% |
| TC-SEC-01 | `check_secrets.py` không thấy bí mật trong repo; `.env` trong `.gitignore` | PASS |

Thứ tự chạy gợi ý: ENV → BASE → DATA → AI → REC → RPT → APV → BOT → BKL → SCH → E2E → SEC.
Có thể dùng kết quả đã lưu trong `reports/` cho các mục tốn chi phí (AI), nhưng file kết quả phải mới hơn lần sửa mã gần nhất.

## 2. Ca kiểm thử thủ công (nghiệm thu với "bộ phận sử dụng")
| Mã | Người thực hiện | Bước | Kỳ vọng |
|---|---|---|---|
| UAT-01 | Kế toán | Bỏ 1 file hóa đơn mới vào `data/inbox/`, chờ 5 phút | Bản ghi mới đúng trường; nếu ≥ 5 triệu có phiếu duyệt |
| UAT-02 | Giám đốc | Mở Lark Approval, duyệt 1 phiếu, từ chối 1 phiếu | Base cập nhật trong ≤ 1 phút |
| UAT-03 | Quản lý | Gõ `/baocao` trong nhóm | Thẻ KPI đúng ngày hôm qua |
| UAT-04 | Kế toán | Gõ `/doisoat` | Thấy các giao dịch lệch cài sẵn |
| UAT-05 | Nhân viên | Gõ `/gopy Mỗi sáng em copy số đơn từ 3 sàn sang Excel mất 20 phút` | Có hạng mục mới với ước tính hợp lý |

## 3. Kịch bản E2E (`scripts/e2e_demo.py`)
1. Tạo 1 đơn Website mới (Mới) → chuyển Hoàn tất → KPI ngày tăng đúng doanh thu đơn.
2. Thêm giao dịch Thu có nội dung "thanh toan mx 123456" đúng tiền → Khớp với đơn ở bước 1.
3. Thêm file hóa đơn 7.500.000 đ vào inbox → AI đọc → tạo phiếu duyệt → (người dùng duyệt hoặc dùng phiếu đã duyệt sẵn) → Đã duyệt.
4. Thêm giao dịch Chi đúng MST + tổng tiền → hóa đơn biến khỏi công nợ.
5. Gửi `/baocao <hôm nay>` → thẻ phản ánh bước 1–4.
6. Gửi `/gopy ...` → có hạng mục backlog mới.
Mỗi bước ghi PASS/FAIL vào `reports/e2e_<yyyymmdd>.md`. Dọn bản ghi thử nghiệm sau khi chạy (hoặc gắn cờ `la_du_lieu_thu=true`).
