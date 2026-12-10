# BLOCKERS — việc cần người dùng làm

Claude Code thêm mục theo mẫu dưới đây khi gặp việc không tự làm được.

```
## B<n> — <tiêu đề ngắn> — Mở | Đã xử lý
- Phase: Px
- Vì sao cần bạn: ...
- Cách làm:
  1. ...
  2. ...
- Cách kiểm tra đã xong: chạy `...`, kỳ vọng thấy ...
```

## B1 — Điền 3 biến `CLAUDE_CLI_*` còn thiếu trong `.env` — Đã xử lý
- Phase: P0
- Vì sao cần bạn: `.env` chứa thông tin riêng, Claude Code không được đọc hay sửa file này (quy tắc bí mật + `deny` trong
  `claude-settings.json`). Lần kiểm tra mới nhất: `LARK_OWNER_EMAIL` đã SET; còn thiếu `CLAUDE_CLI_PATH`,
  `CLAUDE_CLI_MODEL`, `CLAUDE_CLI_TIMEOUT_SEC` (cần cho `claude_runner.py` theo cách A — `claude -p`).
- Cách làm:
  1. Mở `.env` bằng trình soạn thảo (VS Code / Notepad).
  2. Thêm 3 dòng sau (đúng giá trị mặc định trong `.env.example`; `claude` đã chạy được trong PATH):
     ```
     CLAUDE_CLI_PATH=claude
     CLAUDE_CLI_MODEL=haiku
     CLAUDE_CLI_TIMEOUT_SEC=120
     ```
  3. Khuyến nghị (không bắt buộc): xóa 2 dòng `AIOPS_ANTHROPIC_API_KEY` và `ANTHROPIC_MODEL` vì cách A không dùng
     API key — bớt một bí mật không cần thiết nằm trên máy. Không thêm `ANTHROPIC_API_KEY`.
  4. Lưu file dạng UTF-8.
- Cách kiểm tra đã xong: chạy `.venv\Scripts\python.exe scripts/check_env.py --skip-claude`, kỳ vọng dòng
  `[OK] .env đủ biến của .env.example` và dòng cuối `KẾT QUẢ P0: TẤT CẢ OK`.

## B2 — Chọn một cách gọi AI — Đã xử lý
- Phase: P0
- Kết quả: người dùng chọn **A — `claude -p` (gói Pro)**. Kiểm tra lại cho thấy `CLAUDE.md` (mục "Gọi AI"), `PLAN.md`,
  `.env.example`, `GOAL.md` và `docs/05_test_plan.md` (TC-AI-05) **đều đã thống nhất theo cách A**; mâu thuẫn ghi ở
  lần trước là báo nhầm (Claude Code đối chiếu với bản CLAUDE.md cũ trong ngữ cảnh, không phải file trên đĩa).
  Không cần sửa tài liệu. Chỉ còn 2 biến thừa trong `.env` (xem B1 bước 3).

## B3 — Bấm Duyệt 1 phiếu và Từ chối 1 phiếu "Mẫu Xanh – Duyệt chi hóa đơn" — Đã xử lý (trên Lark)
- Kiểm tra 2026-12-06 qua API (app .env): phiếu Đã duyệt 2, Từ chối 1, Chờ 16, Rút (phiếu thử E2E) 2. Việc ghi
  kết quả về Base sẽ chạy ngay khi lark-cli có lại quyền Base (xem B4).
- Phase: P7 (TC-APV-03, UAT-02)
- Vì sao cần bạn: Claude Code đã tạo định nghĩa phê duyệt và 19 phiếu thật (mỗi hóa đơn thỏa BR-01 một phiếu), người
  duyệt là bạn. Bấm duyệt/từ chối là quyết định của người duyệt, Claude Code không làm thay (lệnh
  `lark-cli approval tasks approve/reject` là thao tác rủi ro cao, cần bạn xác nhận).
