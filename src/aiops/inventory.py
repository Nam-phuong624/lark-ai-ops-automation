"""Phân hệ Mua hàng – Kho: Thẻ kho, Tồn kho, Điểm đặt hàng (ROP), Xuất bán bù & Làm sạch tồn đầu kỳ.

Mọi phép tính tồn kho, ROP, SL gợi ý đều chạy bằng code thuần (test được bằng pytest không cần Lark).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook

from .base_repo import BaseRepo
from .kpi import to_date


def _sel(v):
    return (v[0] if v else None) if isinstance(v, list) else v


def _link_code(val, id_to_code: dict[str, str] | None = None) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, list) and val:
        first = val[0]
        if isinstance(first, dict):
            rid = first.get("id") or first.get("record_id") or ""
            if id_to_code and rid in id_to_code:
                return id_to_code[rid]
            txt = first.get("text") or ""
            if txt:
                return txt
            arr = first.get("text_arr") or []
            if arr:
                return str(arr[0])
            return rid
        return str(first)
    return ""


# =========================================================================
# 1. Làm sạch & chuyển đổi file Excel Tồn đầu kỳ (BR-MK-09)
# =========================================================================
@dataclass
class CleaningReport:
    total_raw_rows: int = 0
    valid_rows: dict[str, int] = field(default_factory=dict)
    rejected_rows: list[dict] = field(default_factory=list)
    raw_numeric_sum: int = 0
    clean_sum: int = 0

    @property
    def diff_sum(self) -> int:
        return self.raw_numeric_sum - self.clean_sum


def _parse_nonneg_int(val) -> tuple[bool, int | None, str]:
    if val is None or (isinstance(val, str) and not val.strip()):
        return False, None, "Số lượng để trống"
    if isinstance(val, bool):
        return False, None, "Số lượng sai kiểu (boolean)"
    if isinstance(val, (int, float)):
        if math.isnan(val) or val != int(val):
            return False, None, f"Số lượng không phải số nguyên ({val})"
        iv = int(val)
    else:
        s = str(val).strip().replace(",", "").replace(".", "")
        if not s.lstrip("-").isdigit():
            return False, None, f"Số lượng không phải số ({val!r})"
        iv = int(s)
    if iv < 0:
        return False, iv, f"Số lượng âm ({iv})"
    return True, iv, ""


def clean_opening_excel(xlsx_path: Path, valid_skus: set[str]) -> CleaningReport:
    """Làm sạch file Excel tồn đầu kỳ theo BR-MK-09 (SKU chuẩn hóa, lọc trùng/âm/rỗng/không tồn tại)."""
    wb = load_workbook(xlsx_path, data_only=True)
    ws = wb.active
    rep = CleaningReport()
    for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if row is None or all(c is None or str(c).strip() == "" for c in row):
            continue
        rep.total_raw_rows += 1
        raw_sku = row[0] if len(row) > 0 else None
        raw_qty = row[2] if len(row) > 2 else (row[1] if len(row) > 1 else None)
        if isinstance(raw_qty, (int, float)) and not isinstance(raw_qty, bool):
            rep.raw_numeric_sum += int(raw_qty)

        sku = str(raw_sku or "").strip().upper()
        if not sku:
            rep.rejected_rows.append({"row": row_idx, "raw_sku": raw_sku, "raw_qty": raw_qty, "reason": "Thiếu SKU"})
            continue
        if sku not in valid_skus:
            rep.rejected_rows.append({"row": row_idx, "raw_sku": raw_sku, "raw_qty": raw_qty,
                                      "reason": f"SKU '{sku}' không tồn tại"})
            continue
        ok_q, qty, err = _parse_nonneg_int(raw_qty)
        if not ok_q or qty is None:
            rep.rejected_rows.append({"row": row_idx, "raw_sku": raw_sku, "raw_qty": raw_qty, "reason": err})
            continue
        if sku in rep.valid_rows:
            rep.rejected_rows.append({"row": row_idx, "raw_sku": raw_sku, "raw_qty": raw_qty,
                                      "reason": f"Trùng SKU '{sku}' (giữ dòng đầu)"})
            continue
        rep.valid_rows[sku] = qty
    rep.clean_sum = sum(rep.valid_rows.values())
    return rep


def format_conversion_report(rep: CleaningReport, source_name: str = "ton_dau_ky_ban.xlsx",
                             active_skus: set[str] | None = None,
                             inactive_skus: set[str] | None = None,
                             receipt_split: tuple[int, int] | None = None) -> str:
    lines = [
        "# Báo cáo chuyển đổi dữ liệu Tồn đầu kỳ", "",
        f"- Nguồn: `{source_name}`",
        f"- Tổng dòng dữ liệu đọc vào: **{rep.total_raw_rows}**",
        f"- Số dòng hợp lệ (đã chuẩn hóa): **{len(rep.valid_rows)}**",
        f"- Số dòng bị loại: **{len(rep.rejected_rows)}**",
        f"- Tổng số lượng gốc (các dòng số): **{rep.raw_numeric_sum:,}**".replace(",", "."),
        f"- Tổng số lượng sạch sau chuẩn hóa: **{rep.clean_sum:,}**".replace(",", "."),
        f"- Chênh lệch tổng (gốc − sạch): **{rep.diff_sum:+,}**".replace(",", "."),
    ]
    if active_skus is not None:
        inactive = sorted(inactive_skus or set())
        missing_active = sorted(active_skus - set(rep.valid_rows))
        active_with_stock = sorted(active_skus & set(rep.valid_rows))
        lines += [
            "", "## Đối chiếu danh mục sản phẩm (30 SKU)", "",
            f"- Tổng SKU hợp lệ có tồn đầu kỳ: **{len(rep.valid_rows)}** = **{len(active_with_stock)}** SKU đang kinh doanh + **{len(inactive)}** SKU ngừng kinh doanh (`{', '.join(inactive) or '—'}`).",
            f"- SKU đang kinh doanh thiếu tồn đầu kỳ: **{len(missing_active)}**" + (f" (`{', '.join(missing_active)}`)" if missing_active else " (đủ 100% 28/28 SKU đang kinh doanh)."),
        ]
    if receipt_split is not None:
        pre_n, post_n = receipt_split
        lines += [
            "", "## Phân tách chứng từ quanh mốc Cutover", "",
            f"- Phiếu nhập kho trước/tại mốc cutover (đã gộp vào số dư Tồn đầu kỳ): **{pre_n}** dòng.",
            f"- Phiếu nhập kho hậu cutover (ghi thành dòng `Nhập mua` riêng trong `the_kho`): **{post_n}** dòng.",
        ]
    lines += [
        "", "## Danh sách dòng bị loại & lý do", "",
        "| Dòng Excel | SKU gốc | Số lượng gốc | Lý do loại |", "|---|---|---|---|",
    ]
    for r in rep.rejected_rows:
        lines.append(f"| {r['row']} | `{r['raw_sku']}` | `{r['raw_qty']}` | {r['reason']} |")
    lines.append("")
    return "\n".join(lines)


# =========================================================================
# 2. Tồn kho & Điểm đặt hàng (BR-MK-01, BR-MK-02, Q-MK-02)
# =========================================================================
def compute_stock_by_sku(ledger_rows: list[dict], sku_id_map: dict[str, str] | None = None) -> dict[str, int]:
    """BR-MK-01: Tồn kho = tổng số lượng thẻ kho theo SKU."""
    totals: dict[str, int] = {}
    for r in ledger_rows:
        sku = r.get("sku") or _link_code(r.get("SKU"), sku_id_map)
        if not sku:
            continue
        qty = int(r.get("so_luong") if "so_luong" in r else (r.get("Số lượng") or 0))
        totals[sku] = totals.get(sku, 0) + qty
    return totals


def avg_daily_sales_28d(orders: list[dict], anchor_day: date, sku_id_map: dict[str, str] | None = None) -> dict[str, float]:
    """Bán bình quân/ngày trong 28 ngày gần nhất từ các đơn Hoàn tất."""
    d_start = anchor_day - timedelta(days=27)
    sold: dict[str, int] = {}
    for o in orders:
        st = o.get("trang_thai") or _sel(o.get("Trạng thái"))
        if st != "Hoàn tất":
            continue
        raw_d = o.get("ngay_hoan_tat") or o.get("Ngày hoàn tất")
        nd = to_date(raw_d)
        if not nd or not (d_start <= nd <= anchor_day):
            continue
        sku = o.get("sku") or _link_code(o.get("SKU"), sku_id_map)
        qty = int(o.get("so_luong") if "so_luong" in o else (o.get("Số lượng") or 0))
        if sku:
            sold[sku] = sold.get(sku, 0) + qty
    return {sku: qty / 28.0 for sku, qty in sold.items()}


def compute_reorder_point(avg_daily: float, lead_time: int, safety_stock: int) -> int:
    """BR-MK-02: ceil(bán BQ/ngày × lead time) + tồn an toàn."""
    return math.ceil(max(0.0, avg_daily) * max(0, lead_time)) + max(0, safety_stock)


def compute_suggested_qty(avg_daily: float, lead_time: int, safety_stock: int,
                          current_stock: int, incoming_qty: int, cover_days: int = 14) -> int:
    """Q-MK-02: max(0, ceil(bán BQ/ngày × (lead time + 14) + tồn an toàn − tồn hiện tại − SL đang về))."""
    raw = max(0.0, avg_daily) * (max(0, lead_time) + cover_days) + max(0, safety_stock) - current_stock - incoming_qty
    return max(0, math.ceil(raw))


def incoming_qty_by_sku(po_rows: list[dict], po_items: list[dict],
                        po_id_map: dict[str, str] | None = None,
                        sku_id_map: dict[str, str] | None = None) -> dict[str, int]:
    """Số lượng đang về từ các PO ở trạng thái Đã duyệt / Nhận một phần."""
    open_pos = set()
    for p in po_rows:
        po_no = p.get("so_po") or p.get("Số PO")
        st = p.get("trang_thai") or _sel(p.get("Trạng thái"))
        if po_no and st in ("Đã duyệt", "Nhận một phần"):
            open_pos.add(po_no)
    inc: dict[str, int] = {}
    for it in po_items:
        po_no = it.get("so_po") or _link_code(it.get("PO"), po_id_map)
        if po_no not in open_pos:
            continue
        sku = it.get("sku") or _link_code(it.get("SKU"), sku_id_map)
        ord_q = int(it.get("so_luong_dat") if "so_luong_dat" in it else (it.get("Số lượng đặt") or 0))
        rec_q = int(it.get("so_luong_da_nhan") if "so_luong_da_nhan" in it else (it.get("Số lượng đã nhận") or 0))
        rem = max(0, ord_q - rec_q)
        if sku and rem > 0:
            inc[sku] = inc.get(sku, 0) + rem
    return inc


def plan_replenishment(products: list[dict], orders: list[dict], ledger: list[dict],
                       po_rows: list[dict], po_items: list[dict], suppliers: list[dict],
                       anchor_day: date, cover_days: int = 14) -> list[dict]:
    """Tính kế hoạch đặt hàng cho từng SKU đang kinh doanh (theo BR-MK-02 & Q-MK-02)."""
    stock = compute_stock_by_sku(ledger)
    avg28 = avg_daily_sales_28d(orders, anchor_day)
    incoming = incoming_qty_by_sku(po_rows, po_items)
    sup_map = {s.get("ma_ncc") or s.get("Mã NCC"): s for s in suppliers}
    plan = []
    for p in products:
        active = p.get("dang_kinh_doanh")
        if isinstance(active, str):
            active = active.lower() == "true"
        elif active is None:
            active = bool(p.get("Đang kinh doanh"))
        if not active:
            continue
        sku = p.get("sku") or p.get("SKU")
        name = p.get("ten_san_pham") or p.get("Tên sản phẩm") or sku
        ncc_code = p.get("ncc_chinh") or _link_code(p.get("NCC chính"))
        sup = sup_map.get(ncc_code, {})
        lt = int(sup.get("lead_time") or sup.get("Lead time (ngày)") or 4)
        safety = int(p.get("ton_toi_thieu") or p.get("Tồn tối thiểu") or 3)
        bq = avg28.get(sku, 0.0)
        rop = compute_reorder_point(bq, lt, safety)
        cur = stock.get(sku, 0)
        inc = incoming.get(sku, 0)
        sug = compute_suggested_qty(bq, lt, safety, cur, inc, cover_days=cover_days)
        below = cur <= rop
        note = "đã có PO đang về" if (below and sug == 0 and inc > 0) else ("cần đặt hàng" if (below and sug > 0) else "đủ tồn")
        plan.append({
            "sku": sku, "ten_san_pham": name, "ncc_chinh": ncc_code,
            "ten_ncc": sup.get("ten_ncc") or sup.get("Tên NCC") or ncc_code,
            "lead_time": lt, "ban_bq_28d": round(bq, 2),
            "ton_hien_tai": cur, "ton_toi_thieu": safety, "diem_dat_hang": rop,
            "sl_dang_ve": inc, "sl_goi_y": sug,
            "duoi_rop": below, "gui_the_ngay": below and sug > 0, "ghi_chu": note,
        })
    return plan


# =========================================================================
# 3. Xuất bán / Hoàn hàng / Xuất bán bù & Không xuất âm (BR-MK-06, Q-MK-03)
# =========================================================================
def validate_stock_adjustment(sku: str, delta: int, current_stock: dict[str, int]) -> tuple[bool, str]:
    cur = current_stock.get(sku, 0)
    if cur + delta < 0:
        return False, f"Từ chối xuất/giảm {sku}: tồn {cur}, biến động {delta} sẽ âm ({cur + delta})"
    return True, ""


def compute_moving_avg_state(ledger_rows: list[dict], fallback_costs: dict[str, int] | None = None) -> tuple[dict[str, int], dict[str, int], dict[tuple[str, str], int]]:
    """BR-MK-11: Tính tồn (SL), tổng giá trị tồn và đơn giá xuất gốc theo bình quân gia quyền."""
    stock: dict[str, int] = {}
    val: dict[str, int] = {}
    export_cost: dict[tuple[str, str], int] = {}
    fb = fallback_costs or {}
    for r in ledger_rows:
        sku = r.get("sku") or _link_code(r.get("SKU"))
        if not sku:
            continue
        q = int(r.get("so_luong") if "so_luong" in r else (r.get("Số lượng") or 0))
        cost = int(r.get("don_gia_von") if r.get("don_gia_von") is not None else (r.get("Đơn giá vốn") or fb.get(sku, 0)))
        loai = r.get("loai_giao_dich") or _sel(r.get("Loại giao dịch")) or ""
        doc = r.get("chung_tu_goc") or r.get("Chứng từ gốc") or ""
        cur_q = stock.get(sku, 0)
        cur_v = val.get(sku, 0)
        if q >= 0:
            stock[sku] = cur_q + q
            val[sku] = cur_v + q * cost
        else:
            out_q = -q
            if loai == "Xuất bán" and doc:
                export_cost[(doc, sku)] = cost
            stock[sku] = cur_q - out_q
            val[sku] = max(0, cur_v - out_q * cost) if stock[sku] > 0 else 0
    return stock, val, export_cost


def moving_avg_cost(sku: str, stock: dict[str, int], val: dict[str, int], fallback_costs: dict[str, int]) -> int:
    q = stock.get(sku, 0)
    if q > 0 and val.get(sku, 0) > 0:
        return round(val[sku] / q)
    return int(fallback_costs.get(sku, 0))


def apply_order_stock_events(orders: list[dict], existing_ledger: list[dict],
                             unit_costs: dict[str, int]) -> tuple[list[dict], list[dict], int]:
    """Xử lý xuất bán / hoàn hàng / chờ xuất bù (BR-MK-06, Q-MK-03, BR-MK-11 giá bình quân gia quyền).
    Trả về: (new_ledger_entries, order_status_updates, oversell_count).
    """
    stock, val, export_cost = compute_moving_avg_state(existing_ledger, unit_costs)
    seen_keys = {
        (r.get("loai_giao_dich") or _sel(r.get("Loại giao dịch")),
         r.get("chung_tu_goc") or r.get("Chứng từ gốc"),
         r.get("sku") or _link_code(r.get("SKU")))
        for r in existing_ledger
    }
    new_entries: list[dict] = []
    order_updates: list[dict] = []
    oversell_count = 0

    sorted_orders = sorted(orders, key=lambda o: (str(o.get("ngay_hoan_tat") or o.get("ngay_dat") or ""), o.get("ma_don") or ""))
    for o in sorted_orders:
        ma_don = o.get("ma_don") or o.get("Mã đơn")
        sku = o.get("sku") or _link_code(o.get("SKU"))
        qty = int(o.get("so_luong") if "so_luong" in o else (o.get("Số lượng") or 0))
        st = o.get("trang_thai") or _sel(o.get("Trạng thái"))
        if not ma_don or not sku or qty <= 0:
            continue

        if st == "Hoàn tất":
            k_out = ("Xuất bán", ma_don, sku)
            if k_out in seen_keys:
                continue
            cur = stock.get(sku, 0)
            if cur >= qty:
                avg_c = moving_avg_cost(sku, stock, val, unit_costs)
                stock[sku] = cur - qty
                val[sku] = max(0, val.get(sku, 0) - qty * avg_c) if stock[sku] > 0 else 0
                export_cost[(ma_don, sku)] = avg_c
                seen_keys.add(k_out)
                new_entries.append({
                    "sku": sku, "loai_giao_dich": "Xuất bán", "so_luong": -qty,
                    "don_gia_von": avg_c, "chung_tu_goc": ma_don,
                    "thoi_diem": str(o.get("ngay_hoan_tat") or o.get("ngay_dat") or ""),
                    "ghi_chu": f"Xuất bán đơn {ma_don}",
                })
                order_updates.append({"ma_don": ma_don, "trang_thai_kho": "Đã xuất"})
            else:
                oversell_count += 1
                order_updates.append({"ma_don": ma_don, "trang_thai_kho": "Chờ xuất bù",
                                      "ly_do": f"Thiếu tồn {sku}: cần {qty}, còn {cur}"})
        elif st in ("Hoàn hàng", "Hủy"):
            k_out = ("Xuất bán", ma_don, sku)
            k_ret = ("Hoàn hàng", ma_don, sku)
            if k_out in seen_keys and k_ret not in seen_keys:
                ret_c = export_cost.get((ma_don, sku), int(unit_costs.get(sku, 0)))
                stock[sku] = stock.get(sku, 0) + qty
                val[sku] = val.get(sku, 0) + qty * ret_c
                seen_keys.add(k_ret)
                new_entries.append({
                    "sku": sku, "loai_giao_dich": "Hoàn hàng", "so_luong": qty,
                    "don_gia_von": ret_c, "chung_tu_goc": ma_don,
                    "thoi_diem": str(o.get("ngay_hoan") or o.get("ngay_huy") or o.get("ngay_dat") or ""),
                    "ghi_chu": f"Hoàn hàng từ đơn {ma_don}",
                })
                order_updates.append({"ma_don": ma_don, "trang_thai_kho": "Đã hoàn"})
    return new_entries, order_updates, oversell_count


def backfill_pending_orders(pending_orders: list[dict], existing_ledger: list[dict],
                            unit_costs: dict[str, int], when_str: str = "") -> tuple[list[dict], list[dict]]:
    """Q-MK-03 & BR-MK-11: Khi nhập kho đủ hàng, tự động xuất bán bù theo giá BQGQ tại thời điểm xuất."""
    stock, val, _ = compute_moving_avg_state(existing_ledger, unit_costs)
    seen_keys = {
        (r.get("loai_giao_dich") or _sel(r.get("Loại giao dịch")),
         r.get("chung_tu_goc") or r.get("Chứng từ gốc"),
         r.get("sku") or _link_code(r.get("SKU")))
        for r in existing_ledger
    }
    new_entries, updates = [], []
    for o in sorted(pending_orders, key=lambda x: (str(x.get("ngay_hoan_tat") or x.get("ngay_dat") or ""), x.get("ma_don") or "")):
        ma_don = o.get("ma_don") or o.get("Mã đơn")
        sku = o.get("sku") or _link_code(o.get("SKU"))
        qty = int(o.get("so_luong") if "so_luong" in o else (o.get("Số lượng") or 0))
        k_out = ("Xuất bán", ma_don, sku)
        if not ma_don or not sku or k_out in seen_keys:
            continue
        cur = stock.get(sku, 0)
        if cur >= qty:
            avg_c = moving_avg_cost(sku, stock, val, unit_costs)
            stock[sku] = cur - qty
            val[sku] = max(0, val.get(sku, 0) - qty * avg_c) if stock[sku] > 0 else 0
            seen_keys.add(k_out)
            new_entries.append({
                "sku": sku, "loai_giao_dich": "Xuất bán", "so_luong": -qty,
                "don_gia_von": avg_c, "chung_tu_goc": ma_don,
                "thoi_diem": when_str or str(o.get("ngay_hoan_tat") or ""),
                "ghi_chu": f"Xuất bán bù cho đơn {ma_don}",
            })
            updates.append({"ma_don": ma_don, "trang_thai_kho": "Đã xuất"})
    return new_entries, updates


# =========================================================================
# 4. Đọc / ghi Lark Base (chỉ dùng khi gọi từ bot / scheduler / scripts)
# =========================================================================
def load_base_inventory_state(repo: BaseRepo) -> dict:
    prods = repo.list_records("san_pham")
    prod_id_to_sku = {r["record_id"]: r.get("SKU") for r in prods}
    sku_to_prod_id = {r.get("SKU"): r["record_id"] for r in prods if r.get("SKU")}
    sups = repo.list_records("nha_cung_cap")
    sup_id_to_code = {r["record_id"]: r.get("Mã NCC") for r in sups}
    pos = repo.list_records("don_mua_hang")
    po_id_to_no = {r["record_id"]: r.get("Số PO") for r in pos}
    po_items = repo.list_records("chi_tiet_po")
    ledger = repo.list_records("the_kho")

    norm_prods = [{
        "record_id": r["record_id"], "sku": r.get("SKU"), "ten_san_pham": r.get("Tên sản phẩm"),
        "gia_von": int(r.get("Giá vốn") or 0), "dang_kinh_doanh": bool(r.get("Đang kinh doanh")),
        "ton_toi_thieu": int(r.get("Tồn tối thiểu") or 3), "diem_dat_hang": int(r.get("Điểm đặt hàng") or 0),
        "ncc_chinh": _link_code(r.get("NCC chính"), sup_id_to_code),
    } for r in prods]
    norm_sups = [{
        "ma_ncc": r.get("Mã NCC"), "ten_ncc": r.get("Tên NCC"), "mst": r.get("MST"),
        "lead_time": int(r.get("Lead time (ngày)") or 4),
        "dieu_khoan_thanh_toan": int(r.get("Điều khoản thanh toán (ngày)") or 30),
    } for r in sups]
    norm_pos = [{
        "record_id": r["record_id"], "so_po": r.get("Số PO"),
        "ma_ncc": _link_code(r.get("Nhà cung cấp"), sup_id_to_code),
        "ngay_dat": r.get("Ngày đặt"), "ngay_giao_du_kien": r.get("Ngày giao dự kiến"),
        "trang_thai": _sel(r.get("Trạng thái")), "tong_tien": int(r.get("Tổng tiền") or 0),
    } for r in pos]
    norm_items = [{
        "record_id": r["record_id"], "ma_dong_po": r.get("Mã dòng PO"),
        "so_po": _link_code(r.get("PO"), po_id_to_no),
        "sku": _link_code(r.get("SKU"), prod_id_to_sku),
        "so_luong_dat": int(r.get("Số lượng đặt") or 0),
        "don_gia": int(r.get("Đơn giá") or 0),
        "so_luong_da_nhan": int(r.get("Số lượng đã nhận") or 0),
    } for r in po_items]
    norm_ledger = [{
        "record_id": r["record_id"], "ma_giao_dich_kho": r.get("Mã giao dịch kho"),
        "sku": _link_code(r.get("SKU"), prod_id_to_sku),
        "loai_giao_dich": _sel(r.get("Loại giao dịch")),
        "so_luong": int(r.get("Số lượng") or 0),
        "don_gia_von": int(r.get("Đơn giá vốn") or 0),
        "chung_tu_goc": r.get("Chứng từ gốc"),
        "thoi_diem": r.get("Thời điểm"),
    } for r in ledger]

    return {
        "products": norm_prods, "suppliers": norm_sups, "pos": norm_pos,
        "po_items": norm_items, "ledger": norm_ledger,
        "sku_to_prod_id": sku_to_prod_id, "prod_id_to_sku": prod_id_to_sku,
        "po_id_to_no": po_id_to_no, "sup_id_to_code": sup_id_to_code,
    }


def import_opening_stock(repo: BaseRepo, xlsx_path: Path, cutover_iso: str,
                         report_path: Path | None = None,
                         receipt_split: tuple[int, int] | None = None, log=print) -> CleaningReport:
    """Làm sạch Excel tồn đầu kỳ và nạp vào bảng the_kho trên Lark Base (idempotent)."""
    prods = repo.list_records("san_pham", fields=["SKU", "Giá vốn", "Đang kinh doanh"])
    sku_map = {r.get("SKU"): r for r in prods if r.get("SKU")}
    active_skus = {r["SKU"] for r in prods if r.get("SKU") and r.get("Đang kinh doanh")}
    inactive_skus = {r["SKU"] for r in prods if r.get("SKU") and not r.get("Đang kinh doanh")}
    rep = clean_opening_excel(xlsx_path, set(sku_map))
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            format_conversion_report(rep, xlsx_path.name, active_skus=active_skus,
                                     inactive_skus=inactive_skus, receipt_split=receipt_split),
            encoding="utf-8",
        )

    existing = {
        r.get("Mã giao dịch kho") for r in repo.list_records("the_kho", fields=["Mã giao dịch kho"])
    }
    to_create = []
    for sku, qty in sorted(rep.valid_rows.items()):
        code = f"TK-OPEN-{sku}"
        if code in existing:
            continue
        p = sku_map[sku]
        to_create.append({
            "Mã giao dịch kho": code,
            "SKU": [{"id": p["record_id"]}],
            "Loại giao dịch": ["Tồn đầu kỳ"],
            "Số lượng": qty,
            "Đơn giá vốn": int(p.get("Giá vốn") or 0),
            "Chứng từ gốc": "OPENING",
            "Thời điểm": f"{cutover_iso} 00:00",
            "Ghi chú": f"Nạp tồn đầu kỳ từ {xlsx_path.name}",
            "Là dữ liệu thử": False,
        })
    if to_create:
        repo.create("the_kho", to_create)
        log(f"  + the_kho (Tồn đầu kỳ): tạo {len(to_create)} dòng")
    return rep
