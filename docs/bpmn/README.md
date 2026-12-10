# Sơ đồ BPMN 2.0 — Quy trình To-Be (Mẫu Xanh AI Ops)

Thư mục này lưu các sơ đồ BPMN 2.0 cho 4 quy trình To-Be được đặc tả trong [03_quy_trinh_as_is_to_be.md](../03_quy_trinh_as_is_to_be.md), [01_BRD.md](../01_BRD.md) và [02_user_stories.md](../02_user_stories.md).

## Danh sách file

| File | Nội dung | Cách mở |
|---|---|---|
| [bpmn_to_be.html](./bpmn_to_be.html) | Trình xem BPMN tương tác (gồm cả 4 quy trình, click từng bước để xem BR/Trigger/code, hỗ trợ xuất SVG & BPMN XML) | Mở trực tiếp bằng trình duyệt (Chrome / Edge) |
| [qt1_hoa_don_duyet_chi.bpmn](./qt1_hoa_don_duyet_chi.bpmn) | **QT1:** Tiếp nhận hóa đơn (`data/inbox/` & `/hoadon`), trích xuất AI, kiểm tra quy tắc, duyệt chi Lark Approval (`BR-01`) | Camunda Modeler, [demo.bpmn.io](https://demo.bpmn.io/), hoặc Draw.io (`File -> Import`) |
| [qt2_doi_soat_cong_no.bpmn](./qt2_doi_soat_cong_no.bpmn) | **QT2:** Đối soát ngân hàng (`Thu`/`Chi`, `BR-02`, `BR-04`), cập nhật công nợ phải trả (`SC-02`) & lệnh `/doisoat` | Như trên |
| [qt3_bao_cao_ngay.bpmn](./qt3_bao_cao_ngay.bpmn) | **QT3:** Tính KPI ngày-kênh (`TR-04`, `BR-03`), đối chiếu file Kế toán & Sàn (`BR-05`), gửi thẻ `08:00` (`SC-01`) & lệnh `/baocao` | Như trên |
| [qt4_gop_y_backlog.bpmn](./qt4_gop_y_backlog.bpmn) | **QT4:** Thu thập góp ý tự động hóa (`/gopy` → AI chuẩn hóa → `hang_muc_tdh`) & hướng dẫn (`/trogiup`) | Như trên |

## Phân hệ Mua hàng – Kho (Procure-to-Stock)

| File | Nội dung | Cách mở |
|---|---|---|
| [mua_hang_kho_bpmn.html](./mua_hang_kho_bpmn.html) | Trình xem BPMN 2.0 (As-Is + 3 luồng To-Be, 5 swimlane, đánh dấu Số hóa / Tự động / Tích hợp cũ) | Mở trực tiếp bằng trình duyệt (Chrome / Edge) |
| [mk0_as_is_mua_hang_kho.bpmn](./mk0_as_is_mua_hang_kho.bpmn) | **MK0 (As-Is):** Mua hàng & Kho thủ công (Excel, Zalo, nhận hàng không đối chiếu PO) | Camunda Modeler, [demo.bpmn.io](https://demo.bpmn.io/), hoặc Draw.io |
| [mk1_de_xuat_tao_po.bpmn](./mk1_de_xuat_tao_po.bpmn) | **MK1 (To-Be 1):** Đề xuất mua hàng (`SC-MK-01`), Tạo PO & Phê duyệt (`BR-MK-03`) | Như trên |
| [mk2_nhap_kho_xuat_ban.bpmn](./mk2_nhap_kho_xuat_ban.bpmn) | **MK2 (To-Be 2):** Nhập kho theo PO, Xuất bán / Hoàn hàng & Không xuất âm kho (`BR-MK-05`, `BR-MK-06`) | Như trên |
| [mk3_doi_chieu_3_ben.bpmn](./mk3_doi_chieu_3_ben.bpmn) | **MK3 (To-Be 3):** Đối chiếu 3 bên (`BR-MK-07`), Claude giải thích lệch & Công nợ (`BR-MK-08`) | Như trên |
