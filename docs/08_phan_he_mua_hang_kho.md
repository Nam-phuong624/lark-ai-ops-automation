# 08 — Phân hệ Mua hàng – Kho (Procure-to-Stock)

Tài liệu phân tích nghiệp vụ (Giai đoạn 1) cho phân hệ **Mua hàng – Kho** tích hợp vào hệ thống **Mẫu Xanh – AI Ops**.
Toàn bộ tên bảng, trường tuân thủ quy ước trong `schema/base_schema.json`; chỉ sử dụng **dữ liệu giả lập**.

---

## 1. BRD — Phân hệ Mua hàng – Kho

### 1.1 Bối cảnh & Vấn đề (As-Is)
Hiện tại bộ phận **Mua hàng** và **Thủ kho** của Mẫu Xanh đang vận hành rời rạc, chưa kết nối với sổ sách kế toán và bán hàng trên Lark Base:

| Bộ phận | Việc thủ công hiện tại | Điểm nghẽn & rủi ro |
|---|---|---|
| Mua hàng / Vận hành | Theo dõi tồn kho bằng Excel, tự ước lượng khi đặt hàng | Cập nhật chậm → bán vượt tồn (overselling) hoặc hết hàng mới đặt (stockout) |
| Mua hàng | Đặt hàng nhà cung cấp (NCC) qua Zalo / email | Không có đơn mua hàng (PO) chuẩn, không kiểm soát duyệt chi trước khi đặt |
| Thủ kho | Nhận hàng giao từ NCC theo giấy giao hàng rời | Không đối chiếu với PO; hàng thiếu, hàng lỗi không có vết chuẩn |
| Kế toán | Nhận hóa đơn NCC qua email | Không biết hàng đã về đủ theo PO chưa → rủi ro trả sai giá, sai số lượng hoặc thanh toán cho hàng chưa nhận |

### 1.2 Mục tiêu & Chỉ số đo lường (trước / sau khi go-live)
| Mã KPI | Chỉ số | Ý nghĩa & Cách tính từ dữ liệu |
|---|---|---|
| KPI-MK-01 | Thời gian từ đề xuất đến PO được duyệt | Trung bình `(Thời điểm PO Đã duyệt − Thời điểm gửi thẻ đề xuất)` |
| KPI-MK-02 | Tỷ lệ hóa đơn khớp 3 bên ngay lần đầu | `(Số hóa đơn hàng hóa đạt "Khớp" lần đối chiếu đầu) / (Tổng hóa đơn hàng hóa)` |
| KPI-MK-03 | Số lần hết hàng (stockout) | Số lần/ngày có SKU kinh doanh có `Tồn kho <= 0` hoặc đơn bán không đủ tồn |
| KPI-MK-04 | Độ chính xác tồn kho sau kiểm kê | `1 − |SL hệ thống − SL kiểm kê thực tế| / SL hệ thống` (hoặc tỷ lệ SKU khớp tuyệt đối) |
| KPI-MK-05 | Thời gian xử lý một hóa đơn NCC | Thời gian từ lúc nhận hóa đơn đến khi chốt đối chiếu 3 bên / tạo phiếu duyệt |

### 1.3 Phạm vi
- **Trong phạm vi**:
  - 5 bảng Lark Base mới (`nha_cung_cap`, `don_mua_hang`, `chi_tiet_po`, `phieu_nhap_kho`, `the_kho`) và mở rộng trường trên `san_pham`, `hoa_don`, `nhat_ky_ai`.
  - Tính điểm đặt hàng (ROP) và gửi thẻ đề xuất mua hàng tự động hằng ngày (`SC-MK-01`).
  - Tạo PO và luồng phê duyệt Lark Approval cho `PO ≥ 20.000.000 đ` (dưới ngưỡng tự duyệt).
  - Nhập kho theo PO, tự động ghi `the_kho` (`Nhập mua`), cập nhật `Số lượng đã nhận` và trạng thái PO.
  - Tự động ghi `the_kho` (`Xuất bán`) khi đơn hàng `Hoàn tất` và `Hoàn hàng` khi đơn `Hoàn hàng` / `Hủy` (sau khi đã xuất); **không cho xuất âm kho**.
  - Đối chiếu 3 bên (**PO – Phiếu nhập – Hóa đơn NCC**) theo SKU về số lượng và đơn giá (dung sai giá `±2%`); tích hợp Claude (`claude_runner.py` + prompt mới) để giải thích nguyên nhân chênh lệch khi lệch.
  - 3 lệnh bot mới (`/tonkho`, `/muahang`, `/nhapkho`), giữ nguyên 5 lệnh cũ (`/trogiup`, `/baocao`, `/doisoat`, `/hoadon`, `/gopy`).
  - Làm sạch & chuyển đổi dữ liệu tồn đầu kỳ từ file Excel cố ý bẩn kèm báo cáo chuyển đổi.
  - 4 khối dashboard bổ sung: giá trị tồn kho, SKU dưới điểm đặt hàng, PO quá hạn giao, tỷ lệ khớp 3 bên.
- **Ngoài phạm vi**:
  - Mua hàng đa tiền tệ / nhập khẩu (chỉ dùng VND).
  - Quản lý nhiều kho vật lý, vị trí kệ (bin/shelf), hoặc quản lý lô / hạn sử dụng (FEFO).
  - Gửi email/Zalo đặt hàng tự động tới NCC thật.
  - Hạch toán giá vốn bình quân gia quyền / FIFO (dùng trường `Giá vốn` trên `san_pham` để tính giá trị tồn).

