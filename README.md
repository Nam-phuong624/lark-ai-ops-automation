# Lark AI Ops Automation — dự án mẫu cho vị trí BA Tự động hóa AI

Dự án cá nhân mô phỏng đúng công việc trong JD "Business Analyst – Tự động hóa AI & bot trên Lark":
khảo sát quy trình → thiết kế giải pháp AI/bot → dữ liệu & báo cáo → kiểm thử, nghiệm thu → hướng dẫn người dùng.
Toàn bộ chạy trên **dữ liệu giả lập** của một công ty TMĐT hư cấu ("Mẫu Xanh"), trên tenant Lark của chính bạn.

Thư mục này được viết để **Claude Code tự triển khai từ đầu đến cuối bằng `/goal`**. Bạn chỉ làm các bước
bắt buộc phải có con người (tạo app Lark, đăng nhập, cấp quyền) — liệt kê trong `docs/07_setup_thu_cong.md`.

## Hệ thống sẽ có gì

| Thành phần | Mô tả | Nhóm việc trong JD |
|---|---|---|
| Lark Base "Mẫu Xanh – AI Ops" | 11 bảng: sản phẩm, đơn hàng, chiến dịch QC, chi phí QC, giao dịch ngân hàng, hóa đơn, báo cáo ngày, nhật ký AI, hạng mục tự động hóa, khảo sát as-is, công nợ | 1, 3, 6 |
| AI đọc & phân loại hóa đơn | Claude (gọi qua Claude Code `claude -p`, dùng gói Pro) trích xuất trường hóa đơn điện tử + phân loại chi phí, có độ tin cậy và luồng người kiểm tra | 2 |
| Luồng duyệt Lark Approval | Hóa đơn ≥ 5 triệu hoặc AI không chắc chắn → tạo phiếu duyệt; kết quả duyệt cập nhật về Base | 2 |
| Đối soát ngân hàng | Ghép giao dịch tiền vào với đơn hàng, tiền ra với hóa đơn; phần còn lại thành công nợ | 3 + kế toán cơ bản |
| Báo cáo ngày | Doanh thu, số đơn, hủy/hoàn theo kênh; chi phí QC, ROAS, chi phí/đơn; dòng tiền; đối chiếu với số liệu kế toán và số liệu sàn | 3 |
| Bot Lark | Lệnh `/baocao`, `/doisoat`, `/hoadon`, `/gopy`, `/trogiup`; gửi thẻ báo cáo vào nhóm | 2, 5 |
| Bộ tài liệu BA | Đánh giá JD, BRD, user story + tiêu chí nghiệm thu, quy trình as-is/to-be, data dictionary, test plan, hướng dẫn sử dụng | 1, 2, 4, 5, 6 |

## Cách chạy

1. Làm xong **`docs/07_setup_thu_cong.md`** (khoảng 30–45 phút, làm một lần), gồm cả bước chuyển
   `claude-settings.json` thành `.claude/settings.json`.
2. Mở terminal tại thư mục này, chạy `claude` (Claude Code **v2.1.139 trở lên**).
3. Bật auto mode (`Shift+Tab` tới khi thấy *auto*) để các lượt chạy không phải chờ bạn bấm duyệt.
4. Mở `GOAL.md`, copy nguyên dòng lệnh `/goal ...` và dán vào Claude Code.
5. Theo dõi tiến độ trong `PROGRESS.md`. Nếu Claude Code dừng vì cần bạn, đọc `BLOCKERS.md`, xử lý, rồi dán lại lệnh `/goal`.

Kiểm tra trạng thái goal bất cứ lúc nào: `/goal`. Dừng: `/goal clear`.

## Cấu trúc thư mục

```
CLAUDE.md            Quy tắc làm việc cho Claude Code (đọc trước mọi thứ)
GOAL.md              Lệnh /goal để dán vào Claude Code
PLAN.md              11 giai đoạn P0–P10, mỗi giai đoạn có tiêu chí xong
PROGRESS.md          Claude Code ghi tiến độ + bằng chứng
BLOCKERS.md          Việc cần bạn làm (nếu có)
docs/                Tài liệu BA (00–07)
schema/              Cấu trúc Base (bảng, trường, view)
prompts/             Câu lệnh cho AI (phân loại hóa đơn, gom góp ý)
data/                Đặc tả dữ liệu giả lập (dữ liệu do Claude Code sinh ra)
claude-settings.json Quyền cho Claude Code (chặn đọc .env) — chuyển thành .claude/settings.json
.env.example         Mẫu biến môi trường — copy thành .env và điền
```

## Chi phí và an toàn

