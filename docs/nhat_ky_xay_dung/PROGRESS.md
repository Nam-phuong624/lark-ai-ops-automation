# PROGRESS

Claude Code cập nhật file này sau mỗi phase. Mẫu cho mỗi phase:

```
## Px — <tên> — Done | Đang làm | Bị chặn
- Thời gian: yyyy-mm-dd hh:mm
- Đã làm: ...
- Lệnh kiểm tra: `...`
- Kết quả: ... (rút gọn, không chứa bí mật)
```

| Phase | Trạng thái |
|---|---|
| P0 Môi trường | Done |
| P1 Tài liệu BA bổ sung | Done |
| P2 Dữ liệu giả lập | Done |
| P3 Dựng Lark Base | Done |
| P4 Nạp dữ liệu | Done |
| P5 AI hóa đơn | Done |
| P6 Đối soát & báo cáo | Done |
| P7 Lark Approval | Done |
| P8 Bot Lark | Done |
| P9 Lịch chạy & E2E | Done |
| P10 Hoàn thiện & bàn giao | Done |
| M1 Phân tích Mua hàng – Kho | Done (Đã duyệt 2026-12-10) |
| M2 Xây dựng Mua hàng – Kho | Done (Đã duyệt kèm 7 điểm hoàn thiện) |
| M3 Kiểm thử & Go-live Mua hàng – Kho | Done (tự động 39/39 + 66 pytest + E2E PASS; chờ kiểm tra tay B7 `TR-MK-03`) |

## P0 — Môi trường — Done
- Thời gian: 2026-12-05
- Đã làm: kiểm tra công cụ, skill, `.env` (chỉ SET/MISSING), auth lark-cli, `claude -p` (thường + `--json-schema`);
  tạo `.venv` (Python 3.14.10), cài `requirements.txt`; `git init`; thêm `scripts/check_env.py` (chạy lại toàn bộ
  kiểm tra P0, in OK/THIẾU, exit 0 khi đủ).
- Lệnh kiểm tra: `.venv\Scripts\python.exe scripts/check_env.py`
- Kết quả:
  - OK: python 3.14.10; node v22.17.0; lark-cli 1.0.100; skill `lark-base` (+ các `lark-*`) ở `~/.claude/skills`;
    `.env` tồn tại, trong `.gitignore`, không có `ANTHROPIC_API_KEY`; `lark-cli auth status --verify`: user ready
    (token valid), bot ready, brand `lark`; bot "Mẫu Xanh AI Ops" (app trong `.env`) tìm thấy trong tenant của user;
    `claude -p "ok" --model haiku` exit 0 không có `ANTHROPIC_API_KEY`; `--json-schema` trả `structured_output`;
    `.venv` import đủ lark-oapi 1.9.0, python-dotenv, pandas 3.1.2, apscheduler 3.11.3, pydantic 2.14.4, pytest 9.2.0;
    git đã init.
  - THIẾU (lần chạy đầu): `LARK_OWNER_EMAIL`, `CLAUDE_CLI_PATH`, `CLAUDE_CLI_MODEL`, `CLAUDE_CLI_TIMEOUT_SEC` → B1.
    Lần chạy lại (`check_env.py --skip-claude`): `LARK_OWNER_EMAIL` đã SET; còn thiếu 3 biến `CLAUDE_CLI_*`.
  - B2 (cách gọi AI): người dùng chọn A — `claude -p`. Tài liệu trên đĩa vốn đã thống nhất theo A; B2 là báo nhầm,
    không cần sửa tài liệu. `.env` còn 2 biến thừa `AIOPS_ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` (khuyến nghị xóa).
- Chốt P0 (2026-12-05, sau khi người dùng xử lý B1): `.venv\Scripts\python.exe scripts/check_env.py` →
  tất cả mục [OK], gồm `.env` đủ 14 biến, `claude -p` exit 0, `--json-schema` → `structured_output={'ok': True}`;
  dòng cuối `KẾT QUẢ P0: TẤT CẢ OK`, exit 0.
