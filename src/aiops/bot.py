"""Bot Lark "Mẫu Xanh AI Ops" qua long connection (WebSocket, lark-oapi) — không cần URL công khai.

- im.message.receive_v1: lệnh /trogiup, /baocao, /doisoat, /hoadon (văn bản hoặc file .txt), /gopy → trả lời bằng
  thẻ tương tác (reply vào đúng tin nhắn). Tin không phải lệnh: bỏ qua trong nhóm, nhắc /trogiup trong chat riêng.
- approval_instance (sự kiện v1, nếu Lark đẩy về): cập nhật "Trạng thái duyệt" ngay (TR-05). Scheduler vẫn quét 1 phút.
- Xử lý tuần tự trong một luồng nền (AI chạy 1 lời gọi tại một thời điểm); handler sự kiện trả về ngay.
- Ghi nhật ký vào logs/bot.log; tim đập (heartbeat) ở logs/bot.heartbeat để script kiểm tra biết bot đang chạy.
"""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
from collections import OrderedDict
from datetime import datetime

import lark_oapi as lark

from . import bot_commands
from .base_repo import BaseRepo
from .config import ROOT, load_settings
from .lark_client import request, request_raw

LOG_DIR = ROOT / "logs"
HEARTBEAT = LOG_DIR / "bot.heartbeat"
log = logging.getLogger("aiops.bot")

_q: "queue.Queue[tuple[str, dict]]" = queue.Queue()
_seen: "OrderedDict[str, float]" = OrderedDict()
_seen_lock = threading.Lock()


def _first_time(key: str) -> bool:
    with _seen_lock:
        if key in _seen:
            return False
        _seen[key] = time.time()
        while len(_seen) > 2000:
            _seen.popitem(last=False)
        return True


# ---------- gửi tin ----------
def reply(message_id: str, kind: str, payload) -> dict:
    if kind == "card":
        body = {"msg_type": "interactive", "content": json.dumps(payload, ensure_ascii=False)}
    else:
        body = {"msg_type": "text", "content": json.dumps({"text": str(payload)}, ensure_ascii=False)}
    r = request("POST", f"/open-apis/im/v1/messages/{message_id}/reply", body=body)
    if r.get("code") != 0:
        log.error("Trả lời %s lỗi %s: %s", message_id, r.get("code"), r.get("msg"))
    return r


def send_to_chat(chat_id: str, kind: str, payload) -> dict:
    if kind == "card":
        body = {"receive_id": chat_id, "msg_type": "interactive", "content": json.dumps(payload, ensure_ascii=False)}
    else:
        body = {"receive_id": chat_id, "msg_type": "text", "content": json.dumps({"text": str(payload)}, ensure_ascii=False)}
    r = request("POST", "/open-apis/im/v1/messages", body=body, query={"receive_id_type": "chat_id"})
    if r.get("code") != 0:
        log.error("Gửi tin vào %s lỗi %s: %s", chat_id, r.get("code"), r.get("msg"))
    return r


# ---------- đọc nội dung tin ----------
def message_text(msg_type: str, content: str, message_id: str) -> str:
    try:
        c = json.loads(content or "{}")
    except json.JSONDecodeError:
        return ""
    if msg_type == "text":
        return c.get("text", "")
    if msg_type == "post":
        body = c if "content" in c else next(iter(c.values()), {}) if c else {}
        parts = [body.get("title", "")]
        for line in body.get("content", []):
            parts.append("".join(e.get("text", "") for e in line if e.get("tag") in ("text", "a", "md")))
        return "\n".join(p for p in parts if p).strip()
    if msg_type == "file":
        name = c.get("file_name", "")
        if not name.lower().endswith(".txt"):
            return "/hoadon " + f"(file {name} không phải .txt)"
        raw = request_raw("GET", f"/open-apis/im/v1/messages/{message_id}/resources/{c['file_key']}",
                          query={"type": "file"})
        return "/hoadon " + raw.decode("utf-8", "replace")
    return ""


