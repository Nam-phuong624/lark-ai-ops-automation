"""Đồng bộ sổ ghi lời gọi AI (.ai_cache/calls.jsonl) lên bảng nhat_ky_ai: mỗi lần gọi thật = 1 dòng (TC-AI-04)."""
from __future__ import annotations

from datetime import datetime

from . import claude_runner
from .base_repo import BaseRepo


def sync_ai_log(repo: BaseRepo, verdicts: dict[str, str] | None = None) -> int:
    """Tạo dòng còn thiếu; cập nhật 'Kết quả đúng' theo verdicts {call_id: 'Đúng'|'Sai'}. Trả số dòng tạo mới."""
    verdicts = verdicts or {}
    have = {r.get("Mã lần gọi"): r for r in repo.list_records("nhat_ky_ai", fields=["Mã lần gọi", "Kết quả đúng"])}
    new = []
    for e in claude_runner.ledger_entries():
        if e["call_id"] in have:
            continue
        t = datetime.fromisoformat(e["time"]).astimezone()
        new.append({k: v for k, v in {
            "Mã lần gọi": e["call_id"], "Thời gian": t.strftime("%Y-%m-%d %H:%M"), "Tác vụ": [e["task"]],
            "Tóm tắt đầu vào": e.get("input_preview", "")[:200], "Kết quả JSON": e.get("result", ""),
            "Độ tin cậy": e.get("confidence"), "Model": e.get("model"), "Phiên bản prompt": e.get("prompt_version"),
            "Thời gian xử lý (ms)": e.get("ms"),
            "Kết quả đúng": [verdicts.get(e["call_id"], "Chưa kiểm")] if e.get("ok") else ["Sai"],
            "Lỗi": e.get("error") or None}.items() if v not in (None, "")})
    if new:
        repo.create("nhat_ky_ai", new)
    if verdicts:
        upd = {r["record_id"]: {"Kết quả đúng": [verdicts[cid]]} for cid, r in have.items()
               if cid in verdicts and (r.get("Kết quả đúng") or [None])[0] != verdicts[cid]}
        if upd:
            repo.update("nhat_ky_ai", upd)
    return len(new)
