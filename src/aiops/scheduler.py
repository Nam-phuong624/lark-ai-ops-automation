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


JOB_FUNCS = {"TR-01": job_inbox, "TR-03": job_bank, "TR-04": job_orders, "TR-05": job_approval,
             "SC-01": job_daily_report, "SC-02": job_payables}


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
