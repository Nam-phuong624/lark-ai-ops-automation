# 01 — BRD: Tự động hóa vận hành tài chính – bán hàng cho Mẫu Xanh (giả lập)

## 1. Bối cảnh
Mẫu Xanh (công ty hư cấu) bán mỹ phẩm trên 4 kênh: Shopee, TikTok Shop, Lazada, Website. Khoảng 30 SKU, 30–40 đơn/ngày,
12 chiến dịch quảng cáo đang chạy. Dữ liệu nằm rải rác: file xuất từ sàn, trang quản lý quảng cáo, sao kê ngân hàng,
hóa đơn điện tử gửi về email kế toán. Báo cáo ngày làm thủ công bằng Excel.

## 2. Vấn đề (as-is)
| Bộ phận | Việc thủ công | Vấn đề |
|---|---|---|
| Kế toán | Đọc email hóa đơn, nhập tay vào sổ, phân loại chi phí | Mất thời gian, nhập sai số tiền/MST, phân loại không thống nhất |
| Kế toán | Dò sao kê ngân hàng với đơn hàng Website và hóa đơn | Nội dung chuyển khoản ghi sai, gộp nhiều đơn; dễ sót |
| Vận hành | Tải file sàn, ghép với chi phí QC, làm báo cáo ngày | Ghép SKU – kênh – chiến dịch thủ công, số liệu lệch với kế toán |
| Quản lý | Duyệt chi qua tin nhắn | Không có vết duyệt, không biết hóa đơn nào chưa thanh toán |

Chi tiết thời gian từng bước: bảng `khao_sat_as_is` (data/seed/as_is_survey.csv).

## 3. Mục tiêu và chỉ số thành công
| Mục tiêu | Chỉ số | Mục tiêu (trên dữ liệu giả lập) |
|---|---|---|
| Giảm nhập tay hóa đơn | % hóa đơn AI xử lý không cần sửa | ≥ 85% |
| Chính xác dữ liệu hóa đơn | Độ chính xác trích xuất số HĐ, MST, tổng tiền | ≥ 95% mỗi trường |
| Phân loại chi phí thống nhất | Độ chính xác danh mục | ≥ 90% |
| Đối soát nhanh, đủ | % giao dịch tự ghép đúng | ≥ 90%; 0 ghép sai được tự động xác nhận |
| Báo cáo ngày đúng giờ | Báo cáo gửi lúc 08:00 | 100% ngày chạy thử |
| Phát hiện lệch số liệu | % chênh lệch cài sẵn được phát hiện | 100%, 0 báo động sai |
| Có vết duyệt chi | % hóa đơn ≥ 5 triệu có phiếu Lark Approval | 100% |

## 4. Phạm vi
**Trong phạm vi**: Lark Base (11 bảng), AI trích xuất/phân loại hóa đơn, luồng Lark Approval duyệt chi, đối soát ngân hàng,
công nợ phải trả, báo cáo ngày + đối chiếu, bot Lark (5 lệnh), thu góp ý thành backlog, tài liệu và hướng dẫn.
**Ngoài phạm vi**: xem docs/00 mục 3.

## 5. Các bên liên quan (giả lập)
| Vai trò | Nhu cầu chính |
|---|---|
| Kế toán | Hóa đơn tự vào sổ, đối soát nhanh, biết công nợ |
| Trưởng phòng Bán hàng / Vận hành | Báo cáo ngày theo kênh, ROAS, hủy/hoàn |
| Giám đốc (người duyệt) | Duyệt chi có đủ thông tin, trên điện thoại |
| Trưởng phòng Công nghệ | Danh sách hạng mục, ưu tiên, tiến độ, tỷ lệ AI đúng |

## 6. Quy tắc nghiệp vụ
- BR-01: Hóa đơn có tổng tiền ≥ 5.000.000 đ **hoặc** độ tin cậy AI < 0,80 **hoặc** thiếu MST → bắt buộc qua Lark Approval.
  Còn lại → "Không cần duyệt", nhưng vẫn lưu đầy đủ.
- BR-02: AI không bao giờ tự xác nhận khớp đối soát khi độ tin cậy < 0,90; chuyển trạng thái "Cần kiểm tra".
- BR-03: Doanh thu ghi nhận theo ngày đơn "Hoàn tất"; đơn hủy không tính doanh thu; đơn hoàn trừ doanh thu ngày hoàn.
- BR-04: Một giao dịch có thể khớp nhiều đơn (khách chuyển gộp); tổng tiền phải khớp chính xác.
- BR-05: Chênh lệch báo cáo so với kế toán/sàn > 0 đ ở bất kỳ (ngày, kênh) nào → đánh dấu "Lệch" và nêu trong thẻ báo cáo.
- BR-06: Không gửi dữ liệu cá nhân (tên, SĐT khách) cho AI; chỉ gửi nội dung hóa đơn của nhà cung cấp.

## 7. Giả định và rủi ro
| Giả định / rủi ro | Cách xử lý |
|---|---|
| Gói Lark miễn phí có thể giới hạn Base/Approval | Kiểm tra ở P0; nếu thiếu tính năng, ghi BLOCKERS và điều chỉnh phạm vi |
| API tạo định nghĩa phê duyệt có thể bị hạn chế theo tenant | Phương án dự phòng: tạo thủ công trong Approval Admin, code chỉ tạo phiếu |
| AI trích xuất sai | Ngưỡng tin cậy + người kiểm tra + nhật ký AI để đo tỷ lệ đúng |
| AI chạy bằng hạn mức gói Pro qua `claude -p`: có thể chạm giới hạn 5 giờ/tuần, chậm hơn API | Cache kết quả, chạy tuần tự, hết hạn mức thì xếp hàng chạy lại; khi triển khai thật cho doanh nghiệp sẽ chuyển sang Claude API (chỉ đổi `claude_runner.py`) |
