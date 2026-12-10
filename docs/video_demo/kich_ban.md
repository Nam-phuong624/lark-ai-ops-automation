# Kịch bản Video Demo — Phân hệ Mua hàng – Kho (Procure-to-Stock)

- **Dự án:** `lark-ai-ops-automation` (Hệ thống Tự động hóa Vận hành TMĐT Mẫu Xanh – AI Ops)
- **Mục tiêu người xem:** Nhà tuyển dụng vị trí **Business Analyst (BA chuyển đổi số / triển khai ERP cùng AI)** — chứng minh năng lực làm BA trọn chu trình: *khai thác yêu cầu → quy trình BPMN & tài liệu → phát triển cùng AI (`Claude Code`) → kiểm thử đa tầng → chuẩn bị go-live & KPI*.
- **Tổng thời lượng mục tiêu:** **170 giây (2 phút 50 giây)** — nằm trong khung **165–180 giây**, gồm **12 cảnh**.
- **Thông số kỹ thuật đầu ra:** MP4 (H.264), `1920×1080`, `≤ 25 MB`, `-movflags +faststart`, kèm phụ đề `.vtt` tiếng Việt và bản burn-in, ảnh poster `.jpg` (`1280×720`).

---

## 1. Quy tắc an toàn, số liệu động, chạy nền & bảo mật khi quay

1. **Nhãn cố định:** Mọi khung hình đều gắn cố định góc trên phải nhãn **"Dữ liệu giả lập – Mẫu Xanh"**.
2. **Dữ liệu & phụ đề động từ kết quả thật:**
   - Mọi con số hiển thị trên màn hình và **mọi con số trong phụ đề** đều được `record_demo.py` / `build_video.py` **đọc trực tiếp lúc quay** từ output thật (`pytest -q`), `BaseRepo` / `Approval` API, `reports/` (`ai_po_eval.md`, `ton_dau_ky_chuyen_doi.md`, `e2e_mua_hang_kho_*.md`, `manual_approval_mk.md`) và `logs/` — **không gắn cứng con số vào phụ đề**. Nếu bất kỳ con số đọc được lúc quay khác với `README.md`, script sẽ cảnh báo để kiểm tra và báo ngay cho người dùng.
   - Cảnh phát lại log kết quả cũ (`verify_all.py` & E2E) gắn nhãn rõ trên khung hình: **"Phát lại kết quả chạy ngày `<ngày báo cáo>`"**.
   - Cảnh Lark Approval kiểm tra trạng thái thực tế của `B7` (`TR-MK-03`): nếu đã duyệt/từ chối (`PASS` trong `manual_approval_mk.md`) thì quay cả trạng thái đồng bộ về Base (`Đã duyệt` / `Từ chối`); nếu chưa (`PENDING`) thì phụ đề ghi rõ **"đang chờ duyệt"**, tuyệt đối không dựng trạng thái giả.
3. **Chống lộ thông tin nhạy cảm (Che / Blur):**
   - Không đọc `.env`, không quay `config/base_ids.json`, không để lộ token, App ID/Secret, ID Base/bảng/Approval/nhóm, mã QR đăng nhập, email/SĐT thật, hoặc tên miền tenant.
   - Trên các cảnh Lark Web (`Cảnh 6, 7, 8`): ẩn thanh URL (mặc định Playwright không quay URL bar), dùng lớp phủ che/FFmpeg `boxblur` vùng tài khoản/email/avatar, header chứa tên miền tenant và mã định danh nội bộ nếu xuất hiện.
   - Ở Bước C sẽ trích **1 frame mỗi 5 giây** và tự xem lại từng frame để soát rò rỉ thông tin & lỗi cắt chữ trước khi gửi duyệt.
4. **Chạy nền không chiếm chuột/bàn phím:**
   - Playwright Python chạy `headless=True` với persistent profile tại `.tmp_video/pw_profile/` (`1920×1080`, xuất `.webm` vào `.tmp_video/raw/`).
   - **Tuyệt đối không dùng bất kỳ cờ hay kỹ thuật nào để tắt/né cơ chế phát hiện tự động** (như tắt `AutomationControlled`).
   - Cảnh terminal (`Cảnh 10`) chạy `pytest -q` qua `subprocess` ở nền, render stdout thật thành khung hình Terminal HTML qua Playwright — không quay màn hình desktop thật.
