"""US-11 / TC-BKL-01 — `/gopy`: AI chuẩn hóa góp ý thành 1 hạng mục trong bảng yeu_cau_tu_dong_hoa.

AI gọi qua claude_runner (claude -p, gói Pro) với prompts/feedback_to_backlog.md. Kết quả được kiểm bằng pydantic;
hạng mục mới có nguồn "Góp ý bot", trạng thái "Đề xuất", mã HMxxx kế tiếp.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from . import claude_runner
from .invoice_ai import redact

TASK = "Chuẩn hóa góp ý"
BO_PHAN = ["Kế toán", "Vận hành", "Bán hàng", "Marketing", "Chăm sóc khách hàng"]
GIAI_PHAP = ["AI", "Bot", "Luồng Base", "Lark Approval", "Kết hợp"]
REQUIRED_FIELDS = ["Mã hạng mục", "Tên hạng mục", "Bộ phận", "Mô tả thao tác hiện tại", "Số lần mỗi tuần",
                   "Phút mỗi lần", "Độ khó (1-5)", "Giải pháp đề xuất", "Trạng thái", "Nguồn", "Ngày tạo"]

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "hop_le": {"type": "boolean"},
        "ten_hang_muc": {"type": "string"},
        "bo_phan": {"type": "string", "enum": BO_PHAN},
        "mo_ta_thao_tac_hien_tai": {"type": "string", "maxLength": 300},
        "so_lan_moi_tuan": {"type": "number", "minimum": 0},
        "phut_moi_lan": {"type": "number", "minimum": 0},
        "uoc_tinh": {"type": "boolean"},
        "do_kho_1_5": {"type": "integer", "minimum": 1, "maximum": 5},
        "giai_phap_de_xuat": {"type": "string", "enum": GIAI_PHAP},
        "cau_hoi_lam_ro": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
        "do_tin_cay": {"type": "number", "minimum": 0, "maximum": 1},
        "ly_do_khong_hop_le": {"type": "string"},
    },
    "required": ["hop_le", "ten_hang_muc", "bo_phan", "mo_ta_thao_tac_hien_tai", "so_lan_moi_tuan", "phut_moi_lan",
                 "uoc_tinh", "do_kho_1_5", "giai_phap_de_xuat", "cau_hoi_lam_ro", "do_tin_cay"],
}


class FeedbackOut(BaseModel):
    hop_le: bool
    ten_hang_muc: str
    bo_phan: Literal["Kế toán", "Vận hành", "Bán hàng", "Marketing", "Chăm sóc khách hàng"]
    mo_ta_thao_tac_hien_tai: str = Field(max_length=300)
    so_lan_moi_tuan: float = Field(ge=0)
    phut_moi_lan: float = Field(ge=0)
    uoc_tinh: bool
    do_kho_1_5: int = Field(ge=1, le=5)
    giai_phap_de_xuat: Literal["AI", "Bot", "Luồng Base", "Lark Approval", "Kết hợp"]
    cau_hoi_lam_ro: list[str] = Field(default_factory=list, max_length=2)
    do_tin_cay: float = Field(ge=0, le=1)
    ly_do_khong_hop_le: str = ""


@dataclass
class FeedbackResult:
    ok: bool
    data: dict | None = None
    error: str = ""
    ai: claude_runner.AIResult | None = None


def normalize(text: str, use_cache: bool = True, runner=None) -> FeedbackResult:
    prompt = claude_runner.load_prompt("feedback_to_backlog")
    kw = {"runner": runner} if runner else {}
    ai = claude_runner.run_structured(prompt, f"<gop_y>\n{redact(text)}\n</gop_y>", OUTPUT_SCHEMA, TASK,
                                      instruction="Chuẩn hóa góp ý trong tin nhắn thành một hạng mục, trả JSON đúng schema.",
                                      use_cache=use_cache, **kw)
    if not ai.ok:
        return FeedbackResult(False, error=ai.error or "AI lỗi", ai=ai)
    try:
        return FeedbackResult(True, FeedbackOut.model_validate(ai.data).model_dump(), ai=ai)
    except ValidationError as e:
        return FeedbackResult(False, error=f"Đầu ra AI sai schema: {str(e)[:200]}", ai=ai)


def next_code(existing: list[str]) -> str:
    nums = [int(m.group(1)) for c in existing if c and (m := re.fullmatch(r"HM(\d+)", c.strip()))]
    return f"HM{(max(nums) if nums else 0) + 1:03d}"


def to_record(d: dict, code: str, today: date) -> dict:
    return {"Mã hạng mục": code, "Tên hạng mục": d["ten_hang_muc"][:120], "Bộ phận": [d["bo_phan"]],
            "Mô tả thao tác hiện tại": d["mo_ta_thao_tac_hien_tai"][:300],
            "Số lần mỗi tuần": round(d["so_lan_moi_tuan"], 1), "Phút mỗi lần": round(d["phut_moi_lan"], 1),
            "Độ khó (1-5)": d["do_kho_1_5"], "Giải pháp đề xuất": [d["giai_phap_de_xuat"]], "Trạng thái": ["Đề xuất"],
            "Nguồn": ["Góp ý bot"], "Ngày tạo": f"{today.isoformat()} 00:00"}


def create_from_feedback(repo, text: str, today: date) -> tuple[str | None, FeedbackResult]:
    """Trả (mã hạng mục mới | None nếu không tạo, kết quả AI)."""
    from .ai_log import sync_ai_log
    res = normalize(text)
    sync_ai_log(repo)
    if not res.ok or not res.data["hop_le"]:
        return None, res
    codes = [r.get("Mã hạng mục") for r in repo.list_records("yeu_cau_tu_dong_hoa", fields=["Mã hạng mục"])]
    code = next_code(codes)
    repo.create("yeu_cau_tu_dong_hoa", [to_record(res.data, code, today)])
    return code, res
