# Kiểm tra tay TR-MK-03 — Duyệt PO & Từ chối Lệch 3 bên

- Thời điểm kiểm tra: 2026-12-10 17:50
- Kết quả: **PENDING (chưa duyệt đủ trên Lark)**

## Kết quả đồng bộ về Base

- PO đã duyệt trên Lark (`APPROVED` → Base `Đã duyệt`): `[]`
- Hóa đơn lệch 3 bên bị từ chối trên Lark (`REJECTED` → Base `Từ chối`): `[]`

## Hướng dẫn thao tác tay (nếu PENDING)
1. Mở Lark → **Approval → Chờ tôi duyệt**.
2. Mở phiếu của **`PO-202612-036`** (định nghĩa *Mẫu Xanh – Duyệt mua hàng & chênh lệch*) → bấm **Đồng ý (Approve)**.
3. Mở phiếu lệch 3 bên của **HĐ `0080005`** → bấm **Từ chối (Reject)**.
4. Chờ `run_scheduler.py` (1 phút) hoặc chạy `python scripts/e2e_mk_demo.py --check-manual`.
