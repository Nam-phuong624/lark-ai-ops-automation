"""Phân hệ Mua hàng – Kho: Quản lý PO, ngưỡng duyệt 20 triệu (BR-MK-03), vòng đời PO (BR-MK-04) & Nhập kho (BR-MK-05)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .kpi import to_date

PO_APPROVAL_THRESHOLD_VND = 20_000_000

PO_TRANSITIONS: dict[str, set[str]] = {
    "Nháp": {"Chờ duyệt", "Đã duyệt", "Hủy"},
    "Chờ duyệt": {"Đã duyệt", "Hủy"},
    "Đã duyệt": {"Nhận một phần", "Đã nhận đủ", "Hủy"},
    "Nhận một phần": {"Nhận một phần", "Đã nhận đủ"},
    "Đã nhận đủ": {"Đóng"},
    "Đóng": set(),
    "Hủy": set(),
}


def can_transition_po(old_status: str, new_status: str) -> bool:
    """BR-MK-04: Kiểm tra chuyển trạng thái PO hợp lệ."""
    if old_status == new_status:
        return True
    return new_status in PO_TRANSITIONS.get(old_status, set())


def po_total_amount(items: list[dict]) -> int:
    return sum(int(it.get("so_luong_dat") or 0) * int(it.get("don_gia") or 0) for it in items)


def po_needs_approval(total_amount: int, threshold: int = PO_APPROVAL_THRESHOLD_VND) -> bool:
    """BR-MK-03: PO >= 20.000.000 đ bắt buộc qua Lark Approval; dưới ngưỡng tự duyệt."""
    return int(total_amount) >= threshold


def submit_po_decision(po_row: dict, items: list[dict], threshold: int = PO_APPROVAL_THRESHOLD_VND) -> dict:
    """Xác định trạng thái sau khi gửi PO từ Nháp."""
    total = po_total_amount(items) if items else int(po_row.get("tong_tien") or 0)
    needs = po_needs_approval(total, threshold)
    return {
        "tong_tien": total,
        "needs_approval": needs,
        "trang_thai": "Chờ duyệt" if needs else "Đã duyệt",
        "trang_thai_duyet": "Chờ duyệt" if needs else "Không cần duyệt",
    }


@dataclass
class ReceiptEvaluation:
    ok: bool
    error: str = ""
    new_po_status: str = ""
    updated_items: list[dict] = field(default_factory=list)
    ledger_entries: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def evaluate_receipt_against_po(po_row: dict, po_items: list[dict], new_receipts: list[dict],
                                unit_costs: dict[str, int] | None = None,
                                seen_receipt_keys: set[tuple[str, str]] | None = None) -> ReceiptEvaluation:
    """BR-MK-04 & BR-MK-05: Kiểm tra phiếu nhập kho mới theo PO.
    - Chỉ nhận hàng cho PO ở trạng thái Đã duyệt / Nhận một phần.
    - Chỉ Số lượng thực nhận (hàng đạt) cộng vào đã nhận & thẻ kho Nhập mua; Số lượng lỗi không cộng tồn.
    - Chống trùng theo (so_phieu, sku).
    """
    status = po_row.get("trang_thai") or ""
    if status not in ("Đã duyệt", "Nhận một phần"):
        return ReceiptEvaluation(ok=False, error=f"PO {po_row.get('so_po')} ở trạng thái '{status}' không được phép nhập kho")

    seen = set(seen_receipt_keys or ())
    item_by_sku = {it["sku"]: dict(it) for it in po_items}
    ledger_entries = []
    warnings = []

    for r in new_receipts:
        so_phieu = r.get("so_phieu") or ""
        sku = r.get("sku") or ""
        key = (so_phieu, sku)
        if key in seen:
            continue
        q_ok = int(r.get("so_luong_thuc_nhan") or 0)
        q_err = int(r.get("so_luong_loi") or 0)
        if q_ok < 0 or q_err < 0:
            return ReceiptEvaluation(ok=False, error=f"Số lượng nhập/lỗi âm ở {so_phieu}/{sku}")
        if sku not in item_by_sku:
            return ReceiptEvaluation(ok=False, error=f"SKU {sku} không thuộc PO {po_row.get('so_po')}")
        seen.add(key)
        it = item_by_sku[sku]
        it["so_luong_da_nhan"] = int(it.get("so_luong_da_nhan") or 0) + q_ok
        if it["so_luong_da_nhan"] > int(it.get("so_luong_dat") or 0):
            warnings.append(f"Giao dư {sku}: đã nhận {it['so_luong_da_nhan']} > đặt {it['so_luong_dat']}")
        if q_err > 0:
            warnings.append(f"Hàng lỗi {sku}: {q_err} SP (không cộng tồn)")
        if q_ok > 0:
            # BR-MK-11: Nhập mua dùng đơn giá PO của lô nhập (fallback unit_costs nếu PO chưa ghi giá)
            cost = int(it.get("don_gia") or (unit_costs or {}).get(sku) or 0)
            ledger_entries.append({
                "sku": sku,
                "loai_giao_dich": "Nhập mua",
                "so_luong": q_ok,
                "don_gia_von": cost,
                "chung_tu_goc": so_phieu,
                "thoi_diem": f"{r.get('ngay_nhan') or ''} 09:00".strip(),
                "ghi_chu": f"Nhập từ {po_row.get('so_po')}",
            })

    updated = list(item_by_sku.values())
    all_full = bool(updated) and all(int(it.get("so_luong_da_nhan") or 0) >= int(it.get("so_luong_dat") or 0) for it in updated)
    any_recv = any(int(it.get("so_luong_da_nhan") or 0) > 0 for it in updated)
    new_status = "Đã nhận đủ" if all_full else ("Nhận một phần" if any_recv else status)
    return ReceiptEvaluation(ok=True, new_po_status=new_status, updated_items=updated,
                             ledger_entries=ledger_entries, warnings=warnings)


def summarize_po_receiving(po_row: dict, po_items: list[dict], supplier_name: str = "") -> dict:
    """Tạo dữ liệu tóm tắt cho lệnh /nhapkho <số PO>."""
    lines = []
    tot_ord = tot_rec = tot_rem = 0
    for it in po_items:
        q_ord = int(it.get("so_luong_dat") or 0)
        q_rec = int(it.get("so_luong_da_nhan") or 0)
        q_rem = max(0, q_ord - q_rec)
        tot_ord += q_ord
        tot_rec += q_rec
        tot_rem += q_rem
        lines.append({"sku": it["sku"], "dat": q_ord, "da_nhan": q_rec, "con_cho": q_rem,
                      "don_gia": int(it.get("don_gia") or 0)})
    return {
        "so_po": po_row.get("so_po"),
        "nha_cung_cap": supplier_name or po_row.get("ma_ncc") or "—",
        "trang_thai": po_row.get("trang_thai"),
        "ngay_giao_du_kien": str(po_row.get("ngay_giao_du_kien") or "")[:10] or None,
        "tong_tien": int(po_row.get("tong_tien") or 0),
        "tong_dat": tot_ord, "tong_da_nhan": tot_rec, "tong_con_cho": tot_rem,
        "lines": lines,
    }


def compute_overdue_pos(po_rows: list[dict], today: date) -> list[dict]:
    """Lọc PO đang chờ nhận (Đã duyệt / Nhận một phần) có ngày giao dự kiến < hôm nay."""
    out = []
    for p in po_rows:
        if p.get("trang_thai") not in ("Đã duyệt", "Nhận một phần"):
            continue
        due = to_date(p.get("ngay_giao_du_kien") or p.get("Ngày giao dự kiến"))
        if due and due < today:
            out.append(p)
    return out
