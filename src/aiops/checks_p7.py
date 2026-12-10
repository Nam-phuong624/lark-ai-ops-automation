"""TC-APV-01..03 — đối chiếu định nghĩa/phiếu thật trên Lark Approval với bảng Hóa đơn trên Base."""
from __future__ import annotations

from .approval import (APPROVAL_NAME, INVOICE_FIELDS, ApprovalError, STATUS_MAP, _sel, approval_reasons,
                       get_definition, get_instance)
from .base_repo import BaseRepo
from .base_schema import load_ids


def check_approval(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    res = []
    code = (load_ids().get("approval") or {}).get("approval_code")
    try:
        d = get_definition(code) if code else {}
    except ApprovalError as e:
        d = {"error": str(e)}
    ok1 = d.get("approval_name") == APPROVAL_NAME and d.get("status") == "ACTIVE"
    res.append(("TC-APV-01", ok1, f"định nghĩa '{d.get('approval_name')}' trạng thái {d.get('status')} "
                                  f"(code {str(code)[:8]}…)"))

    recs = [r for r in repo.list_records("hoa_don", fields=[*INVOICE_FIELDS, "Loại hóa đơn"])
            if _sel(r.get("Loại hóa đơn")) != "Mua hàng (PO)"]
    need = [r for r in recs if approval_reasons(r)]
    no_need = [r for r in recs if not approval_reasons(r)]
    missing = [r.get("Số hóa đơn") for r in need if not r.get("Mã phiếu duyệt")]
    extra = [r.get("Số hóa đơn") for r in no_need if r.get("Mã phiếu duyệt")]
    bad_status = [r.get("Số hóa đơn") for r in no_need if _sel(r.get("Trạng thái duyệt")) != "Không cần duyệt"]
    lark_status, wrong_def = {}, []
    for r in recs:
        c = r.get("Mã phiếu duyệt")
        if c:
            inst = get_instance(c)
            lark_status[c] = inst.get("status")
            if inst.get("approval_code") != code:
                wrong_def.append(r.get("Số hóa đơn"))
    ok2 = bool(need) and not missing and not extra and not bad_status and not wrong_def
    res.append(("TC-APV-02", ok2, f"{len(need)} HĐ thỏa BR-01 đều có phiếu thật: thiếu {missing or 0}; "
                                  f"{len(no_need)} HĐ không thỏa: có phiếu {extra or 0}, sai trạng thái "
                                  f"{bad_status or 0}; phiếu sai định nghĩa {wrong_def or 0}"))

    mism, approved, rejected = [], 0, 0
    for r in recs:
        c = r.get("Mã phiếu duyệt")
        if not c:
            continue
        expect = STATUS_MAP.get(lark_status[c]) or "Chờ duyệt"
        base = _sel(r.get("Trạng thái duyệt"))
        if base != expect:
            mism.append(f"{r.get('Số hóa đơn')}: Lark {lark_status[c]} / Base {base}")
        approved += base == "Đã duyệt" and lark_status[c] == "APPROVED"
        rejected += base == "Từ chối" and lark_status[c] == "REJECTED"
    ok3 = approved >= 1 and rejected >= 1 and not mism
    res.append(("TC-APV-03", ok3, f"phản ánh đúng trên Base: Đã duyệt {approved}, Từ chối {rejected}, "
                                  f"lệch {mism or 0}"))
    return res