- Ghi chú cho các phase sau:
  - lark-cli đăng nhập bằng app riêng của CLI, **khác** app "Mẫu Xanh AI Ops" trong `.env` (cùng tenant). Base tạo bằng
    lark-cli (user) sẽ thuộc user; bot Python (app `.env`) cần được cấp quyền vào Base/nhóm chat ở P3–P8.
  - App `.env` lấy được tenant_access_token, bot đã kích hoạt; chưa có scope `tenant:tenant:readonly` (không cần).
  - Console Windows dùng cp1252: script Python phải `sys.stdout.reconfigure(encoding="utf-8")` hoặc chạy với `PYTHONUTF8=1`.

## P1 — Tài liệu BA bổ sung — Done
- Thời gian: 2026-12-05
- Đã làm: đọc docs/00–05; viết `data/seed/as_is_survey.csv` (24 bước, 5 bộ phận, 4 quy trình) và
  `data/seed/automation_backlog.csv` (12 hạng mục, nguồn "Khảo sát", có số lần/tuần, phút/lần, độ khó).
- Lệnh kiểm tra: đối chiếu header + giá trị lựa chọn với `schema/base_schema.json` (Python inline).
- Kết quả: `as_is_survey.csv: 24 dòng (cần ≥ 20) | cột khớp schema: True | bộ phận: 5 | giá trị chọn sai: 0`;
  `automation_backlog.csv: 12 dòng (cần ≥ 10) | cột khớp schema: True | bộ phận: 5 | giá trị chọn sai: 0`.

## P2 — Dữ liệu giả lập — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/kpi.py` (gán chiến dịch + KPI ngày–kênh, hàm thuần); `scripts/gen_data.py` (seed 2026, ngày neo
  2026-12-04 lưu ở `data/seed/_anchor_date.txt`); `tests/test_gen_data.py` (7 test).
- Lệnh kiểm tra: `python scripts/gen_data.py` và `python -m pytest -q tests/test_gen_data.py`
- Kết quả: 30 SP, 12 chiến dịch (2 đã kết thúc), 917 dòng chi phí QC, 3.030 đơn, 471 giao dịch ngân hàng, 60 hóa đơn
  (8 khó, 12 ≥ 5 triệu, mỗi danh mục ≥ 5), 6 chênh lệch kế toán, 5 chênh lệch sàn, ca ngân hàng 15/5/5/5 + 25 chi trả
  đúng + 2 trả 2 lần + 4 công nợ quá hạn. `7 passed` (gồm chạy 2 lần → mọi file giống hệt từng byte).
- Ghi chú: số giao dịch ngân hàng 471 (README ghi "~700", là ước lượng): tiền vào chỉ gồm đơn Website chuyển khoản
  + tiền sàn đối soát theo tuần, tiền ra chỉ gồm trả NCC theo hóa đơn — không thêm giao dịch "nhiễu" để giữ ca kiểm
  thử đối soát rõ ràng. Mã đơn bắt đầu từ MX200001; `MX123456` để dành cho kịch bản E2E (docs/05 mục 3).

## P3 — Dựng Lark Base — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/larkcli.py` (gọi lark-cli qua node, đọc hợp đồng JSON, retry), `src/aiops/base_schema.py`
  (ánh xạ kiểu logic → trường Lark), `src/aiops/base_repo.py`, `scripts/setup_base.py` (Base, 11 bảng, trường thường
  → liên kết → công thức, 15 view có lọc/sắp xếp/nhóm, dashboard "Tổng quan vận hành" 7 khối), `src/aiops/checks_base.py`
  + `scripts/check_base.py` (TC-BASE-01..03). Id lưu ở `config/base_ids.json` (gitignore).
- Lệnh kiểm tra: `python scripts/setup_base.py` (lần 2) và `python scripts/check_base.py`
- Kết quả: lần 2 `Số thay đổi lần chạy này: 0`; `PASS TC-BASE-01 Base 'Mẫu Xanh – AI Ops', 11 bảng`;
  `PASS TC-BASE-02 128 trường đối chiếu; sai/thiếu: 0`; `PASS TC-BASE-03 15 view + 1 dashboard / 7 khối; thiếu: 0`.
- Điều chỉnh schema (không phải docs/00–05): thêm trường chính "Mã công nợ" cho bảng Công nợ phải trả (Lark không cho
  trường liên kết làm trường chính); thêm trường công thức "Điểm đúng" ở Nhật ký AI để dashboard tính "Tỷ lệ AI đúng".
  Múi giờ Base = `Asia/Bangkok` (API từ chối `Asia/Ho_Chi_Minh`; cùng UTC+7, không có giờ mùa hè).

