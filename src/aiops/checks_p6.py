"""TC-REC-01..03, TC-RPT-01..04 trên dữ liệu thật trong Lark Base (đối chiếu file nguồn + data/expected)."""
from __future__ import annotations

import csv
import json
from datetime import date, timedelta

import pandas as pd

from .base_repo import BaseRepo
from .config import ROOT
from .kpi import CHANNELS
from .kpi_pandas import kpis_from_frames
from .reports import _d, _ids, _sel, anchor_and_start

D = ROOT / "data"


def _rd(p):
    return list(csv.DictReader((D / p).open(encoding="utf-8")))


def check_reconcile(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    cases = json.loads((D / "expected/bank_cases.json").read_text(encoding="utf-8"))
    tx = {r["Mã giao dịch"]: r for r in repo.list_records("giao_dich_ngan_hang")}
    orders = {r["record_id"]: r for r in repo.list_records("don_hang", fields=["Mã đơn", "Số lượng", "Đơn giá"])}
    code_of = {rid: r["Mã đơn"] for rid, r in orders.items()}
    rev = {rid: (r.get("Số lượng") or 0) * (r.get("Đơn giá") or 0) for rid, r in orders.items()}
    st = lambda g: _sel(tx[g].get("Trạng thái đối soát"))  # noqa: E731
    special = {c["ma_giao_dich"] for k in ("thu_lech_tien", "thu_khong_tim_thay") for c in cases[k]}
    order_tx = [g for g, r in tx.items() if _sel(r.get("Loại")) == "Thu" and r.get("Đối tác") == "Khách lẻ"
                and g not in special and not r.get("Là dữ liệu thử")]
    auto = [g for g in order_tx if st(g) == "Khớp"]
    wrong = []
    for g, r in tx.items():
        if _sel(r.get("Loại")) == "Thu" and st(g) == "Khớp" and r.get("Đối tác") == "Khách lẻ":
            ids = _ids(r.get("Đơn khớp"))
            content = (r.get("Nội dung chuyển khoản") or "").upper().replace(" ", "").replace("-", "")
            if sum(rev.get(i, 0) for i in ids) != r.get("Số tiền") or not all(code_of[i][2:] in content for i in ids):
                wrong.append(g)
    bad_cases = [c["ma_giao_dich"] for c in cases["thu_noi_dung_ban"] if st(c["ma_giao_dich"]) != "Khớp"]
    bad_cases += [c["ma_giao_dich"] for c in cases["thu_lech_tien"] if st(c["ma_giao_dich"]) != "Lệch"]
    bad_cases += [c["ma_giao_dich"] for c in cases["thu_khong_tim_thay"] if st(c["ma_giao_dich"]) != "Không tìm thấy"]
    rate = len(auto) / max(1, len(order_tx))
    res = [("TC-REC-01", rate >= 0.90 and not wrong and not bad_cases,
            f"tự khớp {len(auto)}/{len(order_tx)} = {rate:.1%} (≥ 90%); khớp sai: {len(wrong)}; "
            f"ca cài sẵn sai: {bad_cases or 0}")]
    g_bad = []
    for c in cases["thu_gop_don"]:
        linked = sorted(code_of.get(i) for i in _ids(tx[c["ma_giao_dich"]].get("Đơn khớp")))
        if st(c["ma_giao_dich"]) != "Khớp" or linked != sorted(c["don"]):
            g_bad.append(c["ma_giao_dich"])
    res.append(("TC-REC-02", not g_bad, f"{len(cases['thu_gop_don']) - len(g_bad)}/{len(cases['thu_gop_don'])} "
                                         f"giao dịch gộp liên kết đủ đơn; sai: {g_bad or 0}"))
    inv = {r["record_id"]: r["Khóa hóa đơn"] for r in repo.list_records("hoa_don", fields=["Khóa hóa đơn"])}
    cn = {r.get("Mã công nợ"): r for r in repo.list_records("cong_no_phai_tra")}
    c_bad = []
    for c in cases["chi_tra_dung"]:
        r = tx[c["ma_giao_dich"]]
        if st(c["ma_giao_dich"]) != "Khớp" or [inv.get(i) for i in _ids(r.get("Hóa đơn khớp"))] != [c["khoa"]]:
            c_bad.append(c["ma_giao_dich"])
        if c["khoa"] in cn:
            c_bad.append(f"{c['khoa']} còn trong công nợ")
    for c in cases["chi_tra_hai_lan"]:
        c_bad += [g for g in c["giao_dich"] if st(g) != "Khớp"]
        if c["khoa"] in cn:
            c_bad.append(f"{c['khoa']} (trả 2 lần) còn trong công nợ")
    today = date.today()
    for c in cases["cong_no_qua_han"]:
        r = cn.get(c["khoa"])
        want = max(0, (today - date.fromisoformat(c["han_thanh_toan"])).days)
        if not r or r.get("Số ngày quá hạn") != want or (r.get("Tổng tiền") or 0) - (r.get("Đã trả") or 0) != c["tong_tien"]:
            c_bad.append(f"công nợ {c['khoa']}")
    n = len(cases["chi_tra_dung"]) + 2 * len(cases["chi_tra_hai_lan"]) + len(cases["cong_no_qua_han"])
    res.append(("TC-REC-03", not c_bad, f"{n} ca chi/công nợ cài sẵn; sai: {c_bad or 0}"))
    return res


def check_reports(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    anchor, start = anchor_and_start()
    days = [(start + timedelta(days=i)).isoformat() for i in range((anchor - start).days + 1)]
    od = pd.DataFrame(_rd("seed/orders.csv")).replace({"": None})
    for c in ("so_luong", "don_gia"):
        od[c] = od[c].astype(int)
    ad = pd.DataFrame(_rd("seed/ad_spend.csv")).assign(chi_phi=lambda x: x["chi_phi"].astype(int))
    bk = pd.DataFrame(_rd("seed/bank_transactions.csv")).assign(so_tien=lambda x: x["so_tien"].astype(int))
    ref, cash = kpis_from_frames(od, ad, pd.DataFrame(_rd("seed/campaigns.csv")), bk, days)
    rows = {r.get("Khóa"): r for r in repo.list_records("bao_cao_ngay")}
    fmap = {"Doanh thu": "doanh_thu", "Doanh thu hoàn": "doanh_thu_hoan", "Doanh thu thuần": "doanh_thu_thuan",
            "Số đơn": "so_don", "Số đơn hủy": "so_don_huy", "Số đơn hoàn": "so_don_hoan", "Chi phí QC": "chi_phi_qc",
            "ROAS": "roas", "Chi phí mỗi đơn": "chi_phi_moi_don", "Tỷ lệ hủy hoàn": "ty_le_huy_hoan"}
    mism, checked = [], 0
    roas_bad, cpo_bad = [], []
    for (d, k), r in ref.iterrows():
        row = rows.get(f"{d}|{k}")
        if not row:
            mism.append(f"{d}|{k} thiếu")
            continue
        for bf, rf in fmap.items():
            v, want = row.get(bf), r[rf]
            checked += 1
            if pd.isna(want):
                if v not in (None, ""):
                    mism.append(f"{d}|{k}.{bf}={v} (kỳ vọng trống)")
            elif v is None or abs(float(v) - float(want)) > (1e-6 if rf in ("roas", "ty_le_huy_hoan") else 0):
                mism.append(f"{d}|{k}.{bf}={v}≠{want}")
        if (row.get("ROAS") in (None, "")) != (r["chi_phi_qc"] == 0):
            roas_bad.append(f"{d}|{k}")
        if (row.get("Chi phí mỗi đơn") in (None, "")) != (r["don_cd"] == 0):
            cpo_bad.append(f"{d}|{k}")
    for d, r in cash.iterrows():
        row = rows.get(f"{d}|Tất cả") or {}
        checked += 3
        for bf, rf in (("Tiền vào", "tien_vao"), ("Tiền ra", "tien_ra"), ("Dòng tiền ròng", "dong_tien_rong")):
            if (row.get(bf) or 0) != r[rf]:
                mism.append(f"{d}|Tất cả.{bf}={row.get(bf)}≠{r[rf]}")
    res = [("TC-RPT-01", not mism, f"{checked} giá trị KPI (Base vs pandas từ file nguồn), sai số 0 đ; lệch: "
                                   f"{mism[:5] or 0}")]
    exp_acc = {(e["ngay"], e["kenh"]): e["chenh_lech"] for e in json.loads((D / "expected/accounting_diffs.json")
                                                                           .read_text(encoding="utf-8"))}
    exp_san = {(e["ngay"], e["kenh"]) for e in json.loads((D / "expected/marketplace_diffs.json").read_text("utf-8"))}
    got_acc = {(k.split("|")[0], k.split("|")[1]): r.get("Chênh lệch kế toán") for k, r in rows.items()
               if r.get("Chênh lệch kế toán") not in (None, 0)}
    got_san = {(k.split("|")[0], k.split("|")[1]) for k, r in rows.items() if r.get("Chênh lệch sàn")}
    lech = {(k.split("|")[0], k.split("|")[1]) for k, r in rows.items() if _sel(r.get("Kết quả đối chiếu")) == "Lệch"}
    ok2 = got_acc == exp_acc and set(exp_acc) <= lech
    ok3 = got_san == exp_san and exp_san <= lech
    false_alarm = lech - set(exp_acc) - exp_san
    res.append(("TC-RPT-02", ok2 and not false_alarm, f"bắt {len(set(got_acc) & set(exp_acc))}/{len(exp_acc)} chênh lệch "
                                                       f"kế toán (đúng số tiền: {got_acc == exp_acc}); báo sai: {len(false_alarm)}"))
    res.append(("TC-RPT-03", ok3 and not false_alarm, f"bắt {len(got_san & exp_san)}/{len(exp_san)} chênh lệch sàn; "
                                                       f"báo sai: {len(false_alarm)}"))
    res.append(("TC-RPT-04", not roas_bad and not cpo_bad,
                f"ROAS trống ⇔ chi phí QC = 0 ({sum(1 for _, r in ref.iterrows() if r['chi_phi_qc'] == 0)} ô); "
                f"CPO trống ⇔ số đơn quy về chiến dịch = 0; sai: {(roas_bad + cpo_bad)[:5] or 0}"))
    return res
