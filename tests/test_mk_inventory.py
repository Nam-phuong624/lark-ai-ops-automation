"""Unit test logic thuần cho src/aiops/inventory.py (tồn kho, ROP, xuất bù, giá BQGQ, làm sạch Excel)."""
import json
from datetime import date
from pathlib import Path

from gen_mk_data import write_deterministic_xlsx

from aiops.inventory import (
    apply_order_stock_events,
    avg_daily_sales_28d,
    backfill_pending_orders,
    clean_opening_excel,
    compute_moving_avg_state,
    compute_reorder_point,
    compute_stock_by_sku,
    compute_suggested_qty,
    format_conversion_report,
    plan_replenishment,
    validate_stock_adjustment,
)

ROOT = Path(__file__).resolve().parent.parent


def test_stock_is_sum_of_ledger():
    ledger = [
        {"sku": "SP001", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 20, "don_gia_von": 100000},
        {"sku": "SP001", "loai_giao_dich": "Nhập mua", "so_luong": 10, "don_gia_von": 110000},
        {"sku": "SP001", "loai_giao_dich": "Xuất bán", "so_luong": -7, "don_gia_von": 103333},
        {"sku": "SP001", "loai_giao_dich": "Hoàn hàng", "so_luong": 2, "don_gia_von": 103333},
        {"sku": "SP001", "loai_giao_dich": "Điều chỉnh kiểm kê", "so_luong": -1, "don_gia_von": 103333},
        {"sku": "SP002", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 5, "don_gia_von": 50000},
    ]
    assert compute_stock_by_sku(ledger) == {"SP001": 24, "SP002": 5}


