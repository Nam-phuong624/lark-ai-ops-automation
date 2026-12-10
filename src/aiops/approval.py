"""P7 — Lark Approval "Mẫu Xanh – Duyệt chi hóa đơn" (US-05, BR-01, TR-05).

- Định nghĩa: tạo một lần qua POST /open-apis/approval/v4/approvals bằng app .env (tenant token). Định nghĩa tạo qua
  API không xóa được, nên approval_code được lưu ở config/base_ids.json ("approval") và lần chạy sau chỉ kiểm tra lại.
- Phiếu: POST /open-apis/approval/v4/instances cho hóa đơn "Chờ duyệt" chưa có "Mã phiếu duyệt"; uuid suy ra từ
  "Khóa hóa đơn" + record_id nên gọi lại không tạo phiếu trùng (lỗi 60012 → đọc phiếu theo uuid).
- Trạng thái: GET /open-apis/approval/v4/instances/:code cho các phiếu chưa kết thúc → cập nhật "Trạng thái duyệt"
  (chạy mỗi phút trong scheduler; bot nhận thêm sự kiện approval_instance nếu Lark đẩy về).
"""
from __future__ import annotations

import json
import uuid as uuidlib

from .base_repo import BaseRepo
from .base_schema import load_ids, save_ids
from .config import load_settings
from .invoice_ai import approval_check
from .lark_client import request

APPROVAL_NAME = "Mẫu Xanh – Duyệt chi hóa đơn"
UUID_NS = uuidlib.UUID("6f1b3c2e-6a0d-4d1e-9b7a-4d61a7c0b0a1")
# trạng thái phiếu Lark → "Trạng thái duyệt" trên Base (None = giữ "Chờ duyệt")
STATUS_MAP = {"PENDING": None, "APPROVED": "Đã duyệt", "REJECTED": "Từ chối", "CANCELED": "Từ chối",
              "DELETED": "Từ chối", "REVERTED": "Từ chối"}
WIDGETS = [  # (id, loại, nhãn hiển thị, bắt buộc)
    ("khoa_hoa_don", "input", "Khóa hóa đơn (MST|Ký hiệu|Số)", True),
    ("so_hoa_don", "input", "Số hóa đơn", True),
    ("nha_cung_cap", "input", "Nhà cung cấp", True),
    ("tong_tien", "number", "Tổng tiền (VND)", True),
    ("danh_muc", "input", "Danh mục chi phí", True),
    ("ly_do", "textarea", "Lý do cần duyệt", True),
]


class ApprovalError(RuntimeError):
    pass


def _ok(r: dict, what: str) -> dict:
    if r.get("code") != 0:
        raise ApprovalError(f"{what} lỗi {r.get('code')}: {r.get('msg')}")
    return r.get("data") or {}


def definition_body(approver_open_id: str) -> dict:
    """Thân yêu cầu tạo định nghĩa (đặc tả: server-docs/approval-v4/approval/create)."""
    texts = {"@i18n@approval_name": APPROVAL_NAME,
             "@i18n@approval_desc": "Duyệt chi hóa đơn đầu vào theo BR-01 (≥ 5 triệu, tin cậy AI < 0,80 hoặc thiếu MST)",
             "@i18n@node_approve": "Kế toán trưởng duyệt"}
    form = []
    for wid, wtype, label, req in WIDGETS:
        key = f"@i18n@w_{wid}"
        texts[key] = label
        form.append({"id": wid, "type": wtype, "required": req, "name": key})
    i18n = [{"locale": loc, "is_default": loc == "en-US",
             "texts": [{"key": k, "value": v} for k, v in texts.items()]} for loc in ("en-US", "zh-CN")]
    return {
        "approval_name": "@i18n@approval_name",
        "description": "@i18n@approval_desc",
        "viewers": [{"viewer_type": "TENANT"}],
        "form": {"form_content": json.dumps(form, ensure_ascii=False)},
        "node_list": [
            {"id": "START"},
            {"id": "approve_chief_accountant", "name": "@i18n@node_approve", "node_type": "AND",
             "approver": [{"type": "Personal", "user_id": approver_open_id}],
             "starter_assignee": "STARTER"},
            {"id": "END"},
        ],
        "settings": {"revert_interval": 0, "revert_option": 0, "reject_option": 0, "quick_approval_option": 1},
        "config": {"can_update_viewer": False, "can_update_form": False, "can_update_process": False,
                   "can_update_revert": False},
        "icon": 0,
        "i18n_resources": i18n,
    }


