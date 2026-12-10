"""Unit test logic thuần cho src/aiops/purchasing.py (vòng đời PO, ngưỡng 20 triệu, nhập kho nhiều đợt/dư/lỗi)."""
from datetime import date

from aiops.purchasing import (
    can_transition_po,
    compute_overdue_pos,
    evaluate_receipt_against_po,
    po_needs_approval,
    submit_po_decision,
    summarize_po_receiving,
)


def test_po_lifecycle_and_20m_threshold():
    assert can_transition_po("Nháp", "Chờ duyệt")
    assert can_transition_po("Đã duyệt", "Nhận một phần")
    assert can_transition_po("Nhận một phần", "Đã nhận đủ")
    assert can_transition_po("Đã nhận đủ", "Đóng")
    assert not can_transition_po("Đóng", "Đã duyệt")
    assert not can_transition_po("Hủy", "Đã nhận đủ")
    assert not can_transition_po("Nháp", "Đã nhận đủ")

    assert not po_needs_approval(19_999_999)
    assert po_needs_approval(20_000_000)

    d_low = submit_po_decision({"so_po": "PO-1"}, [{"so_luong_dat": 199, "don_gia": 100000}])
    assert not d_low["needs_approval"] and d_low["trang_thai"] == "Đã duyệt"
    d_high = submit_po_decision({"so_po": "PO-2"}, [{"so_luong_dat": 200, "don_gia": 100000}])
    assert d_high["needs_approval"] and d_high["trang_thai"] == "Chờ duyệt"


def test_receipt_rejects_unapproved_po():
    ev = evaluate_receipt_against_po({"so_po": "PO-1", "trang_thai": "Chờ duyệt"}, [], [])
    assert not ev.ok


def test_multi_batch_over_delivery_and_defects():
    po = {"so_po": "PO-10", "trang_thai": "Đã duyệt"}
    items = [{"sku": "SP001", "so_luong_dat": 20, "don_gia": 150000, "so_luong_da_nhan": 0}]

    # Đợt 1: thực nhận 10, lỗi 2 (không cộng tồn, không cộng đã nhận)
    ev1 = evaluate_receipt_against_po(po, items, [
        {"so_phieu": "PNK-1A", "sku": "SP001", "so_luong_thuc_nhan": 10, "so_luong_loi": 2, "ngay_nhan": "2026-12-05"}
    ])
    assert ev1.ok and ev1.new_po_status == "Nhận một phần"
    assert ev1.updated_items[0]["so_luong_da_nhan"] == 10
    assert ev1.ledger_entries[0]["so_luong"] == 10 and ev1.ledger_entries[0]["don_gia_von"] == 150000
    assert any("Hàng lỗi" in w for w in ev1.warnings)

    # Đợt 2: giao dư thêm 12 (tổng 22 > 20) + test chống trùng PNK-1A
    po2 = {"so_po": "PO-10", "trang_thai": ev1.new_po_status}
    ev2 = evaluate_receipt_against_po(
        po2, ev1.updated_items,
        [
            {"so_phieu": "PNK-1A", "sku": "SP001", "so_luong_thuc_nhan": 10, "so_luong_loi": 2},
            {"so_phieu": "PNK-1B", "sku": "SP001", "so_luong_thuc_nhan": 12, "so_luong_loi": 0, "ngay_nhan": "2026-12-06"},
        ],
        seen_receipt_keys={("PNK-1A", "SP001")},
    )
    assert ev2.ok and ev2.new_po_status == "Đã nhận đủ"
    assert ev2.updated_items[0]["so_luong_da_nhan"] == 22
    assert len(ev2.ledger_entries) == 1 and ev2.ledger_entries[0]["so_luong"] == 12
    assert any("Giao dư" in w for w in ev2.warnings)


def test_po_summary_and_overdue():
    po = {"so_po": "PO-202611-031", "ma_ncc": "NCC001", "trang_thai": "Đã duyệt",
          "ngay_giao_du_kien": "2026-12-02T00:00:00.000+07:00", "tong_tien": 8100000}
    items = [{"sku": "SP001", "so_luong_dat": 90, "so_luong_da_nhan": 0, "don_gia": 90000}]
    s = summarize_po_receiving(po, items, "Sao Mai")
    assert s["ngay_giao_du_kien"] == "2026-12-02" and s["tong_con_cho"] == 90
    overdue = compute_overdue_pos([po, {"so_po": "PO-OK", "trang_thai": "Đã nhận đủ", "ngay_giao_du_kien": "2026-12-01"}],
                                  date(2026, 12, 4))
    assert [p["so_po"] for p in overdue] == ["PO-202611-031"]
