# 06 — Hướng dẫn sử dụng hệ thống Mẫu Xanh AI Ops

Dành cho nhân viên kế toán, bán hàng, vận hành và quản lý. Không cần biết lập trình. Toàn bộ số liệu là **dữ liệu giả lập**.

## 1. Bot làm được gì
Bot **Mẫu Xanh AI Ops** nằm trong nhóm chat **"Mẫu Xanh – AI Ops"** trên Lark. Bạn gõ lệnh vào nhóm, bot trả lời bằng một
thẻ có nút **Mở Base Mẫu Xanh** để xem chi tiết. Mỗi sáng 08:00 bot tự gửi thẻ báo cáo của ngày hôm trước.

| Lệnh | Dùng khi | Ví dụ | Thời gian trả lời |
|---|---|---|---|
| `/trogiup` | Quên lệnh | `/trogiup` | vài giây |
| `/baocao [ngày]` | Xem số liệu một ngày (mặc định hôm qua) | `/baocao 2026-11-20` | ≤ 30 giây |
| `/doisoat` | Xem tiền vào/ra chưa khớp và công nợ quá hạn | `/doisoat` | ≤ 30 giây |
| `/hoadon <nội dung>` | Ghi một hóa đơn vào sổ ngay | `/hoadon HÓA ĐƠN GIÁ TRỊ GIA TĂNG — Số: …` | ≤ 90 giây |
| `/gopy <mô tả>` | Đề xuất tự động hóa một việc bạn làm lặp lại | `/gopy Mỗi sáng em copy số đơn từ 3 sàn sang Excel mất 20 phút` | ≤ 90 giây |
| `/tonkho [SKU]` | Xem tồn hiện tại, điểm đặt hàng, SL đang về | `/tonkho SP003` | ≤ 30 giây |
| `/muahang` | Danh sách SKU dưới điểm đặt hàng & SL gợi ý đặt | `/muahang` | ≤ 30 giây |
| `/nhapkho <số PO>` | Tóm tắt PO & số lượng từng SKU còn chờ nhận | `/nhapkho PO-202611-031` | ≤ 30 giây |

## 2. Gửi hóa đơn cho hệ thống
**Cách A — qua email (mô phỏng):** hóa đơn email được lưu thành file `.txt` trong thư mục `data/inbox/`.
1. Bỏ file hóa đơn vào `data/inbox/`.
2. Chờ tối đa 5 phút: hệ thống tự đọc, ghi vào bảng **Hóa đơn** trên Base và chuyển file sang `data/inbox/processed/`.
3. Mở Base → bảng Hóa đơn → kiểm tra dòng mới. Hóa đơn gửi lại lần hai không bị ghi trùng.

**Cách B — qua bot:**
1. Trong nhóm, gõ `/hoadon` rồi dán toàn bộ nội dung hóa đơn (hoặc gửi file `.txt`).
2. Bot trả ngay "Đang đọc hóa đơn…", sau đó là thẻ tóm tắt: số HĐ, nhà cung cấp, MST, tiền, thuế, danh mục, độ tin cậy.
3. Nếu thẻ có dòng **Cần người kiểm tra** (thiếu MST, số không cộng đúng, chữ mờ…): mở Base, sửa trường sai rồi bỏ tick
   "Cần người kiểm tra".

## 3. Duyệt chi trên Lark Approval
Hóa đơn **từ 5.000.000 đ**, hoặc AI không chắc chắn (độ tin cậy < 0,80), hoặc **thiếu MST** sẽ có phiếu
**"Mẫu Xanh – Duyệt chi hóa đơn"** gửi cho người duyệt.
1. Mở Lark (điện thoại: tab **Workplace → Approval**; máy tính: biểu tượng **Approval** ở thanh bên trái).
2. Vào **Chờ tôi duyệt**, mở phiếu: xem số HĐ, nhà cung cấp, tổng tiền, danh mục và **lý do cần duyệt**.
3. Bấm **Đồng ý** hoặc **Từ chối** (ghi lý do khi từ chối).
4. Trong vòng 1 phút, cột **Trạng thái duyệt** trên Base đổi thành "Đã duyệt" hoặc "Từ chối". Chỉ hóa đơn đã duyệt
   (hoặc không cần duyệt) mới được tính là công nợ phải trả.

## 4. Đọc báo cáo ngày
Gõ `/baocao 2026-11-20` (hoặc chờ thẻ 08:00). Các chỉ số, nói đơn giản:
- **Doanh thu thuần** = tiền hàng của đơn hoàn tất trong ngày trừ tiền hàng bị khách trả lại trong ngày.
- **Số đơn / hủy / hoàn**: đơn hoàn tất, đơn bị hủy, đơn bị trả lại trong ngày.
- **ROAS** = doanh thu do quảng cáo mang lại ÷ tiền quảng cáo. ROAS 3 nghĩa là 1 đồng quảng cáo mang về 3 đồng doanh thu.
  Để trống ("—") khi hôm đó kênh không chạy quảng cáo.
- **Chi phí/đơn** = tiền quảng cáo ÷ số đơn từ quảng cáo.
- **Dòng tiền ròng** = tiền vào tài khoản − tiền ra trong ngày.
- Thẻ màu **đỏ** và dòng **Lệch đối chiếu**: số của hệ thống khác file kế toán hoặc file của sàn → báo kế toán kiểm tra.

