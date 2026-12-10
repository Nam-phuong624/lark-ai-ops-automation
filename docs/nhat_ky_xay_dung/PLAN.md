# PLAN — 11 giai đoạn

Mỗi phase chỉ Done khi **lệnh kiểm tra** đã chạy, kết quả in ra transcript và ghi vào `PROGRESS.md`.

## P0 — Môi trường
- Kiểm tra: `python --version` (≥ 3.10), `node --version`, `lark-cli --version`, skill `lark-base` đã cài
  (`npx skills list` hoặc thư mục skills), `.env` tồn tại và đủ biến trong `.env.example` (in SET/MISSING),
  `lark-cli auth status` (hoặc lệnh tương đương theo skill `lark-shared`) đã đăng nhập đúng tenant,
  `claude -p "ok" --output-format json --model haiku` chạy được (exit 0) **không** có `ANTHROPIC_API_KEY` trong môi trường,
  và thử một lời gọi có `--json-schema` để xác nhận trường `structured_output` hoạt động với phiên bản CLI đang cài.
- Tạo `.venv`, `requirements.txt`, cài đặt. `git init` nếu chưa có.
- Thiếu bất kỳ thứ gì cần con người → `BLOCKERS.md` + dừng.
- **Xong khi**: tất cả kiểm tra in OK.

## P1 — Tài liệu BA bổ sung
- Đọc `docs/00`–`docs/05`. Điền bảng khảo sát as-is giả lập (≥ 4 bộ phận, ≥ 20 bước) vào `data/seed/as_is_survey.csv`
  theo cột của bảng `khao_sat_as_is` trong schema.
- Sinh danh sách ≥ 10 hạng mục tự động hóa với số lần/tuần, phút/lần, độ khó → `data/seed/automation_backlog.csv`.
- **Xong khi**: 2 file tồn tại, đúng cột, số dòng đạt yêu cầu (in `wc`/đếm dòng).

## P2 — Dữ liệu giả lập
- Viết `scripts/gen_data.py` theo `data/README.md` (seed 2026). Sinh: sản phẩm, chiến dịch, chi phí QC, đơn hàng,
  giao dịch ngân hàng, 60 hóa đơn trong `data/inbox/`, nhãn đúng `data/labels/invoices_labels.csv`,
  file xuất số liệu sàn và kế toán có chênh lệch cài sẵn, danh sách chênh lệch kỳ vọng `data/expected/*.json`.
- Unit test cho bộ sinh dữ liệu (chạy hai lần ra kết quả giống nhau).
- **Xong khi**: `python scripts/gen_data.py` chạy OK và `python -m pytest -q tests/test_gen_data.py` pass.

## P3 — Dựng Lark Base
- `scripts/setup_base.py` (gọi lark-cli hoặc SDK): tạo Base "Mẫu Xanh – AI Ops", 11 bảng, trường, liên kết, công thức,
  view và dashboard theo `schema/base_schema.json`. Lưu id vào `config/base_ids.json`. Xóa dòng trống mặc định.
- **Xong khi**: script chạy lại lần 2 không tạo trùng; liệt kê bảng + số trường qua API khớp schema.

## P4 — Nạp dữ liệu
- `scripts/load_data.py`: nạp dữ liệu P1–P2 vào Base theo lô (tôn trọng giới hạn tần suất API, có retry/backoff).
- **Xong khi**: số bản ghi từng bảng trên Base = số dòng nguồn (in bảng so sánh).

## P5 — AI hóa đơn
- `src/aiops/claude_runner.py` theo mục "Gọi AI" trong CLAUDE.md (claude -p, json-schema, cache, timeout, xử lý hết hạn mức).
- `src/aiops/invoice_ai.py` dùng `prompts/invoice_extract_classify.md`, đầu ra JSON theo schema trong prompt,
  có kiểm tra hợp lệ (pydantic), retry khi lỗi, ghi mỗi lần gọi vào bảng `nhat_ky_ai`.
- `scripts/eval_ai.py` chạy 60 hóa đơn, so với nhãn, xuất `reports/ai_eval.md`. Để tiết kiệm hạn mức Pro: thử prompt
  trên 10 hóa đơn trước, chỉ chạy đủ 60 khi đã ổn; mỗi lần sửa prompt thì tăng phiên bản (cache tự tách theo phiên bản).
- **Xong khi**: đạt ngưỡng trong `docs/05_test_plan.md` (TC-AI-01..03).

## P6 — Đối soát & báo cáo
- `reconcile.py`: ghép giao dịch thu ↔ đơn hàng, giao dịch chi ↔ hóa đơn; cập nhật trạng thái; sinh công nợ phải trả.
- `reports.py`: tính KPI theo `docs/04_data_dictionary_kpi.md`, ghi bảng `bao_cao_ngay`, đối chiếu với file kế toán và sàn.
- **Xong khi**: bắt được 100% chênh lệch trong `data/expected/` và không báo động sai (TC-REC-*, TC-RPT-*); pytest pass.

## P7 — Lark Approval
- Tạo định nghĩa phê duyệt "Mẫu Xanh – Duyệt chi hóa đơn" qua API (`POST /open-apis/approval/v4/approvals`) nếu tenant
  cho phép; nếu không, ghi hướng dẫn tạo thủ công vào `BLOCKERS.md` và dừng.