# ---------- xử lý ----------
def process_message(repo: BaseRepo, ev: dict) -> None:
    t0 = time.time()
    text = message_text(ev["msg_type"], ev["content"], ev["message_id"])
    cmd, _ = bot_commands.parse_command(text)
    if not cmd:
        if ev["chat_type"] == "p2p":
            reply(ev["message_id"], "text", "Mình chưa hiểu tin này. Gõ /trogiup để xem các lệnh.")
        return
    if cmd == "/hoadon":
        reply(ev["message_id"], "text", "Đang đọc hóa đơn…")
    elif cmd == "/gopy":
        reply(ev["message_id"], "text", "Đang chuẩn hóa góp ý…")
    from .approval import submit_record
    try:
        _, replies = bot_commands.handle(repo, text, submit_approval=lambda rid: submit_record(repo, rid))
    except Exception as e:  # noqa: BLE001 — báo lỗi cho người dùng thay vì im lặng
        log.exception("Lỗi xử lý %s", cmd)
        replies = [("text", f"Xin lỗi, xử lý {cmd} bị lỗi: {str(e)[:200]}")]
    for kind, payload in replies:
        reply(ev["message_id"], kind, payload)
    log.info("%s xong trong %.1f s", cmd, time.time() - t0)


def process_approval(repo: BaseRepo, ev: dict) -> None:
    from .approval import apply_event
    changed = apply_event(repo, ev.get("instance_code", ""), ev.get("status", ""))
    log.info("Sự kiện phê duyệt %s %s → cập nhật Base: %s", ev.get("instance_code"), ev.get("status"), changed)


def worker() -> None:
    repo = BaseRepo()
    while True:
        kind, ev = _q.get()
        try:
            if kind == "message":
                process_message(repo, ev)
            elif kind == "approval":
                process_approval(repo, ev)
        except Exception:  # noqa: BLE001
            log.exception("Lỗi worker")
        finally:
            _q.task_done()


# ---------- handler sự kiện (trả về ngay) ----------
def on_message(data) -> None:
    m, s = data.event.message, data.event.sender
    if s and s.sender_type == "app":
        return
    if not _first_time(m.message_id):
        return
    _q.put(("message", {"message_id": m.message_id, "chat_id": m.chat_id, "chat_type": m.chat_type,
                        "msg_type": m.message_type, "content": m.content}))


def on_approval(data) -> None:
    ev = data.event or {}
    if isinstance(ev, dict) and ev.get("instance_code") and _first_time(f"apv:{ev.get('uuid') or ''}"
                                                                         f"{ev['instance_code']}:{ev.get('status')}"):
        _q.put(("approval", ev))


def _heartbeat() -> None:
    import os
    while True:
        HEARTBEAT.write_text(f"{datetime.now().isoformat(timespec='seconds')} {os.getpid()}", encoding="utf-8")
        time.sleep(10)


def _pid_running(pid: int) -> bool:
    import os
    import subprocess
    if os.name == "nt":  # không dùng os.kill(pid, 0) trên Windows (sẽ kết thúc tiến trình)
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True,
                             errors="replace").stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def bot_alive(max_age_s: int = 30) -> bool:
    """Bot đang chạy: heartbeat mới (≤ 30 s) và tiến trình ghi heartbeat vẫn còn."""
    try:
        ts, pid = HEARTBEAT.read_text(encoding="utf-8").split()
        fresh = (datetime.now() - datetime.fromisoformat(ts)).total_seconds() < max_age_s
        return fresh and _pid_running(int(pid))
    except (OSError, ValueError):
        return False


def run() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8"), logging.StreamHandler()])
    s = load_settings()
    handler = (lark.EventDispatcherHandler.builder("", "")
               .register_p2_im_message_receive_v1(on_message)
               .register_p1_customized_event("approval_instance", on_approval)
               .build())
    threading.Thread(target=worker, daemon=True, name="bot-worker").start()
    threading.Thread(target=_heartbeat, daemon=True, name="bot-heartbeat").start()
    log.info("Bot Mẫu Xanh AI Ops khởi động (long connection)")
    cli = lark.ws.Client(s.lark_app_id, s.lark_app_secret, event_handler=handler, domain=s.lark_domain,
                         log_level=lark.LogLevel.WARNING)
    cli.start()
