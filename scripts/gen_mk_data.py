"""Sinh dữ liệu giả lập cho Phân hệ Mua hàng – Kho (Giai đoạn 2, seed cố định, tất định theo byte)."""
from __future__ import annotations

import csv
import io
import json
import math
import random
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

BUYER = "Công ty TNHH Mẫu Xanh (giả lập)"
BUYER_MST = "9900000000"

SUPPLIERS_DEF = [
    ("NCC001", "Công ty TNHH Mỹ phẩm Sao Mai (giả lập)", "9900001001", 30, 4),
    ("NCC002", "Công ty CP Dược mỹ phẩm Hoa Sen (giả lập)", "9900001002", 30, 5),
    ("NCC003", "Công ty TNHH Tinh dầu Thiên Nhiên (giả lập)", "9900001003", 15, 3),
    ("NCC004", "Công ty CP Sắc Đẹp Phương Đông (giả lập)", "9900001004", 30, 6),
    ("NCC005", "Công ty TNHH Chăm sóc Tóc Xanh (giả lập)", "9900001005", 30, 4),
    ("NCC006", "Công ty CP Thảo Mộc Việt (giả lập)", "9900001006", 45, 7),
    ("NCC007", "Công ty TNHH Hóa mỹ phẩm Á Châu (giả lập)", "9900001007", 30, 5),
    ("NCC008", "Công ty CP Phân phối Sức Khỏe & Đẹp (giả lập)", "9900001008", 15, 3),
]


def _money(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _dmy(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})


