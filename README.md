# Lark AI Ops Automation — dự án mẫu cho vị trí BA Tự động hóa AI

Dự án cá nhân mô phỏng đúng công việc trong JD "Business Analyst – Tự động hóa AI & bot trên Lark":
khảo sát quy trình → thiết kế giải pháp AI/bot → dữ liệu & báo cáo → kiểm thử, nghiệm thu → hướng dẫn người dùng.
Toàn bộ chạy trên **dữ liệu giả lập** của một công ty TMĐT hư cấu ("Mẫu Xanh"), trên tenant Lark của chính bạn.

Toàn bộ hệ thống được **Claude Code xây dựng từ đầu đến cuối bằng `/goal`** theo bộ tài liệu BA trong `docs/`;
người làm dự án chỉ xử lý các bước bắt buộc có con người (tạo app Lark, đăng nhập, cấp quyền, bấm duyệt). Quá trình
xây dựng — kế hoạch, tiến độ, bằng chứng kiểm thử, các lần bị chặn — lưu ở `docs/nhat_ky_xay_dung/`.

## Hệ thống có gì

| Thành phần | Mô tả | Nhóm việc trong JD |
|---|---|---|
| Lark Base "Mẫu Xanh – AI Ops" | 16 bảng (11 bảng lõi + 5 bảng Mua hàng – Kho: nhà cung cấp, đơn mua hàng, chi tiết PO, phiếu nhập kho, thẻ kho); 23 view, dashboard 11 khối | 1, 3, 6 |
| Phân hệ Mua hàng – Kho | Điểm đặt hàng 28 ngày (`SC-MK-01` 08:10), PO ngưỡng duyệt 20 triệu, nhập kho & thẻ kho (giá vốn bình quân gia quyền), chặn xuất âm & xuất bán bù, đối chiếu 3 bên dung sai ±2% | 1, 2, 3, 6 |
| AI đọc & phân loại hóa đơn | Claude (gọi qua Claude Code `claude -p`, dùng gói Pro) trích xuất hóa đơn dịch vụ + dòng SKU hóa đơn PO + giải thích chênh lệch 3 bên, có độ tin cậy và luồng người kiểm tra | 2 |
| Luồng duyệt Lark Approval | Hai định nghĩa riêng: hóa đơn dịch vụ `≥ 5 triệu` hoặc tin cậy thấp (`0EAFFEBA…`); PO `≥ 20 triệu` & hóa đơn lệch 3 bên (`Mẫu Xanh – Duyệt mua hàng & chênh lệch`); đồng bộ về Base | 2 |
| Đối soát ngân hàng | Ghép giao dịch tiền vào với đơn hàng, tiền ra với hóa đơn; hóa đơn Mua hàng (PO) chỉ vào công nợ phải trả khi khớp 3 bên | 3 + kế toán cơ bản |
| Báo cáo ngày | Doanh thu, số đơn, hủy/hoàn theo kênh; chi phí QC, ROAS, chi phí/đơn; dòng tiền; đối chiếu với số liệu kế toán và số liệu sàn | 3 |
| Bot Lark | 8 lệnh: `/baocao`, `/doisoat`, `/hoadon`, `/gopy`, `/trogiup`, `/tonkho`, `/muahang`, `/nhapkho`; gửi thẻ báo cáo & đề xuất mua hàng vào nhóm | 2, 5 |
| Bộ tài liệu BA | Đánh giá JD, BRD, user story + tiêu chí nghiệm thu, quy trình as-is/to-be (kèm BPMN), data dictionary, test plan, hướng dẫn sử dụng, go-live/hypercare/KPI (`docs/00`→`09`) | 1, 2, 4, 5, 6 |

## Cách chạy

