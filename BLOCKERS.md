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

## B1 — Điền 4 biến còn trống trong `.env` — Mở
- Phase: P0
- Vì sao cần bạn: `.env` chứa thông tin riêng, Claude Code không được đọc hay sửa file này (quy tắc bí mật + `deny` trong
  `claude-settings.json`). Kiểm tra P0 thấy 4 biến có trong `.env.example` nhưng đang trống/thiếu trong `.env`:
  `LARK_OWNER_EMAIL`, `CLAUDE_CLI_PATH`, `CLAUDE_CLI_MODEL`, `CLAUDE_CLI_TIMEOUT_SEC`.
- Cách làm:
  1. Mở `.env` bằng trình soạn thảo (VS Code / Notepad).
  2. Thêm hoặc điền các dòng sau (giữ nguyên các biến khác):
     ```
     LARK_OWNER_EMAIL=<email bạn dùng để đăng nhập Lark>
     CLAUDE_CLI_PATH=claude
     CLAUDE_CLI_MODEL=haiku
     CLAUDE_CLI_TIMEOUT_SEC=120
     ```
     (3 biến `CLAUDE_CLI_*` lấy đúng giá trị mặc định trong `.env.example`; `claude` đã chạy được trong PATH.)
  3. Không thêm `ANTHROPIC_API_KEY` vào `.env`.
  4. Lưu file dạng UTF-8.
- Cách kiểm tra đã xong: chạy `.venv\Scripts\python.exe scripts/check_env.py --skip-claude`, kỳ vọng dòng
  `[OK] .env đủ biến của .env.example` và dòng cuối `KẾT QUẢ P0: TẤT CẢ OK`.

## B2 — Chọn một cách gọi AI (tài liệu dự án đang mâu thuẫn) — Mở
- Phase: P0 (ảnh hưởng `.env` ở B1 và P5)
- Vì sao cần bạn: đây là quyết định về chi phí và kiến trúc, Claude Code không tự chọn được:
  - `CLAUDE.md` (mục "Công cụ và kiến trúc") yêu cầu dùng thư viện `anthropic` với khóa `AIOPS_ANTHROPIC_API_KEY`
    và model `ANTHROPIC_MODEL` (tính phí theo API). `.env` hiện có 2 biến này.
  - `.env.example`, `PLAN.md` (P0, P5: `claude_runner.py`, "theo mục 'Gọi AI' trong CLAUDE.md" — mục này **không có**
    trong CLAUDE.md hiện tại) và `GOAL.md` ("mọi lời gọi AI đi qua `claude -p` bằng gói Pro, không dùng API key hay
    thư viện anthropic") lại yêu cầu gọi `claude -p` bằng gói Pro.
  - Cả hai cách đã được kiểm tra ở mức môi trường: `claude -p` chạy được và trả `structured_output`;
    `AIOPS_ANTHROPIC_API_KEY` có trong `.env` (chưa gọi thử API).
- Cách làm:
  1. Chọn **A — `claude -p` (gói Pro)** hoặc **B — Anthropic API (`anthropic` + `AIOPS_ANTHROPIC_API_KEY`)**.
  2. Sửa tài liệu cho thống nhất:
     - Nếu A: trong `CLAUDE.md` thay đoạn về `anthropic`/`AIOPS_ANTHROPIC_API_KEY` bằng mục "Gọi AI" mô tả `claude -p`
       (json-schema, cache, timeout, xử lý hết hạn mức) như PLAN P5 nhắc tới. Có thể xóa `AIOPS_ANTHROPIC_API_KEY`
       khỏi `.env`.
     - Nếu B: sửa `.env.example` (thay khối `CLAUDE_CLI_*` bằng `AIOPS_ANTHROPIC_API_KEY=`, `ANTHROPIC_MODEL=`),
       sửa P0/P5 trong `PLAN.md` và `GOAL.md`. Khi đó B1 chỉ còn `LARK_OWNER_EMAIL`.
  3. Hoặc chỉ cần trả lời Claude Code "chọn A" / "chọn B", Claude Code sẽ sửa tài liệu (trừ `.env`) và ghi vào
     `PROGRESS.md` mục "Thay đổi yêu cầu".
- Cách kiểm tra đã xong: `CLAUDE.md`, `PLAN.md`, `.env.example` mô tả cùng một cách gọi AI; chạy
  `.venv\Scripts\python.exe scripts/check_env.py` → `KẾT QUẢ P0: TẤT CẢ OK`.
