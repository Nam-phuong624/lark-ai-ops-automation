# 04 — Data dictionary, quy tắc ghép dữ liệu và định nghĩa KPI

Cấu trúc chi tiết từng trường: `schema/base_schema.json` (nguồn sự thật cho P3). Tài liệu này mô tả ý nghĩa và quy tắc.

## 1. Nguồn dữ liệu (giả lập)
| Nguồn | Mô phỏng bằng | Bảng đích |
|---|---|---|
| Danh mục sản phẩm | `data/seed/products.csv` | `san_pham` |
| Đơn hàng các sàn + Website | `data/seed/orders.csv` | `don_hang` |
| Quản lý quảng cáo | `data/seed/campaigns.csv`, `data/seed/ad_spend.csv` | `chien_dich_qc`, `chi_phi_qc` |
| Sao kê ngân hàng | `data/seed/bank_transactions.csv` | `giao_dich_ngan_hang` |
| Email hóa đơn điện tử | `data/inbox/*.txt` | `hoa_don` |
| Số liệu kế toán | `data/exports/ke_toan_doanh_thu.csv` | chỉ dùng để đối chiếu |
| Số liệu sàn | `data/exports/san_<kenh>.csv` | chỉ dùng để đối chiếu |
| Khảo sát as-is | `data/seed/as_is_survey.csv` | `khao_sat_as_is` |
| Backlog tự động hóa | `data/seed/automation_backlog.csv` | `yeu_cau_tu_dong_hoa` |

## 2. Danh mục dùng chung
- **Kênh**: Shopee, TikTok Shop, Lazada, Website.
- **Nền tảng quảng cáo**: Shopee Ads, TikTok Ads, Lazada Sponsored, Facebook Ads, Google Ads.
- **Trạng thái đơn**: Mới, Hoàn tất, Hủy, Hoàn hàng.
- **Danh mục chi phí**: Hàng hóa – nguyên vật liệu; Vận chuyển – kho vận; Quảng cáo – marketing; Phần mềm – dịch vụ số;
  Thuê mặt bằng; Văn phòng phẩm – vật tư; Phí sàn – phí thanh toán; Khác.
- **Trạng thái đối soát**: Chưa đối soát, Khớp, Lệch, Không tìm thấy, Cần kiểm tra.
- **Trạng thái duyệt**: Không cần duyệt, Chờ duyệt, Đã duyệt, Từ chối.

## 3. Quy tắc ghép SKU – kênh – chiến dịch
1. Mỗi đơn có `sku` (liên kết `san_pham`) và `kenh`. `ma_chien_dich` lấy từ tham số nguồn (UTM/mã chiến dịch của sàn) nếu có.
2. Chiến dịch gắn với đúng 1 kênh bán và 1 hoặc nhiều SKU.
3. Đơn có `ma_chien_dich` hợp lệ → quy về chiến dịch đó. Đơn không có mã nhưng SKU + kênh thuộc **đúng một** chiến dịch đang chạy
   trong ngày đặt → quy về chiến dịch đó (gán "suy luận"). Nhiều hơn một ứng viên hoặc không có → "Tự nhiên" (organic).
4. Chi phí QC phân bổ theo ngày – chiến dịch – kênh; ROAS tính ở mức kênh và chiến dịch.
5. Mã không hợp lệ (không tồn tại, khác kênh) → ghi cảnh báo, coi như không có mã.

## 4. Định nghĩa KPI (theo ngày D, kênh K)
| KPI | Công thức | Ghi chú |
|---|---|---|
| Doanh thu | Σ `doanh_thu` các đơn có `ngay_hoan_tat` = D, trạng thái Hoàn tất | Đơn hủy không tính |
| Doanh thu hoàn | Σ `doanh_thu` các đơn có `ngay_hoan` = D | Trừ vào doanh thu thuần |
| Doanh thu thuần | Doanh thu − Doanh thu hoàn | |
| Số đơn | Số đơn Hoàn tất có `ngay_hoan_tat` = D | |
| Số đơn hủy | Số đơn có `ngay_huy` = D | |
| Số đơn hoàn | Số đơn có `ngay_hoan` = D | |
| Tỷ lệ hủy/hoàn | (hủy + hoàn) / (số đơn đặt ngày D) | Mẫu số = đơn đặt trong ngày |
| Chi phí QC | Σ `chi_phi` trong `chi_phi_qc` ngày D của các chiến dịch thuộc kênh K | |
| ROAS | Doanh thu thuần quy về chiến dịch / Chi phí QC | Chi phí = 0 → để trống, không chia |
| Chi phí/đơn (CPO) | Chi phí QC / Số đơn quy về chiến dịch | Số đơn = 0 → để trống |
| Tiền vào | Σ giao dịch Thu ngày D | Mức toàn công ty (kênh = "Tất cả") |
| Tiền ra | Σ giao dịch Chi ngày D | Mức toàn công ty |
| Dòng tiền ròng | Tiền vào − Tiền ra | |
| Chênh lệch vs kế toán | Doanh thu thuần (hệ thống) − doanh thu thuần (file kế toán) | ≠ 0 → "Lệch" |
| Chênh lệch vs sàn | Số đơn & doanh thu (hệ thống) − (file sàn) | ≠ 0 → "Lệch" |

Tiền: VND, số nguyên, không làm tròn trung gian. Ngày theo múi giờ Asia/Ho_Chi_Minh.

## 5. Quy tắc đối soát ngân hàng
- **Thu**: chuẩn hóa nội dung CK (bỏ dấu, viết hoa, bỏ ký tự đặc biệt). Tìm mẫu mã đơn `MX\d{6}` (chấp nhận thiếu tiền tố "MX",
  có khoảng trắng). Tổng tiền các đơn tìm thấy = số tiền giao dịch → Khớp. Tìm thấy nhưng lệch tiền → Lệch. Không thấy → Không tìm thấy.
- **Chi**: khớp với hóa đơn Đã duyệt / Không cần duyệt theo MST trong nội dung hoặc tên NCC + số tiền = tổng tiền hóa đơn
  (cho phép trả nhiều lần: tổng các lần = tổng tiền → đã trả đủ).
- Có thể dùng AI gợi ý khi quy tắc không ra kết quả, nhưng theo BR-02 chỉ được đặt "Cần kiểm tra", không tự xác nhận.

## 6. Công nợ phải trả
Hóa đơn Đã duyệt / Không cần duyệt − tổng tiền đã chi khớp > 0 → 1 dòng trong `cong_no_phai_tra`:
còn nợ, hạn thanh toán = ngày hóa đơn + 30 ngày, số ngày quá hạn = max(0, hôm nay − hạn).

## 7. Bảo mật dữ liệu
- Base: chỉ tài khoản của bạn và bot có quyền. Không chia sẻ công khai link Base.
- AI: chỉ nhận nội dung hóa đơn của nhà cung cấp (dữ liệu giả lập); không nhận tên, SĐT khách hàng.
- Nhật ký AI lưu tóm tắt đầu vào (≤ 200 ký tự), không lưu toàn văn.
