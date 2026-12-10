"""Giai đoạn 2 — Nạp dữ liệu Phân hệ Mua hàng – Kho vào Lark Base & chạy chuyển đổi Tồn đầu kỳ.

Chạy: python scripts/load_mk_data.py
Idempotent: đọc khóa chính đã có, chỉ tạo/cập nhật phần còn thiếu.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops.approval import setup_mk, submit_mk_pending  # noqa: E402
from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.inventory import import_opening_stock  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SEED = ROOT / "data" / "seed"


def _rows(name: str) -> list[dict]:
    with (SEED / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _day(v: str):
    return f"{v} 00:00" if v else None


def _dt(v: str):
    return v if v else None


def _num(v: str):
    return int(v) if v not in (None, "") else None


def _bool(v: str) -> bool:
    return str(v).lower() == "true"


def main() -> int:
    repo = BaseRepo()
    cutover = (SEED / "_anchor_date.txt").read_text(encoding="utf-8").strip()

    # 1. Đọc map SKU -> record_id từ san_pham
    sp_recs = repo.list_records("san_pham", fields=["SKU", "Giá vốn", "Tồn tối thiểu", "Điểm đặt hàng", "NCC chính"])
    sp_id = {r["SKU"]: r["record_id"] for r in sp_recs if r.get("SKU")}

    # 2. Nhà cung cấp
    sup_src = _rows("suppliers.csv")
    sup_exist = {r.get("Mã NCC"): r["record_id"] for r in repo.list_records("nha_cung_cap", fields=["Mã NCC"])}
    sup_todo = []
    for r in sup_src:
        if r["ma_ncc"] in sup_exist:
            continue
        sup_todo.append({
            "Mã NCC": r["ma_ncc"], "Tên NCC": r["ten_ncc"], "MST": r["mst"],
            "Điều khoản thanh toán (ngày)": _num(r["dieu_khoan_thanh_toan"]),
            "Lead time (ngày)": _num(r["lead_time"]),
            "SKU cung cấp": [{"id": sp_id[s]} for s in r["sku_cung_cap"].split(";") if s in sp_id],
            "Đang hợp tác": _bool(r["dang_hop_tac"]),
        })
    if sup_todo:
        repo.create("nha_cung_cap", sup_todo)
        print(f"  + nha_cung_cap: {len(sup_todo)} dòng", flush=True)
    sup_id = {r.get("Mã NCC"): r["record_id"] for r in repo.list_records("nha_cung_cap", fields=["Mã NCC"])}

    # 3. Cập nhật trường mở rộng trên san_pham (Tồn tối thiểu, Điểm đặt hàng, NCC chính)
    sp_upd = {}
    sp_by_code = {r["SKU"]: r for r in sp_recs if r.get("SKU")}
    for r in _rows("products_mk.csv"):
        cur = sp_by_code.get(r["sku"])
        if not cur:
            continue
        ncc_rid = sup_id.get(r["ncc_chinh"])
        if cur.get("Điểm đặt hàng") != _num(r["diem_dat_hang"]) or cur.get("Tồn tối thiểu") != _num(r["ton_toi_thieu"]):
            sp_upd[cur["record_id"]] = {
                "Tồn tối thiểu": _num(r["ton_toi_thieu"]),
                "Điểm đặt hàng": _num(r["diem_dat_hang"]),
                "NCC chính": [{"id": ncc_rid}] if ncc_rid else [],
            }
    if sp_upd:
        repo.update("san_pham", sp_upd)
        print(f"  ~ san_pham: cập nhật {len(sp_upd)} SKU", flush=True)

    # 4. Đơn mua hàng (PO)
    po_src = _rows("purchase_orders.csv")
    po_exist = {r.get("Số PO"): r["record_id"] for r in repo.list_records("don_mua_hang", fields=["Số PO"])}
    po_todo = []
    for r in po_src:
        if r["so_po"] in po_exist:
            continue
        po_todo.append({k: v for k, v in {
            "Số PO": r["so_po"],
            "Nhà cung cấp": [{"id": sup_id[r["ma_ncc"]]}] if r["ma_ncc"] in sup_id else [],
            "Ngày đặt": _day(r["ngay_dat"]),
            "Ngày giao dự kiến": _day(r["ngay_giao_du_kien"]),
            "Trạng thái": [r["trang_thai"]],
            "Tổng tiền": _num(r["tong_tien"]),
            "Trạng thái duyệt": [r["trang_thai_duyet"]],
            "Quá hạn giao": _bool(r["qua_han_giao"]),
            "Ghi chú": r["ghi_chu"],
            "Là dữ liệu thử": False,
        }.items() if v is not None})
    if po_todo:
        repo.create("don_mua_hang", po_todo)
        print(f"  + don_mua_hang: {len(po_todo)} dòng", flush=True)
    po_id = {r.get("Số PO"): r["record_id"] for r in repo.list_records("don_mua_hang", fields=["Số PO"])}

    # 5. Chi tiết PO
    pi_src = _rows("purchase_order_items.csv")
    pi_exist = {r.get("Mã dòng PO") for r in repo.list_records("chi_tiet_po", fields=["Mã dòng PO"])}
    pi_todo = [{
        "Mã dòng PO": r["ma_dong_po"],
        "PO": [{"id": po_id[r["so_po"]]}] if r["so_po"] in po_id else [],
        "SKU": [{"id": sp_id[r["sku"]]}] if r["sku"] in sp_id else [],
        "Số lượng đặt": _num(r["so_luong_dat"]),
        "Đơn giá": _num(r["don_gia"]),
        "Số lượng đã nhận": _num(r["so_luong_da_nhan"]),
    } for r in pi_src if r["ma_dong_po"] not in pi_exist]
    if pi_todo:
        repo.create("chi_tiet_po", pi_todo)
        print(f"  + chi_tiet_po: {len(pi_todo)} dòng", flush=True)

    # 6. Phiếu nhập kho
    pnk_src = _rows("goods_receipts.csv")
    pnk_exist = {r.get("Mã dòng nhập") for r in repo.list_records("phieu_nhap_kho", fields=["Mã dòng nhập"])}
    pnk_todo = [{
        "Mã dòng nhập": r["ma_dong_nhap"],
        "Số phiếu": r["so_phieu"],
        "PO": [{"id": po_id[r["so_po"]]}] if r["so_po"] in po_id else [],
        "Ngày nhận": _day(r["ngay_nhan"]),
        "SKU": [{"id": sp_id[r["sku"]]}] if r["sku"] in sp_id else [],
        "Số lượng thực nhận": _num(r["so_luong_thuc_nhan"]),
        "Số lượng lỗi": _num(r["so_luong_loi"]),
        "Người nhận": r["nguoi_nhan"],
        "Ghi chú": r["ghi_chu"],
        "Là dữ liệu thử": False,
    } for r in pnk_src if r["ma_dong_nhap"] not in pnk_exist]
    if pnk_todo:
        repo.create("phieu_nhap_kho", pnk_todo)
        print(f"  + phieu_nhap_kho: {len(pnk_todo)} dòng", flush=True)

    # 7. Chuyển đổi Tồn đầu kỳ từ Excel cố ý bẩn → Thẻ kho + báo cáo
    pre_pnk = sum(1 for r in pnk_src if r["ngay_nhan"] <= cutover)
    post_pnk = sum(1 for r in pnk_src if r["ngay_nhan"] > cutover)
    rep = import_opening_stock(
        repo, SEED / "ton_dau_ky_ban.xlsx", cutover,
        report_path=ROOT / "reports" / "ton_dau_ky_chuyen_doi.md",
        receipt_split=(pre_pnk, post_pnk), log=print,
    )
    print(f"  Tồn đầu kỳ Excel: {len(rep.valid_rows)}/{rep.total_raw_rows} hợp lệ, loại {len(rep.rejected_rows)} dòng.",
          flush=True)

    # 8. Đơn hàng hậu cutover (Là dữ liệu thử = True để không lệch TC-DATA-01) & đồng bộ TR-MK-02/TR-MK-01
    ord_exist = {r.get("Mã đơn") for r in repo.list_records("don_hang", fields=["Mã đơn"])}
    ord_todo = []
    for r in _rows("mk_test_orders.csv"):
        if r["ma_don"] in ord_exist:
            continue
        ord_todo.append({k: v for k, v in {
            "Mã đơn": r["ma_don"], "Ngày đặt": _day(r["ngay_dat"]), "Kênh": [r["kenh"]],
            "SKU": [{"id": sp_id[r["sku"]]}] if r["sku"] in sp_id else [],
            "Số lượng": _num(r["so_luong"]), "Đơn giá": _num(r["don_gia"]),
            "Trạng thái": [r["trang_thai"]], "Ngày hoàn tất": _day(r["ngay_hoan_tat"]),
            "Ngày hủy": _day(r["ngay_huy"]), "Ngày hoàn": _day(r["ngay_hoan"]),
            "Đã thu tiền": False, "Là dữ liệu thử": True,
        }.items() if v is not None})
    if ord_todo:
        repo.create("don_hang", ord_todo)
        print(f"  + don_hang (hậu cutover thử): {len(ord_todo)} dòng", flush=True)

    from aiops.scheduler import job_receipts_and_backfill, job_stock_orders
    r_pnk = job_receipts_and_backfill(repo)
    r_ord = job_stock_orders(repo)
    print(f"  Đồng bộ thẻ kho hậu cutover: +{r_pnk['receipts_posted']} nhập mua, "
          f"+{r_ord['entries']} xuất/hoàn, oversell={r_ord['oversell']}, backfill={r_pnk['backfilled']}.", flush=True)

    # 9. Định nghĩa Lark Approval mới ("Mẫu Xanh – Duyệt mua hàng & chênh lệch") + gửi phiếu PO >= 20tr
    setup_mk(log=print)
    sub = submit_mk_pending(repo, log=print)
    print(f"  Approval MK: gửi {sub['po_submitted']} PO, {sub['three_way_submitted']} lệch 3 bên.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