- Đăng ký sự kiện thay đổi trạng thái phê duyệt, cập nhật `trang_thai_duyet` của hóa đơn.
- **Xong khi**: TC-APV-01..03 pass (tạo phiếu thật, duyệt/từ chối được phản ánh về Base — bước bấm duyệt có thể cần
  người dùng: ghi rõ trong BLOCKERS và cung cấp script kiểm tra lại).

## P8 — Bot Lark
- `bot.py` qua long connection: lệnh `/baocao [yyyy-mm-dd]`, `/doisoat`, `/hoadon` (văn bản hoặc file), `/gopy <nội dung>`,
  `/trogiup`; trả lời bằng thẻ tương tác (interactive card). `/gopy` dùng `prompts/feedback_to_backlog.md` để tạo
  hạng mục mới trong `yeu_cau_tu_dong_hoa`.
- Tạo nhóm chat "Mẫu Xanh – AI Ops" và thêm bot (nếu API không cho, ghi BLOCKERS).
- **Xong khi**: TC-BOT-01..05 pass (gửi tin thử bằng API dưới danh nghĩa người dùng qua lark-cli, đọc lại phản hồi của bot).

## P9 — Lịch chạy & E2E
- `scheduler.py`: 5 phút/lần quét `data/inbox/` (mô phỏng "có email hóa đơn"); 1 phút/lần quét giao dịch ngân hàng mới
  (mô phỏng "có tiền vào"); khi đơn chuyển "Hoàn tất" → cập nhật báo cáo; 08:00 hằng ngày gửi thẻ báo cáo vào nhóm.
- `scripts/e2e_demo.py`: chạy kịch bản trong `docs/05_test_plan.md` mục E2E, xuất `reports/e2e_<ngày>.md`.
- **Xong khi**: e2e_demo chạy hết kịch bản, mọi bước PASS.

## P10 — Hoàn thiện & bàn giao
- Viết `docs/06_huong_dan_su_dung.md` (ngắn, có ảnh chụp màn hình nếu lấy được, hoặc mô tả từng bước).
- `scripts/check_secrets.py`: quét repo tìm mẫu khóa/token, xác nhận `.env` nằm trong `.gitignore`.
- `scripts/verify_all.py`: chạy toàn bộ danh sách "Kiểm tra tự động" trong `docs/05_test_plan.md`, in `PASS`/`FAIL`
  từng mục, dòng cuối `ALL CHECKS PASSED` và exit 0 khi tất cả đạt.
- Cập nhật `README.md` mục "Kết quả" với số liệu thật (độ chính xác AI, số chênh lệch bắt được…).
- **Xong khi**: `python scripts/verify_all.py` → `ALL CHECKS PASSED`, `python -m pytest -q` pass.

---

# Mở rộng — Phân hệ Mua hàng – Kho (3 giai đoạn: M1 → M3)

## M1 — Phân tích (CHỈ viết tài liệu, chưa code)
- Viết BRD, 6–8 User Story (Given/When/Then + MoSCoW), quy tắc nghiệp vụ `BR-MK-xx`, Data Dictionary, Ma trận truy vết, Câu hỏi mở & mâu thuẫn tiềm ẩn vào `docs/08_phan_he_mua_hang_kho.md`.
- Vẽ BPMN As-Is & To-Be (5 swimlane, đánh dấu điểm số hóa / tự động hóa / tích hợp bảng cũ) trong `docs/bpmn/mua_hang_kho_bpmn.html` + 4 file `.bpmn`.
- Lưu đặc tả schema mở rộng ở `schema/mua_hang_kho_schema.json` (chưa đụng `base_schema.json` để giữ 29 kiểm tra cũ pass).
- **Xong khi**: Tài liệu, BPMN XML, schema JSON hợp lệ; `pytest` cũ và `check_secrets.py` pass; người dùng duyệt M1 và chốt câu hỏi mở.

## M2 — Xây dựng (chỉ chạy sau khi duyệt M1)
- Mở rộng `scripts/gen_data.py` (seed 2026: 8 NCC, ~40 PO, phiếu nhập, tồn đầu kỳ, file Excel tồn đầu kỳ cố ý bẩn, tình huống lỗi + `data/expected/`).
- Hợp nhất `schema/mua_hang_kho_schema.json` vào `schema/base_schema.json` và chạy `setup_base.py` (5 bảng mới, trường mở rộng, view, 4 khối dashboard).
- Viết code thuần trong `src/aiops/` (`inventory.py`, `purchasing.py`, `three_way_match.py`, script làm sạch tồn đầu kỳ), prompt giải thích lệch mới trong `prompts/`, mở rộng `bot_commands.py` (`/tonkho`, `/muahang`, `/nhapkho`), `scheduler.py`, `approval.py`.
- **Xong khi**: Demo được luồng chính và báo cáo các điểm khác biệt (nếu có) so với M1.

## M3 — Kiểm thử, go-live, đo lường (chỉ chạy sau khi duyệt M2)
- Bổ sung unit test (`pytest`), mở rộng `verify_all.py` và `docs/05_test_plan.md` (giữ nguyên 29 mã cũ + thêm mã mới), kịch bản E2E `reports/e2e_mua_hang_kho_<ngày>.md`, eval AI giải thích lệch.
- Nhật ký lỗi, cập nhật `docs/06_huong_dan_su_dung.md` (Mua hàng & Thủ kho), checklist go-live, kế hoạch hypercare 2 tuần, định nghĩa KPI đo trước/sau, cập nhật `README.md`.
- **Xong khi**: Toàn bộ `pytest`, `verify_all.py` (cũ + mới), E2E và `check_secrets.py` đạt.