### 1.4 Giả định & Rủi ro
| Loại | Nội dung | Hướng xử lý dự kiến |
|---|---|---|
| Rủi ro nền tảng | Gói Lark miễn phí giới hạn **2.000 bản ghi/bảng** (đã gặp ở P4 với `don_hang`) | Tính tồn đầu kỳ tại ngày neo (cutover) và chỉ ghi `the_kho` từ ngày cutover (không hồi tố 1.842 đơn lịch sử vào `the_kho`) |
| Rủi ro nghiệp vụ | Hóa đơn chi phí dịch vụ (quảng cáo, mặt bằng, phần mềm) không có PO | Áp dụng đối chiếu 3 bên cho hóa đơn hàng hóa / có liên kết PO; giữ nguyên luồng `BR-01` cho hóa đơn dịch vụ |
| Rủi ro AI | AI giải thích lệch 3 bên hoặc trích xuất dòng SKU sai số liệu | Phép tính chênh lệch làm 100% bằng code thuần; AI chỉ diễn giải lời và luôn có `do_tin_cay` (`< 0,80` → `Cần người kiểm tra`) |
| Rủi ro tích hợp | Thay đổi `schema/` có thể làm hỏng `TC-BASE-01` của `verify_all.py` nếu chạy trước khi dựng bảng | Giai đoạn 1 lưu schema đề xuất riêng ở `schema/mua_hang_kho_schema.json`; Giai đoạn 2 mới hợp nhất vào `schema/base_schema.json` và chạy `setup_base.py` |

---

## 2. User Story & Tiêu chí nghiệm thu (MoSCoW)

| Mã | Tên User Story | Ưu tiên (MoSCoW) |
|---|---|---|
| US-MK-01 | Đề xuất mua hàng tự động theo điểm đặt hàng | **Must have** |
| US-MK-02 | Tạo Đơn mua hàng (PO) và duyệt chi qua Lark Approval | **Must have** |
| US-MK-03 | Nhập kho theo PO và tự động ghi thẻ kho | **Must have** |
| US-MK-04 | Tự động xuất kho / hoàn hàng theo trạng thái đơn, không âm kho | **Must have** |
| US-MK-05 | Đối chiếu 3 bên (PO – Phiếu nhập – Hóa đơn NCC) & giải thích lệch bằng AI | **Must have** |
| US-MK-06 | Tra cứu tồn kho, đề xuất mua, trạng thái PO qua Bot Lark | **Must have** |
| US-MK-07 | Làm sạch & chuyển đổi dữ liệu tồn đầu kỳ từ Excel bẩn | **Must have** |
| US-MK-08 | Điều chỉnh kiểm kê & theo dõi KPI Mua hàng – Kho trên Dashboard | **Should have** |

### Chi tiết User Story & Given/When/Then

**US-MK-01 — Đề xuất mua hàng tự động theo điểm đặt hàng.**
*Là nhân viên Mua hàng, tôi muốn hệ thống hằng ngày tự tính điểm đặt hàng theo tốc độ bán 28 ngày gần nhất và cảnh báo SKU sắp hết, để đặt hàng kịp thời trước khi đứt tồn.*
- **Given** bảng `don_hang` có lịch sử đơn `Hoàn tất` trong 28 ngày gần nhất và `san_pham` có `NCC chính` cùng `lead_time`, `tồn tối thiểu`.
- **When** lịch `SC-MK-01` chạy hằng ngày, **Then** hệ thống tính `bán BQ/ngày = tổng SL hoàn tất 28 ngày / 28` và `điểm đặt hàng = ceil(bán BQ/ngày × lead_time) + tồn tối thiểu`.
- **Given** SKU có `tồn hiện tại <= điểm đặt hàng` và `SL gợi ý > 0` (`max(0, ceil(bán BQ/ngày × (lead_time + 14)) + tồn tối thiểu − tồn hiện tại − SL đang về)`), **When** tổng hợp đề xuất hằng ngày (`08:10`), **Then** gửi thẻ đề xuất mua vào nhóm chat gồm SKU, tồn hiện tại, điểm đặt hàng, SL đang về, SL gợi ý đặt và NCC chính. Nếu `SL gợi ý = 0` do đã có PO đang về thì **không** gửi thẻ đề xuất hằng ngày, nhưng vẫn hiển thị `"đã có PO đang về"` khi tra cứu `/muahang`.

**US-MK-02 — Tạo & duyệt Đơn mua hàng (PO).**
*Là nhân viên Mua hàng và Quản lý duyệt, tôi muốn tạo PO chuẩn và duyệt PO giá trị lớn trên Lark Approval, để mọi khoản đặt mua đều có vết phê duyệt.*
- **Given** một PO có `Tổng tiền >= 20.000.000 đ` chuyển từ `Nháp` sang gửi duyệt, **When** hệ thống kiểm tra `BR-MK-03`, **Then** trạng thái PO là `Chờ duyệt` và sinh 1 phiếu Lark Approval thuộc định nghĩa mới **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"** (không tạo trùng khi chạy lại, không sửa định nghĩa `"Mẫu Xanh – Duyệt chi hóa đơn"` cũ).
- **Given** một PO có `Tổng tiền < 20.000.000 đ`, **When** gửi duyệt, **Then** hệ thống tự động duyệt (`Đã duyệt`), không tạo phiếu Approval.
- **When** Quản lý bấm `Đồng ý` hoặc `Từ chối` trên Lark Approval, **Then** trong ≤ 1 phút trạng thái PO cập nhật thành `Đã duyệt` hoặc giữ/chuyển `Hủy` theo kết quả duyệt.

