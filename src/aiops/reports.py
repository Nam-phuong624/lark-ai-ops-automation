"""KPI ngày – kênh từ dữ liệu Base (docs/04 mục 4), đối chiếu file kế toán / sàn (BR-05), ghi bảng bao_cao_ngay."""
from __future__ import annotations

import csv
from datetime import date, timedelta

from .config import ROOT
from .kpi import ALL_CHANNELS, CHANNELS, compute_kpis, to_date

EXPORTS = ROOT / "data" / "exports"
SAN_FILES = {"Shopee": "san_shopee.csv", "TikTok Shop": "san_tiktok_shop.csv", "Lazada": "san_lazada.csv"}


def _sel(v):
    return (v or [None])[0] if isinstance(v, list) else v


def _ids(v):
    return [x.get("id") if isinstance(x, dict) else x for x in (v or [])]


def _d(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        from datetime import datetime, timezone
        return (datetime.fromtimestamp(v / 1000, tz=timezone(timedelta(hours=7)))).date().isoformat()
    return str(v)[:10]


def load_base_orders(repo):
    """Đọc đơn hàng, chiến dịch, chi phí QC từ Base → dict theo khóa của kpi.py."""
    sku_of = {r["record_id"]: r["SKU"] for r in repo.list_records("san_pham", fields=["SKU"])}
    camp_recs = repo.list_records("chien_dich_qc")
    code_of = {r["record_id"]: r["Mã chiến dịch"] for r in camp_recs}
    campaigns = [{"ma_chien_dich": r["Mã chiến dịch"], "kenh": _sel(r.get("Kênh")),
                  "skus": [sku_of.get(i) for i in _ids(r.get("SKU"))], "ngay_bat_dau": _d(r.get("Ngày bắt đầu")),
                  "ngay_ket_thuc": _d(r.get("Ngày kết thúc"))} for r in camp_recs]
    spend = [{"ngay": _d(r.get("Ngày")), "ma_chien_dich": code_of.get((_ids(r.get("Chiến dịch")) or [None])[0]),
              "chi_phi": r.get("Chi phí") or 0}
             for r in repo.list_records("chi_phi_qc", fields=["Ngày", "Chiến dịch", "Chi phí"])]
    orders = []
    for r in repo.list_records("don_hang"):
        camp = code_of.get((_ids(r.get("Mã chiến dịch")) or [None])[0])
        orders.append({"record_id": r["record_id"], "ma_don": r["Mã đơn"], "ngay_dat": _d(r.get("Ngày đặt")),
                       "kenh": _sel(r.get("Kênh")), "sku": sku_of.get((_ids(r.get("SKU")) or [None])[0]),
                       "so_luong": r.get("Số lượng") or 0, "don_gia": r.get("Đơn giá") or 0,
                       "trang_thai": _sel(r.get("Trạng thái")), "ngay_hoan_tat": _d(r.get("Ngày hoàn tất")),
                       "ngay_huy": _d(r.get("Ngày hủy")), "ngay_hoan": _d(r.get("Ngày hoàn")),
                       "cach_gan": _sel(r.get("Cách gán chiến dịch")), "ma_chien_dich_gan": camp,
                       "da_thu_tien": bool(r.get("Đã thu tiền")), "la_du_lieu_thu": bool(r.get("Là dữ liệu thử")),
                       "trang_thai_kho": _sel(r.get("Trạng thái kho"))})
    return orders, campaigns, spend


def load_base_bank(repo):
    return [{"ngay": _d(r.get("Ngày")), "loai": _sel(r.get("Loại")), "so_tien": r.get("Số tiền") or 0}
            for r in repo.list_records("giao_dich_ngan_hang", fields=["Ngày", "Loại", "Số tiền"])]


def load_exports():
    acc = {}
    with (EXPORTS / "ke_toan_doanh_thu.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            acc[(r["ngay"], r["kenh"])] = int(r["doanh_thu_thuan"])
    san = {}
    for k, fn in SAN_FILES.items():
        with (EXPORTS / fn).open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                san[(r["ngay"], k)] = (int(r["so_don"]), int(r["doanh_thu"]))
    return acc, san


def money(n) -> str:
    return f"{int(n):,}".replace(",", ".") + " đ"


def compare(kpis: dict, acc: dict, san: dict) -> dict[tuple[str, str], dict]:
    """Chênh lệch = hệ thống − nguồn đối chiếu. Chỉ so các (ngày, kênh) có trong file đối chiếu."""
    out = {}
    for (d, k), v in kpis.items():
        if k == ALL_CHANNELS:
            continue
        r = {"acc_diff": None, "san_don": None, "san_dt": None, "result": None}
        if (d, k) in acc:
            r["acc_diff"] = v["doanh_thu_thuan"] - acc[(d, k)]
        if (d, k) in san:
            r["san_don"] = v["so_don"] - san[(d, k)][0]
            r["san_dt"] = v["doanh_thu"] - san[(d, k)][1]
        if r["acc_diff"] is not None or r["san_don"] is not None:
            lech = bool(r["acc_diff"]) or bool(r["san_don"]) or bool(r["san_dt"])
            r["result"] = "Lệch" if lech else "Khớp"
        out[(d, k)] = r
    return out


def san_text(r: dict) -> str:
    if not (r.get("san_don") or r.get("san_dt")):
        return ""
    return f"Số đơn: {r['san_don']:+d}; Doanh thu: {'+' if r['san_dt'] >= 0 else '-'}{money(abs(r['san_dt']))}"


def report_days(orders, bank, start: date, anchor: date) -> list[date]:
    last = anchor
    for o in orders:
        for f in ("ngay_dat", "ngay_hoan_tat", "ngay_huy", "ngay_hoan"):
            if o.get(f):
                last = max(last, to_date(o[f]))
    for t in bank:
        if t.get("ngay"):
            last = max(last, to_date(t["ngay"]))
    return [start + timedelta(days=i) for i in range((last - start).days + 1)]


def build_rows(kpis: dict, cmp: dict) -> dict[str, dict]:
    rows = {}
    for (d, k), v in kpis.items():
        row = {"Khóa": f"{d}|{k}", "Ngày": f"{d} 00:00", "Kênh": [k]}
        if k == ALL_CHANNELS:
            row.update({"Tiền vào": v["tien_vao"], "Tiền ra": v["tien_ra"], "Dòng tiền ròng": v["dong_tien_rong"]})
        else:
            c = cmp.get((d, k), {})
            row.update({"Doanh thu": v["doanh_thu"], "Doanh thu hoàn": v["doanh_thu_hoan"],
                        "Doanh thu thuần": v["doanh_thu_thuan"], "Số đơn": v["so_don"], "Số đơn hủy": v["so_don_huy"],
                        "Số đơn hoàn": v["so_don_hoan"], "Tỷ lệ hủy hoàn": v["ty_le_huy_hoan"],
                        "Chi phí QC": v["chi_phi_qc"], "ROAS": v["roas"], "Chi phí mỗi đơn": v["chi_phi_moi_don"],
                        "Chênh lệch kế toán": c.get("acc_diff"), "Chênh lệch sàn": san_text(c),
                        "Kết quả đối chiếu": [c["result"]] if c.get("result") else None})
        rows[row["Khóa"]] = row
    return rows


def _same(a, b) -> bool:
    if isinstance(a, list) or isinstance(b, list):
        return [x for x in (a or []) if x] == [x for x in (b or []) if x]
    if a in (None, "") and b in (None, ""):
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-6
    if isinstance(b, str) and isinstance(a, str) and a[:10] == b[:10] and len(a) >= 10:
        return a == b or a.startswith(b[:10])
    return a == b


def anchor_and_start() -> tuple[date, date]:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from gen_data import N_DAYS  # noqa: WPS433
    anchor = date.fromisoformat((ROOT / "data" / "seed" / "_anchor_date.txt").read_text(encoding="utf-8").strip())
    return anchor, anchor - timedelta(days=N_DAYS - 1)


def run_reports(repo, log=print) -> dict:
    anchor, start = anchor_and_start()
    orders, campaigns, spend = load_base_orders(repo)
    bank = load_base_bank(repo)
    days = report_days(orders, bank, start, anchor)
    kpis = compute_kpis(orders, campaigns, spend, bank, days)
    acc, san = load_exports()
    cmp = compare(kpis, acc, san)
    rows = build_rows(kpis, cmp)
    cur = {r.get("Khóa"): r for r in repo.list_records("bao_cao_ngay")}
    create, upd = [], {}
    for key, row in rows.items():
        if key not in cur:
            create.append({k: v for k, v in row.items() if v not in (None, "")})
        else:
            c = cur[key]
            diff = {k: v for k, v in row.items() if k not in ("Khóa",) and not _same(c.get(k), v)}
            if "Ngày" in diff and str(c.get("Ngày", ""))[:10] == row["Ngày"][:10]:
                diff.pop("Ngày")
            if diff:
                upd[c["record_id"]] = {k: (v if v != "" else None) for k, v in diff.items()}
    if create:
        repo.create("bao_cao_ngay", create)
    if upd:
        repo.update("bao_cao_ngay", upd)
    lech = sorted(k for k, v in cmp.items() if v["result"] == "Lệch")
    log(f"  Báo cáo: {len(rows)} dòng ({len(days)} ngày), tạo {len(create)}, cập nhật {len(upd)}, lệch {len(lech)}")
    return {"rows": len(rows), "created": len(create), "updated": len(upd), "lech": lech, "cmp": cmp, "kpis": kpis}


def day_summary(repo, day: str) -> dict:
    """Tóm tắt một ngày cho thẻ báo cáo bot: đọc bao_cao_ngay (mặc định hôm qua do bot quyết định)."""
    import json
    f = json.dumps({"logic": "and", "conditions": [["Khóa", "intersects", day]]}, ensure_ascii=False)
    rows = repo.list_records("bao_cao_ngay", filter_json=f)
    by = {_sel(r.get("Kênh")): r for r in rows if str(r.get("Khóa", "")).startswith(day)}
    return {"day": day, "channels": {k: by[k] for k in CHANNELS if k in by}, "all": by.get(ALL_CHANNELS),
            "lech": [k for k in CHANNELS if k in by and _sel(by[k].get("Kết quả đối chiếu")) == "Lệch"]}
