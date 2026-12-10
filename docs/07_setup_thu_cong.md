# 07 — Việc bạn phải tự làm trước khi chạy /goal

Các bước này cần đăng nhập trình duyệt hoặc quyền quản trị nên Claude Code không làm thay được. Làm một lần, khoảng 30–45 phút.
Giao diện Lark thay đổi theo thời gian; nếu tên nút khác, tìm mục tương đương.

## 1. Cài đặt trên máy (Windows)
1. Python 3.10+ (tick "Add python.exe to PATH" khi cài). Kiểm tra: `python --version`.
2. Node.js LTS. Kiểm tra: `node --version`.
3. Git. Kiểm tra: `git --version`.
4. Claude Code v2.1.139+ . Kiểm tra: `claude --version`.
5. Lark CLI và skill cho Claude Code:
   ```
   npm install -g @larksuite/cli
   npx skills add larksuite/cli -y -g
   ```
   Kiểm tra: `lark-cli --version`.

## 2. Tenant Lark để thử nghiệm
1. Đăng ký tài khoản Lark (larksuite.com) và tạo **tổ chức riêng** để thử nghiệm — không dùng tổ chức công ty.
2. Bạn là quản trị viên của tổ chức này (cần cho Approval Admin và duyệt app).
3. Kiểm tra gói của tổ chức có Base và Approval. Nếu thiếu, ghi lại — Claude Code sẽ điều chỉnh phạm vi.

## 3. Tạo app tự xây dựng (custom app) trên Lark Developer
1. Vào Lark Developer Console (open.larksuite.com/app) → **Create Custom App**, tên "Mẫu Xanh AI Ops".
2. **Credentials**: ghi lại App ID và App Secret (chỉ dán vào `.env`, không gửi cho ai).
3. **Add features → Bot**: bật bot.
4. **Permissions & Scopes**: thêm quyền cho Base (bitable), Approval, IM (gửi/nhận tin nhắn với tư cách bot, đọc tin nhắn trong
   nhóm có @bot), Drive (nếu cần đọc file đính kèm). Khi chạy P0, Claude Code sẽ đối chiếu danh sách quyền thật cần dùng và ghi
   phần thiếu vào `docs/nhat_ky_xay_dung/BLOCKERS.md` — bạn bổ sung sau cũng được.
5. **Events & Callbacks → Subscription method**: chọn **long connection** (không cần URL công khai). Thêm sự kiện
   `im.message.receive_v1` và các sự kiện phê duyệt mà Claude Code yêu cầu. Lưu ý: tùy giao diện, có thể phải chạy bot
   (`python scripts/run_bot.py`) một lần thì mới lưu được chế độ long connection — Claude Code sẽ báo khi tới bước đó.
6. **Version management → Create version → Publish**. Với tổ chức của bạn, vào Admin Console duyệt app nếu được hỏi.

## 4. Đăng nhập lark-cli
```
lark-cli config init
lark-cli auth login --recommend
```
Làm theo hướng dẫn trên màn hình (mở trình duyệt, chọn đúng tổ chức thử nghiệm, chọn bản Lark quốc tế nếu được hỏi).

## 5. Claude Code dùng gói Pro (không cần API key)
Dự án gọi AI bằng chính Claude Code (`claude -p`), nên mọi lời gọi trừ vào hạn mức gói Pro của bạn.
1. Mở `claude`, gõ `/status`: phải thấy đang đăng nhập bằng tài khoản Pro (không phải API key / Console).
   Nếu không đúng, gõ `/logout` rồi `/login` và chọn tài khoản Claude (Pro).
2. Kiểm tra biến môi trường không có API key — trong PowerShell:
   `echo $env:ANTHROPIC_API_KEY` phải in ra dòng trống. Nếu có giá trị, xóa nó trong
   *System Properties → Environment Variables*, rồi mở terminal mới.
3. Thử gọi không tương tác: `claude -p "trả lời đúng một từ: ok" --model haiku` → in ra `ok`.
4. Khi Claude Code hỏi có muốn dùng API credit lúc chạm giới hạn, chọn **không** nếu bạn muốn giữ chi phí trong gói Pro.

## 6. Tạo file .env
Copy `.env.example` thành `.env` và điền giá trị (Lark App ID/Secret, email; phần AI giữ mặc định). **Không** dán nội dung `.env` vào chat với Claude Code.

## 7. Cấu hình quyền cho Claude Code
Repo đã kèm sẵn `.claude/settings.json`: cho phép Claude Code chạy python/lark-cli/git mà không hỏi, và **chặn**
Claude Code đọc `.env` và chạy `git push`. Không cần làm gì thêm; chỉ kiểm tra file này tồn tại.

## 8. Kiểm tra nhanh trước khi chạy /goal
- `lark-cli --version` chạy được.
- `.env` đã điền đủ.
- Trong thư mục dự án: `claude` → `/goal` (không tham số) báo "No goal set" là được.
Sau đó làm theo `docs/nhat_ky_xay_dung/GOAL.md`.

## 9. [Phân hệ Mua hàng – Kho] Thêm cột Rollup tồn kho trên bảng Sản phẩm (tùy chọn)
Do `lark-cli` chưa hỗ trợ tạo trường kiểu `rollup` tự động qua API, hệ thống đang hiển thị tồn kho bằng view **"Tồn kho theo SKU"** (nhóm theo SKU) trên bảng `Thẻ kho`, lệnh `/tonkho` và khối Dashboard **"Giá trị tồn kho"**. Nếu muốn xem tổng tồn ngay trên từng dòng bảng `Sản phẩm`:
1. Mở Base **"Mẫu Xanh – AI Ops"** → bảng **Sản phẩm** → bấm **`+`** thêm trường ở cuối bảng.
2. Chọn loại trường **Lookup / Rollup (Tra cứu / Tổng hợp)**, đặt tên **`Tồn hiện tại (Rollup)`**.
3. Chọn bảng liên kết **Thẻ kho**, trường **Số lượng**, phép tính **Sum (Tổng)**.
4. Lưu lại; mỗi khi `Thẻ kho` phát sinh giao dịch mới, cột trên `Sản phẩm` sẽ tự cộng theo SKU.