**Chuẩn bị (một lần):** làm theo `docs/07_setup_thu_cong.md` — Python 3.10+, Node.js, `lark-cli`, tenant Lark thử
nghiệm, custom app "Mẫu Xanh AI Ops" (bot + long connection + sự kiện `im.message.receive_v1`), Claude Code đăng nhập
gói Pro, copy `.env.example` thành `.env` và điền.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\check_env.py         # P0: kiểm tra môi trường
.venv\Scripts\python scripts\gen_data.py          # sinh dữ liệu giả lập (seed 2026) — repo đã kèm sẵn kết quả
.venv\Scripts\python scripts\setup_base.py        # tạo Base, bảng, view, dashboard (chạy lại không tạo trùng)
.venv\Scripts\python scripts\load_data.py         # nạp dữ liệu nền
.venv\Scripts\python scripts\eval_ai.py           # AI đọc 60 hóa đơn, xuất reports/ai_eval.md
.venv\Scripts\python scripts\eval_ai_po.py        # AI trích xuất 10 HĐ PO & giải thích lệch 3 bên → reports/ai_po_eval.md
.venv\Scripts\python scripts\load_mk_data.py      # Làm sạch Excel tồn đầu kỳ & nạp dữ liệu Mua hàng – Kho
.venv\Scripts\python scripts\run_approval.py      # định nghĩa + phiếu Lark Approval
.venv\Scripts\python scripts\run_bot.py           # bot (cửa sổ 1, chạy thường trực)
.venv\Scripts\python scripts\run_scheduler.py     # lịch tự động (cửa sổ 2, chạy thường trực)
.venv\Scripts\python scripts\e2e_mk_demo.py       # E2E Mua hàng – Kho → reports/e2e_mua_hang_kho_<ngày>.md
.venv\Scripts\python scripts\verify_all.py        # 39 kiểm tra (29 cũ + 10 Mua hàng – Kho) → ALL CHECKS PASSED
.venv\Scripts\python -m pytest -q                 # 66 unit test logic thuần
```

**Hoặc để Claude Code tự dựng lại:** mở `claude` tại thư mục này, dán lệnh trong `docs/nhat_ky_xay_dung/GOAL.md`.

## Cấu trúc thư mục

```
README.md, CLAUDE.md      Giới thiệu; quy tắc làm việc cho Claude Code
.env.example              Mẫu biến môi trường (copy thành .env — không commit .env)
.claude/settings.json     Quyền cho Claude Code (chặn đọc .env, chặn git push)
requirements.txt          Thư viện Python
docs/                     Tài liệu BA: 00→07, 08 Phân hệ Mua hàng – Kho (kèm docs/bpmn/), 09 Go-live/Hypercare/KPI
docs/nhat_ky_xay_dung/    PLAN (P0–P10, M1–M3), PROGRESS (tiến độ + bằng chứng), BLOCKERS, GOAL (lệnh /goal)
schema/                   Cấu trúc Lark Base (16 bảng, trường, view, dashboard)
prompts/                  System prompt cho AI (hóa đơn dịch vụ, hóa đơn PO, giải thích lệch 3 bên, góp ý)
src/aiops/                Mã nguồn: inventory, purchasing, three_way_match, claude_runner, invoice_ai, reconcile, reports, approval, bot…
scripts/                  Lệnh chạy: setup, nạp dữ liệu, eval AI, bot, scheduler, e2e, e2e_mk_demo, verify_all, check_secrets
tests/                    66 pytest cho logic thuần (49 lõi + 17 Mua hàng – Kho, không gọi AI/Lark thật)
data/                     Dữ liệu giả lập: seed/, inbox_po/, exports/ (file kế toán, sàn), labels/, expected/
reports/                  Bằng chứng: ai_eval.md, ai_po_eval.md, ton_dau_ky_chuyen_doi.md, e2e_*.md, e2e_mua_hang_kho_*.md
```

Không đưa lên repo (đã có trong `.gitignore`): `.env`, `.venv/`, `config/` (ID Base/nhóm/phê duyệt của tenant),
`.ai_cache/` (kết quả AI lưu đệm), `logs/`, `data/inbox/` (hóa đơn đã xử lý), `.tmp_lark/`, `.ai_sandbox/`.

## Chi phí và an toàn

- Chi phí: Lark gói miễn phí (kiểm tra giới hạn Base/Approval của gói bạn dùng) và **hạn mức gói Claude Pro** — không cần
  API key. Cả việc Claude Code xây dự án lẫn các lời gọi AI của dự án (`claude -p`, model Haiku, có cache) đều trừ vào
  hạn mức Pro, nên `/goal` có thể tạm dừng khi chạm giới hạn 5 giờ/tuần; đợi reset rồi chạy tiếp.
- Khi phỏng vấn: nói rõ bản demo chạy AI qua Claude Code CLI cho tiện thử nghiệm cá nhân; triển khai thật cho doanh nghiệp
  sẽ dùng Claude API (chỉ cần thay `claude_runner.py`).
- Chỉ dùng tenant Lark thử nghiệm của bạn, không dùng tenant công ty.
- Không bao giờ commit `.env`. `.claude/settings.json` đã chặn Claude Code đọc file này; `scripts/check_secrets.py` quét repo trước khi đẩy lên.

## Kết quả (đo thật trên tenant Lark thử nghiệm, dữ liệu giả lập — 2026-12-10)

- `python scripts/verify_all.py` → **39/39 mục PASS (`29/29 cũ + 10/10 Mua hàng – Kho`), `ALL CHECKS PASSED`** (đúng danh sách `docs/05` mục 1 & 1b, gọi API Lark thật).
- `python -m pytest -q` → **66 passed** (49 unit test lõi + 17 unit test logic thuần Mua hàng – Kho).

| Hạng mục | Kết quả |
|---|---|
| Lark Base "Mẫu Xanh – AI Ops" | 16 bảng, 185 trường, 23 view, dashboard 11 khối; nạp 1.842 đơn, 532 dòng chi phí QC, 297 giao dịch, 60 HĐ dịch vụ + 8 NCC, 40 PO, 79 chi tiết PO, 68 phiếu nhập kho, 32 thẻ kho (tất cả `< 2.000` dòng/bảng) |
| AI đọc hóa đơn (`claude -p`, Haiku, gói Pro) | 60 HĐ dịch vụ: số HĐ / MST / tổng tiền **100%**, danh mục **100%**, 8/8 ca khó gắn "cần kiểm tra"; 10 HĐ PO: **10/10** trích xuất dòng SKU, **10/10** khớp kỳ vọng đối chiếu 3 bên, **5/5** giải thích lệch có độ tin cậy; 83/83 lần gọi khớp `nhat_ky_ai` |
| Phân hệ Mua hàng – Kho | Chuyển đổi Excel tồn đầu kỳ bẩn: **30/38** dòng hợp lệ (**28/28** SKU đang bán + 2 SKU ngừng bán, 0 thiếu); bất biến tồn kho **30/30** SKU khớp `mk_expected.json`, **0** SKU âm kho, chặn xuất âm + tự xuất bù `MX900002`; đối chiếu 3 bên dung sai ±2% (`4` Khớp vào công nợ, `5` Lệch/Ko PO tạo phiếu duyệt) |
| Lark Approval | 2 định nghĩa `ACTIVE`: `"Mẫu Xanh – Duyệt chi hóa đơn"` (`0EAFFEBA…`, 19/19 HĐ dịch vụ thỏa `BR-01`) & `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"` (3/3 PO ≥ 20tr + 5/5 lệch 3 bên); đồng bộ trạng thái về Base ≤ 1 phút |
| Đối soát ngân hàng | Tự khớp 240/240 giao dịch thu (100%), 0 khớp sai; 5/5 giao dịch gộp đơn; 30/30 ca chi/công nợ; `25` công nợ phải trả (21 HĐ dịch vụ + 4 HĐ PO Khớp, idempotent) |
| Báo cáo ngày | 2.365 giá trị KPI khớp tính lại độc lập bằng pandas (sai số 0 đ); bắt 6/6 chênh lệch kế toán và 5/5 chênh lệch sàn, 0 báo sai |
| Bot Lark (long connection) | 8 lệnh: `/trogiup`, `/baocao`, `/doisoat`, `/hoadon`, `/gopy` (HM016 backlog) + `/tonkho`, `/muahang`, `/nhapkho` (`TC-MK-05` khớp tuyệt đối code = view `the_kho` = `/tonkho SP003`) |
| Lịch chạy | `TR-01` (5p), `TR-03/04/05` (1p), `SC-01` 08:00, `SC-02` 08:05, `SC-MK-01` 08:10, `TR-MK-01/02/03` (1p) |
| E2E | E2E lõi **6/6 bước PASS** (`reports/e2e_20261210.md`); E2E Mua hàng – Kho **8/8 bước PASS** (`reports/e2e_mua_hang_kho_20261210.md`), dữ liệu thử tự dọn sau khi chạy |
| Bảo mật | `check_secrets.py` PASS; không dùng API key/thư viện anthropic (quét mã 0 vi phạm) |

