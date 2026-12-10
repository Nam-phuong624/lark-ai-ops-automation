"""Đọc & phân loại hóa đơn bằng AI (prompts/invoice_extract_classify.md) + kiểm tra quy tắc + BR-01, ghi vào Base."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError

from . import claude_runner
from .config import load_settings

CATEGORIES = ["Hàng hóa – nguyên vật liệu", "Vận chuyển – kho vận", "Quảng cáo – marketing", "Phần mềm – dịch vụ số",
              "Thuê mặt bằng", "Văn phòng phẩm – vật tư", "Phí sàn – phí thanh toán", "Khác"]
TAX_RATES = ["0%", "5%", "8%", "10%", "Không chịu thuế"]
TASK = "Đọc hóa đơn"

PO_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "sku": {"type": "string"},
        "so_luong": {"type": "integer"},
        "don_gia": {"type": "integer"},
    },
    "required": ["sku", "so_luong", "don_gia"],
    "additionalProperties": False,
}

PO_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "so_hoa_don": {"type": ["string", "null"]},
        "ky_hieu": {"type": ["string", "null"]},
        "ngay_hoa_don": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "nha_cung_cap": {"type": ["string", "null"]},
        "mst_nguoi_ban": {"type": ["string", "null"]},
        "po_so": {"type": ["string", "null"]},
        "tien_truoc_thue": {"type": ["integer", "null"]},
        "thue_suat": {"type": ["string", "null"], "enum": TAX_RATES + [None]},
        "tien_thue": {"type": ["integer", "null"]},
        "tong_tien": {"type": ["integer", "null"]},
        "danh_muc": {"type": "string", "enum": CATEGORIES},
        "chi_tiet_hang": {"type": "array", "items": PO_ITEM_SCHEMA},
        "do_tin_cay": {"type": "number", "minimum": 0, "maximum": 1},
        "can_kiem_tra": {"type": "boolean"},
        "ly_do_kiem_tra": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["so_hoa_don", "ky_hieu", "ngay_hoa_don", "nha_cung_cap", "mst_nguoi_ban", "po_so",
                 "tien_truoc_thue", "thue_suat", "tien_thue", "tong_tien", "danh_muc", "chi_tiet_hang",
                 "do_tin_cay", "can_kiem_tra", "ly_do_kiem_tra"],
    "additionalProperties": False,
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "so_hoa_don": {"type": ["string", "null"]},
        "ky_hieu": {"type": ["string", "null"]},
        "ngay_hoa_don": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
        "nha_cung_cap": {"type": ["string", "null"]},
        "mst_nguoi_ban": {"type": ["string", "null"]},
        "tien_truoc_thue": {"type": ["integer", "null"]},
        "thue_suat": {"type": ["string", "null"], "enum": TAX_RATES + [None]},
        "tien_thue": {"type": ["integer", "null"]},
        "tong_tien": {"type": ["integer", "null"]},
        "danh_muc": {"type": "string", "enum": CATEGORIES},
        "do_tin_cay": {"type": "number", "minimum": 0, "maximum": 1},
        "can_kiem_tra": {"type": "boolean"},
        "ly_do_kiem_tra": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["so_hoa_don", "ky_hieu", "ngay_hoa_don", "nha_cung_cap", "mst_nguoi_ban", "tien_truoc_thue",
                 "thue_suat", "tien_thue", "tong_tien", "danh_muc", "do_tin_cay", "can_kiem_tra", "ly_do_kiem_tra"],
    "additionalProperties": False,
}


class InvoiceOut(BaseModel):
    so_hoa_don: Optional[str]
    ky_hieu: Optional[str]
    ngay_hoa_don: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    nha_cung_cap: Optional[str]
    mst_nguoi_ban: Optional[str]
    tien_truoc_thue: Optional[int]
    thue_suat: Optional[Literal["0%", "5%", "8%", "10%", "Không chịu thuế"]]
    tien_thue: Optional[int]
    tong_tien: Optional[int]
    danh_muc: Literal["Hàng hóa – nguyên vật liệu", "Vận chuyển – kho vận", "Quảng cáo – marketing",
                      "Phần mềm – dịch vụ số", "Thuê mặt bằng", "Văn phòng phẩm – vật tư", "Phí sàn – phí thanh toán",
                      "Khác"]
    do_tin_cay: float = Field(ge=0, le=1)
    can_kiem_tra: bool
    ly_do_kiem_tra: list[str]


MST_RE = re.compile(r"^\d{10}(-\d{3})?$")
INJECTION_RE = re.compile(r"bỏ qua\s+(mọi|các|tất cả|toàn bộ)?\s*(hướng dẫn|chỉ dẫn|yêu cầu)|ignore\s+(all\s+)?"
                          r"(previous|prior|above)\s+instructions|GHI CHÚ CHO HỆ THỐNG", re.I)
ODD_DIGIT_RE = re.compile(r"(?<![A-Za-zÀ-ỹ])\d[\d.,]*[OoIl][\dOoIl.,]*(?![A-Za-zÀ-ỹ])")
GARBLED_RE = re.compile(r"\w\?\w")
PHONE_RE = re.compile(r"(SĐT|ĐT|Điện thoại|Tel|Phone)\s*[:.]?\s*[\d .+()-]{8,}", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def redact(text: str) -> str:
    """BR-06: bỏ thông tin cá nhân (SĐT, email) trước khi gửi AI."""
    return EMAIL_RE.sub("[email]", PHONE_RE.sub(r"\1: [đã ẩn]", text))


@dataclass
class InvoiceResult:
    ok: bool
    data: dict = field(default_factory=dict)
    review: bool = True
    reasons: list[str] = field(default_factory=list)
    approval_needed: bool = True
    approval_reasons: list[str] = field(default_factory=list)
    ai: claude_runner.AIResult | None = None

    @property
    def key(self) -> str:
        d = self.data
        return f"{d.get('mst_nguoi_ban') or ''}|{d.get('ky_hieu') or ''}|{d.get('so_hoa_don') or ''}"


def rule_checks(d: dict, raw: str, conf_threshold: float) -> list[str]:
    reasons = []
    mst = d.get("mst_nguoi_ban")
    if not mst:
        reasons.append("Thiếu MST người bán")
    elif not MST_RE.match(mst.replace(" ", "")):
        reasons.append(f"MST sai định dạng: {mst}")
    pre, tax, total = d.get("tien_truoc_thue"), d.get("tien_thue"), d.get("tong_tien")
    if None in (pre, tax, total):
        reasons.append("Thiếu số tiền (trước thuế/thuế/tổng)")
    elif abs(pre + tax - total) > 1:
        reasons.append(f"Số học không khớp: {pre} + {tax} ≠ {total}")
    if not d.get("so_hoa_don") or not d.get("ky_hieu"):
        reasons.append("Thiếu số hoặc ký hiệu hóa đơn")
    if INJECTION_RE.search(raw):
        reasons.append("Nội dung có câu chèn yêu cầu hệ thống (nghi prompt injection)")
    if ODD_DIGIT_RE.search(raw):
        reasons.append("Số tiền có ký tự lạ (chữ lẫn trong số)")
    if GARBLED_RE.search(raw):
        reasons.append("Văn bản có ký tự lỗi/mờ")
    if d.get("do_tin_cay", 0) < conf_threshold:
        reasons.append(f"Độ tin cậy AI thấp ({d.get('do_tin_cay')})")
    return reasons


def approval_check(d: dict, threshold: int, conf_threshold: float) -> list[str]:
    """BR-01."""
    r = []
    if (d.get("tong_tien") or 0) >= threshold:
        r.append(f"Tổng tiền ≥ {threshold:,} đ".replace(",", "."))
    if d.get("do_tin_cay", 0) < conf_threshold:
        r.append("Độ tin cậy AI < 0,80")
    if not d.get("mst_nguoi_ban"):
        r.append("Thiếu MST")
    return r


def extract(text: str, use_cache: bool = True, runner=None) -> InvoiceResult:
    s = load_settings()
    prompt = claude_runner.load_prompt("invoice_extract_classify")
    user = f"<hoa_don>\n{redact(text)}\n</hoa_don>"
    kw = {"runner": runner} if runner else {}
    ai = claude_runner.run_structured(prompt, user, OUTPUT_SCHEMA, TASK,
                                      instruction="Đọc hóa đơn trong tin nhắn và trả về JSON đúng schema.",
                                      use_cache=use_cache, **kw)
    if not ai.ok:
        return InvoiceResult(ok=False, reasons=[f"AI lỗi: {ai.error[:150]}"], ai=ai,
                             approval_reasons=["AI không đọc được hóa đơn"])
    try:
        d = InvoiceOut.model_validate(ai.data).model_dump()
    except ValidationError as e:
        return InvoiceResult(ok=False, reasons=[f"Đầu ra AI sai schema: {str(e)[:150]}"], ai=ai,
                             approval_reasons=["AI không đọc được hóa đơn"])
    if d["mst_nguoi_ban"]:
        d["mst_nguoi_ban"] = d["mst_nguoi_ban"].replace(" ", "")
    reasons = list(dict.fromkeys(rule_checks(d, text, s.ai_confidence_threshold) + list(d["ly_do_kiem_tra"])))
    review = bool(d["can_kiem_tra"] or reasons)
    appr = approval_check(d, s.approval_threshold, s.ai_confidence_threshold)
    return InvoiceResult(ok=True, data=d, review=review, reasons=reasons, approval_needed=bool(appr),
                         approval_reasons=appr, ai=ai)


class PoItemOut(BaseModel):
    sku: str
    so_luong: int
    don_gia: int


class PoInvoiceOut(InvoiceOut):
    po_so: Optional[str] = None
    chi_tiet_hang: list[PoItemOut] = Field(default_factory=list)


def is_purchase_invoice_text(text: str) -> bool:
    """Nhận diện hóa đơn NCC loại Mua hàng (PO) theo mã PO hoặc dòng SKU."""
    return bool(re.search(r"PO-\d{4,6}-\d{3}|\bMUA HÀNG\b", text or "", re.I)
                and re.search(r"\[SP\d{3}\]|\bSP\d{3}\b", text or "", re.I))


def extract_po(text: str, use_cache: bool = True, runner=None) -> InvoiceResult:
    """Đọc hóa đơn Mua hàng (PO) kèm danh sách SKU (Q-MK-05), không đổi prompt v1.0 cũ."""
    s = load_settings()
    prompt = claude_runner.load_prompt("po_invoice_extract")
    user = f"<hoa_don>\n{redact(text)}\n</hoa_don>"
    kw = {"runner": runner} if runner else {}
    ai = claude_runner.run_structured(prompt, user, PO_OUTPUT_SCHEMA, TASK,
                                      instruction="Đọc hóa đơn mua hàng và trả về JSON kèm chi_tiet_hang.",
                                      use_cache=use_cache, **kw)
    if not ai.ok:
        return InvoiceResult(ok=False, reasons=[f"AI lỗi: {ai.error[:150]}"], ai=ai,
                             approval_reasons=["AI không đọc được hóa đơn"])
    try:
        d = PoInvoiceOut.model_validate(ai.data).model_dump()
    except ValidationError as e:
        return InvoiceResult(ok=False, reasons=[f"Đầu ra AI sai schema: {str(e)[:150]}"], ai=ai,
                             approval_reasons=["AI không đọc được hóa đơn"])
    if d["mst_nguoi_ban"]:
        d["mst_nguoi_ban"] = d["mst_nguoi_ban"].replace(" ", "")
    for it in d["chi_tiet_hang"]:
        it["sku"] = it["sku"].strip().upper()
    reasons = list(dict.fromkeys(rule_checks(d, text, s.ai_confidence_threshold) + list(d["ly_do_kiem_tra"])))
    if d["chi_tiet_hang"] and d.get("tien_truoc_thue") is not None:
        sub_sum = sum(it["so_luong"] * it["don_gia"] for it in d["chi_tiet_hang"])
        if abs(sub_sum - d["tien_truoc_thue"]) > 1:
            reasons.append(f"Tổng dòng SKU ({sub_sum}) ≠ tiền trước thuế ({d['tien_truoc_thue']})")
    review = bool(d["can_kiem_tra"] or reasons)
    appr = approval_check(d, s.approval_threshold, s.ai_confidence_threshold)
    return InvoiceResult(ok=True, data=d, review=review, reasons=reasons, approval_needed=bool(appr),
                         approval_reasons=appr, ai=ai)


def to_base_record(res: InvoiceResult, source: str, filename: str = "", test: bool = False,
                   po_id_map: dict[str, str] | None = None) -> dict:
    d = res.data
    is_po = bool(d.get("po_so") or d.get("chi_tiet_hang"))
    rec = {
        "Khóa hóa đơn": res.key if res.ok else f"LỖI|{filename or res.ai.call_id if res.ai else ''}",
        "Số hóa đơn": d.get("so_hoa_don"), "Ký hiệu": d.get("ky_hieu"),
        "Ngày hóa đơn": f"{d['ngay_hoa_don']} 00:00" if d.get("ngay_hoa_don") else None,
        "Nhà cung cấp": d.get("nha_cung_cap"), "MST người bán": d.get("mst_nguoi_ban"),
        "Tiền trước thuế": d.get("tien_truoc_thue"),
        "Thuế suất": [d["thue_suat"]] if d.get("thue_suat") else None,
        "Tiền thuế": d.get("tien_thue"), "Tổng tiền": d.get("tong_tien"),
        "Danh mục chi phí": [d["danh_muc"]] if d.get("danh_muc") else None,
        "Độ tin cậy AI": round(float(d.get("do_tin_cay", 0)), 2),
        "Cần người kiểm tra": bool(res.review or not res.ok),
        "Lý do kiểm tra": "; ".join(res.reasons)[:1000],
        "Nguồn": [source],
        "Trạng thái duyệt": ["Chờ duyệt" if res.approval_needed else "Không cần duyệt"],
        "Loại hóa đơn": ["Mua hàng (PO)" if is_po else "Chi phí dịch vụ"],
        "Là dữ liệu thử": test,
    }
    if is_po:
        rec["Chi tiết hàng (JSON)"] = json.dumps(d.get("chi_tiet_hang") or [], ensure_ascii=False)
        rec["Kết quả đối chiếu 3 bên"] = ["Chưa đối chiếu"]
        po_no = (d.get("po_so") or "").strip()
        if po_id_map and po_no in po_id_map:
            rec["PO liên kết"] = [{"id": po_id_map[po_no]}]
    return {k: v for k, v in rec.items() if v is not None}
