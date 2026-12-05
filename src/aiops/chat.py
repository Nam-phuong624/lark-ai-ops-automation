"""Nhóm chat "Mẫu Xanh – AI Ops": tạo (idempotent) bằng danh tính người dùng qua lark-cli, mời bot của app .env,
và lấy open_id của người dùng *theo app .env* (open_id khác nhau giữa các app) qua danh sách thành viên nhóm.

Kết quả lưu ở config/base_ids.json (khóa "chat"): chat_id, owner_open_id_app (open_id theo app .env).
"""
from __future__ import annotations

import time

from . import larkcli
from .base_schema import load_ids, save_ids
from .config import load_settings
from .lark_client import request


def chat_name() -> str:
    return load_settings().report_chat_name or "Mẫu Xanh – AI Ops"


def find_chat_id(name: str) -> str | None:
    """Tìm nhóm theo tên chính xác mà bot app .env đang ở trong (GET /im/v1/chats, tenant token)."""
    page = None
    while True:
        q = {"page_size": "100"}
        if page:
            q["page_token"] = page
        r = request("GET", "/open-apis/im/v1/chats", query=q)
        if r.get("code") != 0:
            raise RuntimeError(f"Liệt kê nhóm của bot lỗi {r.get('code')}: {r.get('msg')}")
        for it in r["data"].get("items") or []:
            if it.get("name") == name:
                return it["chat_id"]
        if not r["data"].get("has_more"):
            return None
        page = r["data"].get("page_token")


def ensure_chat(log=print) -> str:
    name = chat_name()
    assert name.startswith("Mẫu Xanh"), "Chỉ được tạo nhóm của dự án"
    cid = find_chat_id(name)
    if cid:
        return cid
    app_id = load_settings().lark_app_id
    larkcli.run("im", "+chat-create", "--name", name, "--description", "Nhóm vận hành tự động hóa AI của Mẫu Xanh",
                "--bots", app_id, "--format", "json", as_="user")
    for _ in range(10):  # danh sách nhóm của bot cập nhật trễ vài giây
        cid = find_chat_id(name)
        if cid:
            break
        time.sleep(2)
    if not cid:
        raise RuntimeError("Đã tạo nhóm nhưng bot app .env chưa thấy nhóm")
    log(f"  + tạo nhóm chat '{name}' và mời bot")
    return cid


def member_open_ids(chat_id: str) -> list[dict]:
    out, page = [], None
    while True:
        q = {"member_id_type": "open_id", "page_size": "100"}
        if page:
            q["page_token"] = page
        r = request("GET", f"/open-apis/im/v1/chats/{chat_id}/members", query=q)
        if r.get("code") != 0:
            raise RuntimeError(f"Liệt kê thành viên lỗi {r.get('code')}: {r.get('msg')}")
        out += r["data"].get("items") or []
        if not r["data"].get("has_more"):
            return out
        page = r["data"].get("page_token")


def ensure_chat_info(log=print) -> dict:
    """Trả {"chat_id", "owner_open_id_app"} — lưu lại trong config/base_ids.json."""
    ids = load_ids()
    info = ids.get("chat") or {}
    cid = ensure_chat(log)
    if info.get("chat_id") == cid and info.get("owner_open_id_app"):
        return info
    r = request("GET", f"/open-apis/im/v1/chats/{cid}", query={"user_id_type": "open_id"})
    if r.get("code") != 0:
        raise RuntimeError(f"Đọc thông tin nhóm lỗi {r.get('code')}: {r.get('msg')}")
    owner = r["data"].get("owner_id")
    if not owner or not str(owner).startswith("ou_"):
        members = member_open_ids(cid)
        owner = members[0]["member_id"] if len(members) == 1 else None
    if not owner:
        raise RuntimeError("Không xác định được open_id của người dùng theo app .env")
    info = {"chat_id": cid, "owner_open_id_app": owner}
    ids["chat"] = info
    save_ids(ids)
    return info