def get_definition(code: str) -> dict:
    return _ok(request("GET", f"/open-apis/approval/v4/approvals/{code}", query={"locale": "en-US"}),
               "Đọc định nghĩa phê duyệt")


def ensure_definition(approver_open_id: str, log=print) -> str:
    ids = load_ids()
    info = ids.get("approval") or {}
    if info.get("approval_code"):
        d = get_definition(info["approval_code"])
        if d.get("approval_name") != APPROVAL_NAME:
            raise ApprovalError(f"approval_code đã lưu trỏ tới '{d.get('approval_name')}'")
        return info["approval_code"]
    d = _ok(request("POST", "/open-apis/approval/v4/approvals", body=definition_body(approver_open_id),
                    query={"user_id_type": "open_id"}), "Tạo định nghĩa phê duyệt")
    code = d["approval_code"]
    ids["approval"] = {"approval_code": code, "approval_name": APPROVAL_NAME}
    save_ids(ids)
    log(f"  + tạo định nghĩa phê duyệt '{APPROVAL_NAME}' ({code})")
    sub = request("POST", f"/open-apis/approval/v4/approvals/{code}/subscribe")
    if sub.get("code") not in (0, 1390007):
        log(f"  ! đăng ký sự kiện phê duyệt lỗi {sub.get('code')}: {sub.get('msg')} (vẫn đồng bộ bằng quét 1 phút)")
    return code


# ---------- logic thuần (có test) ----------

def _sel(v):
    if isinstance(v, list):
        return v[0] if v else None
    return v


def approval_reasons(rec: dict) -> list[str]:
    """BR-01 tính lại từ bản ghi Base (để ghi lý do vào phiếu và kiểm tra TC-APV-02)."""
    s = load_settings()
    d = {"tong_tien": rec.get("Tổng tiền") or 0, "do_tin_cay": float(rec.get("Độ tin cậy AI") or 0),
         "mst_nguoi_ban": rec.get("MST người bán")}
    return approval_check(d, s.approval_threshold, s.ai_confidence_threshold)


def instance_uuid(invoice_key: str, record_id: str = "") -> str:
    """uuid ổn định theo (khóa HĐ, bản ghi): gọi lại không tạo phiếu trùng; bản ghi tạo lại (E2E) có phiếu mới."""
    return str(uuidlib.uuid5(UUID_NS, f"{invoice_key}|{record_id}" if record_id else invoice_key))


def widget_map(approval_code: str) -> dict[str, str]:
    """Lark đổi id widget khi lưu định nghĩa (giữ id của ta ở custom_id) → ánh xạ custom_id → id thật (có lưu đệm)."""
    ids = load_ids()
    info = ids.setdefault("approval", {})
    if info.get("approval_code") == approval_code and info.get("widgets"):
        return info["widgets"]
    form = json.loads(get_definition(approval_code).get("form") or "[]")
    wm = {w["custom_id"]: w["id"] for w in form if w.get("custom_id")}
    missing = [wid for wid, *_ in WIDGETS if wid not in wm]
    if missing:
        raise ApprovalError(f"Định nghĩa thiếu widget {missing}")
    info["widgets"] = wm
    save_ids(ids)
    return wm


def form_values(rec: dict, wmap: dict[str, str] | None = None) -> list[dict]:
    reasons = approval_reasons(rec) or ["Được đánh dấu Chờ duyệt khi nhập"]
    vals = {"khoa_hoa_don": rec.get("Khóa hóa đơn") or "", "so_hoa_don": rec.get("Số hóa đơn") or "(trống)",
            "nha_cung_cap": rec.get("Nhà cung cấp") or "(trống)", "tong_tien": int(rec.get("Tổng tiền") or 0),
            "danh_muc": _sel(rec.get("Danh mục chi phí")) or "(trống)", "ly_do": "; ".join(reasons)}
    wmap = wmap or {}
    return [{"id": wmap.get(wid, wid), "type": wtype, "value": vals[wid]} for wid, wtype, *_ in WIDGETS]