- Cách làm:
  1. Mở ứng dụng Lark (máy tính hoặc điện thoại) → **Phê duyệt / Approval** → tab **Chờ tôi duyệt / Pending**.
  2. Mở một phiếu "Mẫu Xanh – Duyệt chi hóa đơn" bất kỳ (ví dụ phiếu có Số hóa đơn `0060009`) → bấm **Đồng ý / Approve**.
  3. Mở một phiếu khác (ví dụ Số hóa đơn `0019998`) → bấm **Từ chối / Reject** (lý do tùy ý, ví dụ "Thử nghiệm").
  4. Để nguyên các phiếu còn lại (chúng sẽ vẫn là "Chờ duyệt").
- Cách kiểm tra đã xong: chạy `.venv\Scripts\python.exe scripts\run_approval.py --check`, kỳ vọng thấy dòng
  `~ rec…: Đã duyệt`, `~ rec…: Từ chối` (lần đồng bộ đầu) và
  `PASS TC-APV-03 phản ánh đúng trên Base: Đã duyệt 1, Từ chối 1, lệch 0`. Khi scheduler (P9) chạy, việc đồng bộ
  này tự động mỗi phút.

## B4 — Đăng nhập lại lark-cli với ĐỦ quyền + `im:message.send_as_user` — Đã xử lý (2026-12-06 07:16)
- Phase: P8, P9, P10 (TC-BOT-01..05, TC-BKL-01, TC-E2E-01 — và lúc này **mọi** thao tác Base)
- Vì sao cần bạn: hướng dẫn lần trước của Claude Code bị sai: lệnh `lark-cli auth login --scope "im:message.send_as_user"`
  **thay** toàn bộ quyền cũ bằng đúng 1 quyền đó (kiểm tra 2026-12-06: token chỉ còn `im:message.send_as_user`,
  `auth:user.id:read`, `offline_access`). Vì vậy lark-cli báo thiếu `im:message` và hiện cũng mất quyền Base/Approval.
  Cần đăng nhập lại một lần với bộ quyền khuyến nghị **cộng thêm** quyền gửi tin thay người dùng. Đăng nhập OAuth phải
  làm trên trình duyệt.
- Cách làm:
  1. Mở PowerShell tại thư mục dự án và chạy (một dòng):
     `lark-cli auth login --recommend --scope "im:message.send_as_user"`
  2. Mở đường link (hoặc quét mã QR) lệnh in ra, chọn đúng tổ chức thử nghiệm, bấm **Authorize / Cho phép**.
  3. Chờ lệnh báo đăng nhập thành công.
- Cách kiểm tra đã xong:
  1. `lark-cli auth status` → trong `scope` có cả `base:record:read`, `im:message` và `im:message.send_as_user`.
  2. `.venv\Scripts\python.exe scripts\check_bot.py` → 6 dòng PASS từ `TC-BOT-01` đến `TC-BKL-01`.

## B5 — Bật sự kiện nhận tin nhắn (long connection) cho app "Mẫu Xanh AI Ops" và publish phiên bản — Đã xử lý (2026-12-06)
- Phase: P8, P9 (TC-BOT-01..05, TC-BKL-01, bước 5–6 của TC-E2E-01)
- Vì sao cần bạn: kiểm tra 2026-12-06 07:26 — bot kết nối long connection **thành công**, người dùng gửi tin vào nhóm
  "Mẫu Xanh – AI Ops" **thành công** (`ok: true`), nhưng trong 25 giây bot **không nhận được sự kiện nào**. App đã có
  quyền đọc tin trong nhóm (`im:message.group_msg`), nên nguyên nhân gần như chắc chắn là app chưa đăng ký sự kiện
  `im.message.receive_v1` ở chế độ long connection, hoặc thay đổi đó chưa được publish. Cấu hình này chỉ làm được trên
  Developer Console (không có API).
