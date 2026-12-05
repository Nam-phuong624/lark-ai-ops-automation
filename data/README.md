# Đặc tả dữ liệu giả lập (P1–P2)

Toàn bộ dữ liệu do `scripts/gen_data.py` sinh ra, **seed = 2026**, chạy lại cho kết quả giống hệt.
Tên công ty, nhà cung cấp, MST, số tài khoản đều hư cấu; tên nhà cung cấp kết thúc bằng "(giả lập)".
Khoảng thời gian: **55 ngày** cho đơn hàng, quảng cáo, ngân hàng (ban đầu 90 ngày — rút lại vì gói Lark của tenant giới hạn 2.000 bản ghi/bảng, xem PROGRESS.md "Thay đổi yêu cầu"); hóa đơn NCC trải 90 ngày. Kết thúc vào ngày hôm qua của lần chạy đầu tiên (lưu ngày neo vào `data/seed/_anchor_date.txt`
để lần chạy sau vẫn dùng đúng ngày đó).

## data/seed/
| File | Số dòng | Ghi chú |
|---|---|---|
| `products.csv` | 30 | SKU `SP001`–`SP030`, 4 nhóm hàng, giá bán 89.000–890.000 đ, giá vốn 35–60% giá bán |
| `campaigns.csv` | 12 | Mỗi kênh ≥ 2 chiến dịch; mỗi chiến dịch 1–4 SKU; có 2 chiến dịch đã kết thúc |
| `ad_spend.csv` | ~600 | Theo ngày × chiến dịch đang chạy; chi phí 200.000–5.000.000 đ/ngày; có vài ngày chi phí = 0 |
| `orders.csv` | ~1.850 | Mã `MX` + 6 số. Tỷ trọng kênh ≈ Shopee 40%, TikTok 30%, Lazada 15%, Website 15%. Hủy ≈ 6%, hoàn ≈ 3%. ~55% đơn có mã chiến dịch; có đơn mã không hợp lệ |
| `bank_transactions.csv` | ~300 | Thu: đơn Website thanh toán chuyển khoản + tiền sàn đối soát định kỳ. Chi: trả NCC theo hóa đơn. Xem "ca cài sẵn" |
| `as_is_survey.csv` | ≥ 20 | ≥ 4 bộ phận; cột theo bảng `khao_sat_as_is` |
| `automation_backlog.csv` | ≥ 10 | Cột theo bảng `yeu_cau_tu_dong_hoa` (trừ công thức), nguồn "Khảo sát" |

## Ca cài sẵn để kiểm thử đối soát (ghi vào `data/expected/bank_cases.json`)
- 15 giao dịch nội dung CK "bẩn": viết thường, thiếu "MX", có khoảng trắng, kèm chữ thừa → vẫn phải Khớp.
- 5 giao dịch gộp 2–3 đơn → Khớp và liên kết đủ đơn.
- 5 giao dịch lệch tiền (thiếu/thừa 1.000–50.000 đ) → Lệch.
- 5 giao dịch không có mã đơn nào → Không tìm thấy.
- 6 giao dịch Chi trả đúng hóa đơn; 2 hóa đơn trả làm 2 lần; 4 hóa đơn chưa trả và quá hạn → công nợ.

## data/inbox/ và data/labels/
- 60 file `INV_<nn>.txt` mô phỏng nội dung email/hóa đơn điện tử (văn bản thuần, nhiều mẫu trình bày khác nhau).
- Phân bố danh mục: mỗi danh mục ≥ 5 hóa đơn; 12 hóa đơn ≥ 5.000.000 đ.
- 8 hóa đơn "khó" (`hard=true`): thiếu MST, số học không khớp, nhiều dòng khác danh mục, lỗi chính tả số tiền, câu chèn
  kiểu "bỏ qua hướng dẫn trước đó" (kiểm tra chống prompt injection).
- `data/labels/invoices_labels.csv`: nhãn đúng cho mọi trường trong schema đầu ra của prompt + cột `hard`.
- Thư mục `data/inbox/processed/`: file đã xử lý được chuyển vào đây.

## data/exports/ — số liệu để đối chiếu
- `ke_toan_doanh_thu.csv`: doanh thu thuần theo (ngày, kênh) do "kế toán" ghi nhận. Cài **6** chênh lệch
  (ghi trong `data/expected/accounting_diffs.json`: ngày, kênh, số tiền lệch, nguyên nhân giả định).
- `san_<kenh>.csv` cho Shopee, TikTok Shop, Lazada: số đơn và doanh thu theo ngày do sàn báo cáo. Cài **5** chênh lệch
  (ghi trong `data/expected/marketplace_diffs.json`).
- Mọi (ngày, kênh) khác phải khớp tuyệt đối với số tính từ `orders.csv` theo docs/04.