def status_updates(records: list[dict], statuses: dict[str, str]) -> dict[str, dict]:
    """records: hóa đơn có mã phiếu; statuses: mã phiếu → trạng thái Lark. Trả cập nhật cần ghi Base."""
    out = {}
    for r in records:
        code = r.get("Mã phiếu duyệt")
        if not code or code not in statuses:
            continue
        new = STATUS_MAP.get(statuses[code])
        if new and _sel(r.get("Trạng thái duyệt")) != new:
            out[r["record_id"]] = {"Trạng thái duyệt": [new]}
    return out


# ---------- thao tác Lark ----------

def cancel_instance(approval_code: str, instance_code: str, initiator_open_id: str) -> dict:
    """Rút phiếu (dọn dữ liệu thử E2E)."""
    return request("POST", "/open-apis/approval/v4/instances/cancel", query={"user_id_type": "open_id"},
                   body={"approval_code": approval_code, "instance_code": instance_code, "user_id": initiator_open_id})


def get_instance(code_or_uuid: str) -> dict:
    return _ok(request("GET", f"/open-apis/approval/v4/instances/{code_or_uuid}"), "Đọc phiếu duyệt")


def create_instance(approval_code: str, initiator_open_id: str, rec: dict) -> str:
    u = instance_uuid(rec["Khóa hóa đơn"], rec.get("record_id", ""))
    body = {"approval_code": approval_code, "open_id": initiator_open_id, "uuid": u,
            "form": json.dumps(form_values(rec, widget_map(approval_code)), ensure_ascii=False)}
    r = request("POST", "/open-apis/approval/v4/instances", body=body)
    if r.get("code") == 0:
        return r["data"]["instance_code"]
    if r.get("code") == 60012:  # uuid đã dùng → phiếu đã tạo ở lần chạy trước
        return get_instance(u)["instance_code"]
    raise ApprovalError(f"Tạo phiếu duyệt lỗi {r.get('code')}: {r.get('msg')}")


INVOICE_FIELDS = ["Khóa hóa đơn", "Số hóa đơn", "Nhà cung cấp", "MST người bán", "Tổng tiền", "Danh mục chi phí",
                  "Độ tin cậy AI", "Trạng thái duyệt", "Mã phiếu duyệt"]


def submit_pending(repo: BaseRepo, approval_code: str, initiator_open_id: str, log=print) -> int:
    recs = repo.list_records("hoa_don", fields=INVOICE_FIELDS)
    todo = [r for r in recs if _sel(r.get("Trạng thái duyệt")) == "Chờ duyệt" and not r.get("Mã phiếu duyệt")]
    for r in todo:
        code = create_instance(approval_code, initiator_open_id, r)
        repo.update("hoa_don", {r["record_id"]: {"Mã phiếu duyệt": code}})
        log(f"  + phiếu {code[:8]}… cho HĐ {r.get('Số hóa đơn')} ({r.get('Nhà cung cấp')})")
    return len(todo)


def sync_status(repo: BaseRepo, log=print) -> dict[str, int]:
    """Đọc trạng thái các phiếu chưa kết thúc (Base đang 'Chờ duyệt') và ghi kết quả về Base."""
    recs = [r for r in repo.list_records("hoa_don", fields=["Số hóa đơn", "Trạng thái duyệt", "Mã phiếu duyệt"])
            if r.get("Mã phiếu duyệt") and _sel(r.get("Trạng thái duyệt")) == "Chờ duyệt"]
    statuses = {r["Mã phiếu duyệt"]: get_instance(r["Mã phiếu duyệt"]).get("status") for r in recs}
    upd = status_updates(recs, statuses)
    if upd:
        repo.update("hoa_don", upd)
        for rid, f in upd.items():
            log(f"  ~ {rid}: {f['Trạng thái duyệt'][0]}")
    counts: dict[str, int] = {"_cap_nhat": len(upd)}
    for st in statuses.values():
        counts[st] = counts.get(st, 0) + 1
    return counts


def apply_event(repo: BaseRepo, instance_code: str, status: str) -> bool:
    """Xử lý sự kiện approval_instance (TR-05) — cập nhật đúng một hóa đơn."""
    new = STATUS_MAP.get(status)
    if not new:
        return False
    recs = repo.list_records("hoa_don", fields=["Trạng thái duyệt", "Mã phiếu duyệt"])
    upd = status_updates([r for r in recs if r.get("Mã phiếu duyệt") == instance_code], {instance_code: status})
    if upd:
        repo.update("hoa_don", upd)
    return bool(upd)