**US-MK-03 — Nhập kho theo PO & tự động ghi thẻ kho.**
*Là Thủ kho, tôi muốn tạo Phiếu nhập kho theo PO để hệ thống tự cộng tồn vào Thẻ kho và cập nhật tiến độ nhận hàng của PO.*
- **Given** một PO đang ở trạng thái `Đã duyệt` hoặc `Nhận một phần`, **When** Thủ kho ghi nhận `phieu_nhap_kho` với `Số lượng thực nhận > 0` (và `Số lượng lỗi >= 0`), **Then** hệ thống tạo bản ghi `the_kho` loại `Nhập mua` với `Số lượng = +Số lượng thực nhận` (chỉ hàng đạt mới cộng tồn) và cộng dồn vào `Số lượng đã nhận` trên `chi_tiet_po`.
- **Given** tổng `Số lượng đã nhận` của mọi SKU trên PO bằng `Số lượng đặt`, **Then** PO tự chuyển sang `Đã nhận đủ`; nếu mới nhận một phần (`0 < đã nhận < đặt`) → `Nhận một phần`.
- **Given** cùng `Số phiếu nhập + SKU` được quét lại, **Then** không ghi trùng `the_kho` hoặc cộng trùng `chi_tiet_po`.

**US-MK-04 — Tự động xuất bán / hoàn hàng & chặn xuất âm kho.**
*Là Thủ kho và Vận hành, tôi muốn đơn hàng hoàn tất tự trừ tồn trong Thẻ kho và đơn hoàn tự cộng lại tồn, nhưng không bao giờ làm tồn kho bị âm.*
- **Given** một đơn hàng chuyển sang `Hoàn tất` và `Tồn hiện tại(SKU) >= Số lượng đơn`, **When** job đồng bộ kho chạy, **Then** tạo 1 dòng `the_kho` loại `Xuất bán` với `Số lượng = -Số lượng đơn` và `Chứng từ gốc = Mã đơn`.
- **Given** đơn hàng chuyển `Hoàn tất` nhưng `Tồn hiện tại(SKU) < Số lượng đơn`, **When** job chạy, **Then** giữ nguyên `Trạng thái = Hoàn tất` trên `don_hang`, **không** ghi dòng xuất âm vào `the_kho`, đánh dấu đơn ở trạng thái `"Chờ xuất bù"`, tính vào `KPI-MK-03` (số lần hết hàng / bán vượt tồn), và khi có phiếu nhập kho đủ hàng thì tự động ghi thẻ kho `Xuất bán` (xuất bán bù) rồi đóng cảnh báo.
- **Given** một đơn đã từng ghi `Xuất bán` nay chuyển sang `Hoàn hàng` (hoặc `Hủy`), **Then** tạo 1 dòng `the_kho` loại `Hoàn hàng` với `Số lượng = +Số lượng đơn`.

**US-MK-05 — Đối chiếu 3 bên (PO – Phiếu nhập – Hóa đơn NCC).**
*Là Kế toán và Quản lý duyệt, tôi muốn mọi hóa đơn NCC hàng hóa được tự đối chiếu với PO và Phiếu nhập trước khi ghi nhận công nợ, để phát hiện ngay lệch số lượng, lệch giá hoặc hóa đơn không có PO.*
- **Given** hóa đơn loại `Mua hàng (PO)` (7 danh mục dịch vụ giữ nguyên luồng `BR-01` cũ) gắn với `PO` và có `chi_tiet_hang` JSON theo SKU trên `hoa_don`, **When** đối chiếu 3 bên chạy:
  - Nếu không có PO hoặc PO chưa có phiếu nhập hợp lệ → `Không có PO`.
  - Nếu `SL hóa đơn != SL thực nhận` ở bất kỳ SKU nào → `Lệch số lượng`.
  - Nếu SL khớp nhưng `|Đơn giá HĐ - Đơn giá PO| / Đơn giá PO > 2%` → `Lệch giá`.
  - Nếu SL khớp và chênh lệch giá `<= 2%` (kể cả đúng `2,00%`) → `Khớp`.
- **Given** kết quả `Khớp`, **Then** hóa đơn được ghi nhận vào `cong_no_phai_tra`.
- **Given** kết quả khác `Khớp` (`Lệch số lượng`, `Lệch giá`, `Không có PO`), **Then** **không** ghi vào `cong_no_phai_tra`, gọi Claude (`claude_runner.py`) sinh giải thích chênh lệch (kèm `do_tin_cay`; nếu `< 0,80` đánh dấu `Cần người kiểm tra`), và tạo phiếu Lark Approval kèm lời giải thích.

**US-MK-06 — Bot Lark tra cứu Kho & Mua hàng.**
*Là nhân viên Mua hàng, Thủ kho và Quản lý, tôi muốn gõ lệnh ngay trong nhóm Lark để xem tồn kho, hàng cần đặt và chi tiết PO chờ nhập.*
- **When** gửi `/tonkho [SKU]`, **Then** bot trả thẻ hiển thị tồn hiện tại, điểm đặt hàng, số lượng đang về (theo từng SKU hoặc tóm tắt các SKU sắp hết nếu bỏ trống `[SKU]`) trong ≤ 30 giây.
- **When** gửi `/muahang`, **Then** bot trả danh sách SKU có `tồn <= điểm đặt hàng` kèm số lượng gợi ý đặt và NCC chính.
- **When** gửi `/nhapkho <số PO>`, **Then** bot trả tóm tắt PO (NCC, trạng thái, từng SKU: đặt / đã nhận / còn chờ nhận).
- **Given** các lệnh cũ (`/trogiup`, `/baocao`, `/doisoat`, `/hoadon`, `/gopy`), **Then** vẫn hoạt động đúng hành vi cũ.

