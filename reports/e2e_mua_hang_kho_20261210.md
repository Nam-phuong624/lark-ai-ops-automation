# Kết quả E2E — Phân hệ Mua hàng – Kho

- Thời điểm: 2026-12-10 17:50
- Kết luận: **TC-MK-E2E: PASS**

| Bước | Trạng thái | Chi tiết |
|---|---|---|
| 1. Tồn thấp -> Đề xuất (SP003) | PASS | SP003 tồn=3, ROP=6, SL gợi ý=8 |
| 2. PO >= 20tr -> Approval MK | PASS | PO-E2E-HI (22.000.000 đ) -> phiếu 794A13F4… (đã hủy thử) |
| 3. PO < 20tr -> Nhập 1 phần -> Đủ -> Thẻ kho | PASS | đợt 1=Nhận một phần, đợt 2=Đã nhận đủ, +10 SP003 vào the_kho |
| 4. Hóa đơn Khớp 3 bên -> Công nợ | PASS | 3way=Khớp, có trong cong_no_phai_tra=True |
| 5. Đơn bán Hoàn tất -> Xuất bán (BQGQ) | PASS | SL=-2. đơn giá vốn BQGQ=102.538 đ |
| 6. Bán vượt tồn -> Chờ xuất bù -> Tự xuất bù | PASS | oversell=1. backfill=-3 SP006 @ 95.000 đ |
| 7. Lệnh /tonkho, /muahang, /nhapkho | PASS | 3 thẻ phản hồi hợp lệ cho PO-E2E-LO & SP003 |
| 8. Dọn dữ liệu thử & đồng bộ lại công nợ | PASS | đã xóa bản ghi E2E + hủy 1 phiếu duyệt thử |
