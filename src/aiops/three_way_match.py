"""Phân hệ Mua hàng – Kho: Đối chiếu 3 bên (PO – Phiếu nhập – Hóa đơn NCC) & AI giải thích chênh lệch.

- Phép tính lệch số lượng và lệch giá (dung sai ±2% dùng nhân chéo số nguyên để chính xác tại biên) chạy bằng code thuần.
- Chỉ áp dụng cho hóa đơn loại 'Mua hàng (PO)' (Q-MK-01); 7 danh mục dịch vụ giữ nguyên luồng BR-01 cũ.
- Giải thích lệch bằng lời gọi Claude qua claude_runner (prompts/three_way_explain.md), luôn có độ tin cậy.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Optional

from pydantic import BaseModel, Field, ValidationError

from . import claude_runner
from .config import load_settings
from .kpi import to_date

TASK_EXPLAIN = "Giải thích lệch 3 bên"

EXPLAIN_SCHEMA = {
    "type": "object",
    "properties": {
        "giai_thich": {"type": "string"},
        "hanh_dong_de_xuat": {"type": "string"},
        "do_tin_cay": {"type": "number", "minimum": 0, "maximum": 1},
        "can_kiem_tra": {"type": "boolean"},
        "ly_do_kiem_tra": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["giai_thich", "hanh_dong_de_xuat", "do_tin_cay", "can_kiem_tra", "ly_do_kiem_tra"],
    "additionalProperties": False,
}


class ExplainOut(BaseModel):
    giai_thich: str
    hanh_dong_de_xuat: str
    do_tin_cay: float = Field(ge=0, le=1)
    can_kiem_tra: bool
    ly_do_kiem_tra: list[str]


@dataclass
class ThreeWayResult:
    status: str  # Khớp | Lệch số lượng | Lệch giá | Không có PO
    po_so: str = ""
    sku_diffs: list[dict] = field(default_factory=list)
    summary_text: str = ""
    needs_approval: bool = False
    can_record_payable: bool = False
    ai_explanation: str = ""
    ai_confidence: Optional[float] = None
    ai_review: bool = False
    ai: claude_runner.AIResult | None = None


def match_three_way(invoice: dict, po_row: dict | None, po_items: list[dict],
                    receipts: list[dict], tolerance_pct: float = 2.0) -> ThreeWayResult:
    """BR-MK-07: Đối chiếu 3 bên (PO – Phiếu nhập – Hóa đơn NCC) bằng code thuần.
    - Kiểm tra chính xác tại biên dung sai 2%: |gia_hd - gia_po| * 100 <= gia_po * tolerance_pct.
    """
    po_so = (invoice.get("po_so") or "").strip()
    items = invoice.get("chi_tiet_hang") or []
    if isinstance(items, str):
        try:
            items = json.loads(items) if items.strip() else []
        except json.JSONDecodeError:
            items = []

    if not po_so or po_row is None:
        return ThreeWayResult(
            status="Không có PO", po_so=po_so, needs_approval=True, can_record_payable=False,
            summary_text=f"Hóa đơn tham chiếu PO '{po_so or 'trống'}' không tồn tại trong hệ thống.",
        )

    po_status = po_row.get("trang_thai") or ""
    if po_status in ("Nháp", "Chờ duyệt", "Hủy"):
        return ThreeWayResult(
            status="Không có PO", po_so=po_so, needs_approval=True, can_record_payable=False,
            summary_text=f"PO {po_so} đang ở trạng thái '{po_status}', chưa hợp lệ để đối chiếu nhập/thanh toán.",
        )

    # Tổng hợp thực nhận theo SKU từ Phiếu nhập kho của PO này
    recv_by_sku: dict[str, int] = {}
    for r in receipts:
        if (r.get("so_po") or "") == po_so:
            s = (r.get("sku") or "").strip().upper()
            recv_by_sku[s] = recv_by_sku.get(s, 0) + int(r.get("so_luong_thuc_nhan") or 0)

    if not recv_by_sku:
        return ThreeWayResult(
            status="Không có PO", po_so=po_so, needs_approval=True, can_record_payable=False,
            summary_text=f"PO {po_so} chưa có Phiếu nhập kho nào được ghi nhận.",
        )

    po_by_sku = {(it.get("sku") or "").strip().upper(): it for it in po_items}
    inv_by_sku: dict[str, dict] = {}
    for it in items:
        s = (it.get("sku") or "").strip().upper()
        if not s:
            continue
        if s in inv_by_sku:
            inv_by_sku[s]["so_luong"] += int(it.get("so_luong") or 0)
        else:
            inv_by_sku[s] = {"sku": s, "so_luong": int(it.get("so_luong") or 0), "don_gia": int(it.get("don_gia") or 0)}

    if not inv_by_sku:
        return ThreeWayResult(
            status="Lệch số lượng", po_so=po_so, needs_approval=True, can_record_payable=False,
            summary_text=f"Hóa đơn thiếu chi tiết dòng hàng SKU để đối chiếu với PO {po_so}.",
        )

    all_skus = sorted(set(po_by_sku) | set(recv_by_sku) | set(inv_by_sku))
    qty_diffs, price_diffs, all_rows = [], [], []
    tol_num = round(tolerance_pct * 100)  # 2.0% -> 200 (trên mẫu số 10000)

    for sku in all_skus:
        po_it = po_by_sku.get(sku)
        inv_it = inv_by_sku.get(sku)
        q_po = int(po_it.get("so_luong_dat") or 0) if po_it else 0
        p_po = int(po_it.get("don_gia") or 0) if po_it else 0
        q_rec = recv_by_sku.get(sku, 0)
        q_inv = int(inv_it.get("so_luong") or 0) if inv_it else 0
        p_inv = int(inv_it.get("don_gia") or 0) if inv_it else 0

        pct_diff = ((p_inv - p_po) / p_po * 100.0) if p_po > 0 else (100.0 if p_inv > 0 else 0.0)
        row_info = {
            "sku": sku, "sl_po": q_po, "sl_nhap": q_rec, "sl_hd": q_inv,
            "gia_po": p_po, "gia_hd": p_inv, "lech_gia_pct": round(pct_diff, 2),
        }
        all_rows.append(row_info)

        # Kiểm tra lệch số lượng: HĐ so với thực nhận (hoặc SKU lạ không có trên PO)
        if not po_it or q_inv != q_rec or q_rec != q_po and q_inv != q_rec:
            if q_inv != q_rec or not po_it:
                qty_diffs.append(f"{sku}: HĐ={q_inv}, Thực nhận={q_rec}, PO={q_po}")
        # Nếu là PO giao dư (q_rec != q_po) dù q_inv == q_po thì cũng lệch số lượng giữa PNK và HĐ/PO
        if po_it and q_inv != q_rec:
            pass  # đã bắt ở trên

        if po_it and inv_it and p_po > 0:
            # Chính xác tại biên 2%: |p_inv - p_po| * 10000 <= p_po * tol_num
            if abs(p_inv - p_po) * 10000 > p_po * tol_num:
                price_diffs.append(f"{sku}: giá HĐ={p_inv:,} ≠ giá PO={p_po:,} ({pct_diff:+.2f}%)".replace(",", "."))

    if qty_diffs:
        return ThreeWayResult(
            status="Lệch số lượng", po_so=po_so, sku_diffs=all_rows,
            needs_approval=True, can_record_payable=False,
            summary_text="Lệch số lượng: " + "; ".join(qty_diffs),
        )
    if price_diffs:
        return ThreeWayResult(
            status="Lệch giá", po_so=po_so, sku_diffs=all_rows,
            needs_approval=True, can_record_payable=False,
            summary_text="Lệch đơn giá vượt dung sai ±2%: " + "; ".join(price_diffs),
        )
    return ThreeWayResult(
        status="Khớp", po_so=po_so, sku_diffs=all_rows,
        needs_approval=False, can_record_payable=True,
        summary_text=f"Khớp 3 bên (PO {po_so} – Phiếu nhập – Hóa đơn NCC) trong dung sai ±2%.",
    )


def explain_discrepancy(res: ThreeWayResult, invoice: dict, use_cache: bool = True, runner=None) -> ThreeWayResult:
    """BR-MK-08: Dùng Claude giải thích nguyên nhân chênh lệch 3 bên (chỉ gọi khi không Khớp)."""
    if res.status == "Khớp":
        return res
    s = load_settings()
    prompt = claude_runner.load_prompt("three_way_explain")
    payload = {
        "ket_qua": res.status,
        "po_so": res.po_so,
        "so_hoa_don": invoice.get("so_hoa_don"),
        "nha_cung_cap": invoice.get("nha_cung_cap"),
        "tom_tat_code": res.summary_text,
        "chi_tiet_sku": res.sku_diffs,
    }
    user_msg = f"<doi_chieu_3_ben>\n{json.dumps(payload, ensure_ascii=False, indent=2)}\n</doi_chieu_3_ben>"
    kw = {"runner": runner} if runner else {}
    ai = claude_runner.run_structured(
        prompt, user_msg, EXPLAIN_SCHEMA, TASK_EXPLAIN,
        instruction="Giải thích ngắn gọn chênh lệch đối chiếu 3 bên theo đúng JSON schema.",
        use_cache=use_cache, **kw,
    )
    res.ai = ai
    if not ai.ok:
        res.ai_explanation = f"{res.summary_text} (AI giải thích lỗi: {ai.error[:120]})"
        res.ai_confidence = 0.0
        res.ai_review = True
        return res
    try:
        parsed = ExplainOut.model_validate(ai.data)
    except ValidationError as e:
        res.ai_explanation = f"{res.summary_text} (Đầu ra AI sai schema: {str(e)[:120]})"
        res.ai_confidence = 0.0
        res.ai_review = True
        return res

    res.ai_explanation = f"{parsed.giai_thich} Đề xuất: {parsed.hanh_dong_de_xuat}"
    res.ai_confidence = round(float(parsed.do_tin_cay), 2)
    res.ai_review = bool(parsed.can_kiem_tra or parsed.do_tin_cay < s.ai_confidence_threshold or parsed.ly_do_kiem_tra)
    return res


def payable_due_date(invoice_date_raw, payment_term_days: int = 30) -> str | None:
    d = to_date(invoice_date_raw)
    return (d + timedelta(days=payment_term_days)).isoformat() if d else None