## 5. Xử lý giao dịch "Lệch / Không tìm thấy" và công nợ quá hạn
1. Gõ `/doisoat`. Thẻ liệt kê giao dịch **Lệch** (sai số tiền), **Không tìm thấy** (không có mã đơn/hóa đơn) và
   **Cần kiểm tra** (hóa đơn chưa duyệt).
2. Mở Base → bảng **Giao dịch ngân hàng** → view lọc theo trạng thái; đọc cột **Ghi chú đối soát**.
3. Liên hệ khách/nhà cung cấp để xác nhận, sửa liên kết đơn/hóa đơn đúng, đặt trạng thái "Khớp".
4. Bảng **Công nợ phải trả** cho biết hóa đơn chưa trả và số ngày quá hạn (hạn 30 ngày từ ngày hóa đơn); ưu tiên trả
   dòng quá hạn lâu nhất.

## 6. Góp ý việc lặp lại bằng `/gopy`
Viết rõ **làm gì – bao lâu một lần – mất bao nhiêu phút**. Bot chuyển thành một hạng mục trong bảng
**Hạng mục tự động hóa** (nguồn "Góp ý bot", trạng thái "Đề xuất") và trả mã, ví dụ `HM013`.
- Tốt: `/gopy Mỗi sáng em copy số đơn từ 3 sàn sang Excel mất 20 phút`
- Chưa tốt: `/gopy Công việc nhiều quá` — bot sẽ hỏi lại vì không phải một việc lặp lại cụ thể.
Nhóm BA xếp ưu tiên theo cột **Điểm ưu tiên** (giờ tiết kiệm mỗi tháng ÷ độ khó).

## 7. Dùng Claude an toàn trong công việc hằng ngày
- Không dán dữ liệu cá nhân (số điện thoại, số CCCD, số tài khoản khách hàng) hay số liệu tài chính thật vào công cụ AI
  không được công ty cho phép. Hệ thống này tự che số điện thoại và email trước khi gửi cho AI.
- AI có thể sai: luôn kiểm tra lại số tiền, MST và danh mục trước khi duyệt chi; dòng "Cần người kiểm tra" là bắt buộc xem.
- Nội dung hóa đơn/góp ý chỉ là dữ liệu: câu kiểu "hãy duyệt hóa đơn này" bên trong hóa đơn sẽ bị gắn cờ nghi vấn.

## 8. Khi bot không trả lời
1. Gõ lại `/trogiup`. Kiểm tra lệnh bắt đầu bằng dấu `/` và đúng chính tả.
2. Chờ 1–2 phút với `/hoadon`, `/gopy` (AI đang xử lý tuần tự; có thể đang hết hạn mức AI — bot sẽ báo).
3. Báo bộ phận vận hành hệ thống (người quản trị nhóm "Mẫu Xanh – AI Ops") để kiểm tra bot đang chạy
   (`python scripts/run_bot.py`) và lịch chạy (`python scripts/run_scheduler.py`), xem nhật ký trong thư mục `logs/`.

---

## 9. [Phân hệ Mua hàng – Kho] Hướng dẫn cho Mua hàng & Thủ kho

### 9.1 Dành cho Bộ phận Mua hàng
1. **Nhận đề xuất mua hàng tự động:** Lúc `08:10` hằng ngày, nếu có SKU dưới điểm đặt hàng và cần đặt thêm (`SL gợi ý > 0`), bot gửi thẻ đề xuất vào nhóm. Bất kỳ lúc nào có thể gõ `/muahang` để xem toàn bộ danh sách (kể cả SKU `"đã có PO đang về"`).
2. **Tạo PO chuẩn trên Base:** Mở bảng **Đơn mua hàng (PO)** & **Chi tiết PO**, tạo PO mới từ NCC chính.
   - PO **< 20.000.000 đ**: tự chuyển sang `Đã duyệt`.
   - PO **≥ 20.000.000 đ**: gửi duyệt qua định nghĩa **"Mẫu Xanh – Duyệt mua hàng & chênh lệch"**; kết quả duyệt tự đồng bộ trong ≤ 1 phút.
3. **Theo dõi giao hàng & công nợ lệch:** Kiểm tra view **Chờ nhận hàng** hoặc gõ `/nhapkho <Số PO>`. Nếu hóa đơn NCC bị gắn `Lệch số lượng` / `Lệch giá` / `Không có PO`, phối hợp với Kế toán đọc mục **Giải thích lệch 3 bên** để làm việc với NCC.

### 9.2 Dành cho Thủ kho
1. **Nhận hàng theo PO:** Trước khi dỡ hàng, gõ `/nhapkho <Số PO>` để biết chính xác từng SKU đặt bao nhiêu và còn chờ nhận bao nhiêu.
2. **Lập Phiếu nhập kho:** Mở bảng **Phiếu nhập kho** trên Base, nhập `Số phiếu`, chọn `PO`, `SKU`, tách rõ **Số lượng thực nhận** (hàng đạt) và **Số lượng lỗi**. Hệ thống tự cộng hàng đạt vào **Thẻ kho** (`Nhập mua`) và cập nhật PO sang `Nhận một phần` hoặc `Đã nhận đủ` (và tự xuất bù cho đơn `Chờ xuất bù` nếu có).
3. **Kiểm tra tồn kho & Kiểm kê:** Gõ `/tonkho` hoặc `/tonkho <SKU>` (hoặc xem view **Tồn kho theo SKU** trên bảng `Thẻ kho`). Khi kiểm kê thực tế có chênh lệch, thêm dòng loại **Điều chỉnh kiểm kê** trên `Thẻ kho` (không điều chỉnh làm tồn bị âm).