## P4 — Nạp dữ liệu — Done
- Thời gian: 2026-12-05
- Đã làm: `scripts/load_data.py` (lô ≤ 200, tuần tự, retry/backoff trong `larkcli.run`, chống trùng theo khóa chính,
  `--reset` xóa dữ liệu nền cũ trong Base của dự án). Đơn hàng liên kết SKU + chiến dịch đã gán theo docs/04 mục 3.
- Lệnh kiểm tra: `python scripts/load_data.py --reset` rồi chạy lại `python scripts/load_data.py` (không tạo thêm).
- Kết quả: san_pham 30/30, chien_dich_qc 12/12, chi_phi_qc 532/532, don_hang 1842/1842, giao_dich_ngan_hang 297/297,
  khao_sat_as_is 24/24, yeu_cau_tu_dong_hoa 12/12 — tất cả BẰNG. Lần 2 không tạo bản ghi mới.
- Sự cố: lần nạp đầu (3.030 đơn) bị `800040832 The target table has reached the record limit` ở đúng 2.000 bản ghi →
  rút kỳ dữ liệu (xem "Thay đổi yêu cầu").

## P5 — AI hóa đơn — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/config.py`, `src/aiops/claude_runner.py` (module duy nhất gọi AI: `claude -p` + `--json-schema`,
  đọc `structured_output`, retry ≤ 2, cache `.ai_cache/`, sổ ghi `calls.jsonl`, phát hiện hết hạn mức, chạy tuần tự),
  `src/aiops/invoice_ai.py` (pydantic, ẩn SĐT/email theo BR-06, quy tắc kiểm tra: MST, số học, prompt injection, ký tự lạ
  trong số, chữ mờ, độ tin cậy; BR-01), `src/aiops/ai_log.py` (đồng bộ sổ ghi → bảng Nhật ký AI, 1 dòng/lần gọi),
  `scripts/eval_ai.py`, `tests/test_invoice_ai.py` (20 test, runner giả — không gọi claude thật).
- Kiểm chứng cách ly: chạy `claude -p` trong `.ai_sandbox/` vẫn nạp CLAUDE.md dự án (thư mục cha) → thêm
  `--setting-sources ""`; kiểm lại: ngữ cảnh không còn CLAUDE.md (token ngữ cảnh 5.390 → 1.119).
- Lệnh kiểm tra: `python scripts/eval_ai.py --limit 10 --no-base` (thử 10 HĐ) rồi `python scripts/eval_ai.py` (60 HĐ).
- Kết quả: 10 HĐ: 10/10 đúng. 60 HĐ (prompt v1.0, haiku): TC-AI-01 số HĐ 100%, MST 100%, tổng tiền 100%;
  TC-AI-02 danh mục 100%; TC-AI-03 8/8 HĐ khó được gắn cần kiểm tra; không cần sửa 50/60; 60 lời gọi thật, chi phí
  quy đổi ≈ 0,064 USD (gói Pro, không bị trừ tiền); bảng Nhật ký AI +60 dòng = 60 lần gọi. Báo cáo: `reports/ai_eval.md`.

## P6 — Đối soát & báo cáo — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/inbox.py` (TR-01: inbox → AI → hoa_don, chống trùng theo khóa, chuyển `processed/`; nạp 60 HĐ:
  41 "Không cần duyệt", 19 "Chờ duyệt", 10 cần kiểm tra), `src/aiops/reconcile.py` (Thu: mã đơn bẩn/gộp/lệch/không thấy +
  tiền sàn đối soát theo kỳ; Chi: MST/NCC + số HĐ + số tiền, trả nhiều lần; HĐ chưa duyệt → "Cần kiểm tra" (BR-02);
  công nợ phải trả + số ngày quá hạn), `src/aiops/reports.py` (KPI từ Base, đối chiếu kế toán/sàn BR-05, ghi
  bao_cao_ngay chỉ phần thay đổi), `src/aiops/kpi_pandas.py` (tính lại độc lập bằng pandas), `src/aiops/checks_p6.py`,
  `tests/test_reconcile_reports.py` (7 test).
- Lệnh kiểm tra: chạy `run_reconcile` + `run_reports` 2 lần trên Base, rồi `check_reconcile` + `check_reports`
  (gọi API Lark thật); `python -m pytest -q`.
