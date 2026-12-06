# CLAUDE.md — Quy tắc làm việc cho Claude Code

Bạn đang triển khai một dự án portfolio cho ứng viên Business Analyst: hệ thống tự động hóa bằng AI + bot trên **Lark**
(Base, Approval, Bot) cho công ty TMĐT hư cấu "Mẫu Xanh". Làm theo `docs/nhat_ky_xay_dung/PLAN.md` theo đúng thứ tự P0 → P10.

## Đọc trước khi làm
1. `docs/nhat_ky_xay_dung/PLAN.md` — các giai đoạn và tiêu chí xong.
2. `docs/00_danh_gia_JD.md` → `docs/05_test_plan.md` — yêu cầu nghiệp vụ là nguồn sự thật.
3. `schema/base_schema.json` — cấu trúc Base. `prompts/` — câu lệnh AI. `data/README.md` — đặc tả dữ liệu giả lập.
4. `docs/nhat_ky_xay_dung/PROGRESS.md` và `docs/nhat_ky_xay_dung/BLOCKERS.md` — để biết đã làm tới đâu (phiên có thể được tiếp tục sau khi gián đoạn).

## Công cụ và kiến trúc
- **Lark CLI chính thức** (`lark-cli`, npm `@larksuite/cli`) và các skill của nó (`lark-base`, `lark-approval`, `lark-im`,
  `lark-event`, `lark-shared`…) cho thao tác Base/Approval/IM. Trước mỗi nhóm lệnh, đọc SKILL.md tương ứng và
  `lark-cli <lệnh> --help`. **Không đoán** tên lệnh, tham số, kiểu trường hay JSON shape — tra skill hoặc tài liệu
  `https://open.larksuite.com/document` (bản Lark quốc tế; không dùng feishu.cn trừ khi tenant là Feishu).
- **Python ≥ 3.10** cho phần chạy lâu dài: `lark-oapi` (bot qua **long connection/WebSocket**, không cần URL công khai),
  `pandas`, `apscheduler`, `python-dotenv`, `pydantic`, `pytest`. Ghi phụ thuộc vào `requirements.txt`.
  **Không** dùng thư viện `anthropic` và **không** dùng API key — xem mục "Gọi AI" bên dưới.
- Nếu một việc làm được bằng cả lark-cli và SDK: dùng lark-cli cho thiết lập một lần (tạo bảng, trường, view, dashboard),
  dùng SDK cho tiến trình chạy thường trực (bot, scheduler, xử lý sự kiện).

## Gọi AI: qua Claude Code CLI, trừ vào hạn mức gói Pro (không dùng API)
Mọi lời gọi AI (đọc hóa đơn, chuẩn hóa góp ý, gợi ý đối soát) đi qua **một** module `src/aiops/claude_runner.py`, chạy
tiến trình con `claude -p` ở chế độ không tương tác, dùng phiên đăng nhập gói Pro của người dùng.
- Lệnh gốc: `claude -p "<chỉ dẫn ngắn>" --output-format json --json-schema '<schema>' --model <CLAUDE_CLI_MODEL>`
  + system prompt lấy từ file trong `prompts/` (dùng cờ system prompt của CLI; kiểm tra tên cờ chính xác bằng
  `claude --help` trước khi dùng). Nội dung hóa đơn/góp ý truyền qua **stdin**, bọc trong thẻ như prompt quy định.
- Đọc kết quả từ trường `structured_output` của JSON; nếu thiếu trường này → coi là lỗi (retry tối đa 2 lần).
  Lưu `total_cost_usd` (ước tính quy đổi, không phải tiền thật bị trừ) vào `nhat_ky_ai` để báo cáo.
- **Không dùng `--bare`** (chế độ này bỏ qua đăng nhập gói Pro và đòi API key).
- Chạy tiến trình con với `cwd` = thư mục trống `.ai_sandbox/` (đã gitignore) để không nạp `CLAUDE.md` của dự án,
  và với `--permission-mode dontAsk` để nó không dùng công cụ nào cần quyền. Xóa `ANTHROPIC_API_KEY` khỏi `env`
  truyền cho tiến trình con, phòng trường hợp máy có đặt biến này.
- Timeout `CLAUDE_CLI_TIMEOUT_SEC`; chạy tuần tự (1 lời gọi tại một thời điểm) để đỡ tốn hạn mức.
- **Bộ nhớ đệm**: lưu kết quả theo khóa (hash nội dung đầu vào + phiên bản prompt + model) trong `.ai_cache/`.
  Cùng đầu vào, cùng prompt → dùng lại, không gọi lại. `eval_ai.py` và `verify_all.py` dùng cache này.
