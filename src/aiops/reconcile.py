"""Đối soát ngân hàng (docs/04 mục 5–6, BR-02, BR-04) và công nợ phải trả.

Phần đầu là hàm thuần (test được bằng pytest). Phần cuối `run_reconcile` đọc/ghi Lark Base, chỉ ghi bản ghi thay đổi.
Quy tắc khớp là quy tắc xác định (độ tin cậy 1,0); trường hợp không chắc → "Lệch"/"Không tìm thấy"/"Cần kiểm tra",
không bao giờ tự xác nhận khớp khi chưa chắc (BR-02).
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from .kpi import to_date

ORDER_CODE_RE = re.compile(r"(?<![0-9A-Z])(?:MX\s*)?((?:\d\s*){5}\d)(?![0-9])")
SETTLE_RE = re.compile(r"DOI SOAT SAN (.+?) KY (\d{2}/\d{2}/\d{4})-(\d{2}/\d{2}/\d{4})")
MST_RE = re.compile(r"(?<!\d)(\d{10}(?:-\d{3})?)(?![\d-])")
INV_NO_RE = re.compile(r"(?:HD|HOA DON)\s*(?:SO\s*)?(\d{5,8})")
SETTLE_CHANNELS = {"SHOPEE": "Shopee", "TIKTOK SHOP": "TikTok Shop", "LAZADA": "Lazada"}
PAYABLE_STATUSES = ("Đã duyệt", "Không cần duyệt")


def strip_accents(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize_content(s: str) -> str:
    """Bỏ dấu, viết hoa, thay ký tự đặc biệt bằng khoảng trắng (docs/04 mục 5)."""
    s = strip_accents(s or "").upper()
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", s).split())


def find_order_codes(content: str, known: set[str]) -> list[str]:
    """Tìm mã đơn MX\\d{6} (chấp nhận thiếu tiền tố, có khoảng trắng giữa các số); chỉ giữ mã tồn tại."""
    norm = normalize_content(content)
    found = []
    for m in ORDER_CODE_RE.finditer(norm):
        code = "MX" + re.sub(r"\s", "", m.group(1))
        if code in known and code not in found:
            found.append(code)
    return found


@dataclass
class Match:
    status: str  # Khớp | Lệch | Không tìm thấy | Cần kiểm tra
    orders: list[str] = field(default_factory=list)
    invoices: list[str] = field(default_factory=list)
    note: str = ""


def parse_settlement(content: str):
    m = SETTLE_RE.search(strip_accents(content or "").upper())
    if not m:
        return None
    kenh = SETTLE_CHANNELS.get(m.group(1).strip())
    d1, d2 = (date(int(x[6:]), int(x[3:5]), int(x[:2])) for x in (m.group(2), m.group(3)))
    return kenh, d1, d2


def match_thu(tx: dict, order_revenue: dict[str, int], channel_net: dict[tuple[str, str], int]) -> Match:
    """tx: so_tien, noi_dung_chuyen_khoan. order_revenue: {mã đơn: doanh thu}. channel_net: {(ngày ISO, kênh): DT thuần}."""
    amount = int(tx["so_tien"])
    st = parse_settlement(tx.get("noi_dung_chuyen_khoan", ""))
    if st:
        kenh, d1, d2 = st
        if not kenh:
            return Match("Cần kiểm tra", note="Đối soát sàn: không nhận ra kênh")
        exp = sum(channel_net.get(((d1 + timedelta(days=i)).isoformat(), kenh), 0) for i in range((d2 - d1).days + 1))
        if exp == amount:
            return Match("Khớp", note=f"Tiền sàn {kenh} kỳ {d1:%d/%m}–{d2:%d/%m} = DT thuần hệ thống")
        return Match("Lệch", note=f"Tiền sàn {kenh}: nhận {amount:,} ≠ DT thuần hệ thống {exp:,}".replace(",", "."))
    codes = find_order_codes(tx.get("noi_dung_chuyen_khoan", ""), set(order_revenue))
    if not codes:
        return Match("Không tìm thấy", note="Không tìm thấy mã đơn hợp lệ trong nội dung CK")
    total = sum(order_revenue[c] for c in codes)
    if total == amount:
        return Match("Khớp", orders=codes, note=f"Khớp {len(codes)} đơn" + (" (gộp)" if len(codes) > 1 else ""))
    return Match("Lệch", orders=codes,
                 note=f"Tiền CK {amount:,} ≠ tổng đơn {total:,} (lệch {amount - total:+,})".replace(",", "."))


def match_chi_all(txs: list[dict], invoices: list[dict]) -> dict[str, Match]:
    """txs: ma_giao_dich, ngay, so_tien, noi_dung_chuyen_khoan, doi_tac. invoices: key, so_hoa_don, mst, nha_cung_cap,
    tong_tien, trang_thai_duyet. Xử lý theo thứ tự ngày để cộng dồn trả nhiều lần."""
    paid: dict[str, int] = defaultdict(int)
    out: dict[str, Match] = {}
    for tx in sorted(txs, key=lambda t: (str(t["ngay"]), t["ma_giao_dich"])):
        amount = int(tx["so_tien"])
        raw = tx.get("noi_dung_chuyen_khoan", "") or ""
        norm = normalize_content(raw)
        msts = set(MST_RE.findall(raw))
        partner = " ".join((tx.get("doi_tac") or "").split()).casefold()
        cands = [i for i in invoices if (i.get("mst") and i["mst"] in msts)
                 or (partner and " ".join((i.get("nha_cung_cap") or "").split()).casefold() == partner)]
        nums = set(INV_NO_RE.findall(norm))
        if nums:
            by_no = [i for i in cands if i.get("so_hoa_don") in nums]
            cands = by_no or cands
        if not cands:
            out[tx["ma_giao_dich"]] = Match("Không tìm thấy", note="Không tìm thấy hóa đơn theo MST/NCC")
            continue
        payable = [i for i in cands if i.get("trang_thai_duyet") in PAYABLE_STATUSES]
        if not payable:
            out[tx["ma_giao_dich"]] = Match("Cần kiểm tra", invoices=[cands[0]["key"]],
                                            note="Hóa đơn chưa được duyệt/không cần duyệt — không tự xác nhận")
            continue
        exact = [i for i in payable if i["tong_tien"] - paid[i["key"]] == amount]
        if len(exact) == 1 or (exact and nums):
            inv = exact[0]
            first = paid[inv["key"]] == 0
            paid[inv["key"]] += amount
            out[tx["ma_giao_dich"]] = Match("Khớp", invoices=[inv["key"]],
                                            note="Trả đủ" if first else "Trả nốt (đã trả đủ sau nhiều lần)")
            continue
        partial = [i for i in payable if 0 < amount < i["tong_tien"] - paid[i["key"]]]
        if nums and len(partial) == 1:
            inv = partial[0]
            paid[inv["key"]] += amount
            out[tx["ma_giao_dich"]] = Match("Khớp", invoices=[inv["key"]],
                                            note=f"Trả một phần, còn {inv['tong_tien'] - paid[inv['key']]:,}"
                                            .replace(",", "."))
            continue
        out[tx["ma_giao_dich"]] = Match("Lệch", invoices=[payable[0]["key"]],
                                        note="Số tiền không khớp số còn phải trả của hóa đơn")
    return out


def compute_payables(invoices: list[dict], chi_matches: dict[str, Match], txs: list[dict], today: date,
                     term_days: int = 30) -> dict[str, dict]:
    """{khóa HĐ: {tong_tien, da_tra, han, qua_han}} cho HĐ đã duyệt/không cần duyệt còn nợ > 0 (docs/04 mục 6)."""
    amount = {t["ma_giao_dich"]: int(t["so_tien"]) for t in txs}
    paid: dict[str, int] = defaultdict(int)
    for gd, m in chi_matches.items():
        if m.status == "Khớp":
            for k in m.invoices:
                paid[k] += amount.get(gd, 0)
    out = {}
    for inv in invoices:
        if inv.get("loai_hoa_don") == "Mua hàng (PO)":
            # Q-MK-01 / BR-MK-08: Hóa đơn Mua hàng (PO) chỉ vào công nợ khi Khớp 3 bên hoặc đã duyệt ngoại lệ
            if inv.get("ket_qua_3_ben") != "Khớp" and inv.get("trang_thai_duyet") != "Đã duyệt":
                continue
        elif inv.get("trang_thai_duyet") not in PAYABLE_STATUSES:
            continue
        if inv.get("tong_tien") is None:
            continue
        remain = inv["tong_tien"] - paid[inv["key"]]
        if remain > 0 and inv.get("ngay"):
            han = to_date(inv["ngay"]) + timedelta(days=term_days)
            out[inv["key"]] = {"tong_tien": inv["tong_tien"], "da_tra": paid[inv["key"]], "han": han,
                               "qua_han": max(0, (today - han).days), "nha_cung_cap": inv.get("nha_cung_cap")}
    return out


# ------------------------------------------------------------------ Base adapter
def _sel(v):
    return (v or [None])[0] if isinstance(v, list) else v


def _link_ids(v):
    return [x.get("id") if isinstance(x, dict) else x for x in (v or [])]


def run_reconcile(repo, today: date | None = None, term_days: int = 30, log=print) -> dict:
    """Đối soát toàn bộ giao dịch, cập nhật Base (chỉ phần thay đổi) và bảng công nợ. Trả thống kê."""
    from .kpi import compute_kpis, order_revenue
    from .reports import load_base_orders  # tránh import vòng
    today = today or date.today()
    orders, campaigns, spend = load_base_orders(repo)
    rev = {o["ma_don"]: order_revenue(o) for o in orders}
    order_rid = {o["ma_don"]: o["record_id"] for o in orders}
    days = sorted({to_date(o["ngay_hoan_tat"]) for o in orders if o.get("ngay_hoan_tat")}
                  | {to_date(o["ngay_hoan"]) for o in orders if o.get("ngay_hoan")})
    net = {k: v["doanh_thu_thuan"] for k, v in compute_kpis(orders, campaigns, spend, [], days).items()
           if "doanh_thu_thuan" in v}
    inv_recs = repo.list_records("hoa_don", fields=["Khóa hóa đơn", "Số hóa đơn", "MST người bán", "Nhà cung cấp",
                                                    "Tổng tiền", "Trạng thái duyệt", "Ngày hóa đơn",
                                                    "Loại hóa đơn", "Kết quả đối chiếu 3 bên"])
    invoices = [{"key": r["Khóa hóa đơn"], "so_hoa_don": r.get("Số hóa đơn"), "mst": r.get("MST người bán"),
                 "nha_cung_cap": r.get("Nhà cung cấp"), "tong_tien": r.get("Tổng tiền"),
                 "trang_thai_duyet": _sel(r.get("Trạng thái duyệt")), "ngay": r.get("Ngày hóa đơn"),
                 "loai_hoa_don": _sel(r.get("Loại hóa đơn")),
                 "ket_qua_3_ben": _sel(r.get("Kết quả đối chiếu 3 bên")),
                 "record_id": r["record_id"]} for r in inv_recs]
    inv_rid = {i["key"]: i["record_id"] for i in invoices}
    tx_recs = repo.list_records("giao_dich_ngan_hang")
    txs = [{"ma_giao_dich": r["Mã giao dịch"], "ngay": r.get("Ngày"), "loai": _sel(r.get("Loại")),
            "so_tien": r.get("Số tiền") or 0, "noi_dung_chuyen_khoan": r.get("Nội dung chuyển khoản") or "",
            "doi_tac": r.get("Đối tác") or "", "rec": r} for r in tx_recs]
    chi = [t for t in txs if t["loai"] == "Chi"]
    chi_m = match_chi_all(chi, invoices)
    updates, paid_orders, stats = {}, set(), defaultdict(int)
    for t in txs:
        m = match_thu(t, rev, net) if t["loai"] == "Thu" else chi_m[t["ma_giao_dich"]]
        stats[f"{t['loai']}:{m.status}"] += 1
        if t["loai"] == "Thu" and m.status == "Khớp":
            paid_orders.update(m.orders)
        want = {"Trạng thái đối soát": [m.status], "Ghi chú đối soát": m.note,
                "Đơn khớp": [{"id": order_rid[c]} for c in m.orders if c in order_rid],
                "Hóa đơn khớp": [{"id": inv_rid[k]} for k in m.invoices if k in inv_rid]}
        r = t["rec"]
        cur = {"Trạng thái đối soát": [_sel(r.get("Trạng thái đối soát"))], "Ghi chú đối soát": r.get("Ghi chú đối soát") or "",
               "Đơn khớp": [{"id": x} for x in _link_ids(r.get("Đơn khớp"))],
               "Hóa đơn khớp": [{"id": x} for x in _link_ids(r.get("Hóa đơn khớp"))]}
        diff = {k: v for k, v in want.items() if (sorted(map(str, v)) if isinstance(v, list) else v)
                != (sorted(map(str, cur[k])) if isinstance(cur[k], list) else cur[k])}
        if diff:
            updates[r["record_id"]] = diff
    if updates:
        repo.update("giao_dich_ngan_hang", updates)
    # Đơn đã thu tiền
    paid_upd = {o["record_id"]: {"Đã thu tiền": o["ma_don"] in paid_orders} for o in orders
                if bool(o.get("da_thu_tien")) != (o["ma_don"] in paid_orders)}
    if paid_upd:
        repo.update("don_hang", paid_upd)
    # Công nợ phải trả
    pay = compute_payables(invoices, chi_m, chi, today, term_days)
    cur_cn = {r.get("Mã công nợ"): r for r in repo.list_records("cong_no_phai_tra")}
    create, upd, delete = [], {}, []
    for key, p in pay.items():
        row = {"Mã công nợ": key, "Hóa đơn": [{"id": inv_rid[key]}], "Nhà cung cấp": p["nha_cung_cap"],
               "Tổng tiền": p["tong_tien"], "Đã trả": p["da_tra"], "Hạn thanh toán": f"{p['han']} 00:00",
               "Số ngày quá hạn": p["qua_han"]}
        if key not in cur_cn:
            create.append({k: v for k, v in row.items() if v is not None})
        else:
            c = cur_cn[key]
            if (c.get("Đã trả"), c.get("Số ngày quá hạn"), c.get("Tổng tiền")) != (p["da_tra"], p["qua_han"], p["tong_tien"]):
                upd[c["record_id"]] = {"Đã trả": p["da_tra"], "Số ngày quá hạn": p["qua_han"], "Tổng tiền": p["tong_tien"]}
    delete = [r["record_id"] for k, r in cur_cn.items() if k not in pay]
    if create:
        repo.create("cong_no_phai_tra", create)
    if upd:
        repo.update("cong_no_phai_tra", upd)
    if delete:
        repo.delete("cong_no_phai_tra", delete)
    stats.update({"gd_cap_nhat": len(updates), "don_cap_nhat": len(paid_upd), "cong_no": len(pay),
                  "cong_no_qua_han": sum(1 for p in pay.values() if p["qua_han"] > 0)})
    log(f"  Đối soát: {dict(stats)}")
    return dict(stats)