- Cách làm:
  1. Mở https://open.larksuite.com/app → chọn app **Mẫu Xanh AI Ops**.
  2. **Events & Callbacks** (Sự kiện & Callback) → tab **Event Configuration** → **Subscription mode / Phương thức đăng
     ký**: chọn **Receive events through persistent connection / Long connection** → Save.
     (Nếu console báo cần có kết nối đang chạy: mở PowerShell tại thư mục dự án, chạy
     `.venv\Scripts\python.exe scripts\run_bot.py`, để nguyên cửa sổ đó, rồi bấm Save lại.)
  3. Cùng trang → **Add Events / Thêm sự kiện** → tìm `im.message.receive_v1` (**Message received / Nhận tin nhắn**,
     phiên bản v2.0) → Add. Nếu hỏi quyền, chọn quyền đọc tin nhắn nhóm/tin nhắn riêng gửi cho bot.
  4. **Version Management & Release** → **Create a version** → điền số phiên bản (ví dụ 1.0.1) → **Save** → **Publish**.
     Nếu cần duyệt: vào Admin Console của tổ chức thử nghiệm và duyệt.
  5. Nếu có cửa sổ `run_bot.py` đang chạy từ bước 2, đóng nó (Ctrl+C).
- Cách kiểm tra đã xong: chạy `.venv\Scripts\python.exe scripts\check_bot.py` → 6 dòng PASS từ `TC-BOT-01` đến
  `TC-BKL-01` (trong nhóm sẽ thấy các lệnh thử và thẻ trả lời của bot).

## B6 — Chốt 7 câu hỏi mở & quyết định nghiệp vụ trước khi bước vào M2 (Mua hàng – Kho) — Đã xử lý (2026-12-10)
- Phase: M1 → M2
- Kết quả: Người dùng đã duyệt Giai đoạn 1 và chốt cả 7 điểm `Q-MK-01` → `Q-MK-07` (chi tiết đã cập nhật vào `docs/08_phan_he_mua_hang_kho.md`, `docs/bpmn/mua_hang_kho_bpmn.html`, `schema/mua_hang_kho_schema.json`). Chuyển sang M2.

## B7 — Kiểm tra tay có hướng dẫn cho Approval Mua hàng & Lệch 3 bên (`TR-MK-03`) — Chờ người dùng thao tác
- Phase: M3
- Ngữ cảnh: E2E tự động đã kiểm tra luồng chính, nhưng cần người dùng thực hiện 1 lượt duyệt thật trên Lark Approval mới (`"Mẫu Xanh – Duyệt mua hàng & chênh lệch"`) để chứng minh `TR-MK-03` đồng bộ trạng thái về Base trong ≤ 1 phút.
- Hướng dẫn từng bước cho người dùng:
  1. Mở 2 cửa sổ PowerShell riêng tại `c:\Users\User\Desktop\lark-ai-ops-automation`: chạy `.venv\Scripts\python scripts\run_bot.py` và `.venv\Scripts\python scripts\run_scheduler.py` (hoặc chạy kiểm tra sau khi thao tác).
  2. Mở ứng dụng **Lark Approval**, vào mục **Cần duyệt (To Approve)** thuộc định nghĩa **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"**:
     - **Duyệt (Approve)** phiếu của đơn mua hàng **`PO-202612-036`** (`don_mua_hang` sẽ chuyển `Chờ duyệt` → `Đã duyệt`).
     - **Từ chối (Reject)** phiếu của hóa đơn lệch 3 bên **`0080005`** (`hoa_don` sẽ cập nhật `Trạng thái duyệt = Từ chối` và không ghi vào `cong_no_phai_tra`).
  3. Đợi tối đa 1 phút cho `TR-MK-03` đồng bộ (hoặc chạy `.venv\Scripts\python scripts\e2e_mk_demo.py --check-manual`) để xuất báo cáo xác nhận `reports/manual_approval_mk.md`.