**US-MK-07 — Làm sạch & chuyển đổi Tồn đầu kỳ từ Excel bẩn.**
*Là Quản lý dự án / Thủ kho, tôi muốn nạp số dư tồn đầu kỳ từ file Excel cũ sau khi tự động làm sạch các dòng lỗi, để hệ thống bắt đầu go-live với số liệu sạch và có biên bản đối chiếu.*
- **Given** file Excel tồn đầu kỳ cố ý bẩn (SKU sai hoa/thường, khoảng trắng thừa, SKU không tồn tại trong `san_pham`, dòng trùng SKU, số lượng âm hoặc rỗng), **When** chạy script chuyển đổi, **Then**:
  - Chuẩn hóa SKU (`strip` + `upper`), tách rõ dòng hợp lệ và dòng bị loại kèm lý do.
  - Nạp dòng hợp lệ vào `the_kho` với `Loại giao dịch = Tồn đầu kỳ`, `Chứng từ gốc = OPENING`.
  - Xuất báo cáo chuyển đổi gồm: tổng dòng đọc vào, số dòng hợp lệ, danh sách dòng bị loại kèm lý do, và chênh lệch tổng số lượng trước/sau làm sạch.

**US-MK-08 — Kiểm kê & Dashboard Mua hàng – Kho.**
*Là Thủ kho và Quản lý, tôi muốn ghi nhận chênh lệch kiểm kê qua Thẻ kho và theo dõi sức khỏe kho – mua hàng trên Lark Base Dashboard.*
- **When** Thủ kho nhập giao dịch `Điều chỉnh kiểm kê` (`+` hoặc `-`) trên `the_kho`, **Then** tồn kho SKU tự cập nhật tương ứng (và vẫn tuân thủ không cho điều chỉnh về âm).
- **When** mở Dashboard trên Lark Base, **Then** hiển thị thêm 4 khối: Giá trị tồn kho, SKU dưới điểm đặt hàng, PO quá hạn giao, Tỷ lệ khớp 3 bên.

---

## 3. Quy tắc nghiệp vụ (Business Rules — `BR-MK-xx`)