5. **Dọn dữ liệu thử sau khi quay:** Tin nhắn test phát sinh ở Cảnh 7 (gửi thật qua cơ chế `checks_bot.py`) được thu hồi / dọn sau khi quay xong; không để lại dữ liệu thử rác trên Lark Base.

---

## 2. Phân cảnh chi tiết (12 cảnh — 170 giây)

*(Ghi chú: `{...}` trong cột phụ đề là biến đọc động từ dữ liệu thật lúc quay/dựng.)*

| # | Cảnh & Mốc thời gian | Thời lượng | Nguồn hình | Thao tác tự động (`record_demo.py`) | Phụ đề tiếng Việt (≤ 2 dòng, số liệu đọc động lúc quay) |
|---|---|---|---|---|---|
| **1** | **Mở đầu**<br>`0:00–0:05` | **5s** | Slide HTML intro render trên Playwright | Hiển thị tên dự án *Mẫu Xanh – AI Ops (Phân hệ Mua hàng – Kho)*, vai trò **Business Analyst**, nhãn *Dữ liệu giả lập*. | Chào bạn, tôi là Nam Phương — Business Analyst.<br>Đây là demo phân hệ Mua hàng – Kho tôi xây dựng cùng AI trên Lark. |
| **2** | **Hook: Bot `/tonkho` & Thẻ đề xuất**<br>`0:05–0:10` | **5s** | Đoạn clip cắt trực tiếp từ kết quả quay thật của Cảnh 7 (`/tonkho` + thẻ đề xuất mua) | `build_video.py` cắt đoạn nổi bật từ clip bot (`scene_07`): khoảnh khắc bot trả thẻ tồn kho `/tonkho` và thẻ đề xuất đặt hàng trong nhóm chat. | Chỉ một lệnh trong nhóm chat, tồn kho và đề xuất đặt hàng hiện ra ngay.<br>Hãy xem tôi đã phân tích, xây dựng và kiểm thử hệ thống này như thế nào. |
| **3** | **Vấn đề & BPMN As-Is → To-Be**<br>`0:10–0:25` | **15s** | File local `docs/bpmn/mua_hang_kho_bpmn.html` | Mở tab **As-Is: Thủ công** (5s), click node điểm nghẽn *"Mở file Excel xem tồn thủ công"* mở bảng chi tiết; chuyển nhanh sang **MK1: Đề xuất & PO**, **MK2: Nhập & Xuất kho**, **MK3: Đối chiếu 3 bên** (10s) làm nổi 5 swimlane và nhãn `Số hóa`, `Tự động`, `Tích hợp cũ`. | Trước đây mua hàng, kho và kế toán dùng Excel và Zalo rời rạc.<br>Tôi vẽ BPMN 5 swimlane để chuẩn hóa điểm số hóa và tự động hóa. |
| **4** | **Tài liệu BA & Truy vết**<br>`0:25–0:35` | **10s** | `docs/08_phan_he_mua_hang_kho.md` render HTML | Cuộn từ Mục 2 (*User Story Given/When/Then & MoSCoW*) xuống Mục 6 (*Ma trận truy vết `US-MK` → `BR-MK` → `pytest` / `TC-MK`*). | {so_us} User Story theo chuẩn Given/When/Then được viết rõ tiêu chí nghiệm thu.<br>Ma trận truy vết nối thẳng từ quy tắc nghiệp vụ đến từng test case. |
| **5** | **Phát triển cùng AI (BA → Claude Code → Kiểm chứng)**<br>`0:35–0:50` | **15s** | Render HTML trực quan từ `docs/nhat_ky_xay_dung/PROGRESS.md` & `docs/09_go_live_hypercare_kpi.md` | Hiển thị luồng 3 giai đoạn `M1 → M2 → M3` (mỗi giai đoạn dừng chờ BA duyệt), {so_q} câu hỏi mở `Q-MK-01..07` đã chốt, {so_diem_review} điểm BA rà soát phát hiện khi duyệt M2 (thiếu unit test, thẻ kho chưa đồng bộ…) và {so_bug} lỗi `BUG-MK` đã xử lý trong `docs/09`. | BA viết đặc tả, Claude Code xây dựng, rồi BA review phát hiện điểm lệch.<br>Qua {so_giai_doan} giai đoạn duyệt và {so_diem_review} điểm rà soát, toàn bộ lỗi đều được sửa và kiểm chứng. |
| **6** | **Lark Base: Bảng & Dashboard**<br>`0:50–1:15` | **25s** | Lark Web — Base *"Mẫu Xanh – AI Ops"* *(blur thanh tài khoản, URL & mã định danh)* | Mở lần lượt: (1) bảng `the_kho` (View *Tồn kho theo SKU*, đọc số dòng thực tế), (2) bảng `don_mua_hang` (đọc số PO thực tế), (3) **Dashboard {so_khoi_dash} khối** (lướt qua 4 khối mới: Giá trị tồn kho, SKU dưới ROP, PO quá hạn giao, Tỷ lệ khớp 3 bên). | Lark Base mở rộng thành {tong_bang} bảng, {tong_view} view và dashboard {so_khoi_dash} khối.<br>Tồn kho tính tổng động từ thẻ kho theo SKU, không lưu tồn trùng lặp. |
| **7** | **Bot trong nhóm Lark**<br>`1:15–1:40` | **25s** | Cửa sổ chat Lark Web nhóm *"Mẫu Xanh – AI Ops"* + `checks_bot.send_and_wait()` | Playwright mở sẵn khung chat nhóm; script gửi thật `/tonkho SP003`, `/muahang`, `/nhapkho PO-202611-031`; quay phản hồi thẻ tương tác theo thời gian thực. Kết thúc cảnh, thu hồi/dọn tin nhắn thử phát sinh. | Nhân viên kho và mua hàng tra cứu ngay trên nhóm chat qua {so_lenh_moi} lệnh mới.<br>Bot trả thẻ tồn kho, gợi ý đặt hàng 28 ngày và tiến độ nhận PO. |
| **8** | **Lark Approval & Trạng thái B7**<br>`1:40–2:00` | **20s** | Lark Web — Approval *"Mẫu Xanh – Duyệt mua hàng & chênh lệch"* *(blur email/ID)* + Base `don_mua_hang` / `hoa_don` nếu B7 đã xong | Mở phiếu PO ≥ 20 triệu (`PO-202612-036`) và phiếu hóa đơn lệch 3 bên (`0080005` / `0080007`) kèm *Giải thích AI*. Đọc trạng thái thực tế của `B7`: nếu đã duyệt/từ chối thì mở tiếp trang Base cho thấy trạng thái đồng bộ; nếu chưa thì giữ nguyên giao diện thực và phụ đề ghi *"đang chờ duyệt"*. | Đơn từ 20 triệu và hóa đơn lệch đi qua luồng duyệt riêng kèm tóm tắt AI.<br>{phu_de_trang_thai_b7} |
| **9** | **Đối chiếu 3 bên & Ca biên dung sai ±2%**<br>`2:00–2:15` | **15s** | Kết hợp bảng kết quả thật `reports/ai_po_eval.md` và minh họa ca test biên `±2,00%` từ `tests/test_mk_three_way.py` | Làm nổi rõ: ca biên lệch **+2,00%** vẫn kết luận **Khớp**, ca vượt dung sai (**+2,01%** ở unit test và **+5,00%** trên `INVPO_07.txt` / HĐ `0080007`) bị đánh **Lệch giá**, kèm nguyên văn câu **Giải thích AI** và **độ tin cậy** đọc từ báo cáo. | Phép tính lệch số lượng và biên dung sai giá đúng ±2,00% chạy bằng code thuần.<br>Vượt ngưỡng là tách ngay Lệch giá và nhờ AI giải thích với {ai_po_pass}/{ai_po_total} ca đạt. |
| **10** | **Kiểm thử (`pytest` thật + phát lại `verify_all` & E2E)**<br>`2:15–2:35` | **20s** | (a) Output **chạy thật** `pytest -q` (10s)<br>(b) Bảng `verify_all` & `reports/e2e_mua_hang_kho_*.md` gắn nhãn **"Phát lại kết quả chạy ngày `<ngày>`"** (10s) | Nửa đầu chạy thật `.venv\Scripts\python -m pytest -q`, render log thật vào Terminal HTML; nửa sau hiển thị bảng kết quả `verify_all` và `TC-MK-E2E` đọc từ `reports/` & `logs/`. | Chạy trực tiếp pytest đạt toàn bộ {pytest_passed} unit test logic thuần.<br>Phát lại kết quả ngày {ngay_chay}: {verify_pass}/{verify_total} kiểm tra Lark thật và E2E {e2e_pass}/{e2e_total} bước đạt. |
| **11** | **Chuẩn bị Go-live & KPI**<br>`2:35–2:45` | **10s** | `reports/ton_dau_ky_chuyen_doi.md` & `docs/09_go_live_hypercare_kpi.md` render HTML | Chia đôi khung hình: bên trái kết quả làm sạch Excel tồn đầu kỳ bẩn ({clean_valid}/{clean_total} dòng hợp lệ, loại {clean_drop} dòng sai, `0` SKU đang bán thiếu); bên phải bảng **{so_kpi} KPI trước/sau** & Hypercare 2 tuần. | Dữ liệu tồn đầu kỳ Excel bẩn được làm sạch còn {clean_valid}/{clean_total} dòng hợp lệ trước go-live.<br>Hệ thống sẵn sàng checklist vận hành, hypercare 2 tuần và {so_kpi} KPI đo lường. |
| **12** | **Kết thúc**<br>`2:45–2:50` | **5s** | Slide HTML outro | Tổng hợp các con số đọc thật lúc quay + link GitHub (`github.com/Nam-phuong624/lark-ai-ops-automation`) và portfolio (`chutranphuongnam.github.io`). | Toàn bộ mã nguồn, tài liệu BA và báo cáo kiểm thử đều công khai trên GitHub.<br>Cảm ơn anh chị đã theo dõi phần trình bày dự án Mẫu Xanh. |

