# Báo cáo chuyển đổi dữ liệu Tồn đầu kỳ

- Nguồn: `ton_dau_ky_ban.xlsx`
- Tổng dòng dữ liệu đọc vào: **38**
- Số dòng hợp lệ (đã chuẩn hóa): **30**
- Số dòng bị loại: **8**
- Tổng số lượng gốc (các dòng số): **970**
- Tổng số lượng sạch sau chuẩn hóa: **932**
- Chênh lệch tổng (gốc − sạch): **+38**

## Đối chiếu danh mục sản phẩm (30 SKU)

- Tổng SKU hợp lệ có tồn đầu kỳ: **30** = **28** SKU đang kinh doanh + **2** SKU ngừng kinh doanh (`SP013, SP027`).
- SKU đang kinh doanh thiếu tồn đầu kỳ: **0** (đủ 100% 28/28 SKU đang kinh doanh).

## Phân tách chứng từ quanh mốc Cutover

- Phiếu nhập kho trước/tại mốc cutover (đã gộp vào số dư Tồn đầu kỳ): **67** dòng.
- Phiếu nhập kho hậu cutover (ghi thành dòng `Nhập mua` riêng trong `the_kho`): **1** dòng.

## Danh sách dòng bị loại & lý do

| Dòng Excel | SKU gốc | Số lượng gốc | Lý do loại |
|---|---|---|---|
| 32 | `SP001` | `12` | Trùng SKU 'SP001' (giữ dòng đầu) |
| 33 | `  sp005` | `8` | Trùng SKU 'SP005' (giữ dòng đầu) |
| 34 | `SP999` | `25` | SKU 'SP999' không tồn tại |
| 35 | `KHONGCO01` | `10` | SKU 'KHONGCO01' không tồn tại |
| 36 | `SP009` | `-5` | Số lượng âm (-5) |
| 37 | `SP010` | `-12` | Số lượng âm (-12) |
| 38 | `SP011` | `None` | Số lượng để trống |
| 39 | `SP012` | `muoi` | Số lượng không phải số ('muoi') |
