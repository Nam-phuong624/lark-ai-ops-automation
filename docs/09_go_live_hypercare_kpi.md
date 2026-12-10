# Go-live, Hypercare, Nhật ký lỗi & KPI — Phân hệ Mua hàng – Kho (Procure-to-Stock)

Tài liệu cho **Giai đoạn 3** của Phân hệ Mua hàng – Kho (tuân thủ `docs/08_phan_he_mua_hang_kho.md` và 7 quyết định `Q-MK-01..07`).

---

## 1. Nhật ký lỗi phát hiện & khắc phục

| Mã lỗi | Mô tả hiện tượng | Nguyên nhân gốc | Cách sửa | Bằng chứng & Trạng thái |
|---|---|---|---|---|
| **BUG-MK-01** | Khi nạp kết quả AI giải thích lệch 3 bên vào bảng `nhat_ky_ai`, Lark trả lỗi `800030005` cho trường `Tác vụ`. | `scripts/setup_base.py` trước đó chỉ tạo bảng/trường mới (`+field-create`), chưa cập nhật bổ sung option mới (`Giải thích lệch 3 bên`) vào trường `single_select` của bảng đã tồn tại. | Bổ sung bước đồng bộ option cho các trường `single_select` đã tồn tại trong `scripts/setup_base.py` bằng `+field-update`, giữ nguyên các option cũ và nối thêm option mới còn thiếu. | **Đã đóng.** Chạy lại `setup_base.py` và `scripts/eval_ai_po.py --ingest-base` exit code `0`, nạp thành công vào `nhat_ky_ai`. |
| **BUG-MK-02** | `tests/test_gen_data.py::test_deterministic` thất bại sau khi sinh `data/seed/ton_dau_ky_ban.xlsx`. | `openpyxl.Workbook.save()` tự ghi timestamp thời điểm hiện tại vào `docProps/core.xml` và metadata entry trong file `.xlsx` (ZIP), làm hash file thay đổi giữa 2 lần chạy `gen_data.py` với cùng seed `2026`. | Trong `scripts/gen_mk_data.py`, chuẩn hóa ghi đè timestamp trong `docProps/core.xml` và `ZipInfo.date_time` về mốc cố định `2026-12-04T00:00:00Z`. | **Đã đóng.** `pytest tests/test_gen_data.py` đạt `7 passed`, hash file deterministic qua nhiều lần sinh. |
| **BUG-MK-03** | `TC-APV-02` trong `src/aiops/checks_p7.py` đếm cả hóa đơn `Mua hàng (PO)` vào kiểm tra phiếu duyệt chi cũ (`BR-01`). | `TC-APV-02` ban đầu quét toàn bộ `hoa_don`, nhưng theo `Q-MK-01` và `Q-MK-06`, hóa đơn `Mua hàng (PO)` đi theo luồng đối chiếu 3 bên và định nghĩa Approval riêng `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"`. | Lọc `Loại hóa đơn != "Mua hàng (PO)"` trong `TC-APV-02` để giữ đúng phạm vi hóa đơn dịch vụ cũ (`BR-01`), và bổ sung `TC-MK-06`, `TC-MK-07` kiểm tra riêng nhóm `Mua hàng (PO)`. Ghi nhận lý do vào `docs/05_test_plan.md` và `PROGRESS.md`. | **Đã đóng.** `verify_all.py` giữ nguyên `TC-APV-02` PASS đồng thời tách bạch 2 luồng duyệt. |

---

## 2. Checklist Go-live (Phân hệ Mua hàng – Kho)