- **Hết hạn mức** (kết quả báo lỗi giới hạn sử dụng, hoặc exit code ≠ 0 lặp lại): không thử vòng lặp vô hạn, không
  chuyển sang API. Đánh dấu bản ghi "Cần người kiểm tra", ghi lỗi vào `nhat_ky_ai`, xếp hàng để chạy lại sau.
- Không viết test gọi `claude -p` thật trong `pytest`; dùng mock. Lời gọi thật chỉ có trong `eval_ai.py`, `e2e_demo.py`
  và khi bot/scheduler chạy.
- Model mặc định `haiku` (alias của CLI) cho tác vụ trích xuất/phân loại, để tốn ít hạn mức nhất.

## Cấu trúc mã nguồn (tạo khi cần)
```
src/aiops/      config.py, claude_runner.py, lark_client.py, base_repo.py, invoice_ai.py, reconcile.py, reports.py,
                approval.py, bot.py, scheduler.py, backlog.py
scripts/        gen_data.py, setup_base.py, load_data.py, eval_ai.py, run_bot.py, run_scheduler.py,
                e2e_demo.py, verify_all.py, check_secrets.py
tests/          pytest cho logic thuần (đối soát, KPI, phân luồng duyệt, parse đầu ra AI)
config/         base_ids.json (app_token, table_id… — sinh ra khi setup, đã gitignore)
reports/        ai_eval.md, reconcile_*.md, e2e_*.md (bằng chứng)
```

## Quy tắc bắt buộc
1. **Bí mật**: không đọc, in, log hay commit `.env`, app secret, access token, API key. Đọc cấu hình qua
   `python-dotenv` trong mã. Khi cần kiểm tra biến có tồn tại, in `SET`/`MISSING`, không in giá trị.
2. **Dữ liệu**: chỉ dùng dữ liệu giả lập sinh bởi `scripts/gen_data.py` (seed cố định 2026). Không dùng tên công ty,
   MST, số tài khoản, tên người thật. Chỉ gửi cho AI dữ liệu giả lập.
3. **Phạm vi Lark**: chỉ tạo/sửa/xóa tài nguyên do dự án tạo (Base tên bắt đầu bằng "Mẫu Xanh", nhóm chat
   "Mẫu Xanh – AI Ops", phê duyệt "Mẫu Xanh – Duyệt chi hóa đơn"). Không đụng tài nguyên khác của tenant.
4. **Idempotent**: mọi script thiết lập chạy lại nhiều lần không tạo bản trùng (tìm theo tên trước khi tạo).
5. **Kiểm chứng thật**: chỉ đánh dấu một phase là Done khi đã chạy lệnh kiểm tra và **in kết quả ra transcript**.
   `scripts/verify_all.py` phải gọi API Lark thật và đối chiếu đúng danh sách kiểm tra trong `docs/05_test_plan.md`
   mục "Kiểm tra tự động". **Không được hạ ngưỡng** (độ chính xác AI, số bảng, số chênh lệch phải bắt được…)
   để cho qua; nếu không đạt, sửa hệ thống hoặc prompt.
6. **Tài liệu nghiệp vụ** `docs/00`–`docs/05`: không sửa yêu cầu cho khớp với code. Nếu yêu cầu thật sự sai hoặc
   bất khả thi trên Lark, sửa và ghi lý do vào `docs/nhat_ky_xay_dung/PROGRESS.md` mục "Thay đổi yêu cầu".
7. **Việc cần con người** (đăng nhập OAuth trên trình duyệt, tạo/publish app, cấp quyền, admin phê duyệt, thêm bot vào
   nhóm, điều chỉnh mà API không hỗ trợ): ghi vào `docs/nhat_ky_xay_dung/BLOCKERS.md` theo mẫu (việc gì, vì sao, cách làm từng bước, cách
   kiểm tra đã xong), **in nội dung đó ra**, rồi dừng. Không tìm cách vượt quyền.
8. Không cài phần mềm toàn cục ngoài `@larksuite/cli` và skill của nó; dùng virtualenv `.venv` cho Python.
9. Hệ điều hành của người dùng là **Windows**: dùng lệnh đa nền tảng (`python -m ...`, đường dẫn bằng `pathlib`),
   ghi file UTF-8, không giả định bash-only.
10. Sau mỗi phase: cập nhật `docs/nhat_ky_xay_dung/PROGRESS.md` (Done/đang làm, lệnh kiểm tra đã chạy, kết quả rút gọn), rồi `git commit`
    nếu repo đã `git init`.

## Ngôn ngữ
Tài liệu, thông điệp bot, tên bảng/trường hiển thị: **tiếng Việt**. Tên biến, hàm, file mã: tiếng Anh.