def setup(log=print) -> dict:
    """Đảm bảo nhóm chat (để lấy open_id người dùng theo app .env) + định nghĩa phê duyệt."""
    from .chat import ensure_chat_info
    info = ensure_chat_info(log)
    code = ensure_definition(info["owner_open_id_app"], log)
    return {"approval_code": code, "owner_open_id_app": info["owner_open_id_app"]}


def submit_record(repo: BaseRepo, record_id: str) -> str | None:
    """Tạo phiếu cho đúng một hóa đơn vừa nhập (bot /hoadon, TR-01). Trả mã phiếu hoặc None nếu không cần."""
    ids = load_ids()
    code = (ids.get("approval") or {}).get("approval_code")
    owner = (ids.get("chat") or {}).get("owner_open_id_app")
    if not code or not owner:
        info = setup()
        code, owner = info["approval_code"], info["owner_open_id_app"]
    rec = next((r for r in repo.list_records("hoa_don", fields=INVOICE_FIELDS) if r["record_id"] == record_id), None)
    if not rec or _sel(rec.get("Trạng thái duyệt")) != "Chờ duyệt":
        return None
    if rec.get("Mã phiếu duyệt"):
        return rec["Mã phiếu duyệt"]
    inst = create_instance(code, owner, rec)
    repo.update("hoa_don", {record_id: {"Mã phiếu duyệt": inst}})
    return inst


# =========================================================================
# Định nghĩa phê duyệt mới cho Phân hệ Mua hàng – Kho (Q-MK-06)
# Không sửa định nghĩa "Mẫu Xanh – Duyệt chi hóa đơn" cũ.
# =========================================================================
MK_APPROVAL_NAME = "Mẫu Xanh – Duyệt mua hàng & chênh lệch"
MK_WIDGETS = [
    ("so_po", "input", "Số PO", True),
    ("ket_qua_3_ben", "input", "Kết quả 3 bên", True),
    ("giai_thich_ai", "textarea", "Giải thích AI", True),
    ("doi_tuong", "input", "Nhà cung cấp / Chứng từ", True),
    ("tong_tien", "number", "Tổng tiền (VND)", True),
]


def mk_definition_body(approver_open_id: str) -> dict:
    texts = {
        "@i18n@approval_name": MK_APPROVAL_NAME,
        "@i18n@approval_desc": "Duyệt Đơn mua hàng >= 20 triệu (BR-MK-03) và Chênh lệch đối chiếu 3 bên (BR-MK-08)",
        "@i18n@node_approve": "Quản lý duyệt Mua hàng – Kho",
    }
    form = []
    for wid, wtype, label, req in MK_WIDGETS:
        key = f"@i18n@w_{wid}"
        texts[key] = label
        form.append({"id": wid, "type": wtype, "required": req, "name": key})
    i18n = [{"locale": loc, "is_default": loc == "en-US",
             "texts": [{"key": k, "value": v} for k, v in texts.items()]} for loc in ("en-US", "zh-CN")]
    return {
        "approval_name": "@i18n@approval_name",
        "description": "@i18n@approval_desc",
        "viewers": [{"viewer_type": "TENANT"}],
        "form": {"form_content": json.dumps(form, ensure_ascii=False)},
        "node_list": [
            {"id": "START"},
            {"id": "approve_mk_manager", "name": "@i18n@node_approve", "node_type": "AND",
             "approver": [{"type": "Personal", "user_id": approver_open_id}],
             "starter_assignee": "STARTER"},
            {"id": "END"},
        ],
        "settings": {"revert_interval": 0, "revert_option": 0, "reject_option": 0, "quick_approval_option": 1},
        "config": {"can_update_viewer": False, "can_update_form": False, "can_update_process": False,
                   "can_update_revert": False},
        "icon": 0,
        "i18n_resources": i18n,
    }


def ensure_mk_definition(approver_open_id: str, log=print) -> str:
    ids = load_ids()
    info = ids.get("approval_mk") or {}
    if info.get("approval_code"):
        d = get_definition(info["approval_code"])
        if d.get("approval_name") != MK_APPROVAL_NAME:
            raise ApprovalError(f"approval_mk đã lưu trỏ tới '{d.get('approval_name')}'")
        return info["approval_code"]
    d = _ok(request("POST", "/open-apis/approval/v4/approvals", body=mk_definition_body(approver_open_id),
                    query={"user_id_type": "open_id"}), "Tạo định nghĩa phê duyệt MK")
    code = d["approval_code"]
    ids["approval_mk"] = {"approval_code": code, "approval_name": MK_APPROVAL_NAME}
    save_ids(ids)
    log(f"  + tạo định nghĩa phê duyệt '{MK_APPROVAL_NAME}' ({code})")
    sub = request("POST", f"/open-apis/approval/v4/approvals/{code}/subscribe")
    if sub.get("code") not in (0, 1390007):
        log(f"  ! đăng ký sự kiện approval_mk lỗi {sub.get('code')}: {sub.get('msg')}")
    return code


