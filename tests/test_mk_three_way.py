"""Unit test logic thuần cho src/aiops/three_way_match.py & invoice_ai.extract_po."""
import json
from datetime import date
from subprocess import CompletedProcess

from aiops import invoice_ai
from aiops.reconcile import compute_payables
from aiops.three_way_match import explain_discrepancy, match_three_way


def _fake_runner(payload: dict):
    def run(*args, **kwargs):
        return CompletedProcess(args[0], 0, stdout=json.dumps({"structured_output": payload, "total_cost_usd": 0.001}), stderr="")
    return run


def test_three_way_tolerance_boundaries():
    po = {"so_po": "PO-1", "trang_thai": "Đã nhận đủ"}
    po_items = [{"sku": "SP001", "so_luong_dat": 10, "don_gia": 100000}]
    receipts = [{"so_po": "PO-1", "sku": "SP001", "so_luong_thuc_nhan": 10}]

    # Đúng +2.00% (102.000) và -2.00% (98.000) -> Khớp
    for p_ok in (100000, 102000, 98000):
        res = match_three_way({"po_so": "PO-1", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 10, "don_gia": p_ok}]},
                              po, po_items, receipts)
        assert res.status == "Khớp" and res.can_record_payable and not res.needs_approval

    # Vừa vượt +2.01% (102.010) và -2.01% (97.990) -> Lệch giá
    for p_bad in (102010, 97990):
        res = match_three_way({"po_so": "PO-1", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 10, "don_gia": p_bad}]},
                              po, po_items, receipts)
        assert res.status == "Lệch giá" and not res.can_record_payable and res.needs_approval


def test_three_way_qty_mismatch_and_no_po():
    po = {"so_po": "PO-2", "trang_thai": "Nhận một phần"}
    po_items = [{"sku": "SP001", "so_luong_dat": 30, "don_gia": 100000}]
    receipts = [{"so_po": "PO-2", "sku": "SP001", "so_luong_thuc_nhan": 20}]

    r_qty = match_three_way({"po_so": "PO-2", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 30, "don_gia": 100000}]},
                            po, po_items, receipts)
    assert r_qty.status == "Lệch số lượng" and not r_qty.can_record_payable

    r_nopo = match_three_way({"po_so": "PO-999", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 10, "don_gia": 100000}]},
                             None, [], [])
    assert r_nopo.status == "Không có PO" and not r_nopo.can_record_payable

    # PO chưa có phiếu nhập kho -> Không có PO
    r_norec = match_three_way({"po_so": "PO-2", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 10, "don_gia": 100000}]},
                              {"so_po": "PO-2", "trang_thai": "Đã duyệt"}, po_items, [])
    assert r_norec.status == "Không có PO"


def test_explain_discrepancy_confidence_flag():
    tw = match_three_way({"po_so": "PO-999", "chi_tiet_hang": [{"sku": "SP001", "so_luong": 5, "don_gia": 100000}]},
                         None, [], [])
    explain_discrepancy(tw, {"so_hoa_don": "0080009", "nha_cung_cap": "NCC A"}, use_cache=False,
                        runner=_fake_runner({"giai_thich": "Không tìm thấy PO", "hanh_dong_de_xuat": "Kiểm tra lại",
                                             "do_tin_cay": 0.65, "can_kiem_tra": False, "ly_do_kiem_tra": []}))
    assert tw.ai_confidence == 0.65 and tw.ai_review


def test_extract_po_and_payables_split():
    sample_po_payload = {
        "so_hoa_don": "0080001", "ky_hieu": "1C26MK", "ngay_hoa_don": "2026-12-02",
        "nha_cung_cap": "Sao Mai (giả lập)", "mst_nguoi_ban": "9900001001", "po_so": "PO-202611-001",
        "tien_truoc_thue": 1000000, "thue_suat": "10%", "tien_thue": 100000, "tong_tien": 1100000,
        "danh_muc": "Hàng hóa – nguyên vật liệu",
        "chi_tiet_hang": [{"sku": "sp001", "so_luong": 10, "don_gia": 100000}],
        "do_tin_cay": 0.96, "can_kiem_tra": False, "ly_do_kiem_tra": [],
    }
    res = invoice_ai.extract_po("HÓA ĐƠN MUA HÀNG PO-202611-001 [SP001]", use_cache=False,
                                runner=_fake_runner(sample_po_payload))
    assert res.ok and res.data["chi_tiet_hang"][0]["sku"] == "SP001"

    # Payables: Khớp vào công nợ, Lệch không vào, dịch vụ cũ giữ nguyên BR-01
    invs = [
        {"key": "K1", "loai_hoa_don": "Mua hàng (PO)", "ket_qua_3_ben": "Khớp", "trang_thai_duyet": "Không cần duyệt",
         "tong_tien": 1100000, "ngay": "2026-11-20", "nha_cung_cap": "NCC1"},
        {"key": "K2", "loai_hoa_don": "Mua hàng (PO)", "ket_qua_3_ben": "Lệch giá", "trang_thai_duyet": "Chờ duyệt",
         "tong_tien": 1200000, "ngay": "2026-11-20", "nha_cung_cap": "NCC1"},
        {"key": "K3", "loai_hoa_don": "Chi phí dịch vụ", "trang_thai_duyet": "Không cần duyệt",
         "tong_tien": 500000, "ngay": "2026-11-20", "nha_cung_cap": "NCC2"},
    ]
    pay = compute_payables(invs, {}, [], date(2026, 12, 10))
    assert sorted(pay) == ["K1", "K3"]