def test_rop_and_suggested_qty_with_incoming():
    anchor = date(2026, 12, 4)
    orders = [
        {"ma_don": "MX1", "sku": "SP001", "so_luong": 28, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-11-20"},
        {"ma_don": "MX2", "sku": "SP001", "so_luong": 28, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-04"},
        {"ma_don": "MX3", "sku": "SP001", "so_luong": 99, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-11-01"},  # ngoài 28 ngày
        {"ma_don": "MX4", "sku": "SP001", "so_luong": 50, "trang_thai": "Hủy", "ngay_hoan_tat": "2026-12-01"},
    ]
    bq = avg_daily_sales_28d(orders, anchor)
    assert bq["SP001"] == 2.0  # (28 + 28) / 28
    assert compute_reorder_point(2.0, lead_time=4, safety_stock=5) == 13  # 2*4 + 5
    # Chu kỳ 14 ngày: ceil(2.0*(4+14) + 5 - 10 - 0) = 31
    assert compute_suggested_qty(2.0, lead_time=4, safety_stock=5, current_stock=10, incoming_qty=0) == 31
    # Có PO đang về 40 -> SL gợi ý = 0
    assert compute_suggested_qty(2.0, lead_time=4, safety_stock=5, current_stock=10, incoming_qty=40) == 0


def test_plan_replenishment_suppresses_daily_alert_when_covered():
    anchor = date(2026, 12, 4)
    products = [
        {"sku": "SP001", "ten_san_pham": "A", "dang_kinh_doanh": "true", "ton_toi_thieu": 4, "ncc_chinh": "NCC1"},
        {"sku": "SP002", "ten_san_pham": "B", "dang_kinh_doanh": "true", "ton_toi_thieu": 4, "ncc_chinh": "NCC1"},
    ]
    suppliers = [{"ma_ncc": "NCC1", "ten_ncc": "NCC 1", "lead_time": 4}]
    orders = [
        {"ma_don": "MX1", "sku": "SP001", "so_luong": 28, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-01"},
        {"ma_don": "MX2", "sku": "SP002", "so_luong": 28, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-01"},
    ]
    ledger = [
        {"sku": "SP001", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 5},
        {"sku": "SP002", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 5},
    ]
    pos = [{"so_po": "PO-1", "trang_thai": "Đã duyệt"}]
    po_items = [{"so_po": "PO-1", "sku": "SP001", "so_luong_dat": 50, "so_luong_da_nhan": 0}]
    plan = {r["sku"]: r for r in plan_replenishment(products, orders, ledger, pos, po_items, suppliers, anchor)}
    assert plan["SP001"]["duoi_rop"] and plan["SP001"]["sl_goi_y"] == 0
    assert not plan["SP001"]["gui_the_ngay"] and plan["SP001"]["ghi_chu"] == "đã có PO đang về"
    assert plan["SP002"]["duoi_rop"] and plan["SP002"]["sl_goi_y"] > 0 and plan["SP002"]["gui_the_ngay"]


def test_no_negative_stock_and_auto_backfill():
    ledger = [{"sku": "SP001", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 2, "don_gia_von": 100000, "chung_tu_goc": "OPENING"}]
    orders = [
        {"ma_don": "MX1", "sku": "SP001", "so_luong": 2, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-05"},
        {"ma_don": "MX2", "sku": "SP001", "so_luong": 3, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-06"},
    ]
    new_e, upds, oversell = apply_order_stock_events(orders, ledger, {"SP001": 100000})
    assert oversell == 1
    assert len(new_e) == 1 and new_e[0]["chung_tu_goc"] == "MX1" and new_e[0]["so_luong"] == -2
    assert {u["ma_don"]: u["trang_thai_kho"] for u in upds} == {"MX1": "Đã xuất", "MX2": "Chờ xuất bù"}
    # Kiểm kê không cho âm
    ok, _ = validate_stock_adjustment("SP001", -1, {"SP001": 0})
    assert not ok

    # Nhập thêm hàng (10 SP giá 120.000) -> tự động xuất bán bù cho MX2
    ledger_after_in = ledger + new_e + [
        {"sku": "SP001", "loai_giao_dich": "Nhập mua", "so_luong": 10, "don_gia_von": 120000, "chung_tu_goc": "PNK-1"}
    ]
    bf_e, bf_u = backfill_pending_orders([orders[1]], ledger_after_in, {"SP001": 100000}, when_str="2026-12-07")
    assert len(bf_e) == 1 and bf_e[0]["chung_tu_goc"] == "MX2" and bf_e[0]["so_luong"] == -3
    assert bf_e[0]["don_gia_von"] == 120000
    assert bf_u == [{"ma_don": "MX2", "trang_thai_kho": "Đã xuất"}]


def test_moving_weighted_average_and_return_cost():
    # Tồn đầu 10 @ 100k + Nhập 10 @ 120k = 20 @ 110k -> Xuất 5 @ 110k -> Hoàn 5 @ 110k
    ledger = [
        {"sku": "SP001", "loai_giao_dich": "Tồn đầu kỳ", "so_luong": 10, "don_gia_von": 100000, "chung_tu_goc": "OPENING"},
        {"sku": "SP001", "loai_giao_dich": "Nhập mua", "so_luong": 10, "don_gia_von": 120000, "chung_tu_goc": "PNK-1"},
    ]
    ord1 = [{"ma_don": "MX10", "sku": "SP001", "so_luong": 5, "trang_thai": "Hoàn tất", "ngay_hoan_tat": "2026-12-05"}]
    e1, _, _ = apply_order_stock_events(ord1, ledger, {"SP001": 90000})
    assert e1[0]["don_gia_von"] == 110000

    ord1_ret = [{"ma_don": "MX10", "sku": "SP001", "so_luong": 5, "trang_thai": "Hoàn hàng", "ngay_hoan": "2026-12-06"}]
    e2, u2, _ = apply_order_stock_events(ord1_ret, ledger + e1, {"SP001": 90000})
    assert e2[0]["loai_giao_dich"] == "Hoàn hàng" and e2[0]["don_gia_von"] == 110000
    assert u2 == [{"ma_don": "MX10", "trang_thai_kho": "Đã hoàn"}]
    stock, val, _ = compute_moving_avg_state(ledger + e1 + e2, {"SP001": 90000})
    assert stock["SP001"] == 20 and val["SP001"] == 2_200_000


def test_clean_opening_excel_all_dirty_cases(tmp_path):
    p = tmp_path / "dirty.xlsx"
    write_deterministic_xlsx(p, ["SKU", "Tên", "SL"], [
        ["sp001 ", "A", 10],
        ["  SP002", "B", 0],
        ["SP001", "A trùng", 5],
        ["SP999", "Không tồn tại", 7],
        ["SP002", "Âm", -3],
        ["SP003", "Rỗng", None],
        ["SP003", "Chữ", "muoi"],
        ["SP003", "Hợp lệ cuối", 15],
    ])
    rep = clean_opening_excel(p, {"SP001", "SP002", "SP003"})
    assert rep.valid_rows == {"SP001": 10, "SP002": 0, "SP003": 15}
    assert len(rep.rejected_rows) == 5
    reasons = [r["reason"] for r in rep.rejected_rows]
    assert any("Trùng SKU" in x for x in reasons)
    assert any("không tồn tại" in x for x in reasons)
    assert any("Số lượng âm" in x for x in reasons)
    assert any("để trống" in x for x in reasons)
    assert any("không phải số" in x for x in reasons)
    md = format_conversion_report(rep, active_skus={"SP001", "SP002"}, inactive_skus={"SP003"})
    assert "Chênh lệch tổng" in md and "thiếu tồn đầu kỳ: **0**" in md


def test_clean_seed_dirty_excel_matches_expected():
    exp = json.loads((ROOT / "data" / "expected" / "mk_expected.json").read_text(encoding="utf-8"))["opening_excel"]
    valid = {f"SP{i:03d}" for i in range(1, 31)}
    rep = clean_opening_excel(ROOT / "data" / "seed" / "ton_dau_ky_ban.xlsx", valid)
    assert rep.total_raw_rows == exp["total_raw_rows"]
    assert len(rep.valid_rows) == exp["valid_rows"]
    assert len(rep.rejected_rows) == exp["rejected_rows"]
    assert rep.clean_sum == exp["clean_total_qty"]
    assert rep.raw_numeric_sum == exp["raw_numeric_total_qty"]
