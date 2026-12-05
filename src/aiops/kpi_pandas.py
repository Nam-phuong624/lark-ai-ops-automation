"""Tính lại KPI độc lập bằng pandas từ file nguồn (TC-RPT-01) — không dùng kpi.py để làm chuẩn so sánh."""
from __future__ import annotations

import numpy as np
import pandas as pd

CH = ["Shopee", "TikTok Shop", "Lazada", "Website"]


def kpis_from_frames(orders: pd.DataFrame, ad: pd.DataFrame, camps: pd.DataFrame, bank: pd.DataFrame,
                     days: list[str]) -> pd.DataFrame:
    o = orders.copy()
    o["rev"] = o["so_luong"].astype("int64") * o["don_gia"].astype("int64")
    o["attr"] = o["ma_chien_dich_gan"].fillna("").astype(str).str.len() > 0
    idx = pd.MultiIndex.from_product([days, CH], names=["ngay", "kenh"])
    done = o[o["trang_thai"].isin(["Hoàn tất", "Hoàn hàng"]) & o["ngay_hoan_tat"].notna()]
    ret = o[(o["trang_thai"] == "Hoàn hàng") & o["ngay_hoan"].notna()]
    can = o[(o["trang_thai"] == "Hủy") & o["ngay_huy"].notna()]
    g = lambda df, col: df.groupby([col, "kenh"])  # noqa: E731
    out = pd.DataFrame(index=idx)
    out["doanh_thu"] = g(done, "ngay_hoan_tat")["rev"].sum()
    out["so_don"] = g(done, "ngay_hoan_tat")["rev"].count()
    out["doanh_thu_hoan"] = g(ret, "ngay_hoan")["rev"].sum()
    out["so_don_hoan"] = g(ret, "ngay_hoan")["rev"].count()
    out["so_don_huy"] = g(can, "ngay_huy")["rev"].count()
    out["dat"] = g(o, "ngay_dat")["rev"].count()
    a_done = done[done["attr"]]
    a_ret = ret[ret["attr"]]
    out["dt_cd"] = g(a_done, "ngay_hoan_tat")["rev"].sum()
    out["dt_cd_hoan"] = g(a_ret, "ngay_hoan")["rev"].sum()
    out["don_cd"] = g(a_done, "ngay_hoan_tat")["rev"].count()
    adm = ad.merge(camps[["ma_chien_dich", "kenh"]], on="ma_chien_dich")
    out["chi_phi_qc"] = adm.groupby(["ngay", "kenh"])["chi_phi"].sum()
    out = out.fillna(0)
    for c in out.columns:
        out[c] = out[c].astype("int64")
    out["doanh_thu_thuan"] = out["doanh_thu"] - out["doanh_thu_hoan"]
    out["ty_le_huy_hoan"] = np.where(out["dat"] > 0, ((out["so_don_huy"] + out["so_don_hoan"]) / out["dat"].where(
        out["dat"] > 0, 1)).round(4), np.nan)
    net_cd = out["dt_cd"] - out["dt_cd_hoan"]
    out["roas"] = np.where(out["chi_phi_qc"] > 0, (net_cd / out["chi_phi_qc"].where(out["chi_phi_qc"] > 0, 1))
                           .round(2), np.nan)
    out["chi_phi_moi_don"] = np.where(out["don_cd"] > 0, np.floor(out["chi_phi_qc"] / out["don_cd"].where(
        out["don_cd"] > 0, 1) + 0.5), np.nan)
    b = bank.copy()
    cash = pd.DataFrame(index=pd.Index(days, name="ngay"))
    cash["tien_vao"] = b[b["loai"] == "Thu"].groupby("ngay")["so_tien"].sum()
    cash["tien_ra"] = b[b["loai"] == "Chi"].groupby("ngay")["so_tien"].sum()
    cash = cash.fillna(0).astype("int64")
    cash["dong_tien_rong"] = cash["tien_vao"] - cash["tien_ra"]
    return out, cash
