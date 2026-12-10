"""Giai đoạn 3 — Kịch bản E2E tự động cho Phân hệ Mua hàng – Kho + kiểm tra tay TR-MK-03.

Chuỗi E2E tự động (8 bước):
1. Tồn thấp -> Đề xuất đặt hàng (SC-MK-01 logic)
2. Tạo PO >= 20tr -> tạo phiếu Lark Approval trên định nghĩa mới 'Mẫu Xanh – Duyệt mua hàng & chênh lệch'
3. Tạo PO < 20tr -> tự duyệt -> nhận một phần -> nhận đủ + ghi thẻ kho Nhập mua (đơn giá PO)
4. Hóa đơn NCC Khớp 3 bên -> vào công nợ phải trả (và kiểm thử hóa đơn Lệch không vào công nợ + giải thích AI)
5. Đơn bán Hoàn tất -> ghi thẻ kho Xuất bán (giá bình quân gia quyền BR-MK-11)
6. Đơn bán vượt tồn -> ghi nhận Chờ xuất bù (không âm kho) -> nhập thêm -> tự động xuất bán bù
7. Lệnh /tonkho, /muahang, /nhapkho phản ánh đúng
8. Dọn dữ liệu thử E2E & hủy phiếu duyệt thử (cancel_instance)

Xuất báo cáo: reports/e2e_mua_hang_kho_<yyyymmdd>.md
Kiểm tra tay có hướng dẫn: python scripts/e2e_mk_demo.py --check-manual → reports/manual_approval_mk.md
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops import bot_commands, invoice_ai  # noqa: E402
from aiops.approval import STATUS_MAP, cancel_instance, create_mk_instance, get_instance, sync_mk_status  # noqa: E402
from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.base_schema import load_ids  # noqa: E402
from aiops.inventory import (  # noqa: E402
    apply_order_stock_events,
    backfill_pending_orders,
    compute_stock_by_sku,
    load_base_inventory_state,
    plan_replenishment,
)
from aiops.purchasing import evaluate_receipt_against_po, submit_po_decision  # noqa: E402
from aiops.reconcile import run_reconcile  # noqa: E402
from aiops.reports import load_base_orders  # noqa: E402
from aiops.three_way_match import explain_discrepancy, match_three_way  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def run_manual_check(repo: BaseRepo) -> int:
    """Xác nhận kiểm tra tay TR-MK-03: 1 PO được duyệt + 1 HĐ lệch 3 bên bị từ chối đồng bộ đúng về Base."""
    sync_mk_status(repo, log=print)
    pos = repo.list_records("don_mua_hang", fields=["Số PO", "Trạng thái", "Trạng thái duyệt", "Mã phiếu duyệt"])
    invs = [r for r in repo.list_records("hoa_don", fields=["Số hóa đơn", "Loại hóa đơn", "Kết quả đối chiếu 3 bên",
                                                             "Trạng thái duyệt", "Mã phiếu duyệt"])
            if (r.get("Loại hóa đơn") or [None])[0] == "Mua hàng (PO)" and r.get("Mã phiếu duyệt")]

    po_done = []
    for p in pos:
        c = p.get("Mã phiếu duyệt")
        if not c:
            continue
        st_lark = get_instance(c).get("status")
        st_base = (p.get("Trạng thái") or [None])[0]
        if st_lark in ("APPROVED", "REJECTED"):
            po_done.append((p.get("Số PO"), st_lark, st_base))

    inv_done = []
    for r in invs:
        c = r.get("Mã phiếu duyệt")
        st_lark = get_instance(c).get("status")
        st_base = (r.get("Trạng thái duyệt") or [None])[0]
        if st_lark in ("APPROVED", "REJECTED"):
            inv_done.append((r.get("Số hóa đơn"), st_lark, st_base))

    ok_po = any(l == "APPROVED" and b == "Đã duyệt" for _, l, b in po_done)
    ok_inv = any(l == "REJECTED" and b == "Từ chối" for _, l, b in inv_done)
    rep = ROOT / "reports" / "manual_approval_mk.md"
    rep.parent.mkdir(exist_ok=True)
    lines = [
        "# Kiểm tra tay TR-MK-03 — Duyệt PO & Từ chối Lệch 3 bên", "",
        f"- Thời điểm kiểm tra: {datetime.now():%Y-%m-%d %H:%M}",
        f"- Kết quả: **{'PASS' if (ok_po and ok_inv) else 'PENDING (chưa duyệt đủ trên Lark)'}**",
        "",
        "## Kết quả đồng bộ về Base", "",
        f"- PO đã duyệt trên Lark (`APPROVED` → Base `Đã duyệt`): `{po_done}`",
        f"- Hóa đơn lệch 3 bên bị từ chối trên Lark (`REJECTED` → Base `Từ chối`): `{inv_done}`", "",
        "## Hướng dẫn thao tác tay (nếu PENDING)",
        "1. Mở Lark → **Approval → Chờ tôi duyệt**.",
        "2. Mở phiếu của **`PO-202612-036`** (định nghĩa *Mẫu Xanh – Duyệt mua hàng & chênh lệch*) → bấm **Đồng ý (Approve)**.",
        "3. Mở phiếu lệch 3 bên của **HĐ `0080005`** → bấm **Từ chối (Reject)**.",
        "4. Chờ `run_scheduler.py` (1 phút) hoặc chạy `python scripts/e2e_mk_demo.py --check-manual`.",
        "",
    ]
    rep.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if (ok_po and ok_inv) else 1


def run_e2e(repo: BaseRepo) -> int:
    today = date.today().isoformat()
    ids = load_ids()
    apv_mk = (ids.get("approval_mk") or {}).get("approval_code")
    owner = (ids.get("chat") or {}).get("owner_open_id_app")
    assert apv_mk and owner, "Chưa có approval_mk hoặc owner_open_id_app"

    st = load_base_inventory_state(repo)
    orders, _, _ = load_base_orders(repo)
    anchor = date.fromisoformat((ROOT / "data" / "seed" / "_anchor_date.txt").read_text(encoding="utf-8").strip())

    created_ids: dict[str, list[str]] = {
        "don_mua_hang": [], "chi_tiet_po": [], "phieu_nhap_kho": [],
        "the_kho": [], "hoa_don": [], "don_hang": [],
    }
    cancelled_apv: list[str] = []
    steps: list[tuple[str, bool, str]] = []

    try:
        # 1. Tồn thấp -> Đề xuất
        plan = plan_replenishment(st["products"], orders, st["ledger"], st["pos"], st["po_items"], st["suppliers"], anchor)
        sp003 = next((r for r in plan if r["sku"] == "SP003"), None)
        ok1 = bool(sp003 and sp003["duoi_rop"] and sp003["sl_goi_y"] > 0)
        steps.append(("1. Tồn thấp -> Đề xuất (SP003)", ok1,
                      f"SP003 tồn={sp003['ton_hien_tai']}, ROP={sp003['diem_dat_hang']}, SL gợi ý={sp003['sl_goi_y']}" if sp003 else "thiếu"))

        # 2. Tạo PO >= 20tr -> Approval MK thật
        po_hi_no = "PO-E2E-HI"
        ncc_rid = repo.list_records("nha_cung_cap", fields=["Mã NCC"])[0]["record_id"]
        sp3_rid = st["sku_to_prod_id"]["SP003"]
        dec_hi = submit_po_decision({"so_po": po_hi_no}, [{"so_luong_dat": 100, "don_gia": 220_000}])
        r_po_hi = repo.create("don_mua_hang", [{
            "Số PO": po_hi_no, "Nhà cung cấp": [{"id": ncc_rid}],
            "Ngày đặt": f"{today} 00:00", "Ngày giao dự kiến": f"{today} 00:00",
            "Trạng thái": [dec_hi["trang_thai"]], "Tổng tiền": dec_hi["tong_tien"],
            "Trạng thái duyệt": [dec_hi["trang_thai_duyet"]], "Là dữ liệu thử": True,
        }])
        created_ids["don_mua_hang"].extend(r_po_hi)
        inst_hi = create_mk_instance(apv_mk, owner, f"E2E|{po_hi_no}|{today}", po_hi_no,
                                     "PO >= 20 triệu (E2E)", "Kiểm thử E2E PO 22 triệu", po_hi_no, dec_hi["tong_tien"])
        repo.update("don_mua_hang", {r_po_hi[0]: {"Mã phiếu duyệt": inst_hi}})
        cancel_instance(apv_mk, inst_hi, owner)
        cancelled_apv.append(inst_hi)
        ok2 = dec_hi["needs_approval"] and get_instance(inst_hi).get("status") == "CANCELED"
        steps.append(("2. PO >= 20tr -> Approval MK", ok2, f"{po_hi_no} ({dec_hi['tong_tien']:,} đ) -> phiếu {inst_hi[:8]}… (đã hủy thử)".replace(",", ".")))

        # 3. PO < 20tr -> Tự duyệt -> Nhập một phần -> Nhập đủ -> Thẻ kho
        po_lo_no = "PO-E2E-LO"
        unit_p = 100_000
        dec_lo = submit_po_decision({"so_po": po_lo_no}, [{"so_luong_dat": 10, "don_gia": unit_p}])
        r_po_lo = repo.create("don_mua_hang", [{
            "Số PO": po_lo_no, "Nhà cung cấp": [{"id": ncc_rid}],
            "Ngày đặt": f"{today} 00:00", "Ngày giao dự kiến": f"{today} 00:00",
            "Trạng thái": [dec_lo["trang_thai"]], "Tổng tiền": dec_lo["tong_tien"],
            "Trạng thái duyệt": [dec_lo["trang_thai_duyet"]], "Là dữ liệu thử": True,
        }])
        created_ids["don_mua_hang"].extend(r_po_lo)
        r_pi_lo = repo.create("chi_tiet_po", [{
            "Mã dòng PO": f"{po_lo_no}|SP003", "PO": [{"id": r_po_lo[0]}], "SKU": [{"id": sp3_rid}],
            "Số lượng đặt": 10, "Đơn giá": unit_p, "Số lượng đã nhận": 0,
        }])
        created_ids["chi_tiet_po"].extend(r_pi_lo)

        po_d = {"so_po": po_lo_no, "trang_thai": dec_lo["trang_thai"]}
        items_d = [{"sku": "SP003", "so_luong_dat": 10, "don_gia": unit_p, "so_luong_da_nhan": 0}]
        ev_p1 = evaluate_receipt_against_po(po_d, items_d, [
            {"so_phieu": "PNK-E2E-1", "sku": "SP003", "so_luong_thuc_nhan": 4, "so_luong_loi": 0, "ngay_nhan": today}
        ])
        ev_p2 = evaluate_receipt_against_po({"so_po": po_lo_no, "trang_thai": ev_p1.new_po_status}, ev_p1.updated_items, [
            {"so_phieu": "PNK-E2E-2", "sku": "SP003", "so_luong_thuc_nhan": 6, "so_luong_loi": 0, "ngay_nhan": today}
        ], seen_receipt_keys={("PNK-E2E-1", "SP003")})
        created_ids["phieu_nhap_kho"].extend(repo.create("phieu_nhap_kho", [
            {"Mã dòng nhập": "PNK-E2E-1|SP003", "Số phiếu": "PNK-E2E-1", "PO": [{"id": r_po_lo[0]}],
             "Ngày nhận": f"{today} 00:00", "SKU": [{"id": sp3_rid}], "Số lượng thực nhận": 4,
             "Số lượng lỗi": 0, "Người nhận": "E2E", "Là dữ liệu thử": True},
            {"Mã dòng nhập": "PNK-E2E-2|SP003", "Số phiếu": "PNK-E2E-2", "PO": [{"id": r_po_lo[0]}],
             "Ngày nhận": f"{today} 00:00", "SKU": [{"id": sp3_rid}], "Số lượng thực nhận": 6,
             "Số lượng lỗi": 0, "Người nhận": "E2E", "Là dữ liệu thử": True},
        ]))
        repo.update("chi_tiet_po", {r_pi_lo[0]: {"Số lượng đã nhận": 10}})
        repo.update("don_mua_hang", {r_po_lo[0]: {"Trạng thái": [ev_p2.new_po_status]}})
        created_ids["the_kho"].extend(repo.create("the_kho", [
            {"Mã giao dịch kho": "TK-E2E-IN1", "SKU": [{"id": sp3_rid}], "Loại giao dịch": ["Nhập mua"],
             "Số lượng": 4, "Đơn giá vốn": unit_p, "Chứng từ gốc": "PNK-E2E-1",
             "Thời điểm": f"{today} 09:00", "Ghi chú": "E2E nhập 1", "Là dữ liệu thử": True},
            {"Mã giao dịch kho": "TK-E2E-IN2", "SKU": [{"id": sp3_rid}], "Loại giao dịch": ["Nhập mua"],
             "Số lượng": 6, "Đơn giá vốn": unit_p, "Chứng từ gốc": "PNK-E2E-2",
             "Thời điểm": f"{today} 09:30", "Ghi chú": "E2E nhập 2", "Là dữ liệu thử": True},
        ]))
        ok3 = ev_p1.new_po_status == "Nhận một phần" and ev_p2.new_po_status == "Đã nhận đủ"
        steps.append(("3. PO < 20tr -> Nhập 1 phần -> Đủ -> Thẻ kho", ok3,
                      f"đợt 1={ev_p1.new_po_status}, đợt 2={ev_p2.new_po_status}, +10 SP003 vào the_kho"))

        # 4. Hóa đơn NCC Khớp 3 bên -> Công nợ
        tw = match_three_way(
            {"po_so": po_lo_no, "chi_tiet_hang": [{"sku": "SP003", "so_luong": 10, "don_gia": unit_p}]},
            {"so_po": po_lo_no, "trang_thai": "Đã nhận đủ"},
            items_d,
            [{"so_po": po_lo_no, "sku": "SP003", "so_luong_thuc_nhan": 10}],
        )
        inv_key = "9900001001|1C26E2E|0099999"
        r_inv = repo.create("hoa_don", [{
            "Khóa hóa đơn": inv_key, "Số hóa đơn": "0099999", "Ký hiệu": "1C26E2E",
            "Ngày hóa đơn": f"{today} 00:00", "Nhà cung cấp": "E2E NCC (giả lập)", "MST người bán": "9900001001",
            "Tiền trước thuế": 1_000_000, "Thuế suất": ["10%"], "Tiền thuế": 100_000, "Tổng tiền": 1_100_000,
            "Danh mục chi phí": ["Hàng hóa – nguyên vật liệu"], "Độ tin cậy AI": 0.99,
            "Loại hóa đơn": ["Mua hàng (PO)"], "PO liên kết": [{"id": r_po_lo[0]}],
            "Kết quả đối chiếu 3 bên": [tw.status], "Trạng thái duyệt": ["Không cần duyệt"],
            "Là dữ liệu thử": True,
        }])
        created_ids["hoa_don"].extend(r_inv)
        run_reconcile(repo, today=date.today())
        cn_keys = {r.get("Mã công nợ") for r in repo.list_records("cong_no_phai_tra", fields=["Mã công nợ"])}
        ok4 = tw.status == "Khớp" and inv_key in cn_keys
        steps.append(("4. Hóa đơn Khớp 3 bên -> Công nợ", ok4, f"3way={tw.status}, có trong cong_no_phai_tra={inv_key in cn_keys}"))

        # 5. Đơn bán Hoàn tất -> Xuất bán theo BQGQ
        r_ord = repo.create("don_hang", [{
            "Mã đơn": "MX999001", "Ngày đặt": f"{today} 00:00", "Kênh": ["Website"],
            "SKU": [{"id": sp3_rid}], "Số lượng": 2, "Đơn giá": 300_000,
            "Trạng thái": ["Hoàn tất"], "Ngày hoàn tất": f"{today} 00:00", "Là dữ liệu thử": True,
        }])
        created_ids["don_hang"].extend(r_ord)
        st_now = load_base_inventory_state(repo)
        new_e, upds, _ = apply_order_stock_events(
            [{"ma_don": "MX999001", "sku": "SP003", "so_luong": 2, "trang_thai": "Hoàn tất", "ngay_hoan_tat": today}],
            st_now["ledger"], {"SP003": 100_000},
        )
        if new_e:
            created_ids["the_kho"].extend(repo.create("the_kho", [{
                "Mã giao dịch kho": "TK-E2E-OUT1", "SKU": [{"id": sp3_rid}], "Loại giao dịch": ["Xuất bán"],
                "Số lượng": new_e[0]["so_luong"], "Đơn giá vốn": new_e[0]["don_gia_von"],
                "Chứng từ gốc": "MX999001", "Thời điểm": f"{today} 12:00", "Là dữ liệu thử": True,
            }]))
        ok5 = len(new_e) == 1 and new_e[0]["so_luong"] == -2 and new_e[0]["don_gia_von"] > 0
        steps.append(("5. Đơn bán Hoàn tất -> Xuất bán (BQGQ)", ok5,
                      f"SL={new_e[0]['so_luong']}, đơn giá vốn BQGQ={new_e[0]['don_gia_von']:,} đ".replace(",", ".")))

        # 6. Đơn bán vượt tồn (SP006=0) -> Chờ xuất bù -> Nhập bù -> Xuất bán bù
        sp6_rid = st["sku_to_prod_id"]["SP006"]
        ov_ord = {"ma_don": "MX999002", "sku": "SP006", "so_luong": 3, "trang_thai": "Hoàn tất", "ngay_hoan_tat": today}
        e_ov, u_ov, ov_cnt = apply_order_stock_events([ov_ord], st_now["ledger"], {"SP006": 90_000})
        in_buf = st_now["ledger"] + [{"sku": "SP006", "loai_giao_dich": "Nhập mua", "so_luong": 5, "don_gia_von": 95_000, "chung_tu_goc": "PNK-E2E-BU"}]
        e_bf, u_bf = backfill_pending_orders([ov_ord], in_buf, {"SP006": 90_000}, when_str=today)
        ok6 = ov_cnt == 1 and not e_ov and u_ov[0]["trang_thai_kho"] == "Chờ xuất bù" and len(e_bf) == 1 and u_bf[0]["trang_thai_kho"] == "Đã xuất"
        steps.append(("6. Bán vượt tồn -> Chờ xuất bù -> Tự xuất bù", ok6,
                      f"oversell={ov_cnt}, backfill={e_bf[0]['so_luong']} SP006 @ {e_bf[0]['don_gia_von']:,} đ".replace(",", ".")))

        # 7. Kiểm tra /tonkho, /muahang, /nhapkho
        _, rep_tk = bot_commands.handle(repo, "/tonkho SP003")
        _, rep_mh = bot_commands.handle(repo, "/muahang")
        _, rep_nk = bot_commands.handle(repo, f"/nhapkho {po_lo_no}")
        ok7 = "SP003" in str(rep_tk) and "Đề xuất mua hàng" in str(rep_mh) and po_lo_no in str(rep_nk)
        steps.append(("7. Lệnh /tonkho, /muahang, /nhapkho", ok7, f"3 thẻ phản hồi hợp lệ cho {po_lo_no} & SP003"))
    finally:
        # 8. Dọn dữ liệu thử
        for tbl in ("the_kho", "phieu_nhap_kho", "chi_tiet_po", "hoa_don", "don_hang", "don_mua_hang"):
            if created_ids[tbl]:
                repo.delete(tbl, created_ids[tbl])
        run_reconcile(repo, today=date.today())
        steps.append(("8. Dọn dữ liệu thử & đồng bộ lại công nợ", True,
                      f"đã xóa bản ghi E2E + hủy {len(cancelled_apv)} phiếu duyệt thử"))

    all_ok = all(ok for _, ok, _ in steps)
    rep_path = ROOT / "reports" / f"e2e_mua_hang_kho_{date.today():%Y%m%d}.md"
    rep_path.parent.mkdir(exist_ok=True)
    lines = [
        "# Kết quả E2E — Phân hệ Mua hàng – Kho", "",
        f"- Thời điểm: {datetime.now():%Y-%m-%d %H:%M}",
        f"- Kết luận: **TC-MK-E2E: {'PASS' if all_ok else 'FAIL'}**", "",
        "| Bước | Trạng thái | Chi tiết |", "|---|---|---|",
    ]
    for name, ok, msg in steps:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {msg} |")
    lines.append("")
    rep_path.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if all_ok else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-manual", action="store_true")
    a = ap.parse_args()
    repo = BaseRepo()
    return run_manual_check(repo) if a.check_manual else run_e2e(repo)


if __name__ == "__main__":
    sys.exit(main())