def mk_widget_map(approval_code: str) -> dict[str, str]:
    ids = load_ids()
    info = ids.setdefault("approval_mk", {})
    if info.get("approval_code") == approval_code and info.get("widgets"):
        return info["widgets"]
    form = json.loads(get_definition(approval_code).get("form") or "[]")
    wm = {w["custom_id"]: w["id"] for w in form if w.get("custom_id")}
    missing = [wid for wid, *_ in MK_WIDGETS if wid not in wm]
    if missing:
        raise ApprovalError(f"Định nghĩa MK thiếu widget {missing}")
    info["widgets"] = wm
    save_ids(ids)
    return wm


def mk_form_values(so_po: str, ket_qua_3_ben: str, giai_thich_ai: str, doi_tuong: str, tong_tien: int,
                   wmap: dict[str, str] | None = None) -> list[dict]:
    vals = {
        "so_po": so_po or "(không có PO)",
        "ket_qua_3_ben": ket_qua_3_ben or "Chờ duyệt PO",
        "giai_thich_ai": giai_thich_ai or "Không có",
        "doi_tuong": doi_tuong or "(trống)",
        "tong_tien": int(tong_tien or 0),
    }
    wmap = wmap or {}
    return [{"id": wmap.get(wid, wid), "type": wtype, "value": vals[wid]} for wid, wtype, *_ in MK_WIDGETS]


def setup_mk(log=print) -> dict:
    from .chat import ensure_chat_info
    info = ensure_chat_info(log)
    code = ensure_mk_definition(info["owner_open_id_app"], log)
    return {"approval_code": code, "owner_open_id_app": info["owner_open_id_app"]}


def create_mk_instance(approval_code: str, initiator_open_id: str, unique_key: str,
                       so_po: str, ket_qua_3_ben: str, giai_thich_ai: str,
                       doi_tuong: str, tong_tien: int) -> str:
    u = instance_uuid(f"MK|{unique_key}")
    body = {
        "approval_code": approval_code,
        "open_id": initiator_open_id,
        "uuid": u,
        "form": json.dumps(mk_form_values(so_po, ket_qua_3_ben, giai_thich_ai, doi_tuong, tong_tien,
                                          mk_widget_map(approval_code)), ensure_ascii=False),
    }
    r = request("POST", "/open-apis/approval/v4/instances", body=body)
    if r.get("code") == 0:
        return r["data"]["instance_code"]
    if r.get("code") == 60012:
        return get_instance(u)["instance_code"]
    raise ApprovalError(f"Tạo phiếu duyệt MK lỗi {r.get('code')}: {r.get('msg')}")


