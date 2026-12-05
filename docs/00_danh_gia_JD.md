# 00 — Đánh giá JD và phạm vi dự án

JD: Business Analyst – Tự động hóa AI & bot trên Lark (doanh nghiệp TMĐT đa kênh).
Mục tiêu dự án: tạo bằng chứng làm được **từng nhóm việc** trong JD, trên dữ liệu giả lập.

## 1. Yêu cầu công việc → thành phần dự án → bằng chứng

| # | Yêu cầu trong JD | Thành phần dự án | Bằng chứng (artifact) |
|---|---|---|---|
| 1.1 | Ghi quy trình as-is, chỉ ra thao tác lặp, điểm nghẽn, chỗ dễ sai | Bảng `khao_sat_as_is`, docs/03 | Sơ đồ as-is, bảng khảo sát ≥ 20 bước |
| 1.2 | Đo thời gian, khối lượng thủ công để chọn việc tự động hóa trước | Bảng `yeu_cau_tu_dong_hoa` với công thức giờ tiết kiệm và điểm ưu tiên | View "Ưu tiên" sắp xếp theo điểm |
| 1.3 | Vẽ quy trình mới: phần AI làm, bot làm, người duyệt | docs/03 sơ đồ to-be có 4 làn: Người, Bot, AI, Lark Approval | Mermaid swimlane |
| 2.1 | Yêu cầu nghiệp vụ, user story, tiêu chí nghiệm thu cho bot/luồng/skill AI | docs/01, docs/02 | 12 user story có Given/When/Then |
| 2.2 | Prompt, mẫu xử lý, quy tắc phân loại cho AI | `prompts/invoice_extract_classify.md`, `prompts/feedback_to_backlog.md` | Prompt có cấu trúc, schema JSON đầu ra, quy tắc phân loại |
| 2.3 | Trigger (tiền vào, email hóa đơn, đơn hoàn tất, người dùng yêu cầu) và lịch chạy | `scheduler.py`, docs/03 bảng trigger | Đủ 4 loại trigger + lịch 08:00 |
| 2.4 | Luồng duyệt Lark Approval, cấu trúc Lark Base, menu/thao tác nhanh bot | Approval "Mẫu Xanh – Duyệt chi hóa đơn", Base 11 bảng, lệnh bot | Phiếu duyệt thật, Base thật, bot trả lời thật |
| 3.1 | Nguồn dữ liệu, trường, quy tắc ghép SKU – kênh – chiến dịch | docs/04 mục 3 | Quy tắc ghép + test |
| 3.2 | Chỉ số: doanh thu, số đơn, hủy/hoàn theo kênh; chi phí QC, ROAS, chi phí/đơn; dòng tiền ngày | Bảng `bao_cao_ngay`, dashboard | Báo cáo tự động mỗi ngày |
| 3.3 | Kiểm tra báo cáo tự động so với số liệu kế toán và sàn | `reports.py` đối chiếu file kế toán/sàn có chênh lệch cài sẵn | Bắt 100% chênh lệch kỳ vọng |
| 4.1 | Phối hợp kỹ sư, trả lời câu hỏi nghiệp vụ | docs/02 mục "Câu hỏi mở & quyết định" | Nhật ký quyết định |
| 4.2 | Kịch bản kiểm thử, chạy thử dữ liệu thật, nghiệm thu | docs/05, `e2e_demo.py` | Báo cáo E2E |
| 4.3 | Theo dõi lỗi, ngoại lệ, tỷ lệ AI xử lý đúng | Bảng `nhat_ky_ai`, `reports/ai_eval.md` | Tỷ lệ đúng theo trường, theo danh mục |
| 5.1 | Hướng dẫn sử dụng ngắn gọn, đào tạo dùng bot và Claude | docs/06, lệnh `/trogiup` | Hướng dẫn 1–2 trang |
| 5.2 | Thu phản hồi, gom thao tác lặp mới thành yêu cầu tự động hóa | Lệnh `/gopy` → AI chuẩn hóa → hạng mục mới trong backlog | Bản ghi backlog nguồn "Góp ý bot" |
| 6.1 | Danh sách hạng mục, ưu tiên, tiến độ; báo cáo định kỳ | Bảng `yeu_cau_tu_dong_hoa` + view Kanban | View theo trạng thái |
| 6.2 | Lưu tài liệu quy trình, quy tắc dữ liệu, thư viện skill AI | `docs/`, `prompts/` (thư viện prompt có phiên bản) | Repo có cấu trúc |

## 2. Yêu cầu ứng viên → mức dự án chứng minh được

| Yêu cầu | Dự án chứng minh? | Ghi chú cho phỏng vấn |
|---|---|---|
| Tốt nghiệp CNTT/HTTTQL/Kế toán… | Không liên quan | Đã đạt (CNTT) |
| ≥ 2 năm BA / triển khai ERP, kế toán, OMS, CRM | **Không** | Dự án không thay được kinh nghiệm; nói rõ là dự án cá nhân, dữ liệu giả lập |
| Kế toán cơ bản: thu/chi, công nợ, hóa đơn điện tử, đối soát ngân hàng | **Một phần** | Có thu/chi, công nợ phải trả, trường hóa đơn điện tử, đối soát ngân hàng. Chưa có hạch toán, công nợ phải thu đầy đủ, báo cáo thuế |
| Mô tả quy trình bằng sơ đồ, viết tài liệu yêu cầu | Có | docs/01–03 |
| Excel/Google Sheets: tra cứu, pivot, làm sạch | Một phần | Có thể xuất báo cáo kèm file Excel có pivot nếu muốn bổ sung |
| Dùng AI cho công việc thật, viết câu lệnh có cấu trúc | Có | Prompt + đánh giá độ chính xác + nhật ký AI |
| Giao tiếp với người không chuyên kỹ thuật | Một phần | Hướng dẫn sử dụng, thông điệp bot bằng ngôn ngữ đời thường |
| Đọc hiểu tiếng Anh | Gián tiếp | Tài liệu Lark/Claude bằng tiếng Anh |
| Tư duy quy trình, ý thức bảo mật dữ liệu tài chính, nhân sự | Có | Không gửi dữ liệu thật cho AI, phân quyền Base, chặn đọc bí mật |

## 3. Ngoài phạm vi
- Kết nối email thật, ngân hàng thật, API sàn thật (Shopee/TikTok/Lazada): mô phỏng bằng file và bản ghi giả lập.
- Hạch toán kế toán, báo cáo thuế.
- Triển khai server thường trực trên cloud: chạy trên máy cá nhân.
