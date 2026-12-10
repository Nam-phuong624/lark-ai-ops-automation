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
| TC-APV-02 | Hóa đơn dịch vụ (`Loại hóa đơn != Mua hàng (PO)`) thỏa BR-01 có mã phiếu; không thỏa thì không | 100% |
| TC-APV-03 | Ít nhất 1 phiếu Đã duyệt và 1 phiếu Từ chối được phản ánh đúng trên Base | Có |
| TC-BOT-01..05 | `/trogiup`, `/baocao <ngày>`, `/doisoat` trả lời ≤ 30 giây; `/hoadon`, `/gopy` (có gọi AI qua `claude -p`) ≤ 90 giây; nội dung đúng | 5/5 |
| TC-BKL-01 | `/gopy` tạo hạng mục nguồn "Góp ý bot" có đủ trường bắt buộc | Có |
| TC-SCH-01 | Scheduler đăng ký đủ TR-01, TR-03, TR-04, SC-01, SC-02 | Đủ |
| TC-E2E-01 | Kịch bản E2E mục 3 chạy hết, mọi bước PASS | 100% |
| TC-SEC-01 | `check_secrets.py` không thấy bí mật trong repo; `.env` trong `.gitignore` | PASS |

Thứ tự chạy gợi ý: ENV → BASE → DATA → AI → REC → RPT → APV → BOT → BKL → SCH → E2E → SEC.
Có thể dùng kết quả đã lưu trong `reports/` cho các mục tốn chi phí (AI), nhưng file kết quả phải mới hơn lần sửa mã gần nhất.

## 1b. Kiểm tra tự động — Phân hệ Mua hàng – Kho (`TC-MK-01..10`)
*(Bổ sung ngoài 29 mã cũ: tổng cộng 29 cũ + 10 mới = 39 mã kiểm tra tự động trong `scripts/verify_all.py`.)*

| Mã | Kiểm tra | Truy vết | Ngưỡng đạt |
|---|---|---|---|
| TC-MK-01 | 5 bảng mới có đủ trường và số dòng `< 2.000` mỗi bảng | US-MK-01..08, Q-MK-04 | Đạt 5/5 bảng |
| TC-MK-02 | Tồn đầu kỳ (`30/38`) & bất biến tồn kho trên Base khớp `mk_expected.json` | US-MK-04, US-MK-07, BR-MK-01, BR-MK-09 | 30/30 SKU khớp |
| TC-MK-03 | Đề xuất mua (`7` dưới ROP, `2` SKU đủ PO không gửi thẻ, `5` SKU gửi thẻ) | US-MK-01, BR-MK-02 | 100% khớp |
| TC-MK-04 | Không xuất âm kho & đơn `MX900002` đánh dấu `Chờ xuất bù` | US-MK-04, BR-MK-06 | 0 SKU âm kho |
| TC-MK-05 | Khớp tồn 3 nơi: tồn code = tồn view `Tồn kho theo SKU` = `/tonkho SP003` | US-MK-06, BR-MK-01, Q-MK-07 | Khớp tuyệt đối |
| TC-MK-06 | Đối chiếu 3 bên (`4` Khớp vào công nợ; `5` Lệch/Ko PO ngoài công nợ + có giải thích AI) | US-MK-05, BR-MK-07, BR-MK-08 | 9/9 HĐ trên Base |
| TC-MK-07 | Định nghĩa Approval `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"` ACTIVE + phiếu PO/Lệch thật | US-MK-02, US-MK-05, BR-MK-03 | ACTIVE + đủ phiếu |
| TC-MK-08 | Bot trả lời `/tonkho SP003`, `/muahang`, `/nhapkho PO-202611-031` đúng nội dung ≤ 30s | US-MK-06 | 3/3 lệnh |
| TC-MK-09 | Scheduler đăng ký đủ `SC-MK-01` (08:10) và `TR-MK-01..03` (1 phút) | US-MK-01, US-MK-03, US-MK-04 | 4/4 job |
| TC-MK-10 | Kịch bản E2E Mua hàng – Kho (`reports/e2e_mua_hang_kho_*.md`) PASS đủ 8 bước | US-MK-01..06 | 8/8 bước PASS |

## 2. Ca kiểm thử thủ công (nghiệm thu với "bộ phận sử dụng")
| Mã | Người thực hiện | Bước | Kỳ vọng |
|---|---|---|---|
| UAT-01 | Kế toán | Bỏ 1 file hóa đơn mới vào `data/inbox/`, chờ 5 phút | Bản ghi mới đúng trường; nếu ≥ 5 triệu có phiếu duyệt |
| UAT-02 | Giám đốc | Mở Lark Approval, duyệt 1 phiếu, từ chối 1 phiếu | Base cập nhật trong ≤ 1 phút |
| UAT-03 | Quản lý | Gõ `/baocao` trong nhóm | Thẻ KPI đúng ngày hôm qua |
| UAT-04 | Kế toán | Gõ `/doisoat` | Thấy các giao dịch lệch cài sẵn |
| UAT-05 | Nhân viên | Gõ `/gopy Mỗi sáng em copy số đơn từ 3 sàn sang Excel mất 20 phút` | Có hạng mục mới với ước tính hợp lý |
| UAT-MK-01 | Quản lý duyệt | Duyệt `PO-202612-036` và từ chối lệch 3 bên HĐ `0080005` trên Approval | `TR-MK-03` đồng bộ Base trong ≤ 1 phút |
| UAT-MK-02 | Thủ kho | Gõ `/nhapkho PO-202611-031`, tạo phiếu nhập trên Base | Thẻ kho tăng đúng SL thực nhận, PO chuyển trạng thái |
| UAT-MK-03 | Mua hàng | Gõ `/muahang` và `/tonkho SP003` | Thấy SL gợi ý đặt & danh sách `"đã có PO đang về"` |

## 3. Kịch bản E2E (`scripts/e2e_demo.py`)
1. Tạo 1 đơn Website mới (Mới) → chuyển Hoàn tất → KPI ngày tăng đúng doanh thu đơn.
2. Thêm giao dịch Thu có nội dung "thanh toan mx 123456" đúng tiền → Khớp với đơn ở bước 1.
3. Thêm file hóa đơn 7.500.000 đ vào inbox → AI đọc → tạo phiếu duyệt → (người dùng duyệt hoặc dùng phiếu đã duyệt sẵn) → Đã duyệt.
4. Thêm giao dịch Chi đúng MST + tổng tiền → hóa đơn biến khỏi công nợ.
5. Gửi `/baocao <hôm nay>` → thẻ phản ánh bước 1–4.
6. Gửi `/gopy ...` → có hạng mục backlog mới.
Mỗi bước ghi PASS/FAIL vào `reports/e2e_<yyyymmdd>.md`. Dọn bản ghi thử nghiệm sau khi chạy (hoặc gắn cờ `la_du_lieu_thu=true`).