| Mã | Tên quy tắc | Định nghĩa chi tiết |
|---|---|---|
| **BR-MK-01** | Tồn kho là tổng Thẻ kho | `Tồn hiện tại(SKU) = Σ Số lượng` trên mọi bản ghi `the_kho` của SKU đó (`Tồn đầu kỳ + Nhập mua − Xuất bán + Hoàn hàng ± Điều chỉnh kiểm kê`). **Không** lưu trường tồn kho tĩnh tách rời khỏi sổ `the_kho`. |
| **BR-MK-02** | Điểm đặt hàng & SL gợi ý | `Bán BQ/ngày = Tổng SL đơn Hoàn tất có Ngày hoàn tất trong 28 ngày gần nhất / 28`. `Điểm đặt hàng = ceil(Bán BQ/ngày × Lead time) + Tồn tối thiểu`. Khi `Tồn hiện tại <= Điểm đặt hàng`: tính `SL gợi ý = max(0, ceil(Bán BQ/ngày × (Lead time + 14) + Tồn tối thiểu − Tồn hiện tại − SL đang về))`. Nếu `SL gợi ý = 0` do đã có PO đang về thì **không** gửi thẻ đề xuất hằng ngày (`08:10`), chỉ hiển thị trạng thái `"đã có PO đang về"` trong `/muahang`. |
| **BR-MK-03** | Ngưỡng duyệt Đơn mua hàng (PO) | `Tổng tiền PO = Σ(Số lượng đặt × Đơn giá)`. Nếu `Tổng tiền PO >= 20.000.000 đ` → bắt buộc tạo phiếu Lark Approval trên định nghĩa **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"** (`Chờ duyệt`). Nếu `< 20.000.000 đ` → tự động chuyển `Đã duyệt`. |
| **BR-MK-04** | Chuyển trạng thái PO hợp lệ | Luồng chuẩn: `Nháp → Chờ duyệt → Đã duyệt → Nhận một phần → Đã nhận đủ → Đóng`. Cho phép hủy (`→ Hủy`) khi PO đang ở `Nháp`, `Chờ duyệt` (hoặc bị từ chối Approval), `Đã duyệt` (chưa nhận hàng). **Không** cho phép nhận kho khi PO chưa ở trạng thái `Đã duyệt` hoặc `Nhận một phần`. |
| **BR-MK-05** | Ghi nhận Nhập kho | Chỉ `Số lượng thực nhận` (hàng đạt chất lượng) được cộng vào `the_kho` (`+SL thực nhận`) và `Số lượng đã nhận` trên `chi_tiet_po`. `Số lượng lỗi` được lưu để thống kê/báo NCC nhưng không cộng tồn khả dụng. Nếu `Tổng đã nhận > Số lượng đặt` → đánh dấu cảnh báo giao dư. |
| **BR-MK-06** | Không cho xuất âm kho & Xuất bán bù | Trước khi tạo thẻ kho `Xuất bán` hoặc `Điều chỉnh kiểm kê` giảm tồn: kiểm tra `Tồn hiện tại(SKU) + Δ >= 0`. Nếu `< 0`: giữ nguyên `Hoàn tất` trên `don_hang`, **không ghi thẻ kho âm**, đánh dấu `Trạng thái kho = Chờ xuất bù` (tính vào `KPI-MK-03`). Khi có phiếu nhập đủ hàng cho SKU đó, hệ thống tự động xuất bán bù (theo thứ tự thời gian đơn) và chuyển `Trạng thái kho = Đã xuất`. Chỉ ghi `Hoàn hàng` cho đơn đã có thẻ `Xuất bán`. Chống trùng theo `(Loại giao dịch, Chứng từ gốc, SKU)`. |
| **BR-MK-07** | Đối chiếu 3 bên & dung sai giá | Chỉ áp dụng cho hóa đơn loại `Mua hàng (PO)` (7 danh mục dịch vụ giữ nguyên `BR-01` cũ và `TC-REC-03`). So sánh theo từng SKU giữa **PO (`chi_tiet_po`) – Phiếu nhập (`phieu_nhap_kho`) – Hóa đơn (`Chi tiết hàng (JSON)`)**: (1) Không có PO hợp lệ hoặc chưa có nhập kho → `Không có PO`; (2) `SL hóa đơn != Tổng SL thực nhận` → `Lệch số lượng`; (3) `|Đơn giá HĐ − Đơn giá PO| / Đơn giá PO > 0,02` → `Lệch giá`; (4) SL khớp và sai lệch giá `<= 0,02` → `Khớp`. |
| **BR-MK-08** | Công nợ & AI giải thích lệch | Hóa đơn `Mua hàng (PO)` có kết quả 3 bên là `Khớp` mới được ghi nhận vào `cong_no_phai_tra`. Các trường hợp lệch (`Lệch số lượng`, `Lệch giá`, `Không có PO`) gọi Claude (`claude_runner.py`, prompt mới) tạo `Giải thích lệch 3 bên` kèm `do_tin_cay` (`< 0,80` → gắn `Cần người kiểm tra`) và tạo phiếu Lark Approval **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"** (ghi `Số PO`, `Kết quả 3 bên`, `Giải thích AI`). |
| **BR-MK-09** | Làm sạch tồn đầu kỳ | Dữ liệu Excel tồn đầu kỳ phải chuẩn hóa SKU (`trim`, `uppercase`), loại dòng thiếu/sai kiểu số lượng, số lượng `< 0`, SKU không có trong `san_pham`, và xử lý dòng trùng SKU. Mọi dòng loại đều ghi rõ lý do vào báo cáo chuyển đổi. |
| **BR-MK-10** | Bảo toàn hệ thống cũ & bảo mật AI | Toàn bộ logic số học chạy bằng code thuần có unit test; AI chỉ dùng `claude_runner.py` (gói Pro, không dùng `anthropic` SDK/API key). Giữ nguyên 5 lệnh bot cũ và 29 kiểm tra `verify_all.py`. |
| **BR-MK-11** | Định giá vốn trên Thẻ kho | `Tồn đầu kỳ`: lấy `Giá vốn` ban đầu trên `san_pham`. `Nhập mua`: lấy `Đơn giá` PO của lô nhập (`chi_tiet_po`). `Xuất bán`: lấy **giá bình quân gia quyền tại thời điểm xuất** = `round(Tổng giá trị tồn hiện có / Tổng SL tồn hiện có)` (nếu tồn `<= 0`, fallback `Giá vốn` trên `san_pham`). `Hoàn hàng`: hoàn lại đúng `Đơn giá vốn` của giao dịch `Xuất bán` gốc của đơn đó. |

---

## 4. Quy trình As-Is & To-Be (BPMN 2.0)

Các sơ đồ BPMN đầy đủ với **5 swimlane** (**Hệ thống / Bot**, **Mua hàng**, **Quản lý duyệt**, **Thủ kho**, **Kế toán**) và đánh dấu trực quan 3 loại điểm chuyển đổi:
- **`[Số hóa]`**: Chuyển thao tác Excel / Zalo / giấy sang dữ liệu chuẩn trên Lark Base & Approval.
- **`[Tự động]`**: Bot / Scheduler / Rule Engine / AI tự xử lý không cần nhập tay.
- **`[Tích hợp cũ]`**: Kết nối trực tiếp vào bảng và module đã có (`san_pham`, `don_hang`, `hoa_don`, `cong_no_phai_tra`, `nhat_ky_ai`, `approval.py`, `bot.py`).

👉 Xem trực tiếp bộ sơ đồ tương tác tại: **[docs/bpmn/mua_hang_kho_bpmn.html](./bpmn/mua_hang_kho_bpmn.html)**
File chuẩn BPMN 2.0 XML:
- [mk0_as_is_mua_hang_kho.bpmn](./bpmn/mk0_as_is_mua_hang_kho.bpmn) — Quy trình As-Is thủ công & các điểm nghẽn.
- [mk1_de_xuat_tao_po.bpmn](./bpmn/mk1_de_xuat_tao_po.bpmn) — To-Be 1: Đề xuất mua hàng (`SC-MK-01`), Tạo PO & Duyệt PO (`BR-MK-03`).
- [mk2_nhap_kho_xuat_ban.bpmn](./bpmn/mk2_nhap_kho_xuat_ban.bpmn) — To-Be 2: Nhập kho theo PO, Xuất bán / Hoàn hàng & Không xuất âm kho (`BR-MK-05`, `BR-MK-06`).
- [mk3_doi_chieu_3_ben.bpmn](./bpmn/mk3_doi_chieu_3_ben.bpmn) — To-Be 3: Đối chiếu 3 bên (`BR-MK-07`), AI giải thích lệch & Công nợ (`BR-MK-08`).

