"""P6 — đối soát + KPI + đối chiếu trên dữ liệu nguồn (không gọi Lark)."""
import csv
import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from aiops import kpi, reconcile, reports
from aiops.kpi_pandas import kpis_from_frames

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"


def rd(p):
    return list(csv.DictReader((D / p).open(encoding="utf-8")))


@pytest.fixture(scope="module")
def src():
    orders, camps, ad, bank = rd("seed/orders.csv"), rd("seed/campaigns.csv"), rd("seed/ad_spend.csv"), rd(
        "seed/bank_transactions.csv")
    anchor = date.fromisoformat((D / "seed/_anchor_date.txt").read_text().strip())
    import gen_data
    days = [anchor - timedelta(days=gen_data.N_DAYS - 1 - i) for i in range(gen_data.N_DAYS)]
    return orders, camps, ad, bank, anchor, days


@pytest.fixture(scope="module")
def invoices():
    out = []
    for l in rd("labels/invoices_labels.csv"):
        ok = l["hard"] == "false" and int(l["tong_tien"]) < 5_000_000
        out.append({"key": f"{l['mst_nguoi_ban']}|{l['ky_hieu']}|{l['so_hoa_don']}", "so_hoa_don": l["so_hoa_don"],
                    "mst": l["mst_nguoi_ban"] or None, "nha_cung_cap": l["nha_cung_cap"], "tong_tien": int(l["tong_tien"]),
                    "trang_thai_duyet": "Không cần duyệt" if ok else "Chờ duyệt", "ngay": l["ngay_hoa_don"]})
    return out


@pytest.fixture(scope="module")
def matched(src, invoices):
    orders, camps, ad, bank, anchor, days = src
    rev = {o["ma_don"]: kpi.order_revenue(o) for o in orders}
    net = {k: v["doanh_thu_thuan"] for k, v in kpi.compute_kpis(orders, camps, ad, [], days).items()
           if "doanh_thu_thuan" in v}
    thu = {t["ma_giao_dich"]: reconcile.match_thu(t, rev, net) for t in bank if t["loai"] == "Thu"}
    chi_tx = [t for t in bank if t["loai"] == "Chi"]
    chi = reconcile.match_chi_all(chi_tx, invoices)
    return thu, chi, chi_tx


def test_normalize_and_codes():
    known = {"MX200123", "MX200124"}
    assert reconcile.find_order_codes("ck đơn hàng mx-200123 nhé", known) == ["MX200123"]
    assert reconcile.find_order_codes("mx 200 123 ck", known) == ["MX200123"]
    assert reconcile.find_order_codes("TT don 200124 cam on", known) == ["MX200124"]
    assert reconcile.find_order_codes("thanh toan MX200123 mx200124", known) == ["MX200123", "MX200124"]
    assert reconcile.find_order_codes("chuyen tien mua hang", known) == []


def test_bank_cases(matched):
    thu, chi, _ = matched
    cases = json.loads((D / "expected/bank_cases.json").read_text(encoding="utf-8"))
    for c in cases["thu_noi_dung_ban"] + cases["thu_gop_don"]:
        m = thu[c["ma_giao_dich"]]
        assert m.status == "Khớp" and sorted(m.orders) == sorted(c["don"]), (c, m)
    for c in cases["thu_lech_tien"]:
        assert thu[c["ma_giao_dich"]].status == "Lệch"
    for c in cases["thu_khong_tim_thay"]:
        assert thu[c["ma_giao_dich"]].status == "Không tìm thấy"
    for c in cases["chi_tra_dung"]:
        assert chi[c["ma_giao_dich"]].status == "Khớp" and chi[c["ma_giao_dich"]].invoices == [c["khoa"]]
    for c in cases["chi_tra_hai_lan"]:
        assert all(chi[g].status == "Khớp" and chi[g].invoices == [c["khoa"]] for g in c["giao_dich"])


