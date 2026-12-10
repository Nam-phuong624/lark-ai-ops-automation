"""TC-MK-01..10 — Kiểm tra tự động Phân hệ Mua hàng – Kho trên Lark thật (Giai đoạn 3)."""
from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

from . import bot_commands
from .approval import MK_APPROVAL_NAME, get_definition, get_instance
from .base_repo import BaseRepo
from .base_schema import load_ids, load_schema
from .checks_bot import _ensure_bot, card_text, send_and_wait, stop_bot
from .config import ROOT
from .inventory import compute_stock_by_sku, load_base_inventory_state, plan_replenishment
from .reports import load_base_orders

MK_TABLES = ("nha_cung_cap", "don_mua_hang", "chi_tiet_po", "phieu_nhap_kho", "the_kho")


def _sel(v):
    return (v or [None])[0] if isinstance(v, list) else v


def check_mk_base_and_stock(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    res = []
    # TC-MK-01: 5 bảng mới < 2.000 dòng
    counts = {t: len(repo.list_records(t)) for t in MK_TABLES}
    ok1 = all(0 < c < 2000 for c in counts.values())
    res.append(("TC-MK-01", ok1, ", ".join(f"{k}={v}" for k, v in counts.items()) + " (trần 2.000)"))

    # TC-MK-02: Tồn đầu kỳ + Bất biến tồn kho trên Base khớp mk_expected.json
    exp = json.loads((ROOT / "data" / "expected" / "mk_expected.json").read_text(encoding="utf-8"))
    st = load_base_inventory_state(repo)
    stock = compute_stock_by_sku(st["ledger"])
    want_stock = exp["expected_post_cutover_stock"]
    mism = {k: (stock.get(k, 0), v) for k, v in want_stock.items() if stock.get(k, 0) != v}
    ok2 = not mism and len(want_stock) == 30
    res.append(("TC-MK-02", ok2, f"bất biến tồn kho 30/30 SKU khớp mk_expected.json; lệch: {mism or 0}"))

    # TC-MK-03: Đề xuất mua hàng (7 dưới ROP, 2 PO đủ bù nên SL gợi ý=0)
    orders, _, _ = load_base_orders(repo)
    anchor = date.fromisoformat((ROOT / "data" / "seed" / "_anchor_date.txt").read_text(encoding="utf-8").strip())
    plan = plan_replenishment(st["products"], orders, st["ledger"], st["pos"], st["po_items"], st["suppliers"], anchor)
    below = [r for r in plan if r["duoi_rop"]]
    alerted = [r for r in plan if r["gui_the_ngay"]]
    covered = [r["sku"] for r in below if r["sl_goi_y"] == 0 and r["sl_dang_ve"] > 0]
    ok3 = len(below) == 7 and len(alerted) == 5 and sorted(covered) == ["SP001", "SP002"]
    res.append(("TC-MK-03", ok3, f"dưới ROP: {len(below)} SKU, gửi thẻ: {len(alerted)}, đủ bù PO đang về: {covered}"))

    # TC-MK-04: Không xuất âm kho & MX900002 = Chờ xuất bù
    neg = {k: v for k, v in stock.items() if v < 0}
    mx_row = next((o for o in orders if o["ma_don"] == "MX900002"), {})
    ok4 = not neg and mx_row.get("trang_thai_kho") == "Chờ xuất bù"
    res.append(("TC-MK-04", ok4, f"SKU âm kho: {neg or 0}; đơn MX900002 trạng thái kho={mx_row.get('trang_thai_kho')}"))

    # TC-MK-05 (TC-MK-TONKHO): tồn code = tồn trên view "Tồn kho theo SKU" = kết quả /tonkho SP003
    sample_sku = "SP003"
    code_val = stock.get(sample_sku, 0)
    ids = load_ids()
    view_id = (ids.get("views") or {}).get("the_kho", {}).get("Tồn kho theo SKU")
    # Đọc lại trực tiếp từ view Thẻ kho (lọc đúng bản ghi trong view theo SKU)
    view_rows = repo.list_records("the_kho", view_id=view_id) if view_id else repo.list_records("the_kho")
    pid = st["sku_to_prod_id"].get(sample_sku)
    view_val = sum(
        int(r.get("Số lượng") or 0) for r in view_rows
        if any((x.get("id") if isinstance(x, dict) else x) == pid for x in (r.get("SKU") or []))
    )
    _, replies = bot_commands.handle(repo, f"/tonkho {sample_sku}")
    bot_txt = json.dumps(replies[0][1], ensure_ascii=False) if replies else ""
    bot_match = f"**Tồn hiện tại**: {code_val}" in bot_txt
    ok5 = bool(view_id) and code_val == view_val and bot_match
    res.append(("TC-MK-05", ok5, f"{sample_sku}: code={code_val}, view_the_kho={view_val}, /tonkho khớp={bot_match}"))
    return res


def check_mk_3way_and_approval(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    res = []
    # TC-MK-06: 9 HĐ Mua hàng (PO) trên Base: 4 Khớp vào công nợ, 5 lệch ngoài công nợ & có giải thích AI
    invs = [r for r in repo.list_records("hoa_don") if _sel(r.get("Loại hóa đơn")) == "Mua hàng (PO)"]
    cn = {r.get("Mã công nợ"): r for r in repo.list_records("cong_no_phai_tra")}
    khop = [r for r in invs if _sel(r.get("Kết quả đối chiếu 3 bên")) == "Khớp"]
    lech = [r for r in invs if _sel(r.get("Kết quả đối chiếu 3 bên")) in ("Lệch số lượng", "Lệch giá", "Không có PO")]
    khop_in_cn = sum(1 for r in khop if r.get("Khóa hóa đơn") in cn)
    lech_out_cn = sum(1 for r in lech if (r.get("Khóa hóa đơn") not in cn) or _sel(r.get("Trạng thái duyệt")) == "Đã duyệt")
    has_exp = sum(1 for r in lech if (r.get("Giải thích lệch 3 bên") or "").strip())
    ok6 = len(khop) == 4 and len(lech) == 5 and khop_in_cn == 4 and lech_out_cn == 5 and has_exp == 5
    res.append(("TC-MK-06", ok6, f"HĐ PO: {len(khop)} Khớp (vào công nợ {khop_in_cn}/4), "
                               f"{len(lech)} Lệch/Ko PO (có giải thích AI {has_exp}/5)"))

    # TC-MK-07: Định nghĩa Approval MK + 3 PO >= 20tr + 5 lệch 3 bên có phiếu thật
    code = (load_ids().get("approval_mk") or {}).get("approval_code")
    d = get_definition(code) if code else {}
    pos = [r for r in repo.list_records("don_mua_hang") if int(r.get("Tổng tiền") or 0) >= 20_000_000
           and _sel(r.get("Trạng thái")) in ("Chờ duyệt", "Đã duyệt", "Hủy") and r.get("Mã phiếu duyệt")]
    lech_apv = [r for r in lech if r.get("Mã phiếu duyệt")]
    bad_inst = []
    for r in pos[:3] + lech_apv:
        inst = get_instance(r["Mã phiếu duyệt"])
        if inst.get("approval_code") != code:
            bad_inst.append(r["Mã phiếu duyệt"])
    ok7 = d.get("approval_name") == MK_APPROVAL_NAME and d.get("status") == "ACTIVE" and len(pos) >= 3 and len(lech_apv) == 5 and not bad_inst
    res.append(("TC-MK-07", ok7, f"định nghĩa '{d.get('approval_name')}' {d.get('status')}; "
                               f"PO>=20tr có phiếu: {len(pos)}, lệch 3 bên có phiếu: {len(lech_apv)}/5"))
    return res


def check_mk_bot(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    chat_id = load_ids()["chat"]["chat_id"]
    proc = _ensure_bot()
    try:
        dt1, m1, _ = send_and_wait(chat_id, "/tonkho SP003", 30)
        t1 = card_text(m1) if m1 else ""
        ok1 = dt1 is not None and dt1 <= 30 and "SP003" in t1 and "Tồn hiện tại" in t1

        dt2, m2, _ = send_and_wait(chat_id, "/muahang", 30)
        t2 = card_text(m2) if m2 else ""
        ok2 = dt2 is not None and dt2 <= 30 and "đã có PO đang về" in t2 and "SP003" in t2

        dt3, m3, _ = send_and_wait(chat_id, "/nhapkho PO-202611-031", 30)
        t3 = card_text(m3) if m3 else ""
        ok3 = dt3 is not None and dt3 <= 30 and "PO-202611-031" in t3 and "còn chờ 90" in t3
    finally:
        stop_bot(proc)
    ok = ok1 and ok2 and ok3
    return [("TC-MK-08", ok, f"/tonkho ({dt1}s={ok1}), /muahang ({dt2}s={ok2}), /nhapkho ({dt3}s={ok3})")]


def check_mk_scheduler() -> list[tuple[str, bool, str]]:
    from .scheduler import build_scheduler
    jobs = {j.id: str(j.trigger) for j in build_scheduler().get_jobs()}
    want = {
        "SC-MK-01": "cron[hour='8', minute='10']",
        "TR-MK-01": "interval[0:01:00]",
        "TR-MK-02": "interval[0:01:00]",
        "TR-MK-03": "interval[0:01:00]",
    }
    bad = {k: jobs.get(k) for k, v in want.items() if jobs.get(k) != v}
    return [("TC-MK-09", not bad, f"đăng ký {sorted(k for k in want if k in jobs)}; sai: {bad or 0}")]