### Bảng tổng hợp Trigger & Tích hợp mới
| Mã | Trigger | Tần suất | Hành động | Tích hợp hệ thống cũ |
|---|---|---|---|---|
| `SC-MK-01` | Lịch định kỳ (APScheduler) | `08:10` hằng ngày | Tính bán BQ 28 ngày & ROP, gửi thẻ đề xuất mua vào nhóm (chỉ gửi khi `SL gợi ý > 0`) | Đọc `don_hang`, `san_pham`, gửi thẻ qua `bot.py` |
| `TR-MK-01` | Đơn hàng đổi `Hoàn tất` / `Hoàn hàng` / `Hủy` | Quét 1 phút (chung nhịp `TR-04`) | Ghi `the_kho` (`Xuất bán` / `Hoàn hàng`), đánh dấu `Chờ xuất bù` nếu thiếu tồn | Mở rộng `job_orders` trong `scheduler.py` |
| `TR-MK-02` | Thủ kho tạo `phieu_nhap_kho` mới | Quét 1 phút / khi gọi xử lý | Ghi `the_kho` (`Nhập mua`), cập nhật `chi_tiet_po` & trạng thái PO, tự động xuất bù đơn `Chờ xuất bù` nếu đủ tồn | Tái sử dụng `BaseRepo` |
| `TR-MK-03` | Phiếu duyệt PO trên Lark Approval thay đổi | Quét 1 phút (chung nhịp `TR-05`) | Đồng bộ `Đã duyệt` / `Từ chối` về `don_mua_hang` | Tái sử dụng `approval.py` |
| `TR-MK-04` | Lệnh Bot mới `/tonkho`, `/muahang`, `/nhapkho` | Tức thời (WebSocket) | Truy vấn tồn kho, danh sách cần đặt, trạng thái PO | Mở rộng `bot_commands.py` |
| `TR-MK-05` | Nhận hóa đơn NCC qua `/hoadon` hoặc inbox | Khi có hóa đơn hàng hóa | Chạy đối chiếu 3 bên; `Khớp` → công nợ, `Lệch` → AI giải thích + Approval | Tái sử dụng `inbox.py`, `claude_runner.py`, `reconcile.py`, `approval.py` |

---

## 5. Data Dictionary & Schema đề xuất (`schema/mua_hang_kho_schema.json`)

Schema chi tiết dạng JSON (khớp hoàn toàn kiểu trường của `base_schema.py`) được đặt tại [schema/mua_hang_kho_schema.json](../schema/mua_hang_kho_schema.json).

### 5.1 Năm bảng mới
1. **`nha_cung_cap` (Nhà cung cấp)**:
   - `Mã NCC` (`text`, khóa chính, VD: `NCC001`)
   - `Tên NCC` (`text`)
   - `MST` (`text`)
   - `Điều khoản thanh toán (ngày)` (`number`, mặc định `30`)
   - `Lead time (ngày)` (`number`)
   - `SKU cung cấp` (`link` → `san_pham`, `multiple: true`)
   - `Đang hợp tác` (`checkbox`)
2. **`don_mua_hang` (Đơn mua hàng (PO))**:
   - `Số PO` (`text`, khóa chính, VD: `PO-202611-001`)
   - `Nhà cung cấp` (`link` → `nha_cung_cap`, `multiple: false`)
   - `Ngày đặt` (`date`)
   - `Ngày giao dự kiến` (`date`)
   - `Trạng thái` (`single_select`: `Nháp`, `Chờ duyệt`, `Đã duyệt`, `Nhận một phần`, `Đã nhận đủ`, `Đóng`, `Hủy`)
   - `Tổng tiền` (`currency_vnd`)
   - `Mã phiếu duyệt` (`text`)
   - `Trạng thái duyệt` (`single_select`, enum `trang_thai_duyet`)
   - `Ghi chú` (`text`)
   - `Là dữ liệu thử` (`checkbox`)
3. **`chi_tiet_po` (Chi tiết PO)**:
   - `Mã dòng PO` (`text`, khóa chính, dạng `<Số PO>|<SKU>`)
   - `PO` (`link` → `don_mua_hang`, `multiple: false`)
   - `SKU` (`link` → `san_pham`, `multiple: false`)
   - `Số lượng đặt` (`number`)
   - `Đơn giá` (`currency_vnd`)
   - `Thành tiền` (`formula`: `Số lượng đặt * Đơn giá`)
   - `Số lượng đã nhận` (`number`)
   - `Số lượng còn chờ` (`formula`: `Số lượng đặt - Số lượng đã nhận`)
4. **`phieu_nhap_kho` (Phiếu nhập kho)**:
   - `Mã dòng nhập` (`text`, khóa chính, dạng `<Số phiếu>|<SKU>`)
   - `Số phiếu` (`text`, VD: `PNK-202611-001`)
   - `PO` (`link` → `don_mua_hang`, `multiple: false`)
   - `Ngày nhận` (`date`)
   - `SKU` (`link` → `san_pham`, `multiple: false`)
   - `Số lượng thực nhận` (`number`)
   - `Số lượng lỗi` (`number`)
   - `Người nhận` (`text`)
   - `Ghi chú` (`text`)
   - `Là dữ liệu thử` (`checkbox`)