- Chi phí: Lark gói miễn phí (kiểm tra giới hạn Base/Approval của gói bạn dùng) và **hạn mức gói Claude Pro** — không cần
  API key. Cả việc Claude Code xây dự án lẫn các lời gọi AI của dự án (`claude -p`, model Haiku, có cache) đều trừ vào
  hạn mức Pro, nên `/goal` có thể tạm dừng khi chạm giới hạn 5 giờ/tuần; đợi reset rồi chạy tiếp.
- Khi phỏng vấn: nói rõ bản demo chạy AI qua Claude Code CLI cho tiện thử nghiệm cá nhân; triển khai thật cho doanh nghiệp
  sẽ dùng Claude API (chỉ cần thay `claude_runner.py`).
- Chỉ dùng tenant Lark thử nghiệm của bạn, không dùng tenant công ty.
- Không bao giờ commit `.env`. `.claude/settings.json` đã chặn Claude Code đọc file này.

## Kết quả (đo thật trên tenant Lark thử nghiệm, dữ liệu giả lập — 2026-12-06)

`python scripts/verify_all.py` → **29/29 mục PASS, `ALL CHECKS PASSED`** (đúng danh sách docs/05 mục 1, gọi API Lark thật).

| Hạng mục | Kết quả |
|---|---|
| Lark Base "Mẫu Xanh – AI Ops" | 11 bảng, 128 trường, 15 view, dashboard 7 khối; nạp 1.842 đơn, 532 dòng chi phí QC, 297 giao dịch, 60 hóa đơn (khớp 100% file nguồn) |
| AI đọc hóa đơn (`claude -p`, Haiku, gói Pro) | 60 hóa đơn: số HĐ / MST / tổng tiền **100%**, danh mục **100%**, 8/8 hóa đơn khó được gắn "cần kiểm tra"; 50/60 không cần sửa; mỗi lần gọi AI có 1 dòng Nhật ký AI |
| Lark Approval | Định nghĩa "Mẫu Xanh – Duyệt chi hóa đơn" tạo qua API; 19/19 hóa đơn thỏa BR-01 có phiếu, 0 phiếu thừa; kết quả duyệt/từ chối về Base trong ≤ 1 phút |
| Đối soát ngân hàng | Tự khớp 240/240 giao dịch thu (100%), 0 khớp sai; 5/5 giao dịch gộp đơn; 30/30 ca chi/công nợ |
| Báo cáo ngày | 2.365 giá trị KPI khớp tính lại độc lập bằng pandas (sai số 0 đ); bắt 6/6 chênh lệch kế toán và 5/5 chênh lệch sàn, 0 báo sai |
| Bot Lark (long connection) | `/trogiup`, `/baocao`, `/doisoat` trả lời 2–5 giây; `/hoadon`, `/gopy` (có AI) 6–13 giây; `/gopy` tạo hạng mục backlog đủ trường |
| Lịch chạy | TR-01 (5 phút), TR-03/TR-04/TR-05 (1 phút), SC-01 08:00, SC-02 08:05 |
| E2E | 6/6 bước PASS (`reports/e2e_20261206.md`), dữ liệu thử tự dọn sau khi chạy |
| Bảo mật | `check_secrets.py` PASS; không dùng API key/thư viện anthropic (quét mã 0 vi phạm) |

Chạy hệ thống: `python scripts/run_bot.py` (bot) và `python scripts/run_scheduler.py` (lịch) — mỗi lệnh một cửa sổ.
Hướng dẫn người dùng: `docs/06_huong_dan_su_dung.md`. Bằng chứng: `reports/ai_eval.md`, `reports/e2e_*.md`, `PROGRESS.md`.

## Sau khi xong: đưa vào CV

Gợi ý (chỉ ghi khi đã chạy được thật, và luôn ghi rõ "dữ liệu giả lập"):

- Khảo sát quy trình as-is của 4 bộ phận (giả lập), lượng hóa thời gian thao tác thủ công để xếp ưu tiên 10+ hạng mục tự động hóa.
- Thiết kế và triển khai Lark Base 11 bảng, bot Lark và luồng Lark Approval cho quy trình duyệt hóa đơn đầu vào.
- Viết prompt có cấu trúc cho Claude trích xuất và phân loại hóa đơn điện tử, đạt độ chính xác 100% (số HĐ, MST, tổng tiền, danh mục) trên 60 hóa đơn kiểm thử.
- Tự động hóa báo cáo ngày (doanh thu, hủy/hoàn, ROAS, dòng tiền) và đối soát ngân hàng, phát hiện 100% chênh lệch cài sẵn so với số liệu kế toán và sàn.