- Kết quả: lần 2 cập nhật 0. PASS TC-REC-01 tự khớp 240/240 = 100%, khớp sai 0; PASS TC-REC-02 5/5 gộp đơn;
  PASS TC-REC-03 30 ca chi/công nợ; PASS TC-RPT-01 2.365 giá trị KPI = pandas, sai số 0 đ; PASS TC-RPT-02 6/6, báo sai 0;
  PASS TC-RPT-03 5/5, báo sai 0; PASS TC-RPT-04. pytest: 34 passed.

## P7 — Lark Approval — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/lark_client.py` (Open API bằng app .env, tenant token), `src/aiops/chat.py` (nhóm
  "Mẫu Xanh – AI Ops" tạo bằng danh tính người dùng + mời bot; lấy open_id người dùng **theo app .env** qua thông tin
  nhóm vì app thiếu quyền contact), `src/aiops/approval.py` (tạo định nghĩa qua `POST /approval/v4/approvals` — tenant
  cho phép; người duyệt Personal = chủ nhóm; ánh xạ custom_id → id widget Lark sinh ra; phiếu có uuid theo khóa HĐ +
  record_id (idempotent, lỗi 60012 → đọc lại phiếu); đồng bộ trạng thái bằng `GET instances/:code` mỗi phút (TR-05) +
  xử lý sự kiện `approval_instance` trong bot; đăng ký subscribe), `src/aiops/checks_p7.py`, `scripts/run_approval.py`,
  `tests/test_approval.py` (6 test). Đặc tả API lấy từ open.larksuite.com (approval-v4 approval/create, instance/create,
  instance/get, instance/cancel, event approval-instance).
- Lệnh kiểm tra: `python scripts/run_approval.py`.
- Kết quả: định nghĩa `0EAFFEBA…` ACTIVE; tạo 19 phiếu thật (1 thử + 18), gọi lại → cùng mã (không trùng).
  PASS TC-APV-01; PASS TC-APV-02 (19/19 HĐ thỏa BR-01 có phiếu, 41 HĐ không thỏa không có phiếu);
  Sau khi người dùng duyệt/từ chối (B3), 2026-12-06 chạy `python scripts/run_approval.py --check`: đồng bộ 3 phiếu
  (Đã duyệt 2, Từ chối 1) → PASS TC-APV-01, PASS TC-APV-02, PASS TC-APV-03 "Đã duyệt 2, Từ chối 1, lệch 0".

## P8 — Bot Lark — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/bot.py` (long connection lark-oapi, hàng đợi xử lý tuần tự, chống xử lý trùng theo message_id,
  trả lời bằng thẻ tương tác + nút "Mở Base", đọc file .txt đính kèm, heartbeat `logs/bot.heartbeat`),
  `src/aiops/bot_commands.py` (5 lệnh), `src/aiops/backlog.py` (`/gopy` qua `claude -p` + prompts/feedback_to_backlog.md,
  pydantic, mã HMxxx), `src/aiops/checks_bot.py` + `scripts/check_bot.py` (gửi lệnh thật dưới danh nghĩa người dùng,
  đọc trả lời của bot, đo thời gian, đối chiếu Base), `scripts/run_bot.py`, `tests/test_bot_backlog.py` (12 test).
  Nhóm "Mẫu Xanh – AI Ops" đã tạo, bot đã ở trong nhóm.
- Lệnh kiểm tra đã chạy: probe long connection (kết nối OK); chạy 5 bộ xử lý lệnh trên Base thật và gửi thẻ vào nhóm
  (`/trogiup` 0 s, `/baocao 2026-11-20` 1,5 s, `/doisoat` 4 s, `/hoadon` 12,7 s có gọi AI, `/gopy` 13,7 s có gọi AI →
  tạo HM013) — mọi thẻ gửi thành công (code 0); `python scripts/check_bot.py` → FAIL vì lark-cli thiếu quyền
  `im:message.send_as_user` (BLOCKERS B4). 2026-12-06 sau B4: gửi tin dưới danh nghĩa người dùng OK nhưng bot
  (long connection đã kết nối) không nhận sự kiện `im.message.receive_v1` → 6 mục FAIL "không có trả lời";
  cần cấu hình sự kiện trong Developer Console (BLOCKERS B5). Sửa thêm: đọc `create_time` dạng chuỗi của lark-cli.