5. **`the_kho` (Thẻ kho)**:
   - `Mã giao dịch kho` (`text`, khóa chính, VD: `TK-20261101-0001`)
   - `SKU` (`link` → `san_pham`, `multiple: false`)
   - `Loại giao dịch` (`single_select`: `Tồn đầu kỳ`, `Nhập mua`, `Xuất bán`, `Hoàn hàng`, `Điều chỉnh kiểm kê`)
   - `Số lượng` (`number` — dương khi nhập/hoàn/tồn đầu, âm khi xuất/giảm kiểm kê)
   - `Đơn giá vốn` (`currency_vnd` — Tồn đầu kỳ: `san_pham.Giá vốn`; Nhập mua: đơn giá PO; Xuất bán: giá bình quân gia quyền tại thời điểm xuất theo `BR-MK-11`; Hoàn hàng: đơn giá vốn của lần xuất gốc)
   - `Giá trị` (`formula`: `Số lượng * Đơn giá vốn`)
   - `Chứng từ gốc` (`text` — `OPENING`, `PNK-...`, `MX...`, `KK-...`)
   - `Thời điểm` (`datetime`)
   - `Ghi chú` (`text`)
   - `Là dữ liệu thử` (`checkbox`)

### 5.2 Mở rộng bảng cũ
- **`san_pham`**: thêm `Tồn tối thiểu` (`number`), `Điểm đặt hàng` (`number`), `NCC chính` (`link` → `nha_cung_cap`, `multiple: false`). *(Tồn kho hiện tại hiển thị bằng View nhóm theo SKU trên `the_kho`, `/tonkho` và Dashboard; nếu Lark API không tạo được cột Rollup tự động, bổ sung hướng dẫn làm tay trong `docs/07_setup_thu_cong.md`).*
- **`don_hang`**: thêm `Trạng thái kho` (`single_select`: `Chưa xử lý`, `Đã xuất`, `Chờ xuất bù`, `Đã hoàn`) để theo dõi xuất bán bù không cần thêm bảng mới.
- **`hoa_don`**: thêm `Loại hóa đơn` (`single_select`: `Chi phí dịch vụ`, `Mua hàng (PO)`), `PO liên kết` (`link` → `don_mua_hang`, `multiple: false`), `Chi tiết hàng (JSON)` (`text` — lưu mảng `[{sku, so_luong, don_gia}]`), `Kết quả đối chiếu 3 bên` (`single_select`: `Chưa đối chiếu`, `Khớp`, `Lệch số lượng`, `Lệch giá`, `Không có PO`), `Giải thích lệch 3 bên` (`text`).
- **`nhat_ky_ai`**: bổ sung option `Giải thích lệch 3 bên` vào trường `Tác vụ`.

### 5.3 Khối Dashboard bổ sung
1. `Giá trị tồn kho` (chỉ số — `Σ(Tồn kho SKU × Giá vốn)`)
2. `SKU dưới điểm đặt hàng` (chỉ số / danh sách SKU cần đặt)
3. `PO quá hạn giao` (chỉ số — PO trạng thái `Đã duyệt` / `Nhận một phần` có `Ngày giao dự kiến < hôm nay`)
4. `Tỷ lệ khớp 3 bên` (chỉ số — `% hóa đơn hàng hóa đạt "Khớp"`)

---

## 6. Ma trận truy vết (User Story → Quy tắc nghiệp vụ → Test Case)

| User Story | Quy tắc nghiệp vụ | Unit Test (`pytest`) | Kiểm tra Base / E2E (`docs/05` & `verify_all.py`) | Mô tả kiểm thử |
|---|---|---|---|---|
| **US-MK-01** | `BR-MK-01`, `BR-MK-02` | `test_rop_and_suggested_qty_with_incoming`, `test_plan_replenishment_suppresses_daily_alert_when_covered` | `TC-MK-03`, `TC-MK-09`, `TC-MK-10` | Tính bán BQ 28 ngày & ROP chính xác; cảnh báo đúng 5 SKU cần đặt, 2 SKU đủ PO không gửi thẻ hằng ngày |
| **US-MK-02** | `BR-MK-03`, `BR-MK-04` | `test_po_lifecycle_and_20m_threshold`, `test_po_summary_and_overdue` | `TC-MK-07`, `TC-MK-10`, `UAT-MK-01` | Biên `PO = 19.999.999` (tự duyệt) vs `PO = 20.000.000` (Lark Approval mới); chặn chuyển trạng thái PO sai |
| **US-MK-03** | `BR-MK-01`, `BR-MK-04`, `BR-MK-05`, `BR-MK-11` | `test_receipt_rejects_unapproved_po`, `test_multi_batch_over_delivery_and_defects` | `TC-MK-09`, `TC-MK-10`, `UAT-MK-02` | Nhập một phần → nhập đủ (PO đổi trạng thái đúng, `the_kho` chỉ cộng SL thực nhận theo đơn giá PO, bỏ qua SL lỗi); bắt ca giao thiếu/dư |
| **US-MK-04** | `BR-MK-01`, `BR-MK-06`, `BR-MK-11` | `test_stock_is_sum_of_ledger`, `test_no_negative_stock_and_auto_backfill`, `test_moving_weighted_average_and_return_cost` | `TC-MK-02`, `TC-MK-04`, `TC-MK-09`, `TC-MK-10` | Đơn `Hoàn tất` trừ kho theo giá BQ gia quyền, `Hoàn hàng` cộng lại; chặn xuất âm & ghi `Chờ xuất bù` (`MX900002`), tự xuất bù khi nhập đủ |
| **US-MK-05** | `BR-MK-07`, `BR-MK-08`, `BR-MK-10` | `test_three_way_tolerance_boundaries`, `test_three_way_qty_mismatch_and_no_po`, `test_explain_discrepancy_confidence_flag`, `test_extract_po_and_payables_split` | `TC-MK-06`, `TC-MK-07`, `TC-MK-10`, `reports/ai_po_eval.md` | Khớp 3 bên ở biên dung sai `±2,00%` vs `2,01%`; bắt sai SL, lệch giá, không có PO, hóa đơn trùng; AI giải thích lệch có `do_tin_cay` & vào Approval mới |
| **US-MK-06** | `BR-MK-01`, `BR-MK-02`, `BR-MK-10` | `test_parse_new_commands`, `test_cards_render_cleanly` | `TC-MK-05`, `TC-MK-08`, `UAT-MK-03` | Lệnh `/tonkho`, `/muahang`, `/nhapkho` trả thẻ đúng ≤ 30s; tồn code = tồn trên view `Tồn kho theo SKU` = `/tonkho SP003`; 5 lệnh cũ vẫn pass |
| **US-MK-07** | `BR-MK-09` | `test_clean_opening_excel_all_dirty_cases`, `test_clean_seed_dirty_excel_matches_expected` | `TC-MK-02`, `reports/ton_dau_ky_chuyen_doi.md` | Làm sạch file Excel tồn đầu kỳ cố ý bẩn (`30/38` dòng hợp lệ), nạp đúng vào `the_kho`, xuất báo cáo đủ dòng loại & chênh lệch tổng |
| **US-MK-08** | `BR-MK-01`, `BR-MK-06`, `Q-MK-04` | `test_stock_is_sum_of_ledger`, `test_no_negative_stock_and_auto_backfill` | `TC-MK-01`, `TC-MK-02`, `TC-MK-10`, `TC-BASE-01..03` | Đủ 5 bảng `< 2.000` dòng + 4 khối dashboard mới; bất biến tồn kho 30/30 SKU; E2E chuỗi Mua hàng – Kho – Hóa đơn – Xuất kho |