---

## 3. Thao tác tay của người dùng & Phương án xử lý khi Lark Web chặn `headless`

### A. Thao tác tay của người dùng
- **Đăng nhập Lark Web 1 lần trước khi quay Cảnh 6, 7, 8:** Chạy `python scripts/video/record_demo.py --login` để mở trình duyệt Playwright **có giao diện** cho bạn đăng nhập vào tenant thử nghiệm và lưu session vào `.tmp_video/pw_profile/`.
- **Kiểm tra trạng thái `B7` (`TR-MK-03`):** Nếu bạn đã bấm duyệt `PO-202612-036` và từ chối HĐ `0080005` trước khi quay Cảnh 8, script sẽ tự phát hiện `PASS` và quay thêm phần đồng bộ trạng thái về Base; nếu chưa bấm, script quay trạng thái thực tế *"đang chờ duyệt"*, không dựng giả.

### B. Phương án xử lý khi Lark Web không cho phép chạy `headless`
1. **Không sử dụng bất kỳ kỹ thuật né cơ chế phát hiện tự động nào** (không tắt cờ `AutomationControlled`, không giả mạo hay can thiệp cơ chế chống bot).
2. **Thử lớp 1 (Playwright có giao diện, cửa sổ thu nhỏ):** Nếu Lark Web từ chối `headless=True` (redirect về màn hình đăng nhập hoặc lỗi trình duyệt không hỗ trợ), chuyển các cảnh Lark Web (`Cảnh 6, 7, 8`) sang dùng Playwright **có giao diện với cửa sổ thu nhỏ / đặt kích thước viewport `1920×1080` ổn định** trên cùng persistent profile `.tmp_video/pw_profile/` đã đăng nhập. *(Các cảnh local 1, 3, 4, 5, 9, 10, 11, 12 vẫn chạy `headless=True` bình thường).*
3. **Dừng và báo người dùng nếu vẫn bị chặn hoặc gặp CAPTCHA:** Nếu chế độ có giao diện vẫn bị Lark chặn hoặc xuất hiện CAPTCHA, script sẽ **dừng ngay tại cảnh đó và báo cho bạn**, để bạn tự quay tay 3 cảnh Lark Web (`Cảnh 6, 7, 8` tương ứng màn hình Lark Base, Bot và Approval) rồi đưa vào bước dựng video `build_video.py`.
