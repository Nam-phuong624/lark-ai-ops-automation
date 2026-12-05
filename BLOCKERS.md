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
