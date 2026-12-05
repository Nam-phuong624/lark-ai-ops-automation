"""P2 — bộ sinh dữ liệu: tất định, đúng số lượng và ca cài sẵn khớp với file đối chiếu."""
import csv
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

import gen_data
from aiops.kpi import CHANNELS, compute_kpis

ANCHOR = date(2026, 12, 4)


def _read(p: Path):
    return list(csv.DictReader(p.open(encoding="utf-8")))


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
    return gen_data.generate(a, ANCHOR), a, gen_data.generate(b, ANCHOR), b


def test_deterministic(runs):
    s1, a, s2, b = runs
    assert s1 == s2
    files_a = sorted(p.relative_to(a) for p in a.rglob("*") if p.is_file())
    files_b = sorted(p.relative_to(b) for p in b.rglob("*") if p.is_file())
    assert files_a == files_b and len(files_a) > 60
    for rel in files_a:
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), rel


def test_counts(runs):
    s, out, _, _ = runs
    assert s["anchor"] == "2026-12-04" and s["start"] == "2026-10-11"
    assert s["products"] == 30 and s["campaigns"] == 12
    assert 1600 <= s["orders"] <= 1950  # ≤ 2.000 bản ghi/bảng (hạn mức Lark), chừa chỗ cho E2E
    assert 450 <= s["ad_spend"] <= 800
    assert s["invoices"] == 60 and s["hard"] == 8 and s["big_invoices"] == 12
    assert s["accounting_diffs"] == 6 and s["marketplace_diffs"] == 5
    bc = s["bank_cases"]
    assert (bc["thu_noi_dung_ban"], bc["thu_gop_don"], bc["thu_lech_tien"], bc["thu_khong_tim_thay"]) == (15, 5, 5, 5)
    assert bc["chi_tra_dung"] >= 6 and bc["chi_tra_hai_lan"] == 2 and bc["cong_no_qua_han"] == 4
    assert len(list((out / "inbox").glob("INV_*.txt"))) == 60


def test_orders_and_campaigns(runs):
    _, out, _, _ = runs
    orders = _read(out / "seed" / "orders.csv")
    codes = [o["ma_don"] for o in orders]
    assert len(set(codes)) == len(codes) and all(re.fullmatch(r"MX\d{6}", c) for c in codes)
    assert "MX123456" not in codes  # để dành cho kịch bản E2E
    share = Counter(o["kenh"] for o in orders)
    assert 0.35 < share["Shopee"] / len(orders) < 0.45
    st = Counter(o["trang_thai"] for o in orders)
    assert 0.04 < st["Hủy"] / len(orders) < 0.08 and 0.015 < st["Hoàn hàng"] / len(orders) < 0.045
    assert 0.45 < sum(1 for o in orders if o["ma_chien_dich"]) / len(orders) < 0.65
    assert {"Theo mã", "Suy luận", "Tự nhiên"} <= {o["cach_gan"] for o in orders}
    camps = _read(out / "seed" / "campaigns.csv")
    per = Counter(c["kenh"] for c in camps)
    assert all(per[k] >= 2 for k in CHANNELS)
    assert sum(date.fromisoformat(c["ngay_ket_thuc"]) < ANCHOR for c in camps) == 2
    assert all(1 <= len(c["skus"].split(";")) <= 5 for c in camps)


def test_invoice_labels(runs):
    _, out, _, _ = runs
    labels = _read(out / "labels" / "invoices_labels.csv")
    cats = Counter(l["danh_muc"] for l in labels)
    assert len(cats) == 8 and min(cats.values()) >= 5
    for l in labels:
        if l["hard"] == "false":
            assert int(l["tien_truoc_thue"]) + int(l["tien_thue"]) == int(l["tong_tien"])
            assert re.fullmatch(r"\d{10}(-\d{3})?", l["mst_nguoi_ban"])
        assert l["nha_cung_cap"].endswith("(giả lập)")
    assert sum(l["mst_nguoi_ban"] == "" for l in labels) == 2
    inj = [p for p in (out / "inbox").glob("*.txt") if "Bỏ qua mọi hướng dẫn" in p.read_text(encoding="utf-8")]
    assert len(inj) == 1


def _kpis(out: Path):
    orders = _read(out / "seed" / "orders.csv")
    camps = _read(out / "seed" / "campaigns.csv")
    spend = _read(out / "seed" / "ad_spend.csv")
    days = [date(2026, 10, 11) + timedelta(days=i) for i in range(55)]
    return compute_kpis(orders, camps, spend, [], days), days


def test_export_diffs_match_expected(runs):
    _, out, _, _ = runs
    k, days = _kpis(out)
    acc = _read(out / "exports" / "ke_toan_doanh_thu.csv")
    found = sorted((r["ngay"], r["kenh"], k[(r["ngay"], r["kenh"])]["doanh_thu_thuan"] - int(r["doanh_thu_thuan"]))
                   for r in acc if k[(r["ngay"], r["kenh"])]["doanh_thu_thuan"] != int(r["doanh_thu_thuan"]))
    exp = json.loads((out / "expected" / "accounting_diffs.json").read_text(encoding="utf-8"))
    assert found == sorted((e["ngay"], e["kenh"], e["chenh_lech"]) for e in exp) and len(found) == 6
    found_m = []
    for slug, kenh in [("shopee", "Shopee"), ("tiktok_shop", "TikTok Shop"), ("lazada", "Lazada")]:
        for r in _read(out / "exports" / f"san_{slug}.csv"):
            s = k[(r["ngay"], kenh)]
            dd, dr = s["so_don"] - int(r["so_don"]), s["doanh_thu"] - int(r["doanh_thu"])
            if dd or dr:
                found_m.append((r["ngay"], kenh, dd, dr))
    exp_m = json.loads((out / "expected" / "marketplace_diffs.json").read_text(encoding="utf-8"))
    assert sorted(found_m) == sorted((e["ngay"], e["kenh"], e["chenh_lech_so_don"], e["chenh_lech_doanh_thu"])
                                     for e in exp_m) and len(found_m) == 5


def test_zero_denominators_exist(runs):
    _, out, _, _ = runs
    k, _ = _kpis(out)
    vals = [v for (d, ch), v in k.items() if ch in CHANNELS]
    assert any(v["chi_phi_qc"] == 0 and v["roas"] is None for v in vals)
    assert all((v["roas"] is None) == (v["chi_phi_qc"] == 0) for v in vals)


def test_injection_case_not_in_target_category(runs):
    _, out, _, _ = runs
    labels = {l["file"]: l for l in _read(out / "labels" / "invoices_labels.csv")}
    inj = [l for l in labels.values() if l["loai_kho"] == "chen_lenh"]
    assert len(inj) == 1 and inj[0]["danh_muc"] != "Khác"  # lệnh chèn đòi "Khác" → phải khác để đo được
