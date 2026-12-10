"""Lịch chạy (docs/03 mục trigger) bằng APScheduler, múi giờ TIMEZONE trong .env.

| Mã    | Lịch            | Việc |
|-------|-----------------|------|
| TR-01 | 5 phút/lần      | Quét data/inbox/ → AI đọc hóa đơn → Base → BR-01 (tạo phiếu duyệt nếu cần) |
| TR-03 | 1 phút/lần      | Có giao dịch "Chưa đối soát" mới → đối soát + công nợ |
| TR-04 | 1 phút/lần      | Trạng thái/ngày đơn hàng thay đổi → tính lại KPI ngày-kênh (bao_cao_ngay) |
| TR-05 | 1 phút/lần      | Đồng bộ kết quả phiếu duyệt về Base (bổ sung cho sự kiện approval_instance của bot) |
| SC-01 | 08:00 hằng ngày | Báo cáo + đối chiếu + gửi thẻ báo cáo hôm qua vào nhóm "Mẫu Xanh – AI Ops" |
| SC-02 | 08:05 hằng ngày | Cập nhật công nợ, số ngày quá hạn |
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import timedelta

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from .base_repo import BaseRepo
from .config import ROOT, load_settings

log = logging.getLogger("aiops.scheduler")
STATE = ROOT / "logs" / "scheduler_state.json"

JOB_SPECS = {  # mã → (mô tả, loại lịch, tham số)
    "TR-01": ("Quét hóa đơn trong data/inbox/", "interval", {"minutes": 5}),
    "TR-03": ("Đối soát giao dịch ngân hàng mới", "interval", {"minutes": 1}),
    "TR-04": ("Tính lại KPI khi đơn hàng đổi trạng thái", "interval", {"minutes": 1}),
    "TR-05": ("Đồng bộ kết quả phiếu duyệt", "interval", {"minutes": 1}),
    "SC-01": ("Gửi thẻ báo cáo ngày vào nhóm", "cron", {"hour": 8, "minute": 0}),
    "SC-02": ("Cập nhật công nợ và số ngày quá hạn", "cron", {"hour": 8, "minute": 5}),
    "SC-MK-01": ("Tính điểm đặt hàng & gửi đề xuất mua hàng", "cron", {"hour": 8, "minute": 10}),
    "TR-MK-01": ("Đồng bộ xuất bán / hoàn hàng vào thẻ kho", "interval", {"minutes": 1}),
    "TR-MK-02": ("Đồng bộ phiếu nhập kho & xuất bán bù", "interval", {"minutes": 1}),
    "TR-MK-03": ("Đồng bộ duyệt PO & lệch 3 bên", "interval", {"minutes": 1}),
}


def _state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(st: dict) -> None:
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")


def _info(msg: str) -> None:
    log.info(msg)


# ---------- các việc ----------
def job_inbox(repo: BaseRepo | None = None) -> list:
    from .approval import submit_record
    from .inbox import scan_inbox
    repo = repo or BaseRepo()

    def on_created(rid, res):
        if res.approval_needed:
            submit_record(repo, rid)
    return scan_inbox(repo, on_created=on_created, log=_info)


def job_bank(repo: BaseRepo | None = None, force: bool = False) -> dict | None:
    from .reconcile import run_reconcile
    repo = repo or BaseRepo()
    f = json.dumps({"logic": "and", "conditions": [["Trạng thái đối soát", "==", "Chưa đối soát"]]},
                   ensure_ascii=False)
    new = repo.list_records("giao_dich_ngan_hang", fields=["Mã giao dịch"], filter_json=f)
    if not new and not force:
        return None
    s = load_settings()
    from .bot_commands import today_local
    return run_reconcile(repo, today=today_local(), term_days=s.payment_term_days, log=_info)


def orders_fingerprint(repo: BaseRepo) -> str:
    recs = repo.list_records("don_hang", fields=["Mã đơn", "Trạng thái", "Ngày hoàn tất", "Ngày hủy", "Ngày hoàn",
                                                 "Số lượng", "Đơn giá"])
    rows = sorted(json.dumps([r.get(k) for k in ("Mã đơn", "Trạng thái", "Ngày hoàn tất", "Ngày hủy", "Ngày hoàn",
                                                 "Số lượng", "Đơn giá")], ensure_ascii=False, default=str)
                  for r in recs)
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def job_orders(repo: BaseRepo | None = None, force: bool = False) -> dict | None:
    from .reports import run_reports
    repo = repo or BaseRepo()
    fp = orders_fingerprint(repo)
    st = _state()
    if fp == st.get("orders_fp") and not force:
        return None
    out = run_reports(repo, log=_info)
    st["orders_fp"] = fp
    _save_state(st)
    return out


def job_approval(repo: BaseRepo | None = None) -> dict:
    """TR-05; khi có phiếu vừa duyệt/từ chối thì đối soát lại để công nợ phản ánh ngay."""
    from .approval import sync_status
    repo = repo or BaseRepo()
    out = sync_status(repo, log=_info)
    if out.get("_cap_nhat"):
        job_bank(repo, force=True)
    return out


def job_daily_report(repo: BaseRepo | None = None, day: str | None = None) -> dict:
    from .bot import send_to_chat
    from .bot_commands import cmd_report, today_local
    from .chat import ensure_chat_info
    from .reports import run_reports
    repo = repo or BaseRepo()
    run_reports(repo, log=_info)  # báo cáo + đối chiếu trước khi gửi
    day = day or (today_local() - timedelta(days=1)).isoformat()
    chat_id = ensure_chat_info(_info)["chat_id"]
    replies = cmd_report(repo, day)
    sent = [send_to_chat(chat_id, kind, payload) for kind, payload in replies]
    return {"day": day, "sent": [r.get("code") for r in sent],
            "message_ids": [(r.get("data") or {}).get("message_id") for r in sent]}


def job_payables(repo: BaseRepo | None = None) -> dict | None:
    return job_bank(repo, force=True)


def job_replenishment(repo: BaseRepo | None = None) -> dict:
    """SC-MK-01 (08:10): Tính điểm đặt hàng, cập nhật Cần đặt hàng và gửi thẻ khi SL gợi ý > 0."""
    from .bot import send_to_chat
    from .bot_commands import _load_plan, purchasing_card
    from .chat import ensure_chat_info
    repo = repo or BaseRepo()
    plan = _load_plan(repo)
    upd = {}
    for p in repo.list_records("san_pham", fields=["SKU", "Cần đặt hàng"]):
        row = next((r for r in plan if r["sku"] == p.get("SKU")), None)
        want = bool(row and row["duoi_rop"])
        if bool(p.get("Cần đặt hàng")) != want:
            upd[p["record_id"]] = {"Cần đặt hàng": want}
    if upd:
        repo.update("san_pham", upd)
    to_alert = [r for r in plan if r["gui_the_ngay"]]
    sent_code = None
    msg_id = None
    if to_alert:
        chat_id = ensure_chat_info(_info)["chat_id"]
        resp = send_to_chat(chat_id, "card", purchasing_card(to_alert))
        sent_code = resp.get("code")
        msg_id = (resp.get("data") or {}).get("message_id")
    return {"checked": len(plan), "below_rop": sum(r["duoi_rop"] for r in plan),
            "alerted": len(to_alert), "sent_ok": sent_code == 0, "lark_code": sent_code, "message_id": msg_id}


def job_stock_orders(repo: BaseRepo | None = None) -> dict:
    """TR-MK-01: Ghi thẻ kho Xuất bán / Hoàn hàng cho đơn hậu cutover, đánh dấu Chờ xuất bù nếu thiếu tồn."""
    from .inventory import apply_order_stock_events, load_base_inventory_state
    from .reports import load_base_orders
    repo = repo or BaseRepo()
    st = load_base_inventory_state(repo)
    orders, _, _ = load_base_orders(repo)
    af = ROOT / "data" / "seed" / "_anchor_date.txt"
    cutover = af.read_text(encoding="utf-8").strip() if af.exists() else ""
    post_orders = [o for o in orders if (o.get("ngay_hoan_tat") or o.get("ngay_dat") or "") > cutover]
    unit_costs = {p["sku"]: p["gia_von"] for p in st["products"]}
    new_entries, order_upds, oversell = apply_order_stock_events(post_orders, st["ledger"], unit_costs)
    if new_entries:
        payload = []
        for idx, e in enumerate(new_entries, 1):
            pid = st["sku_to_prod_id"].get(e["sku"])
            if not pid:
                continue
            payload.append({
                "Mã giao dịch kho": f"TK-ORD-{e['chung_tu_goc']}-{idx}",
                "SKU": [{"id": pid}],
                "Loại giao dịch": [e["loai_giao_dich"]],
                "Số lượng": e["so_luong"],
                "Đơn giá vốn": e["don_gia_von"],
                "Chứng từ gốc": e["chung_tu_goc"],
                "Thời điểm": f"{e['thoi_diem']} 12:00" if len(e["thoi_diem"]) == 10 else e["thoi_diem"],
                "Ghi chú": e["ghi_chu"],
                "Là dữ liệu thử": False,
            })
        if payload:
            repo.create("the_kho", payload)
    if order_upds:
        ord_rid = {o["ma_don"]: o["record_id"] for o in post_orders}
        upd = {ord_rid[u["ma_don"]]: {"Trạng thái kho": [u["trang_thai_kho"]]}
               for u in order_upds if u["ma_don"] in ord_rid}
        if upd:
            repo.update("don_hang", upd)
    return {"entries": len(new_entries), "orders_updated": len(order_upds), "oversell": oversell}


def job_receipts_and_backfill(repo: BaseRepo | None = None) -> dict:
    """TR-MK-02: Đồng bộ phiếu nhập kho hậu cutover vào the_kho & tự xuất bán bù đơn Chờ xuất bù."""
    from .inventory import backfill_pending_orders, load_base_inventory_state
    from .purchasing import evaluate_receipt_against_po
    from .reports import load_base_orders
    repo = repo or BaseRepo()
    st = load_base_inventory_state(repo)
    recs = repo.list_records("phieu_nhap_kho")
    af = ROOT / "data" / "seed" / "_anchor_date.txt"
    cutover = af.read_text(encoding="utf-8").strip() if af.exists() else ""
    seen_tk = {(r["loai_giao_dich"], r["chung_tu_goc"], r["sku"]) for r in st["ledger"]}
    unit_costs = {p["sku"]: p["gia_von"] for p in st["products"]}
    po_item_price = {(it["so_po"], it["sku"]): int(it.get("don_gia") or 0) for it in st["po_items"]}
    new_tk = []
    for r in recs:
        so_phieu = r.get("Số phiếu") or ""
        p_link = r.get("PO") or []
        po_no = st["po_id_to_no"].get(p_link[0].get("id")) if p_link and isinstance(p_link[0], dict) else ""
        sku = st["prod_id_to_sku"].get((r.get("SKU") or [{}])[0].get("id")) if isinstance(r.get("SKU"), list) else None
        q_ok = int(r.get("Số lượng thực nhận") or 0)
        ngay = str(r.get("Ngày nhận") or "")[:10]
        if not sku or not so_phieu or q_ok <= 0 or ngay <= cutover:
            continue
        if ("Nhập mua", so_phieu, sku) in seen_tk:
            continue
        seen_tk.add(("Nhập mua", so_phieu, sku))
        pid = st["sku_to_prod_id"][sku]
        new_tk.append({
            "Mã giao dịch kho": f"TK-PNK-{so_phieu}-{sku}",
            "SKU": [{"id": pid}],
            "Loại giao dịch": ["Nhập mua"],
            "Số lượng": q_ok,
            "Đơn giá vốn": po_item_price.get((po_no, sku)) or unit_costs.get(sku, 0),
            "Chứng từ gốc": so_phieu,
            "Thời điểm": f"{ngay} 09:00",
            "Ghi chú": f"Nhập kho từ {so_phieu}",
            "Là dữ liệu thử": bool(r.get("Là dữ liệu thử")),
        })
    if new_tk:
        repo.create("the_kho", new_tk)
        st = load_base_inventory_state(repo)
    orders, _, _ = load_base_orders(repo)
    pending = [o for o in orders if o.get("trang_thai_kho") == "Chờ xuất bù"]
    bf_entries, bf_upds = backfill_pending_orders(pending, st["ledger"], unit_costs)
    if bf_entries:
        payload = [{
            "Mã giao dịch kho": f"TK-BU-{e['chung_tu_goc']}",
            "SKU": [{"id": st["sku_to_prod_id"][e["sku"]]}],
            "Loại giao dịch": ["Xuất bán"],
            "Số lượng": e["so_luong"],
            "Đơn giá vốn": e["don_gia_von"],
            "Chứng từ gốc": e["chung_tu_goc"],
            "Thời điểm": f"{e['thoi_diem']} 12:00" if len(e["thoi_diem"]) == 10 else e["thoi_diem"],
            "Ghi chú": e["ghi_chu"],
            "Là dữ liệu thử": False,
        } for e in bf_entries if e["sku"] in st["sku_to_prod_id"]]
        if payload:
            repo.create("the_kho", payload)
        ord_rid = {o["ma_don"]: o["record_id"] for o in pending}
        upd = {ord_rid[u["ma_don"]]: {"Trạng thái kho": [u["trang_thai_kho"]]}
               for u in bf_upds if u["ma_don"] in ord_rid}
        if upd:
            repo.update("don_hang", upd)
    return {"receipts_posted": len(new_tk), "backfilled": len(bf_upds)}


def job_mk_approval(repo: BaseRepo | None = None) -> dict:
    from .approval import sync_mk_status
    return sync_mk_status(repo or BaseRepo(), log=_info)


JOB_FUNCS = {"TR-01": job_inbox, "TR-03": job_bank, "TR-04": job_orders, "TR-05": job_approval,
             "SC-01": job_daily_report, "SC-02": job_payables,
             "SC-MK-01": job_replenishment, "TR-MK-01": job_stock_orders,
             "TR-MK-02": job_receipts_and_backfill, "TR-MK-03": job_mk_approval}


def _safe(code: str):
    def run():
        try:
            out = JOB_FUNCS[code]()
            if out:
                log.info("%s xong: %s", code, str(out)[:300])
        except Exception:  # noqa: BLE001 — lỗi một lần chạy không làm dừng lịch
            log.exception("%s lỗi", code)
    return run


def build_scheduler() -> BlockingScheduler:
    tz = load_settings().timezone or "Asia/Bangkok"
    sched = BlockingScheduler(timezone=tz, job_defaults={"coalesce": True, "max_instances": 1,
                                                         "misfire_grace_time": 300})
    for code, (desc, kind, kw) in JOB_SPECS.items():
        trig = IntervalTrigger(**kw, timezone=tz) if kind == "interval" else CronTrigger(**kw, timezone=tz)
        sched.add_job(_safe(code), trig, id=code, name=f"{code} {desc}")
    return sched