Chạy hệ thống: `python scripts/run_bot.py` (bot) và `python scripts/run_scheduler.py` (lịch) — mỗi lệnh một cửa sổ.
Hướng dẫn người dùng: `docs/06_huong_dan_su_dung.md`. Tài liệu phân tích & Go-live: `docs/08_phan_he_mua_hang_kho.md`, `docs/09_go_live_hypercare_kpi.md`. Bằng chứng: `reports/ai_eval.md`, `reports/ai_po_eval.md`, `reports/ton_dau_ky_chuyen_doi.md`, `reports/e2e_*.md`, `docs/nhat_ky_xay_dung/PROGRESS.md`.

## Sau khi xong: đưa vào CV

Gợi ý (chỉ ghi khi đã chạy được thật, và luôn ghi rõ "dữ liệu giả lập"):

- Khảo sát quy trình as-is của 4 bộ phận (giả lập), lượng hóa thời gian thao tác thủ công để xếp ưu tiên 10+ hạng mục tự động hóa.
- Thiết kế và triển khai Lark Base 16 bảng, bot Lark 8 lệnh và 2 luồng Lark Approval riêng biệt cho quy trình duyệt hóa đơn dịch vụ và mua hàng – kho.
- Viết prompt có cấu trúc cho Claude trích xuất và phân loại hóa đơn điện tử, đạt độ chính xác 100% (số HĐ, MST, tổng tiền, danh mục) trên 60 hóa đơn dịch vụ và 10/10 trích xuất dòng SKU + giải thích chênh lệch 3 bên có điểm tin cậy.
- Xây dựng phân hệ Mua hàng – Kho (Procure-to-Stock) trên dữ liệu giả lập: làm sạch tồn đầu kỳ Excel bẩn (30/38 dòng hợp lệ), tính điểm đặt hàng 28 ngày, chặn xuất âm kho / tự xuất bán bù, đối chiếu 3 bên PO – Phiếu nhập – Hóa đơn (dung sai ±2%) và viết 66 unit test + 39 kiểm tra E2E trên Lark Base thật.
- Tự động hóa báo cáo ngày (doanh thu, hủy/hoàn, ROAS, dòng tiền) và đối soát ngân hàng, phát hiện 100% chênh lệch cài sẵn so với số liệu kế toán và sàn.