- Kết quả sau B5 (2026-12-06), `python scripts/check_bot.py`: PASS TC-BOT-01 `/trogiup` 2,2 s; PASS TC-BOT-02
  `/baocao 2026-11-20` 2,4 s khớp bao_cao_ngay; PASS TC-BOT-03 `/doisoat` 5,1 s (Khớp 287, Lệch 5, Không tìm thấy 5);
  PASS TC-BOT-04 `/hoadon` 6,1 s, có tin "Đang đọc hóa đơn…", HĐ 0099001 vào Base nguồn Bot; PASS TC-BOT-05 `/gopy`
  6,2 s; PASS TC-BKL-01 (HM014: nguồn Góp ý bot, Đề xuất, đủ trường).

## P9 — Lịch chạy & E2E — Done
- Thời gian: 2026-12-05
- Đã làm: `src/aiops/scheduler.py` + `scripts/run_scheduler.py` (APScheduler: TR-01 5 phút, TR-03/TR-04/TR-05 1 phút,
  SC-01 08:00, SC-02 08:05; `--list`, `--once`), `scripts/e2e_demo.py` (6 bước docs/05 mục 3, dọn dữ liệu thử: xóa đơn,
  giao dịch, hóa đơn, dòng báo cáo, hạng mục; rút phiếu thử — đã kiểm: phiếu thử chuyển CANCELED).
- Lệnh kiểm tra: `python scripts/run_scheduler.py --list`, `--once TR-05 TR-03 TR-01`, `--once TR-04 SC-02`,
  `python scripts/e2e_demo.py --wait 0`.
- Kết quả: 6 việc đăng ký đúng lịch (TC-SCH-01 PASS). E2E: PASS bước 1 (MX123456 Mới → Hoàn tất, doanh thu Website
  +420.000 đ đúng), PASS bước 2 (Thu "thanh toan mx 123456" → Khớp, đơn Đã thu tiền); bước 3 AI đọc đúng 7.500.000 đ,
  tạo phiếu PENDING nhưng chưa có phiếu đã duyệt (B3); bước 4 phụ thuộc bước 3; bước 5–6 cần B4.
- Sửa: `bot_alive` kiểm heartbeat + PID tiến trình, script kiểm tra xóa heartbeat khi tắt bot (trước đó E2E tưởng bot
  còn chạy nên bước 5–6 không có trả lời).
- Kết quả cuối (2026-12-06, chạy trong verify_all): **TC-E2E-01 PASS 6/6** — đơn MX123456 +420.000 đ doanh thu Website;
  Thu "thanh toan mx 123456" Khớp; HĐ 7.500.000 đ AI đọc đúng, phiếu PENDING, dùng phiếu đã duyệt sẵn (HĐ 0060009);
  Chi 1.036.800 đ → hết công nợ; `/baocao 2026-12-06` 2,8 s phản ánh đủ; `/gopy` 13,3 s tạo HM016; dữ liệu thử đã dọn,
  phiếu thử rút (CANCELED). Báo cáo: `reports/e2e_20261206.md`.

## P10 — Hoàn thiện & bàn giao — Done
- Thời gian: 2026-12-05
- Đã làm: `docs/06_huong_dan_su_dung.md`, `scripts/check_secrets.py`, `scripts/verify_all.py` (29 mã, đối chiếu tự
  động với bảng docs/05 mục 1), `src/aiops/checks_misc.py`; `claude_runner.smoke_test()` để `check_env.py` cũng gọi
  `claude -p` qua claude_runner (TC-AI-05).
- Lệnh kiểm tra: `python scripts/verify_all.py`; `python scripts/check_secrets.py`; `python -m pytest -q`.
- Kết quả: verify_all **21/29 PASS** (ENV, BASE×3, DATA, AI×5, REC×3, RPT×4, APV-01/02, SCH, SEC);
  FAIL: TC-APV-03 (B3), TC-BOT-01..05 + TC-BKL-01 (B4), TC-E2E-01 (B3+B4). check_secrets: PASS. pytest: 49 passed.