def submit_mk_pending(repo: BaseRepo, log=print) -> dict[str, int]:
    """Gửi phiếu duyệt cho PO >= 20tr ('Chờ duyệt' chưa có mã phiếu) và Hóa đơn PO lệch 3 bên."""
    ids = load_ids()
    code = (ids.get("approval_mk") or {}).get("approval_code")
    owner = (ids.get("chat") or {}).get("owner_open_id_app")
    if not code or not owner:
        info = setup_mk(log)
        code, owner = info["approval_code"], info["owner_open_id_app"]

    created_po = created_3way = 0
    pos = repo.list_records("don_mua_hang", fields=["Số PO", "Trạng thái", "Tổng tiền", "Mã phiếu duyệt", "Ghi chú"])
    for p in pos:
        if _sel(p.get("Trạng thái")) == "Chờ duyệt" and not p.get("Mã phiếu duyệt"):
            so_po = p.get("Số PO") or p["record_id"]
            inst = create_mk_instance(
                code, owner, f"PO|{so_po}|{p['record_id']}",
                so_po=so_po, ket_qua_3_ben="PO ≥ 20.000.000 đ (BR-MK-03)",
                giai_thich_ai=p.get("Ghi chú") or f"Đơn mua hàng {so_po} đạt ngưỡng duyệt 20 triệu.",
                doi_tuong=so_po, tong_tien=int(p.get("Tổng tiền") or 0),
            )
            repo.update("don_mua_hang", {p["record_id"]: {"Mã phiếu duyệt": inst, "Trạng thái duyệt": ["Chờ duyệt"]}})
            created_po += 1
            log(f"  + phiếu MK {inst[:8]}… cho PO {so_po}")

    invs = repo.list_records("hoa_don", fields=["Khóa hóa đơn", "Số hóa đơn", "Nhà cung cấp", "Tổng tiền",
                                                 "Loại hóa đơn", "Kết quả đối chiếu 3 bên",
                                                 "Giải thích lệch 3 bên", "Trạng thái duyệt", "Mã phiếu duyệt"])
    for r in invs:
        if (_sel(r.get("Loại hóa đơn")) == "Mua hàng (PO)"
                and _sel(r.get("Kết quả đối chiếu 3 bên")) in ("Lệch số lượng", "Lệch giá", "Không có PO")
                and _sel(r.get("Trạng thái duyệt")) == "Chờ duyệt"
                and not r.get("Mã phiếu duyệt")):
            k3 = _sel(r.get("Kết quả đối chiếu 3 bên")) or "Lệch 3 bên"
            so_hd = r.get("Số hóa đơn") or r.get("Khóa hóa đơn") or r["record_id"]
            inst = create_mk_instance(
                code, owner, f"3WAY|{r.get('Khóa hóa đơn')}|{r['record_id']}",
                so_po=r.get("Số hóa đơn") or so_hd, ket_qua_3_ben=k3,
                giai_thich_ai=r.get("Giải thích lệch 3 bên") or k3,
                doi_tuong=f"HĐ {so_hd} — {r.get('Nhà cung cấp') or ''}",
                tong_tien=int(r.get("Tổng tiền") or 0),
            )
            repo.update("hoa_don", {r["record_id"]: {"Mã phiếu duyệt": inst}})
            created_3way += 1
            log(f"  + phiếu MK {inst[:8]}… cho lệch 3 bên HĐ {so_hd}")
    return {"po_submitted": created_po, "three_way_submitted": created_3way}


def sync_mk_status(repo: BaseRepo, log=print) -> dict[str, int]:
    """TR-MK-03: Đồng bộ kết quả duyệt PO & Hóa đơn lệch 3 bên về Base."""
    updated_po = updated_inv = 0
    pos = [r for r in repo.list_records("don_mua_hang", fields=["Số PO", "Trạng thái", "Trạng thái duyệt", "Mã phiếu duyệt"])
           if r.get("Mã phiếu duyệt") and _sel(r.get("Trạng thái")) == "Chờ duyệt"]
    po_upd = {}
    for p in pos:
        st = get_instance(p["Mã phiếu duyệt"]).get("status")
        mapped = STATUS_MAP.get(st)
        if mapped == "Đã duyệt":
            po_upd[p["record_id"]] = {"Trạng thái": ["Đã duyệt"], "Trạng thái duyệt": ["Đã duyệt"]}
        elif mapped == "Từ chối":
            po_upd[p["record_id"]] = {"Trạng thái": ["Hủy"], "Trạng thái duyệt": ["Từ chối"]}
    if po_upd:
        repo.update("don_mua_hang", po_upd)
        updated_po = len(po_upd)
        log(f"  ~ đồng bộ {updated_po} PO từ Approval MK")

    invs = [r for r in repo.list_records("hoa_don", fields=["Số hóa đơn", "Loại hóa đơn", "Trạng thái duyệt", "Mã phiếu duyệt"])
            if _sel(r.get("Loại hóa đơn")) == "Mua hàng (PO)"
            and r.get("Mã phiếu duyệt") and _sel(r.get("Trạng thái duyệt")) == "Chờ duyệt"]
    statuses = {r["Mã phiếu duyệt"]: get_instance(r["Mã phiếu duyệt"]).get("status") for r in invs}
    inv_upd = status_updates(invs, statuses)
    if inv_upd:
        repo.update("hoa_don", inv_upd)
        updated_inv = len(inv_upd)
        log(f"  ~ đồng bộ {updated_inv} HĐ lệch 3 bên từ Approval MK")
    return {"po_updated": updated_po, "inv_updated": updated_inv}
