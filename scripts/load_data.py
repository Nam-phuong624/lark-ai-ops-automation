"""P4 — Nạp dữ liệu nền (P1–P2) vào Lark Base theo lô ≤ 200, tuần tự, có retry/backoff (trong larkcli.run).

Idempotent: đọc khóa chính đã có trên Base, chỉ tạo bản ghi còn thiếu. In bảng so sánh số bản ghi Base vs file nguồn.
Chạy: python scripts/load_data.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops.base_repo import BaseRepo  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SEED = ROOT / "data" / "seed"


def rows(name: str) -> list[dict]:
    with (SEED / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def day(v: str):
    return f"{v} 00:00" if v else None


def num(v: str):
    return int(v) if v not in (None, "") else None


def boolean(v: str) -> bool:
    return str(v).lower() == "true"


def sel(v: str):
    return [v] if v else None


# (khóa bảng, file nguồn, trường khóa trên Base, cột khóa trong file)
SOURCES = [
    ("san_pham", "products.csv", "SKU", "sku"),
    ("chien_dich_qc", "campaigns.csv", "Mã chiến dịch", "ma_chien_dich"),
    ("chi_phi_qc", "ad_spend.csv", "Mã dòng", "ma_dong"),
    ("don_hang", "orders.csv", "Mã đơn", "ma_don"),
    ("giao_dich_ngan_hang", "bank_transactions.csv", "Mã giao dịch", "ma_giao_dich"),
    ("khao_sat_as_is", "as_is_survey.csv", "Mã bước", "Mã bước"),
    ("yeu_cau_tu_dong_hoa", "automation_backlog.csv", "Mã hạng mục", "Mã hạng mục"),
]


def build(key: str, r: dict, ref: dict[str, dict[str, str]]) -> dict:
    link = lambda table, code: [{"id": ref[table][code]}] if code and code in ref[table] else []  # noqa: E731
    if key == "san_pham":
        return {"SKU": r["sku"], "Tên sản phẩm": r["ten_san_pham"], "Nhóm hàng": sel(r["nhom_hang"]),
                "Giá bán": num(r["gia_ban"]), "Giá vốn": num(r["gia_von"]),
                "Đang kinh doanh": boolean(r["dang_kinh_doanh"])}
    if key == "chien_dich_qc":
        return {"Mã chiến dịch": r["ma_chien_dich"], "Tên chiến dịch": r["ten_chien_dich"], "Kênh": sel(r["kenh"]),
                "Nền tảng QC": sel(r["nen_tang_qc"]),
                "SKU": [{"id": ref["san_pham"][s]} for s in r["skus"].split(";") if s],
                "Ngày bắt đầu": day(r["ngay_bat_dau"]), "Ngày kết thúc": day(r["ngay_ket_thuc"])}
    if key == "chi_phi_qc":
        return {"Mã dòng": r["ma_dong"], "Ngày": day(r["ngay"]), "Chiến dịch": link("chien_dich_qc", r["ma_chien_dich"]),
                "Chi phí": num(r["chi_phi"]), "Lượt click": num(r["luot_click"]),
                "Đơn nền tảng ghi nhận": num(r["don_nen_tang_ghi_nhan"])}
    if key == "don_hang":
        return {"Mã đơn": r["ma_don"], "Ngày đặt": day(r["ngay_dat"]), "Kênh": sel(r["kenh"]),
                "SKU": link("san_pham", r["sku"]), "Số lượng": num(r["so_luong"]), "Đơn giá": num(r["don_gia"]),
                "Mã chiến dịch": link("chien_dich_qc", r["ma_chien_dich_gan"]),
                "Cách gán chiến dịch": sel(r["cach_gan"]), "Trạng thái": sel(r["trang_thai"]),
                "Ngày hoàn tất": day(r["ngay_hoan_tat"]), "Ngày hủy": day(r["ngay_huy"]),
                "Ngày hoàn": day(r["ngay_hoan"]), "Đã thu tiền": False, "Là dữ liệu thử": False}
    if key == "giao_dich_ngan_hang":
        return {"Mã giao dịch": r["ma_giao_dich"], "Ngày": day(r["ngay"]), "Loại": sel(r["loai"]),
                "Số tiền": num(r["so_tien"]), "Nội dung chuyển khoản": r["noi_dung_chuyen_khoan"],
                "Đối tác": r["doi_tac"], "Trạng thái đối soát": ["Chưa đối soát"], "Là dữ liệu thử": False}
    if key == "khao_sat_as_is":
        return {"Mã bước": r["Mã bước"], "Bộ phận": sel(r["Bộ phận"]), "Quy trình": r["Quy trình"],
                "Thứ tự": num(r["Thứ tự"]), "Mô tả bước": r["Mô tả bước"], "Người thực hiện": r["Người thực hiện"],
                "Công cụ": r["Công cụ"], "Thời gian (phút)": num(r["Thời gian (phút)"]), "Tần suất": sel(r["Tần suất"]),
                "Lặp lại thủ công": boolean(r["Lặp lại thủ công"]), "Điểm nghẽn": boolean(r["Điểm nghẽn"]),
                "Lỗi thường gặp": r["Lỗi thường gặp"]}
    if key == "yeu_cau_tu_dong_hoa":
        return {"Mã hạng mục": r["Mã hạng mục"], "Tên hạng mục": r["Tên hạng mục"], "Bộ phận": sel(r["Bộ phận"]),
                "Mô tả thao tác hiện tại": r["Mô tả thao tác hiện tại"], "Số lần mỗi tuần": num(r["Số lần mỗi tuần"]),
                "Phút mỗi lần": num(r["Phút mỗi lần"]), "Độ khó (1-5)": num(r["Độ khó (1-5)"]),
                "Giải pháp đề xuất": sel(r["Giải pháp đề xuất"]), "Trạng thái": sel(r["Trạng thái"]),
                "Nguồn": sel(r["Nguồn"]), "Ngày tạo": day(r["Ngày tạo"])}
    raise KeyError(key)


def main() -> int:
    repo = BaseRepo()
    if "--reset" in sys.argv:  # xóa dữ liệu nền cũ (chỉ trong Base "Mẫu Xanh – AI Ops" của dự án) rồi nạp lại
        assert repo.ids.get("base_name", "").startswith("Mẫu Xanh")
        for key, *_ in reversed(SOURCES):
            old = [r["record_id"] for r in repo.list_records(key, fields=[SOURCES[[x[0] for x in SOURCES].index(key)][2]])]
            if old:
                repo.delete(key, old)
                print(f"  - {key}: xóa {len(old)} bản ghi cũ", flush=True)
    ref: dict[str, dict[str, str]] = {}
    report = []
    for key, fname, kfield, kcol in SOURCES:
        src = rows(fname)
        existing = {r.get(kfield): r["record_id"] for r in repo.list_records(key, fields=[kfield])}
        todo = [r for r in src if r[kcol] not in existing]
        if todo:
            payload = [{k: v for k, v in build(key, r, ref).items() if v is not None} for r in todo]
            repo.create(key, payload)
            existing = {r.get(kfield): r["record_id"] for r in repo.list_records(key, fields=[kfield])}
            print(f"  + {key}: tạo {len(todo)} bản ghi", flush=True)
        ref[key] = existing
        report.append((key, fname, len(src)))
    print("\nBảng so sánh số bản ghi (đọc lại từ Base):")
    print(f"{'Bảng':<22}{'File nguồn':<26}{'Nguồn':>7}{'Base':>7}  Kết quả")
    ok_all = True
    for key, fname, n_src in report:
        n_base = len(repo.list_records(key, fields=[SOURCES[[s[0] for s in SOURCES].index(key)][2]]))
        ok = n_base == n_src
        ok_all &= ok
        print(f"{key:<22}{fname:<26}{n_src:>7}{n_base:>7}  {'BẰNG' if ok else 'LỆCH'}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
