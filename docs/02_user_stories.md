# 02 — User story và tiêu chí nghiệm thu

Định dạng: *Là <vai trò>, tôi muốn <việc>, để <giá trị>.* Tiêu chí nghiệm thu viết dạng Given/When/Then.
Mã TC tương ứng trong docs/05.

## Nhóm A — Hóa đơn và AI

**US-01 — Hóa đơn email tự vào sổ.** Là kế toán, tôi muốn hóa đơn gửi về email được tự đọc và ghi vào Base, để không phải nhập tay.
- Given một file hóa đơn mới trong `data/inbox/` (mô phỏng email), When bộ quét 5 phút chạy, Then có 1 bản ghi trong `hoa_don`
  với số HĐ, ký hiệu, ngày, nhà cung cấp, MST, tiền trước thuế, thuế suất, tiền thuế, tổng tiền, danh mục, độ tin cậy.
- Given cùng file đó được quét lại, Then không tạo bản ghi trùng (khóa: MST + ký hiệu + số HĐ).
- Given AI trả JSON lỗi, Then hệ thống thử lại tối đa 2 lần; nếu vẫn lỗi, tạo bản ghi "Cần người kiểm tra" và ghi lỗi vào `nhat_ky_ai`.

**US-02 — Gửi hóa đơn qua bot.** Là nhân viên, tôi muốn gửi `/hoadon` kèm nội dung hoặc file cho bot, để vào sổ ngay.
- When gửi `/hoadon` + văn bản hóa đơn, Then bot trả thẻ tóm tắt các trường đã đọc và trạng thái duyệt trong ≤ 90 giây (gửi ngay một tin "Đang đọc hóa đơn…").

**US-03 — Phân loại chi phí nhất quán.** Là kế toán trưởng, tôi muốn AI phân loại theo danh mục chuẩn, để báo cáo chi phí thống nhất.
- Then danh mục luôn thuộc danh sách trong `prompts/invoice_extract_classify.md`; độ chính xác ≥ 90% trên 60 hóa đơn kiểm thử.

**US-04 — Đo chất lượng AI.** Là trưởng phòng Công nghệ, tôi muốn xem tỷ lệ AI xử lý đúng, để quyết định mở rộng.
- Then mỗi lần gọi AI có 1 dòng trong `nhat_ky_ai`; `reports/ai_eval.md` có độ chính xác theo trường và theo danh mục.

## Nhóm B — Duyệt chi

**US-05 — Duyệt chi trên Lark Approval.** Là giám đốc, tôi muốn nhận phiếu duyệt cho hóa đơn lớn hoặc đáng ngờ, để kiểm soát chi.
- Given hóa đơn thỏa BR-01, Then tạo 1 phiếu "Mẫu Xanh – Duyệt chi hóa đơn" có số HĐ, NCC, tổng tiền, danh mục, lý do cần duyệt;
  `trang_thai_duyet` = "Chờ duyệt", `ma_phe_duyet` = mã phiếu.
- When phiếu được duyệt / từ chối, Then trong ≤ 1 phút trạng thái trên Base đổi thành "Đã duyệt" / "Từ chối".
- Given hóa đơn không thỏa BR-01, Then không tạo phiếu, trạng thái "Không cần duyệt".

## Nhóm C — Đối soát và công nợ

**US-06 — Ghép tiền vào với đơn hàng.** Là kế toán, tôi muốn giao dịch tiền vào tự ghép với đơn Website, để biết đơn nào đã thu tiền.
- Given giao dịch "Thu" mới, When bộ quét 1 phút chạy, Then ghép theo mã đơn trong nội dung CK (chịu được viết thường, thiếu
  tiền tố, khoảng trắng) và số tiền; khớp → "Khớp", có liên kết đơn; gộp nhiều đơn → liên kết tất cả (BR-04).
- Không tìm thấy hoặc lệch tiền → "Lệch"/"Không tìm thấy", hiện trong `/doisoat`.

**US-07 — Ghép tiền ra với hóa đơn và công nợ.** Là kế toán, tôi muốn biết hóa đơn nào đã trả, hóa đơn nào còn nợ.
- Then giao dịch "Chi" ghép với hóa đơn theo MST/tên NCC + số tiền; hóa đơn đã duyệt chưa có giao dịch chi → xuất hiện ở
  bảng `cong_no_phai_tra` với số ngày quá hạn (hạn mặc định 30 ngày).

## Nhóm D — Báo cáo

**US-08 — Báo cáo ngày tự động.** Là trưởng phòng Bán hàng, tôi muốn nhận báo cáo lúc 08:00 mỗi ngày trong nhóm chat.
- Then thẻ báo cáo có: doanh thu, số đơn, hủy, hoàn theo kênh; chi phí QC, ROAS, chi phí/đơn; tiền vào, tiền ra, dòng tiền ròng;
  các (ngày, kênh) bị "Lệch" so với kế toán/sàn.

**US-09 — Xem báo cáo theo yêu cầu.** Là quản lý, tôi muốn gõ `/baocao 2026-11-20` để xem một ngày bất kỳ.

**US-10 — Đối chiếu số liệu.** Là kế toán, tôi muốn báo cáo tự động được đối chiếu với file kế toán và file sàn.
- Then phát hiện 100% chênh lệch trong `data/expected/` và không báo lệch ở ngày/kênh khớp.

## Nhóm E — Cải tiến liên tục

**US-11 — Góp ý thành yêu cầu tự động hóa.** Là nhân viên, tôi muốn gõ `/gopy` mô tả việc lặp lại, để được xem xét tự động hóa.
- Then AI chuẩn hóa thành 1 hạng mục (tên, bộ phận, mô tả, ước tính số lần/tuần, phút/lần), nguồn "Góp ý bot", trạng thái "Đề xuất";
  bot xác nhận kèm mã hạng mục.

**US-12 — Hướng dẫn tại chỗ.** Là người dùng mới, tôi muốn gõ `/trogiup` để biết bot làm được gì.

## Câu hỏi mở & quyết định (nhật ký BA)
| # | Câu hỏi | Quyết định | Ngày |
|---|---|---|---|
| Q1 | Ngưỡng duyệt chi bao nhiêu? | 5.000.000 đ (giả định, cấu hình được qua `.env`) | |
| Q2 | Đơn hoàn tính vào ngày nào? | Ngày hoàn (BR-03) | |
| Q3 | Hạn thanh toán NCC mặc định? | 30 ngày | |
| Q4 | Đơn hoàn có được tính vào "Doanh thu" ngày hoàn tất không? | Có: "Doanh thu" ngày D gồm mọi đơn có ngày hoàn tất = D (kể cả đơn sau đó hoàn), rồi trừ ở ngày hoàn (BR-03) | 2026-12-05 |
(Claude Code bổ sung các câu hỏi phát sinh khi triển khai.)
