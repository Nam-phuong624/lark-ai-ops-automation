"""TC-BOT-01..05 và TC-BKL-01: gửi lệnh thật vào nhóm "Mẫu Xanh – AI Ops" dưới danh nghĩa người dùng (lark-cli --as user),
đọc lại phản hồi của bot qua API tin nhắn (app .env), đo thời gian và đối chiếu nội dung với Base.

Nếu bot chưa chạy (không có heartbeat), tự khởi động scripts/run_bot.py trong lúc kiểm tra rồi tắt.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time

from . import larkcli
from .backlog import REQUIRED_FIELDS
from .base_repo import BaseRepo
from .base_schema import load_ids
from .bot import HEARTBEAT, LOG_DIR, bot_alive
from .config import ROOT
from .lark_client import request
from .reports import money

REPORT_DAY = "2026-11-20"
TEST_INVOICE_KEY = "0319990011|1C26TBT|0099001"
TEST_INVOICE = """Tiêu đề email: Hóa đơn điện tử số 0099001 — Công ty TNHH Văn phòng phẩm Cánh Diều (giả lập)

HÓA ĐƠN GIÁ TRỊ GIA TĂNG — Ký hiệu: 1C26TBT — Số: 0099001 — Ngày 03 tháng 12 năm 2026
Đơn vị bán: Công ty TNHH Văn phòng phẩm Cánh Diều (giả lập) — MST: 0319990011
1. Giấy in A4 (thùng 5 ram) — Số lượng: 4 — Thành tiền: 1.200.000
2. Bút bi xanh (hộp 20 cây) — Số lượng: 5 — Thành tiền: 300.000
Cộng tiền hàng: 1.500.000
Thuế suất GTGT: 8% — Tiền thuế: 120.000 — Tổng thanh toán: 1.620.000"""
FEEDBACK = "Mỗi sáng em copy số đơn từ 3 sàn sang Excel mất 20 phút"


def _texts(node) -> list[str]:
    if isinstance(node, str):
        try:
            return _texts(json.loads(node)) if node.strip()[:1] in "{[" else [node]
        except json.JSONDecodeError:
            return [node]
    if isinstance(node, dict):
        return [t for v in node.values() for t in _texts(v)]
    if isinstance(node, list):
        return [t for v in node for t in _texts(v)]
    return [str(node)] if isinstance(node, (int, float)) else []


def card_text(msg: dict) -> str:
    return "\n".join(_texts((msg.get("body") or {}).get("content", "")))


def bot_replies(chat_id: str, parent_id: str, since_s: int) -> list[dict]:
    out, page = [], None
    while True:
        q = {"container_id_type": "chat", "container_id": chat_id, "start_time": str(since_s),
             "sort_type": "ByCreateTimeAsc", "page_size": "50"}
        if page:
            q["page_token"] = page
        r = request("GET", "/open-apis/im/v1/messages", query=q)
        if r.get("code") != 0:
            raise RuntimeError(f"Đọc tin nhắn lỗi {r.get('code')}: {r.get('msg')}")
        out += [m for m in r["data"].get("items") or []
                if m.get("parent_id") == parent_id and (m.get("sender") or {}).get("sender_type") == "app"]
        if not r["data"].get("has_more"):
            return out
        page = r["data"].get("page_token")


def send_and_wait(chat_id: str, text: str, timeout_s: int) -> tuple[float | None, dict | None, list[dict]]:
    """Gửi tin dưới danh nghĩa người dùng; chờ thẻ trả lời (interactive) của bot. Trả (giây, thẻ, mọi trả lời)."""
    r = larkcli.run("im", "+messages-send", "--chat-id", chat_id, "--text", text, as_="user")
    d = r.get("data") or {}
    mid = d.get("message_id")
    sent_ms = _ms(d.get("create_time"))
    if not mid:
        raise RuntimeError(f"Gửi tin không trả message_id: {str(r)[:200]}")
    since = sent_ms // 1000 - 5
    deadline = time.time() + timeout_s + 30
    replies: list[dict] = []
    while time.time() < deadline:
        time.sleep(2)
        replies = bot_replies(chat_id, mid, since)
        final = [m for m in replies if m.get("msg_type") == "interactive"]
        if final:
            return (int(final[0]["create_time"]) - sent_ms) / 1000, final[0], replies
        if replies and all(m.get("msg_type") == "text" for m in replies) and not text.startswith(("/hoadon", "/gopy")):
            return (int(replies[0]["create_time"]) - sent_ms) / 1000, replies[0], replies
    return None, None, replies


def _ms(v) -> int:
    """create_time của lark-cli có thể là ms hoặc chuỗi 'yyyy-mm-dd HH:MM:SS' (giờ máy)."""
    if v is None or v == "":
        return int(time.time() * 1000)
    s = str(v)
    if s.isdigit():
        return int(s)
    from datetime import datetime
    return int(datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").timestamp() * 1000)


def _ensure_bot():
    if bot_alive():
        return None
    LOG_DIR.mkdir(exist_ok=True)
    out = (LOG_DIR / "bot_check.out").open("w", encoding="utf-8")
    p = subprocess.Popen([sys.executable, str(ROOT / "scripts" / "run_bot.py")], cwd=ROOT, stdout=out,
                         stderr=subprocess.STDOUT, env={**__import__("os").environ, "PYTHONUTF8": "1"})
    for _ in range(30):
        time.sleep(1)
        if bot_alive():
            time.sleep(4)  # chờ long connection sẵn sàng
            return p
    stop_bot(p)
    raise RuntimeError("Không khởi động được bot (xem logs/bot_check.out)")


def stop_bot(p) -> None:
    """Tắt bot do script kiểm tra bật, xóa heartbeat để lần kiểm tra sau không tưởng bot còn chạy."""
    if p:
        p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()
        HEARTBEAT.unlink(missing_ok=True)


def check_bot(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    chat_id = load_ids()["chat"]["chat_id"]
    proc = _ensure_bot()
    res = []
    try:
        # TC-BOT-01 /trogiup
        dt, m, _ = send_and_wait(chat_id, "/trogiup", 30)
        txt = card_text(m) if m else ""
        ok = dt is not None and dt <= 30 and all(c in txt for c in ("/baocao", "/doisoat", "/hoadon", "/gopy", "/trogiup"))
        res.append(("TC-BOT-01", ok, f"/trogiup trả thẻ sau {dt}s, đủ 5 lệnh: {ok}"))

        # TC-BOT-02 /baocao <ngày>
        f = json.dumps({"logic": "and", "conditions": [["Khóa", "intersects", REPORT_DAY]]})
        rows = [r for r in repo.list_records("bao_cao_ngay", filter_json=f) if str(r.get("Khóa")).startswith(REPORT_DAY)]
        ch = [r for r in rows if (r.get("Kênh") or [None])[0] != "Tất cả"]
        al = next((r for r in rows if (r.get("Kênh") or [None])[0] == "Tất cả"), {})
        exp = [money(sum(int(r.get("Doanh thu thuần") or 0) for r in ch)),
               f"{sum(int(r.get('Số đơn') or 0) for r in ch)} đơn", money(int(al.get("Tiền vào") or 0)), REPORT_DAY]
        dt, m, _ = send_and_wait(chat_id, f"/baocao {REPORT_DAY}", 30)
        txt = card_text(m) if m else ""
        miss = [e for e in exp if e not in txt]
        res.append(("TC-BOT-02", dt is not None and dt <= 30 and not miss and len(ch) == 4,
                    f"/baocao {REPORT_DAY} sau {dt}s; khớp bao_cao_ngay (thiếu: {miss or 0})"))

        # TC-BOT-03 /doisoat
        txs = repo.list_records("giao_dich_ngan_hang", fields=["Trạng thái đối soát"])
        cnt = {}
        for t in txs:
            k = (t.get("Trạng thái đối soát") or ["Chưa đối soát"])[0]
            cnt[k] = cnt.get(k, 0) + 1
        exp = [f"{k}: {cnt.get(k, 0)}" for k in ("Khớp", "Lệch", "Không tìm thấy", "Cần kiểm tra")]
        dt, m, _ = send_and_wait(chat_id, "/doisoat", 30)
        txt = card_text(m) if m else ""
        miss = [e for e in exp if e not in txt]
        res.append(("TC-BOT-03", dt is not None and dt <= 30 and not miss and cnt.get("Lệch", 0) > 0,
                    f"/doisoat sau {dt}s; số liệu {exp} (thiếu: {miss or 0})"))

        # TC-BOT-04 /hoadon (AI qua claude -p)
        filt = json.dumps({"logic": "and", "conditions": [["Khóa hóa đơn", "==", TEST_INVOICE_KEY]]},
                          ensure_ascii=False)
        old = repo.list_records("hoa_don", filter_json=filt)
        if old:  # để lần kiểm tra nào cũng là "hóa đơn mới"
            repo.delete("hoa_don", [r["record_id"] for r in old])
        dt, m, replies = send_and_wait(chat_id, f"/hoadon {TEST_INVOICE}", 90)
        txt = card_text(m) if m else ""
        recs = repo.list_records("hoa_don", filter_json=filt)
        rec = recs[0] if recs else {}
        early = any(r.get("msg_type") == "text" and "Đang đọc hóa đơn" in card_text(r) for r in replies)
        ok = (dt is not None and dt <= 90 and early and "0099001" in txt and money(1_620_000) in txt
              and rec.get("Tổng tiền") == 1_620_000 and (rec.get("Nguồn") or [None])[0] == "Bot"
              and (rec.get("Trạng thái duyệt") or [None])[0] == "Không cần duyệt")
        res.append(("TC-BOT-04", ok, f"/hoadon sau {dt}s; tin 'Đang đọc hóa đơn…': {early}; Base có HĐ 0099001 "
                                     f"tổng {rec.get('Tổng tiền')} nguồn {rec.get('Nguồn')}"))

        # TC-BOT-05 /gopy + TC-BKL-01
        dt, m, _ = send_and_wait(chat_id, f"/gopy {FEEDBACK}", 90)
        txt = card_text(m) if m else ""
        items = repo.list_records("yeu_cau_tu_dong_hoa")
        code = next((i.get("Mã hạng mục") for i in sorted(items, key=lambda i: i.get("Mã hạng mục") or "",
                                                           reverse=True) if i.get("Mã hạng mục") in txt), None)
        item = next((i for i in items if i.get("Mã hạng mục") == code), {})
        res.append(("TC-BOT-05", dt is not None and dt <= 90 and bool(code),
                    f"/gopy sau {dt}s; thẻ xác nhận mã hạng mục {code}"))
        missing = [f for f in REQUIRED_FIELDS if item.get(f) in (None, "", [])]
        sel = lambda f: (item.get(f) or [None])[0]  # noqa: E731
        ok = bool(item) and not missing and sel("Nguồn") == "Góp ý bot" and sel("Trạng thái") == "Đề xuất"
        res.append(("TC-BKL-01", ok, f"hạng mục {code}: nguồn {sel('Nguồn')}, trạng thái {sel('Trạng thái')}, "
                                     f"{item.get('Số lần mỗi tuần')} lần/tuần × {item.get('Phút mỗi lần')} phút; "
                                     f"thiếu trường: {missing or 0}"))
        # giữ bảng gọn: xóa bản trùng cũ do các lần kiểm tra trước tạo (cùng tên, nguồn Góp ý bot)
        if item:
            dup = [i["record_id"] for i in items if i.get("Mã hạng mục") != code and (i.get("Nguồn") or [None])[0]
                   == "Góp ý bot" and i.get("Tên hạng mục") == item.get("Tên hạng mục")]
            if dup:
                repo.delete("yeu_cau_tu_dong_hoa", dup)
    finally:
        stop_bot(proc)
    return res