def test_thu_auto_match_rate_and_no_wrong_match(src, matched):
    orders, _, _, bank, _, _ = src
    thu, _, _ = matched
    cases = json.loads((D / "expected/bank_cases.json").read_text(encoding="utf-8"))
    special = {c["ma_giao_dich"] for k in ("thu_lech_tien", "thu_khong_tim_thay") for c in cases[k]}
    order_tx = [t for t in bank if t["loai"] == "Thu" and t["doi_tac"] == "Khách lẻ" and t["ma_giao_dich"] not in special]
    auto = [t for t in order_tx if thu[t["ma_giao_dich"]].status == "Khớp"]
    assert len(auto) / len(order_tx) >= 0.90
    rev = {o["ma_don"]: kpi.order_revenue(o) for o in orders}
    for t in auto:  # 0 khớp sai: tổng tiền đơn khớp = số tiền và mã đơn có trong nội dung
        m = thu[t["ma_giao_dich"]]
        assert sum(rev[c] for c in m.orders) == int(t["so_tien"])
    settle = [t for t in bank if t["doi_tac"].startswith("Sàn ")]
    assert settle and all(thu[t["ma_giao_dich"]].status == "Khớp" for t in settle)


def test_payables(src, invoices, matched):
    _, _, _, _, anchor, _ = src
    _, chi, chi_tx = matched
    pay = reconcile.compute_payables(invoices, chi, chi_tx, anchor)
    cases = json.loads((D / "expected/bank_cases.json").read_text(encoding="utf-8"))
    for c in cases["cong_no_qua_han"]:
        assert c["khoa"] in pay and pay[c["khoa"]]["qua_han"] > 0 and pay[c["khoa"]]["da_tra"] == 0
    for c in cases["chi_tra_dung"] + cases["chi_tra_hai_lan"]:
        assert c["khoa"] not in pay
    assert all(i["trang_thai_duyet"] != "Chờ duyệt" for i in invoices if i["key"] in pay)


def test_kpi_equals_independent_pandas(src):
    orders, camps, ad, bank, _, days = src
    mine = kpi.compute_kpis(orders, camps, ad, bank, days)
    od = pd.DataFrame(orders).replace({"": None})
    for c in ("so_luong", "don_gia"):
        od[c] = od[c].astype(int)
    adf = pd.DataFrame(ad).assign(chi_phi=lambda x: x["chi_phi"].astype(int))
    bdf = pd.DataFrame(bank).assign(so_tien=lambda x: x["so_tien"].astype(int))
    ref, cash = kpis_from_frames(od, adf, pd.DataFrame(camps), bdf, [d.isoformat() for d in days])
    n = 0
    for (d, k), row in ref.iterrows():
        m = mine[(d, k)]
        for f in ("doanh_thu", "doanh_thu_hoan", "doanh_thu_thuan", "so_don", "so_don_huy", "so_don_hoan", "chi_phi_qc"):
            assert m[f] == row[f], (d, k, f)
        for f in ("ty_le_huy_hoan", "roas", "chi_phi_moi_don"):
            assert (m[f] is None and pd.isna(row[f])) or (m[f] is not None and abs(m[f] - row[f]) < 1e-9), (d, k, f)
        n += 1
    for d, row in cash.iterrows():
        assert mine[(d, kpi.ALL_CHANNELS)]["dong_tien_rong"] == row["dong_tien_rong"]
    assert n == len(days) * 4


def test_diffs_detected_exactly(src):
    orders, camps, ad, bank, _, days = src
    k = kpi.compute_kpis(orders, camps, ad, bank, days)
    acc, san = reports.load_exports()
    cmp = reports.compare(k, acc, san)
    exp_acc = {(e["ngay"], e["kenh"]) for e in json.loads((D / "expected/accounting_diffs.json").read_text("utf-8"))}
    exp_san = {(e["ngay"], e["kenh"]) for e in json.loads((D / "expected/marketplace_diffs.json").read_text("utf-8"))}
    got_acc = {key for key, v in cmp.items() if v["acc_diff"]}
    got_san = {key for key, v in cmp.items() if v["san_don"] or v["san_dt"]}
    assert got_acc == exp_acc and got_san == exp_san  # 100% bắt được, 0 báo sai
    assert {key for key, v in cmp.items() if v["result"] == "Lệch"} == exp_acc | exp_san


def test_roas_cpo_blank_when_denominator_zero(src):
    orders, camps, ad, bank, _, days = src
    k = kpi.compute_kpis(orders, camps, ad, bank, days)
    rows = [v for (d, ch), v in k.items() if ch in kpi.CHANNELS]
    assert any(v["roas"] is None for v in rows) and any(v["chi_phi_moi_don"] is None for v in rows)
    assert all((v["roas"] is None) == (v["chi_phi_qc"] == 0) for v in rows)