| Hạng mục | Việc cần làm | Người phụ trách | Cách kiểm tra đạt |
|---|---|---|---|
| **1. Chuyển đổi dữ liệu** | Chạy làm sạch file tồn đầu kỳ (`scripts/load_mk_data.py`), đối chiếu báo cáo `reports/ton_dau_ky_chuyen_doi.md`; nạp NCC, PO, Phiếu nhập, Thẻ kho trước & sau mốc `cutover = _anchor_date`. | Kỹ thuật + Thủ kho | `30/38` dòng hợp lệ (`28` SKU đang bán + `2` SKU ngừng bán `SP013, SP027`), `0` SKU đang bán thiếu tồn; `TC-MK-02` đạt `30/30` SKU khớp bất biến tồn kho; 5 bảng mới `< 2.000` dòng (`TC-MK-01`). |
| **2. Hạ tầng Lark Base & Approval** | Chạy `scripts/setup_base.py` kiểm tra 16 bảng, 8 view mới, 4 khối dashboard; kiểm tra định nghĩa Approval `"Mẫu Xanh – Duyệt mua hàng & chênh lệch"` trạng thái `ACTIVE`; thực hiện bước tạo cột Rollup thủ công theo `docs/07_setup_thu_cong.md` mục 9 (nếu cần trên bảng `san_pham`). | Kỹ thuật / Admin Lark | `TC-BASE-01..03` PASS; `TC-MK-07` PASS; xem được tồn kho theo SKU trên View `Tồn kho theo SKU` và Dashboard. |
| **3. Phân quyền theo vai trò** | Cấp quyền sửa `don_mua_hang`, `chi_tiet_po` cho **Mua hàng**; quyền tạo `phieu_nhap_kho` cho **Thủ kho**; khóa sửa trực tiếp `the_kho` (chỉ hệ thống ghi qua `TR-MK-01/02` hoặc phiếu kiểm kê có duyệt); cấp quyền duyệt `approval_mk` cho **Quản lý**. | Admin Lark | Mua hàng/Thủ kho thao tác đúng phạm vi; không phát sinh sửa tay sai lệch `the_kho`. |
| **4. Đào tạo & UAT** | Hướng dẫn Mua hàng & Thủ kho theo `docs/06_huong_dan_su_dung.md` (lệnh `/tonkho`, `/muahang`, `/nhapkho` và quy trình nhận hàng/PO); chạy thử 3 ca `UAT-MK-01..03` trong `docs/05_test_plan.md`. | BA / Quản lý vận hành | Người dùng thực hành đúng `/tonkho`, `/muahang`, `/nhapkho` (`TC-MK-08` PASS) và hoàn tất duyệt tay `UAT-MK-01`. |
| **5. Phương án quay lui (Rollback)** | Nếu phát sinh lỗi chặn vận hành: (a) tạm dừng scheduler `run_scheduler.py` (tắt `SC-MK-01`, `TR-MK-01..03`); (b) cô lập dữ liệu thử theo cờ `Là dữ liệu thử = true`; (c) quay lại nhập tay trên bản sao Excel tồn đầu kỳ đã xuất trước cutover; các luồng cũ (`BR-01`, 60 HĐ dịch vụ, `/baocao`, `/doisoat`, `/hoadon` cũ) không bị ảnh hưởng do tách định nghĩa Approval và phân loại `Loại hóa đơn`. | Kỹ thuật | Thời gian quay lui ≤ 15 phút; 29 kiểm tra cũ trong `verify_all.py` không bị ảnh hưởng. |

---

## 3. Kế hoạch Hypercare (2 tuần đầu sau Go-live)

- **Thời gian:** 14 ngày kể từ ngày vận hành chính thức trên Base mới.
- **Kênh tiếp nhận lỗi & phản hồi:** người dùng gõ `/gopy <mô tả lỗi hoặc vướng mắc>` ngay trong nhóm Lark vận hành. Bot tự chuẩn hóa và ghi thành 1 bản ghi trong bảng **`hang_muc_tu_dong_hoa`** (`Nguồn = "Góp ý bot"`) để BA và kỹ thuật phân loại hằng ngày lúc 09:00 và 17:00.