- Kết quả cuối (2026-12-06, sau B3–B5): `python scripts/verify_all.py` → **29/29 PASS, `ALL CHECKS PASSED`, exit 0**
  (583 s); `python scripts/check_secrets.py` → PASS; `python -m pytest -q` → 49 passed. README mục "Kết quả" đã cập nhật.

## M1 — Phân tích (Phân hệ Mua hàng – Kho) — Chờ duyệt
- Thời gian: 2026-12-10
- Đã làm:
  - `docs/08_phan_he_mua_hang_kho.md`: BRD, 8 User Story (Given/When/Then + MoSCoW), quy tắc nghiệp vụ `BR-MK-01..10`, Data Dictionary, Ma trận truy vết `US → BR-MK → TC`, và 7 câu hỏi mở / mâu thuẫn tiềm ẩn (`Q-MK-01..07`).
  - `docs/bpmn/mua_hang_kho_bpmn.html` + 4 file `.bpmn` (`mk0` As-Is + `mk1..mk3` To-Be) đủ 5 swimlane (Hệ thống/Bot, Mua hàng, Quản lý duyệt, Thủ kho, Kế toán), đánh dấu `[Số hóa]`, `[Tự động]`, `[Tích hợp cũ]`, `[Điểm nghẽn]`; cập nhật `docs/bpmn/README.md` và liên kết trong `docs/03_quy_trinh_as_is_to_be.md`.
  - `schema/mua_hang_kho_schema.json`: đặc tả 5 bảng mới (`nha_cung_cap`, `don_mua_hang`, `chi_tiet_po`, `phieu_nhap_kho`, `the_kho`), trường mở rộng (`san_pham`, `hoa_don`, `nhat_ky_ai`) và 4 khối dashboard mới (tách riêng trong M1 để giữ 29 kiểm tra `verify_all.py` không bị vỡ).
- Lệnh kiểm tra: kiểm tra cú pháp JSON (`schema/mua_hang_kho_schema.json`), XML (`docs/bpmn/mk*.bpmn`), `.venv\Scripts\python -m pytest -q`, `.venv\Scripts\python scripts\check_secrets.py`.
- Kết quả: 4 file `.bpmn` XML hợp lệ; `schema/mua_hang_kho_schema.json` hợp lệ; `pytest` cũ 49 passed; `check_secrets.py` PASS. Người dùng đã duyệt M1 và chốt `Q-MK-01..07` (2026-12-10).
- Ước tính số dòng 5 bảng mới (mốc cutover = `_anchor_date` theo `Q-MK-04`, đảm bảo ≤ 2.000 dòng/bảng):
  - `nha_cung_cap`: 8 dòng nền + 1 E2E ≈ **9 dòng** (< 2.000)
  - `don_mua_hang`: 40 PO giả lập + 2 PO test/E2E ≈ **42 dòng** (< 2.000)
  - `chi_tiet_po`: ~100 dòng chi tiết của 40 PO + ~4 dòng test/E2E ≈ **104 dòng** (< 2.000)
  - `phieu_nhap_kho`: ~45 dòng nhập kho tương ứng + ~4 dòng test/E2E ≈ **49 dòng** (< 2.000)
  - `the_kho`: 30 dòng `Tồn đầu kỳ` (mốc cutover) + ~35 dòng nhập/xuất/kiểm kê hậu cutover + ~6 dòng E2E ≈ **71 dòng** (dự phòng vận hành thêm < 300 dòng, rất xa trần 2.000 dòng).

