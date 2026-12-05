"""KPI ngày – kênh và quy tắc gán chiến dịch (docs/04 mục 3–4). Hàm thuần, không I/O.

Quy ước dữ liệu vào (dict, khóa tiếng Việt không dấu như file CSV trong data/seed):
- order: ma_don, ngay_dat, kenh, sku, so_luong, don_gia, ma_chien_dich (mã nguồn, có thể trống/không hợp lệ),
  trang_thai, ngay_hoan_tat, ngay_huy, ngay_hoan
- campaign: ma_chien_dich, kenh, skus (list hoặc chuỗi "SP001;SP002"), ngay_bat_dau, ngay_ket_thuc
- ad_spend: ngay, ma_chien_dich, chi_phi
- bank: ngay, loai ("Thu"/"Chi"), so_tien
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

CHANNELS = ("Shopee", "TikTok Shop", "Lazada", "Website")
ALL_CHANNELS = "Tất cả"
DONE_STATUSES = ("Hoàn tất", "Hoàn hàng")  # đơn đã từng hoàn tất (đơn hoàn vẫn ghi nhận doanh thu ngày hoàn tất, BR-03)


def to_date(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def order_revenue(o: dict) -> int:
    return int(o["so_luong"]) * int(o["don_gia"])


def campaign_skus(c: dict) -> list[str]:
    s = c.get("skus", [])
    return [x for x in s.split(";") if x] if isinstance(s, str) else list(s)


def campaign_active(c: dict, day: date) -> bool:
    start, end = to_date(c.get("ngay_bat_dau")), to_date(c.get("ngay_ket_thuc"))
    return (start is None or start <= day) and (end is None or day <= end)


def attribute_order(order: dict, campaigns: Iterable[dict]) -> tuple[str, str | None, str | None]:
    """Trả (cách gán, mã chiến dịch | None, cảnh báo | None) theo docs/04 mục 3."""
    campaigns = list(campaigns)
    code = (order.get("ma_chien_dich") or "").strip()
    warning = None
    if code:
        c = next((c for c in campaigns if c["ma_chien_dich"] == code), None)
        if c is not None and c["kenh"] == order["kenh"]:
            return "Theo mã", code, None
        warning = f"Mã chiến dịch không hợp lệ: {code}"
    day = to_date(order["ngay_dat"])
    cands = [c for c in campaigns
             if c["kenh"] == order["kenh"] and order["sku"] in campaign_skus(c) and campaign_active(c, day)]
    if len(cands) == 1:
        return "Suy luận", cands[0]["ma_chien_dich"], warning
    return "Tự nhiên", None, warning


def _round_money(x: Decimal) -> int:
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_kpis(orders: Iterable[dict], campaigns: Iterable[dict], ad_spend: Iterable[dict],
                 bank: Iterable[dict], days: Iterable[date]) -> dict[tuple[str, str], dict]:
    """KPI cho mỗi (ngày ISO, kênh) trong `days`; kênh 'Tất cả' chứa dòng tiền."""
    campaigns = list(campaigns)
    camp_channel = {c["ma_chien_dich"]: c["kenh"] for c in campaigns}
    agg: dict[tuple[date, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for o in orders:
        k, rev, st = o["kenh"], order_revenue(o), o.get("trang_thai")
        camp = o.get("ma_chien_dich_gan")
        if camp is None and "cach_gan" not in o:
            _, camp, _ = attribute_order(o, campaigns)
        if (dd := to_date(o.get("ngay_dat"))):
            agg[(dd, k)]["so_don_dat"] += 1
        if st in DONE_STATUSES and (ht := to_date(o.get("ngay_hoan_tat"))):
            a = agg[(ht, k)]
            a["doanh_thu"] += rev
            a["so_don"] += 1
            if camp:
                a["dt_cd"] += rev
                a["don_cd"] += 1
        if st == "Hoàn hàng" and (hn := to_date(o.get("ngay_hoan"))):
            a = agg[(hn, k)]
            a["doanh_thu_hoan"] += rev
            a["so_don_hoan"] += 1
            if camp:
                a["dt_cd"] -= rev
        if st == "Hủy" and (hy := to_date(o.get("ngay_huy"))):
            agg[(hy, k)]["so_don_huy"] += 1

    for s in ad_spend:
        k = camp_channel.get(s["ma_chien_dich"])
        if k:
            agg[(to_date(s["ngay"]), k)]["chi_phi_qc"] += int(s["chi_phi"])

    for t in bank:
        key = "tien_vao" if t["loai"] == "Thu" else "tien_ra"
        agg[(to_date(t["ngay"]), ALL_CHANNELS)][key] += int(t["so_tien"])

    out: dict[tuple[str, str], dict] = {}
    for day in days:
        for k in CHANNELS:
            a = agg.get((day, k), {})
            dt, hoan = a.get("doanh_thu", 0), a.get("doanh_thu_hoan", 0)
            cost, dat = a.get("chi_phi_qc", 0), a.get("so_don_dat", 0)
            huy, so_hoan = a.get("so_don_huy", 0), a.get("so_don_hoan", 0)
            don_cd, dt_cd = a.get("don_cd", 0), a.get("dt_cd", 0)
            out[(day.isoformat(), k)] = {
                "doanh_thu": dt,
                "doanh_thu_hoan": hoan,
                "doanh_thu_thuan": dt - hoan,
                "so_don": a.get("so_don", 0),
                "so_don_huy": huy,
                "so_don_hoan": so_hoan,
                "ty_le_huy_hoan": (float((Decimal(huy + so_hoan) / dat).quantize(Decimal("0.0001"), ROUND_HALF_UP))
                                   if dat else None),
                "chi_phi_qc": cost,
                "roas": (float((Decimal(dt_cd) / cost).quantize(Decimal("0.01"), ROUND_HALF_UP)) if cost else None),
                "chi_phi_moi_don": (_round_money(Decimal(cost) / don_cd) if don_cd else None),
            }
        a = agg.get((day, ALL_CHANNELS), {})
        vao, ra = a.get("tien_vao", 0), a.get("tien_ra", 0)
        out[(day.isoformat(), ALL_CHANNELS)] = {"tien_vao": vao, "tien_ra": ra, "dong_tien_rong": vao - ra}
    return out