| Mức độ | Định nghĩa | Ví dụ | Người xử lý | Thời gian phản hồi | Thời gian khắc phục mục tiêu |
|---|---|---|---|---|---|
| **P1 – Nghiêm trọng** | Sai lệch số liệu tồn kho/công nợ, kẹt đồng bộ duyệt PO ≥ 20 triệu, hoặc dừng bot/scheduler không ghi thẻ kho. | Đơn `Hoàn tất` trừ âm kho; hóa đơn lệch 3 bên vẫn đẩy vào `cong_no_phai_tra`; bot không phản hồi. | Kỹ thuật chính + Kế toán trưởng | ≤ 15 phút | ≤ 2 giờ (hoặc kích hoạt phương án quay lui tạm thời). |
| **P2 – Trung bình** | Sai định dạng thẻ đề xuất, chậm đồng bộ Approval > 1 phút nhưng ≤ 5 phút, AI giải thích thiếu ngữ cảnh hoặc độ tin cậy thấp hàng loạt. | Thẻ `/muahang` hiển thị thiếu cột; phiếu duyệt đã xử lý nhưng chờ chu kỳ sau mới cập nhật. | BA + Kỹ thuật | ≤ 1 giờ | Trong ngày làm việc (≤ 8 giờ). |
| **P3 – Thấp** | Cải thiện câu chữ thông báo, thêm bộ lọc view trên Dashboard, đề xuất tiện ích bổ sung. | Góp ý sắp xếp thứ tự SKU trên `/muahang`, thêm cột hiển thị trên view thủ kho. | BA | ≤ 4 giờ | Tổng hợp xử lý ở bản cập nhật cuối tuần Hypercare. |

---

## 4. Bộ KPI đo trước / sau (Phân hệ Mua hàng – Kho)

Toàn bộ KPI được tính tự động từ dữ liệu bảng trên Lark Base (phục vụ đánh giá hiệu quả trước và sau khi go-live):

| Mã KPI | Tên KPI | Trước Go-live (As-is, ước tính/khảo sát) | Công thức tính từ dữ liệu sau Go-live | Nguồn bảng |
|---|---|---|---|---|
| **KPI-MK-01** | Thời gian từ đề xuất mua đến khi PO được duyệt | Trao đổi qua Zalo/email, tổng hợp Excel thủ công (nhiều ngày / phụ thuộc nhắc tay). | Trung bình số giờ từ `don_mua_hang.Ngày đặt` đến thời điểm `Trạng thái` chuyển `Đã duyệt` (tách riêng PO tự duyệt `< 20 triệu` và PO qua Approval `≥ 20 triệu`). | `don_mua_hang`, nhật ký Approval |
| **KPI-MK-02** | Tỷ lệ hóa đơn NCC khớp 3 bên ngay lần đầu | Không có đối chiếu 3 bên chuẩn PO – Phiếu nhập – Hóa đơn; kiểm tra tay khi có sai sót. | `count(hoa_don where Loại hóa đơn = "Mua hàng (PO)" and Kết quả đối chiếu 3 bên = "Khớp") / count(hoa_don where Loại hóa đơn = "Mua hàng (PO)") × 100%` | `hoa_don` |
| **KPI-MK-03** | Số lần hết hàng / bán vượt tồn | Bán vượt tồn do Excel không cập nhật kịp giữa các sàn (`docs/08` mục 1). | `count(don_hang where Trạng thái kho = "Chờ xuất bù")` trong kỳ + số lần SKU có tồn kho trên `the_kho` `= 0`. | `don_hang`, `the_kho` |
| **KPI-MK-04** | Độ chính xác tồn kho sau kiểm kê | Sai lệch giữa file Excel thủ kho và thực tế do quên trừ đơn hủy/hoàn hoặc nhập sót. | `(1 − Σ|SL hệ thống − SL thực tế| / Σ(SL hệ thống)) × 100%`, lấy từ các bản ghi `the_kho` có `Loại giao dịch = "Điều chỉnh kiểm kê"`. | `the_kho` |
| **KPI-MK-05** | Thời gian xử lý một hóa đơn NCC | Kế toán chờ xác nhận miệng từ thủ kho/mua hàng, nhập liệu và kiểm tra thủ công. | Trung bình thời gian từ khi tiếp nhận file hóa đơn `Mua hàng (PO)` (trong `nhat_ky_ai`) đến khi hoàn tất đối chiếu 3 bên (`Khớp` ghi vào `cong_no_phai_tra`, hoặc `Lệch`/`Không có PO` tạo xong phiếu Approval kèm giải thích AI). | `nhat_ky_ai`, `hoa_don`, `cong_no_phai_tra` |