## M2 — Xây dựng (Phân hệ Mua hàng – Kho) — Chờ duyệt
- Thời gian: 2026-12-10
- Đã làm:
  - Hợp nhất schema vào `schema/base_schema.json` (16 bảng, 185 trường, 23 view, 11 khối dashboard); sửa `src/aiops/base_schema.py`, `src/aiops/checks_base.py`, `scripts/setup_base.py` (thêm hỗ trợ cập nhật lựa chọn `single_select`).
  - Mở rộng `scripts/gen_data.py` + `scripts/gen_mk_data.py`: sinh 8 NCC, 40 PO, 79 dòng chi tiết PO, 68 dòng phiếu nhập kho, file Excel tồn đầu kỳ cố ý bẩn `data/seed/ton_dau_ky_ban.xlsx` (38 dòng, 8 dòng lỗi), 10 hóa đơn Mua hàng (PO) `data/inbox_po/`, đơn hàng hậu cutover `mk_test_orders.csv`, và `data/expected/mk_expected.json`.
  - Viết module mới: `src/aiops/inventory.py` (làm sạch Excel, thẻ kho, ROP, SL gợi ý `Q-MK-02`, chặn xuất âm & xuất bán bù `Q-MK-03`), `src/aiops/purchasing.py` (vòng đời PO, ngưỡng 20 triệu, kiểm tra nhập kho), `src/aiops/three_way_match.py` (đối chiếu 3 bên dung sai ±2% chính xác số nguyên + gọi Claude giải thích lệch), `prompts/po_invoice_extract.md`, `prompts/three_way_explain.md`.
  - Mở rộng `src/aiops/invoice_ai.py`, `src/aiops/inbox.py`, `src/aiops/reconcile.py`, `src/aiops/reports.py`, `src/aiops/approval.py` (định nghĩa mới `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"`), `src/aiops/bot_commands.py` (`/tonkho`, `/muahang`, `/nhapkho`), `src/aiops/scheduler.py` (`SC-MK-01` 08:10, `TR-MK-01..03`), `src/aiops/checks_p7.py` (lọc hóa đơn cũ cho `TC-APV-02`).
  - Tạo `scripts/load_mk_data.py` và `scripts/eval_ai_po.py`, bổ sung mục 9 hướng dẫn tạo Rollup thủ công vào `docs/07_setup_thu_cong.md`.
- Lệnh kiểm tra: `setup_base.py`, `check_base.py`, `load_mk_data.py`, `eval_ai_po.py --ingest-base`, demo `SC-MK-01` & lệnh bot, `pytest -q`, `check_secrets.py`.
- Kết quả: Base thật đạt `TC-BASE-01..03` (16 bảng, 185 trường, 23 view, 11 khối dashboard); nạp thực tế `nha_cung_cap=8`, `don_mua_hang=40`, `chi_tiet_po=79`, `phieu_nhap_kho=68`, `the_kho=32` (tất cả << 2.000 dòng); chuyển đổi Excel `30/38` hợp lệ (loại 8 dòng lỗi → `reports/ton_dau_ky_chuyen_doi.md`); `eval_ai_po.py` đạt `10/10` trích xuất SKU & đối chiếu 3 bên (`reports/ai_po_eval.md`), gửi 3 phiếu duyệt PO + 5 phiếu lệch 3 bên trên định nghĩa Approval mới; `SC-MK-01` chạy thật gửi thẻ thành công (`alerted=5, sent_ok=True`); `job_bank` idempotent (`cong_no=25`); đã xử lý đủ 7 điểm rà soát khi duyệt M2.

## M3 — Kiểm thử, Go-live & Đo lường (Phân hệ Mua hàng – Kho) — Done (phần tự động; chờ kiểm tra tay B7)
- Thời gian: 2026-12-10
- Đã làm:
  - Hoàn thiện 7 điểm yêu cầu trước M3: viết 17 unit test thuần trong `tests/test_mk_inventory.py`, `tests/test_mk_purchasing.py`, `tests/test_mk_three_way.py`, `tests/test_mk_bot.py`; đồng bộ thẻ kho hậu cutover + đơn thử `MX900001/MX900002` và kiểm tra bất biến `30/30` SKU; chứng minh gửi thẻ thật `SC-MK-01`; ghi rõ chênh lệch `30 = 28 đang kinh doanh + 2 ngừng bán (SP013, SP027)` trong `reports/ton_dau_ky_chuyen_doi.md`; chứng minh `job_bank` idempotent; bổ sung `BR-MK-11` đơn giá vốn bình quân gia quyền vào tài liệu & code; ghi nhận tách phạm vi `TC-APV-02` vào `docs/05_test_plan.md` & `PROGRESS.md`.
  - Hỗ trợ `--view-id` trong `BaseRepo.list_records` (`src/aiops/base_repo.py`) và bổ sung `TC-MK-01..10` (`src/aiops/checks_mk.py`) vào `scripts/verify_all.py` (`29 cũ + 10 mới = 39 mã`).
  - Viết & chạy kịch bản E2E tự động `scripts/e2e_mk_demo.py` (8/8 bước PASS → `reports/e2e_mua_hang_kho_20261210.md`) kèm chế độ `--check-manual` cho kiểm tra tay `TR-MK-03`.
  - Viết tài liệu vận hành & đo lường: `docs/06_huong_dan_su_dung.md` (hướng dẫn Mua hàng & Thủ kho), `docs/09_go_live_hypercare_kpi.md` (nhật ký lỗi `BUG-MK-01..03`, checklist go-live, kế hoạch hypercare 2 tuần, 5 KPI trước/sau `KPI-MK-01..05`), cập nhật ma trận truy vết `docs/08_phan_he_mua_hang_kho.md`, `README.md` và hướng dẫn kiểm tra tay `B7` trong `docs/nhat_ky_xay_dung/BLOCKERS.md`.