*(Toàn bộ mã `TC-MK-01..10` và `UAT-MK-01..03` đã đồng bộ với `docs/05_test_plan.md` mục 1b và 2; `29` mã kiểm tra cũ giữ nguyên và đạt song song trong `scripts/verify_all.py`.)*

---

## 7. Quyết định câu hỏi mở & mâu thuẫn tiềm ẩn (Đã chốt 2026-12-10)

| # | Vấn đề | Quyết định đã chốt |
|---|---|---|
| **Q-MK-01** | Phạm vi áp dụng đối chiếu 3 bên cho hóa đơn cũ/dịch vụ | **Đã chốt:** Chỉ áp dụng đối chiếu 3 bên cho hóa đơn loại **`Mua hàng (PO)`**. 7 danh mục dịch vụ giữ nguyên luồng `BR-01` cũ; `TC-REC-03` phải vẫn đạt. |
| **Q-MK-02** | Công thức Đề xuất mua khi đã có PO đang về | **Đã chốt:** Chu kỳ phủ **14 ngày**; `SL gợi ý = max(0, ceil(bán BQ/ngày × (lead time + 14) + tồn an toàn − tồn hiện tại − SL đang về))`. Nếu `SL gợi ý = 0` do đã có PO đang về thì không gửi lại thẻ hằng ngày, chỉ hiển thị `"đã có PO đang về"` trong `/muahang`. |
| **Q-MK-03** | Trạng thái đơn hàng khi thiếu tồn (`BR-MK-06`) | **Đã chốt:** Giữ `Hoàn tất` trên `don_hang`, không ghi thẻ kho âm; ghi nhận `Chờ xuất bù`; khi phiếu nhập đủ hàng thì tự động ghi thẻ kho `Xuất bán` bù và đóng cảnh báo. Số lần bán vượt tồn tính vào `KPI-MK-03`. |
| **Q-MK-04** | Giới hạn 2.000 dòng/bảng trên tenant Lark miễn phí | **Đã chốt:** Mốc `cutover = _anchor_date`. Ước tính số dòng cả 5 bảng mới (gồm dữ liệu test/E2E) ghi trong `PROGRESS.md`, đảm bảo không bảng nào vượt 2.000 dòng. |
| **Q-MK-05** | Trích xuất dòng hàng SKU trên Hóa đơn NCC | **Đã chốt:** Không thêm bảng mới; mở rộng JSON schema AI với trường tùy chọn `chi_tiet_hang` (`SKU, SL, đơn giá`), lưu dạng JSON trên `hoa_don`, tương thích ngược 60 hóa đơn cũ (`TC-AI-01..03`). Sinh thêm hóa đơn Mua hàng có dòng SKU + tình huống lệch và chạy eval AI riêng. |
| **Q-MK-06** | Định nghĩa Approval cho PO & Lệch 3 bên | **Đã chốt:** Tạo định nghĩa Approval mới **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"** với trường `Số PO`, `Kết quả 3 bên`, `Giải thích AI`. Không sửa định nghĩa cũ. |
| **Q-MK-07** | Lịch `SC-MK-01` & hiển thị Tồn kho | **Đã chốt:** `SC-MK-01` lúc **08:10**. Tồn kho hiển thị bằng view nhóm theo SKU trên `the_kho`, `/tonkho` và dashboard. Nếu API không tạo được Rollup thì ghi bước làm tay vào `docs/07`. Thêm 1 kiểm tra trong `verify_all`: tồn code = tồn trên view = `/tonkho` cho một mẫu SKU. |