def _write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_deterministic_xlsx(path: Path, headers: list[str], rows: list[list]) -> None:
    """Ghi file .xlsx tất định từng byte (cố định timestamp ZIP & metadata)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "TonDauKy"
    ws.append(headers)
    for row in rows:
        ws.append(row)
    fixed_dt = datetime(2026, 12, 4, 0, 0, 0)
    wb.properties.created = fixed_dt
    wb.properties.modified = fixed_dt
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    out_buf = io.BytesIO()
    with zipfile.ZipFile(buf, "r") as zin, zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in sorted(zin.infolist(), key=lambda i: i.filename):
            data = zin.read(info.filename)
            if info.filename == "docProps/core.xml":
                import re
                txt = data.decode("utf-8")
                txt = re.sub(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z?", "2026-12-04T00:00:00Z", txt)
                data = txt.encode("utf-8")
            new_info = zipfile.ZipInfo(info.filename, date_time=(2026, 12, 4, 0, 0, 0))
            new_info.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(new_info, data)
    path.write_bytes(out_buf.getvalue())


def _avg_daily_28d(orders: list[dict], anchor: date) -> dict[str, float]:
    d_start = anchor - timedelta(days=27)
    sold: dict[str, int] = {}
    for o in orders:
        if o.get("trang_thai") != "Hoàn tất" or not o.get("ngay_hoan_tat"):
            continue
        nd = date.fromisoformat(str(o["ngay_hoan_tat"]))
        if d_start <= nd <= anchor:
            sold[o["sku"]] = sold.get(o["sku"], 0) + int(o["so_luong"])
    return {sku: qty / 28.0 for sku, qty in sold.items()}


def _render_po_invoice(inv: dict) -> str:
    lines_txt = []
    for idx, it in enumerate(inv["chi_tiet_hang"], 1):
        sub = int(it["so_luong"]) * int(it["don_gia"])
        lines_txt.append(
            f"  {idx}. [{it['sku']}] {it['ten_san_pham']} | SL: {it['so_luong']} | "
            f"Đơn giá: {_money(it['don_gia'])} đ | Thành tiền: {_money(sub)} đ"
        )
    return "\n".join([
        f"HÓA ĐƠN GIÁ TRỊ GIA TĂNG (MUA HÀNG)",
        f"Ký hiệu: {inv['ky_hieu']}   Số hóa đơn: {inv['so_hoa_don']}",
        f"Ngày lập: {_dmy(date.fromisoformat(inv['ngay_hoa_don']))}",
        f"Tham chiếu Đơn mua hàng (PO): {inv['po_so']}",
        f"Đơn vị bán: {inv['nha_cung_cap']}",
        f"Mã số thuế: {inv['mst_nguoi_ban']}",
        f"Đơn vị mua: {BUYER} — MST: {BUYER_MST}",
        "Chi tiết hàng hóa:",
        *lines_txt,
        f"Cộng tiền hàng (trước thuế): {_money(inv['tien_truoc_thue'])} đ",
        f"Thuế suất GTGT: {inv['thue_suat']}   Tiền thuế GTGT: {_money(inv['tien_thue'])} đ",
        f"Tổng cộng tiền thanh toán: {_money(inv['tong_tien'])} đ",
    ]) + "\n"


def generate_mk(out: Path, anchor: date, products: list[dict], orders: list[dict], seed: int = 2026) -> dict:
    rng = random.Random(seed + 101)
    prod_map = {p["sku"]: p for p in products}
    skus = [p["sku"] for p in products]

    # 1. Nhà cung cấp (8 NCC phủ hết 30 SKU)
    suppliers = []
    sup_skus: dict[str, list[str]] = {s[0]: [] for s in SUPPLIERS_DEF}
    for idx, sku in enumerate(skus):
        sup_code = SUPPLIERS_DEF[idx % len(SUPPLIERS_DEF)][0]
        sup_skus[sup_code].append(sku)
    for code, name, mst, term, lt in SUPPLIERS_DEF:
        suppliers.append({
            "ma_ncc": code, "ten_ncc": name, "mst": mst,
            "dieu_khoan_thanh_toan": term, "lead_time": lt,
            "sku_cung_cap": ";".join(sup_skus[code]), "dang_hop_tac": "true",
        })
    sup_by_sku = {sku: SUPPLIERS_DEF[idx % len(SUPPLIERS_DEF)] for idx, sku in enumerate(skus)}

    # 2. Mở rộng sản phẩm (tồn tối thiểu, điểm đặt hàng, NCC chính)
    avg28 = _avg_daily_28d(orders, anchor)
    products_mk = []
    rop_map: dict[str, int] = {}
    for p in products:
        sku = p["sku"]
        bq = avg28.get(sku, 0.5)
        lt = sup_by_sku[sku][4]
        safety = max(3, round(bq * 2))
        rop = math.ceil(bq * lt) + safety
        rop_map[sku] = rop
        products_mk.append({
            "sku": sku, "ten_san_pham": p["ten_san_pham"],
            "ton_toi_thieu": safety, "diem_dat_hang": rop,
            "ncc_chinh": sup_by_sku[sku][0],
            "ban_bq_28d": round(bq, 4),
        })

    # 3. 40 PO + Chi tiết PO + Phiếu nhập kho (gắn các ca test đặc biệt)
    # Bố trí trạng thái: 21 Đã nhận đủ, 4 Đóng, 4 Nhận một phần, 5 Đã duyệt, 3 Chờ duyệt (>=20tr), 2 Nháp, 1 Hủy = 40
    po_rows, po_items, receipt_rows = [], [], []
    post_cutover_ledger = []
    sup_idx_map = {s["ma_ncc"]: s for s in suppliers}

    # Các SKU sẽ có PO đang về ở cutover (SP001, SP002 đủ bù SL gợi ý=0; SP003 thiếu một ít)
    incoming_qty_by_sku: dict[str, int] = {}
    special_po_specs = {
        # po_num: (trang_thai, ncc, day_offset_from_anchor, due_offset, custom_items, note)
        31: ("Đã duyệt", "NCC001", -8, -2, [("SP001", 90)], "PO quá hạn giao #1 + đủ bù SP001"),
        32: ("Đã duyệt", "NCC002", -7, -1, [("SP002", 85)], "PO quá hạn giao #2 + đủ bù SP002"),
        33: ("Đã duyệt", "NCC003", -2, 3, [("SP003", 5)], "PO đang về ít — vẫn cần đặt thêm SP003"),
        34: ("Đã duyệt", "NCC004", -1, 4, [("SP012", 25), ("SP020", 20)], "PO chờ nhận bình thường"),
        35: ("Đã duyệt", "NCC005", 0, 5, [("SP021", 30)], "PO mới duyệt tại ngày cutover"),
        27: ("Nhận một phần", "NCC001", -9, -3, [("SP009", 30)], "PO giao thiếu & quá hạn (đã nhận 20/30)"),
        28: ("Nhận một phần", "NCC006", -5, 2, [("SP014", 40)], "PO nhận đợt 1 (20/40)"),
        29: ("Nhận một phần", "NCC007", -4, 3, [("SP015", 25)], "PO có hàng lỗi đợt 1 (nhận 15 đạt, 2 lỗi)"),
        30: ("Nhận một phần", "NCC008", -3, 4, [("SP016", 35)], "PO nhận đợt 1 (20/35)"),
        36: ("Chờ duyệt", "NCC002", -1, 5, [("SP010", 80), ("SP018", 60)], "PO >= 20tr chờ duyệt #1"),
        37: ("Chờ duyệt", "NCC004", 0, 6, [("SP004", 90), ("SP028", 50)], "PO >= 20tr chờ duyệt #2"),
        38: ("Chờ duyệt", "NCC006", 0, 7, [("SP006", 100)], "PO >= 20tr chờ duyệt #3"),
        39: ("Nháp", "NCC003", 0, 5, [("SP011", 15)], "PO nháp < 20tr"),
        40: ("Hủy", "NCC005", -12, -5, [("SP013", 10)], "PO đã hủy"),
    }

    rec_seq = 1
    tk_seq = 1
    po_lookup: dict[str, dict] = {}
    for idx in range(1, 41):
        spec = special_po_specs.get(idx)
        if spec:
            status, ncc_code, d_off, due_off, items_spec, note = spec
        else:
            status = "Đóng" if idx <= 4 else "Đã nhận đủ"
            ncc_code = SUPPLIERS_DEF[(idx - 1) % len(SUPPLIERS_DEF)][0]
            d_off = -45 + idx
            due_off = d_off + int(sup_idx_map[ncc_code]["lead_time"])
            pool = [s for s in sup_skus[ncc_code] if prod_map[s]["dang_kinh_doanh"] == "true"] or sup_skus[ncc_code]
            chosen = sorted(rng.sample(pool, min(len(pool), rng.randint(2, 3))))
            items_spec = [(s, rng.randint(15, 40)) for s in chosen]
            note = "Giao dư ở phiếu nhập" if idx == 25 else ("Nhận nhiều đợt" if idx == 26 else "")

        order_d = anchor + timedelta(days=d_off)
        due_d = anchor + timedelta(days=due_off)
        po_no = f"PO-{order_d:%Y%m}-{idx:03d}"
        total = sum(qty * int(prod_map[s]["gia_von"]) for s, qty in items_spec)
        # Đảm bảo PO Chờ duyệt luôn >= 20.000.000 đ
        if status == "Chờ duyệt" and total < 20_000_000:
            s0, q0 = items_spec[0]
            need_q = math.ceil((22_000_000 - total) / max(1, int(prod_map[s0]["gia_von"])))
            items_spec[0] = (s0, q0 + need_q)
            total = sum(qty * int(prod_map[s]["gia_von"]) for s, qty in items_spec)

        if status == "Chờ duyệt":
            apv_status = "Chờ duyệt"
            apv_code = f"APV-PO-{idx:03d}"
        elif status == "Nháp":
            apv_status = "Không cần duyệt" if total < 20_000_000 else "Chờ duyệt"
            apv_code = ""
        elif status == "Hủy":
            apv_status = "Từ chối" if total >= 20_000_000 else "Không cần duyệt"
            apv_code = ""
        else:
            apv_status = "Đã duyệt" if total >= 20_000_000 else "Không cần duyệt"
            apv_code = f"APV-PO-{idx:03d}" if total >= 20_000_000 else ""

        overdue = status in ("Đã duyệt", "Nhận một phần") and due_d < anchor
        po_obj = {
            "so_po": po_no, "ma_ncc": ncc_code, "ngay_dat": order_d.isoformat(),
            "ngay_giao_du_kien": due_d.isoformat(), "trang_thai": status,
            "tong_tien": total, "ma_phieu_duyet": apv_code,
            "trang_thai_duyet": apv_status, "qua_han_giao": "true" if overdue else "false",
            "ghi_chu": note,
        }
        po_rows.append(po_obj)
        po_lookup[po_no] = {"po": po_obj, "items": []}

        for s, q_ord in items_spec:
            unit_p = int(prod_map[s]["gia_von"])
            q_rec = 0
            # Sinh phiếu nhập cho Đã nhận đủ / Đóng / Nhận một phần
            if status in ("Đã nhận đủ", "Đóng"):
                if idx == 25:  # giao dư
                    q_rec = q_ord + 4
                    pnk_no = f"PNK-{order_d:%Y%m}-{rec_seq:03d}"
                    rec_seq += 1
                    receipt_rows.append({
                        "ma_dong_nhap": f"{pnk_no}|{s}", "so_phieu": pnk_no, "so_po": po_no,
                        "ngay_nhan": (order_d + timedelta(days=3)).isoformat(), "sku": s,
                        "so_luong_thuc_nhan": q_rec, "so_luong_loi": 0,
                        "nguoi_nhan": "Thủ kho A (giả lập)", "ghi_chu": "Giao dư 4 SP so với PO",
                    })
                elif idx == 26:  # nhận nhiều đợt (2 phiếu)
                    q1 = q_ord // 2
                    q2 = q_ord - q1
                    for part, q_part, off in (("A", q1, 2), ("B", q2, 4)):
                        pnk_no = f"PNK-{order_d:%Y%m}-{rec_seq:03d}{part}"
                        receipt_rows.append({
                            "ma_dong_nhap": f"{pnk_no}|{s}", "so_phieu": pnk_no, "so_po": po_no,
                            "ngay_nhan": (order_d + timedelta(days=off)).isoformat(), "sku": s,
                            "so_luong_thuc_nhan": q_part, "so_luong_loi": 0,
                            "nguoi_nhan": "Thủ kho A (giả lập)", "ghi_chu": f"Nhận đợt {part}",
                        })
                    rec_seq += 1
                    q_rec = q_ord
                else:
                    err_q = 2 if idx in (22, 23) and s == items_spec[0][0] else 0
                    q_rec = q_ord
                    pnk_no = f"PNK-{order_d:%Y%m}-{rec_seq:03d}"
                    rec_seq += 1
                    receipt_rows.append({
                        "ma_dong_nhap": f"{pnk_no}|{s}", "so_phieu": pnk_no, "so_po": po_no,
                        "ngay_nhan": (order_d + timedelta(days=3)).isoformat(), "sku": s,
                        "so_luong_thuc_nhan": q_rec, "so_luong_loi": err_q,
                        "nguoi_nhan": "Thủ kho A (giả lập)",
                        "ghi_chu": f"Có {err_q} SP lỗi trả NCC" if err_q else "",
                    })
            elif status == "Nhận một phần":
                q_rec = 20 if idx in (27, 28, 30) else 15
                err_q = 2 if idx == 29 else 0
                pnk_no = f"PNK-{order_d:%Y%m}-{rec_seq:03d}"
                rec_seq += 1
                recv_d = anchor + timedelta(days=1) if idx == 30 else (order_d + timedelta(days=3))
                receipt_rows.append({
                    "ma_dong_nhap": f"{pnk_no}|{s}", "so_phieu": pnk_no, "so_po": po_no,
                    "ngay_nhan": recv_d.isoformat(), "sku": s,
                    "so_luong_thuc_nhan": q_rec, "so_luong_loi": err_q,
                    "nguoi_nhan": "Thủ kho B (giả lập)",
                    "ghi_chu": "Giao thiếu đợt 1" if idx == 27 else ("Có hàng lỗi" if err_q else "Nhận đợt 1"),
                })
                if recv_d > anchor:
                    post_cutover_ledger.append({
                        "ma_giao_dich_kho": f"TK-{recv_d:%Y%m%d}-{tk_seq:04d}", "sku": s,
                        "loai_giao_dich": "Nhập mua", "so_luong": q_rec,
                        "don_gia_von": unit_p, "chung_tu_goc": pnk_no,
                        "thoi_diem": f"{recv_d.isoformat()} 09:30", "ghi_chu": f"Nhập từ {po_no}",
                    })
                    tk_seq += 1

            if status in ("Đã duyệt", "Nhận một phần"):
                incoming_qty_by_sku[s] = incoming_qty_by_sku.get(s, 0) + max(0, q_ord - q_rec)

            item_row = {
                "ma_dong_po": f"{po_no}|{s}", "so_po": po_no, "sku": s,
                "so_luong_dat": q_ord, "don_gia": unit_p, "so_luong_da_nhan": q_rec,
            }
            po_items.append(item_row)
            po_lookup[po_no]["items"].append(item_row)

    # 4. Tồn đầu kỳ sạch + File Excel cố ý bẩn (ton_dau_ky_ban.xlsx)
    # Cài đặt tồn đầu kỳ cho 30 SKU:
    # - SP001, SP002: <= ROP, nhưng incoming PO đủ lớn -> SL gợi ý = 0
    # - SP003, SP005, SP007: <= ROP và SL gợi ý > 0 (cảnh báo đặt hàng!)
    # - SP006: tồn = 0 (cài cho test bán vượt tồn / Chờ xuất bù & tồn = 0!)
    # - Các SKU còn lại: tồn > ROP
    clean_opening: dict[str, int] = {}
    for p in products:
        sku = p["sku"]
        rop = rop_map[sku]
        if sku in ("SP001", "SP002"):
            clean_opening[sku] = max(1, rop - 2)
        elif sku in ("SP003", "SP005", "SP007"):
            clean_opening[sku] = max(1, rop - 3)
        elif sku == "SP006":
            clean_opening[sku] = 0
        elif sku == "SP004":
            clean_opening[sku] = max(2, rop - 1) if p["dang_kinh_doanh"] == "true" else 10
        else:
            clean_opening[sku] = rop + rng.randint(15, 45)

    # Tạo danh sách dòng cho file Excel cố ý bẩn
    dirty_rows = []
    for idx, (sku, qty) in enumerate(clean_opening.items(), 1):
        if idx == 1:
            dirty_sku = sku.lower()            # viết thường: sp001
        elif idx == 2:
            dirty_sku = f"  {sku}  "          # khoảng trắng thừa
        elif idx == 3:
            dirty_sku = "Sp003 "               # lẫn hoa thường + dấu cách
        elif idx == 5:
            dirty_sku = f"{sku.lower()}  "
        else:
            dirty_sku = sku
        dirty_rows.append([dirty_sku, prod_map[sku]["ten_san_pham"], qty])

    # Chèn các dòng lỗi cố ý:
    dirty_rows.extend([
        ["SP001", prod_map["SP001"]["ten_san_pham"], 12],          # trùng SKU #1
        ["  sp005", prod_map["SP005"]["ten_san_pham"], 8],         # trùng SKU #2
        ["SP999", "Sản phẩm không tồn tại A", 25],                 # SKU không tồn tại #1
        ["KHONGCO01", "Sản phẩm không tồn tại B", 10],             # SKU không tồn tại #2
        ["SP009", prod_map["SP009"]["ten_san_pham"], -5],          # số lượng âm #1
        ["SP010", prod_map["SP010"]["ten_san_pham"], -12],         # số lượng âm #2
        ["SP011", prod_map["SP011"]["ten_san_pham"], None],        # để trống số lượng
        ["SP012", prod_map["SP012"]["ten_san_pham"], "muoi"],      # sai định dạng số lượng
    ])
    write_deterministic_xlsx(out / "seed" / "ton_dau_ky_ban.xlsx",
                             ["SKU", "Tên sản phẩm", "Số lượng tồn đầu kỳ"], dirty_rows)

    # 5. Đơn hàng test hậu cutover (mk_test_orders.csv) để kiểm thử xuất bán / vượt tồn / hoàn hàng
    post_d = anchor + timedelta(days=1)
    test_orders = [
        {"ma_don": "MX900001", "ngay_dat": post_d.isoformat(), "kenh": "Shopee", "sku": "SP015",
         "so_luong": 2, "don_gia": prod_map["SP015"]["gia_ban"], "trang_thai": "Hoàn tất",
         "ngay_hoan_tat": post_d.isoformat(), "ngay_huy": "", "ngay_hoan": "", "expected_kho": "Đã xuất"},
        {"ma_don": "MX900002", "ngay_dat": post_d.isoformat(), "kenh": "Website", "sku": "SP006",
         "so_luong": 3, "don_gia": prod_map["SP006"]["gia_ban"], "trang_thai": "Hoàn tất",
         "ngay_hoan_tat": post_d.isoformat(), "ngay_huy": "", "ngay_hoan": "", "expected_kho": "Chờ xuất bù"},
    ]
    _write_csv(out / "seed" / "mk_test_orders.csv", test_orders,
               ["ma_don", "ngay_dat", "kenh", "sku", "so_luong", "don_gia", "trang_thai",
                "ngay_hoan_tat", "ngay_huy", "ngay_hoan", "expected_kho"])

    # 6. 10 Hóa đơn NCC loại Mua hàng (PO) có dòng SKU + tình huống lệch cài sẵn (data/inbox_po/)
    inbox_po = out / "inbox_po"
    inbox_po.mkdir(parents=True, exist_ok=True)
    po_invs = []
    # Lấy các PO đã nhận đủ từ po_rows (idx 1..25)
    # INVPO_01..04: Khớp (INVPO_03 đúng +2.00%, INVPO_04 -1.50%)
    # INVPO_05: Lệch số lượng (PO 27 giao thiếu 20/30, HĐ tính 30)
    # INVPO_06: Lệch số lượng (PO 25 giao dư 20+4, HĐ tính 20)
    # INVPO_07: Lệch giá (+5%)
    # INVPO_08: Lệch giá (+8%)
    # INVPO_09: Không có PO
    # INVPO_10: Trùng khóa hóa đơn với INVPO_01
    po_nums_closed = [p["so_po"] for p in po_rows if p["trang_thai"] in ("Đã nhận đủ", "Đóng")]
    po25_no = po_rows[24]["so_po"]
    po27_no = po_rows[26]["so_po"]

    def make_inv_from_po(fname: str, inv_no: str, ky_hieu: str, po_no: str, case_kind: str,
                         qty_delta: int = 0, price_mult: float = 1.0, fake_po: str = "") -> dict:
        ref = po_lookup.get(po_no)
        ncc = sup_idx_map[ref["po"]["ma_ncc"]] if ref else suppliers[0]
        items_src = ref["items"] if ref else [{"sku": "SP008", "so_luong_dat": 10, "don_gia": prod_map["SP008"]["gia_von"]}]
        chi_tiet = []
        pre = 0
        for idx_i, it in enumerate(items_src):
            q = int(it["so_luong_dat"]) + (qty_delta if idx_i == 0 else 0)
            p = round(int(it["don_gia"]) * (price_mult if idx_i == 0 else 1.0))
            chi_tiet.append({
                "sku": it["sku"], "ten_san_pham": prod_map[it["sku"]]["ten_san_pham"],
                "so_luong": q, "don_gia": p,
            })
            pre += q * p
        tax = round(pre * 0.10)
        inv = {
            "file": fname, "so_hoa_don": inv_no, "ky_hieu": ky_hieu,
            "ngay_hoa_don": (anchor - timedelta(days=2)).isoformat(),
            "nha_cung_cap": ncc["ten_ncc"], "mst_nguoi_ban": ncc["mst"],
            "po_so": fake_po or po_no, "tien_truoc_thue": pre, "thue_suat": "10%",
            "tien_thue": tax, "tong_tien": pre + tax,
            "chi_tiet_hang": chi_tiet, "expected_3way": case_kind,
        }
        return inv

    po_invs.append(make_inv_from_po("INVPO_01.txt", "0080001", "1C26MK", po_nums_closed[0], "Khớp"))
    po_invs.append(make_inv_from_po("INVPO_02.txt", "0080002", "1C26MK", po_nums_closed[1], "Khớp"))
    po_invs.append(make_inv_from_po("INVPO_03.txt", "0080003", "1C26MK", po_nums_closed[2], "Khớp", price_mult=1.02))
    po_invs.append(make_inv_from_po("INVPO_04.txt", "0080004", "1C26MK", po_nums_closed[3], "Khớp", price_mult=0.985))
    po_invs.append(make_inv_from_po("INVPO_05.txt", "0080005", "1C26MK", po27_no, "Lệch số lượng", qty_delta=0))  # PO 27 đặt 30 nhưng mới nhập 20
    po_invs.append(make_inv_from_po("INVPO_06.txt", "0080006", "1C26MK", po25_no, "Lệch số lượng", qty_delta=0))  # PO 25 đặt N nhưng nhập N+4
    po_invs.append(make_inv_from_po("INVPO_07.txt", "0080007", "1C26MK", po_nums_closed[4], "Lệch giá", price_mult=1.05))
    po_invs.append(make_inv_from_po("INVPO_08.txt", "0080008", "1C26MK", po_nums_closed[5], "Lệch giá", price_mult=1.08))
    po_invs.append(make_inv_from_po("INVPO_09.txt", "0080009", "1C26MK", po_nums_closed[6], "Không có PO", fake_po="PO-999999-999"))
    # INVPO_10: trùng khóa với INVPO_01
    dup = dict(po_invs[0], file="INVPO_10.txt", expected_3way="Trùng")
    po_invs.append(dup)

    for inv in po_invs:
        (inbox_po / inv["file"]).write_text(_render_po_invoice(inv), encoding="utf-8", newline="\n")

    _write_csv(out / "labels" / "po_invoices_labels.csv", [{
        "file": inv["file"], "so_hoa_don": inv["so_hoa_don"], "ky_hieu": inv["ky_hieu"],
        "ngay_hoa_don": inv["ngay_hoa_don"], "nha_cung_cap": inv["nha_cung_cap"],
        "mst_nguoi_ban": inv["mst_nguoi_ban"], "po_so": inv["po_so"],
        "tien_truoc_thue": inv["tien_truoc_thue"], "thue_suat": inv["thue_suat"],
        "tien_thue": inv["tien_thue"], "tong_tien": inv["tong_tien"],
        "chi_tiet_json": json.dumps([{"sku": x["sku"], "so_luong": x["so_luong"], "don_gia": x["don_gia"]}
                                     for x in inv["chi_tiet_hang"]], ensure_ascii=False),
        "expected_3way": inv["expected_3way"],
    } for inv in po_invs], [
        "file", "so_hoa_don", "ky_hieu", "ngay_hoa_don", "nha_cung_cap", "mst_nguoi_ban", "po_so",
        "tien_truoc_thue", "thue_suat", "tien_thue", "tong_tien", "chi_tiet_json", "expected_3way"
    ])

    # Ghi CSV seed cho Phân hệ Mua hàng - Kho
    seed_dir = out / "seed"
    _write_csv(seed_dir / "suppliers.csv", suppliers,
               ["ma_ncc", "ten_ncc", "mst", "dieu_khoan_thanh_toan", "lead_time", "sku_cung_cap", "dang_hop_tac"])
    _write_csv(seed_dir / "products_mk.csv", products_mk,
               ["sku", "ten_san_pham", "ton_toi_thieu", "diem_dat_hang", "ncc_chinh", "ban_bq_28d"])
    _write_csv(seed_dir / "purchase_orders.csv", po_rows,
               ["so_po", "ma_ncc", "ngay_dat", "ngay_giao_du_kien", "trang_thai", "tong_tien",
                "ma_phieu_duyet", "trang_thai_duyet", "qua_han_giao", "ghi_chu"])
    _write_csv(seed_dir / "purchase_order_items.csv", po_items,
               ["ma_dong_po", "so_po", "sku", "so_luong_dat", "don_gia", "so_luong_da_nhan"])
    _write_csv(seed_dir / "goods_receipts.csv", receipt_rows,
               ["ma_dong_nhap", "so_phieu", "so_po", "ngay_nhan", "sku",
                "so_luong_thuc_nhan", "so_luong_loi", "nguoi_nhan", "ghi_chu"])
    _write_csv(seed_dir / "stock_ledger_post.csv", post_cutover_ledger,
               ["ma_giao_dich_kho", "sku", "loai_giao_dich", "so_luong", "don_gia_von",
                "chung_tu_goc", "thoi_diem", "ghi_chu"])

    # Expected summary cho Giai đoạn 2 & 3
    low_stock_skus = [pm["sku"] for pm in products_mk if clean_opening[pm["sku"]] <= pm["diem_dat_hang"]
                      and prod_map[pm["sku"]]["dang_kinh_doanh"] == "true"]
    expected_post_stock = dict(clean_opening)
    for r in post_cutover_ledger:
        expected_post_stock[r["sku"]] = expected_post_stock.get(r["sku"], 0) + int(r["so_luong"])
    for o in test_orders:
        if o["expected_kho"] == "Đã xuất":
            expected_post_stock[o["sku"]] = expected_post_stock.get(o["sku"], 0) - int(o["so_luong"])

    mk_expected = {
        "cutover_date": anchor.isoformat(),
        "opening_excel": {
            "total_raw_rows": len(dirty_rows),
            "valid_rows": len(clean_opening),
            "rejected_rows": len(dirty_rows) - len(clean_opening),
            "clean_total_qty": sum(clean_opening.values()),
            "raw_numeric_total_qty": sum(r[2] for r in dirty_rows if isinstance(r[2], (int, float))),
            "expected_reject_reasons": {
                "duplicate": 2, "unknown_sku": 2, "negative_qty": 2, "invalid_or_empty_qty": 2
            },
        },
        "receipts_pre_cutover": sum(1 for r in receipt_rows if r["ngay_nhan"] <= anchor.isoformat()),
        "receipts_post_cutover": sum(1 for r in receipt_rows if r["ngay_nhan"] > anchor.isoformat()),
        "expected_post_cutover_stock": expected_post_stock,
        "low_stock_skus": sorted(low_stock_skus),
        "incoming_qty_by_sku": incoming_qty_by_sku,
        "overdue_pos": sorted(p["so_po"] for p in po_rows if p["qua_han_giao"] == "true"),
        "approval_required_pos": sorted(p["so_po"] for p in po_rows if p["trang_thai"] == "Chờ duyệt"),
        "three_way_cases": {inv["file"]: inv["expected_3way"] for inv in po_invs},
        "oversell_order": "MX900002",
    }
    _write_json(out / "expected" / "mk_expected.json", mk_expected)
    return {
        "suppliers": len(suppliers), "pos": len(po_rows), "po_items": len(po_items),
        "receipts": len(receipt_rows), "po_invoices": len(po_invs),
        "opening_clean": len(clean_opening), "opening_dirty_rows": len(dirty_rows),
    }