- Lệnh kiểm tra: `.venv\Scripts\python -m pytest -q`, `.venv\Scripts\python scripts\eval_ai_po.py`, `.venv\Scripts\python -u scripts\verify_all.py`, `.venv\Scripts\python scripts\e2e_mk_demo.py --check-manual`, `.venv\Scripts\python scripts\check_secrets.py`.
- Kết quả:
  - `pytest`: **66 passed** (49 unit test lõi + 17 unit test logic thuần Mua hàng – Kho).
  - `eval_ai_po.py`: **10/10** trích xuất dòng SKU & đối chiếu 3 bên khớp kỳ vọng, **5/5** giải thích lệch AI có độ tin cậy (`reports/ai_po_eval.md`).
  - `verify_all.py`: **39/39 mục PASS (`29/29 cũ + 10/10 mới = 39`), `ALL CHECKS PASSED`** trong 909s (gồm `TC-E2E-01` 6/6 bước PASS `reports/e2e_20261210.md` và `TC-MK-10` 8/8 bước PASS `reports/e2e_mua_hang_kho_20261210.md`).
  - `check_secrets.py`: **PASS `TC-SEC-01`** (0 bí mật rò rỉ).
  - `e2e_mk_demo.py --check-manual`: **PENDING** (`reports/manual_approval_mk.md`) — chờ người dùng duyệt tay `PO-202612-036` và từ chối HĐ `0080005` trên Lark Approval (`B7`).

## Thay đổi yêu cầu
(Ghi mọi chỉnh sửa với docs/00–05 kèm lý do.)
- 2026-12-05 — docs/04 mục 4 "Doanh thu: … trạng thái Hoàn tất": diễn giải là đơn **đã hoàn tất** (trạng thái Hoàn tất
  hoặc Hoàn hàng, có `ngay_hoan_tat` = D). Lý do: BR-03 yêu cầu đơn hoàn ghi nhận doanh thu ngày hoàn tất rồi trừ ở
  ngày hoàn; nếu chỉ tính trạng thái hiện tại "Hoàn tất" thì đơn hoàn bị trừ mà chưa từng được cộng. Ghi thành Q4 ở
  docs/02 (nhật ký quyết định), không đổi công thức.
- 2026-12-05 — data/README.md (đặc tả dữ liệu, không thuộc docs/00–05): kỳ đơn hàng/quảng cáo/ngân hàng 90 → **55 ngày**
  (~1.850 đơn, ~530 dòng chi phí QC, ~300 giao dịch); hóa đơn NCC vẫn trải 90 ngày. Lý do: gói Lark của tenant giới hạn
  **2.000 bản ghi/bảng** (API trả `800040832` khi bảng Đơn hàng đạt 2.000). Giữ nguyên quy mô 30–40 đơn/ngày của BRD
  (docs/01) và đủ 11 bảng; mọi ca kiểm thử cài sẵn giữ nguyên số lượng. Muốn 90 ngày: nâng gói Lark rồi đặt
  `N_DAYS = 90` trong `scripts/gen_data.py`.
- 2026-12-10 — `docs/05_test_plan.md` (`TC-APV-02`) & `src/aiops/checks_p7.py`: giới hạn `TC-APV-02` cho hóa đơn dịch vụ (`Loại hóa đơn != "Mua hàng (PO)"`). Lý do: theo quyết định `Q-MK-01` & `Q-MK-06`, hóa đơn `Mua hàng (PO)` dùng luồng đối chiếu 3 bên và định nghĩa Approval mới `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"`, tách phạm vi để không xung đột với `BR-01` của 60 hóa đơn cũ.
