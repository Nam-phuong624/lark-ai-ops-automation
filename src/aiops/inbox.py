"""TR-01: quét data/inbox/ (mô phỏng email hóa đơn) → AI đọc → ghi bảng hoa_don (chống trùng theo khóa) → processed/."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import invoice_ai
from .ai_log import sync_ai_log
from .base_repo import BaseRepo
from .config import ROOT

INBOX = ROOT / "data" / "inbox"
PROCESSED = INBOX / "processed"


@dataclass
class IngestOutcome:
    status: str  # "mới" | "trùng" | "chờ" (hết hạn mức) | "lỗi AI"
    record_id: str | None
    result: invoice_ai.InvoiceResult


def find_invoice(repo: BaseRepo, key: str) -> dict | None:
    f = json.dumps({"logic": "and", "conditions": [["Khóa hóa đơn", "==", key]]}, ensure_ascii=False)
    recs = repo.list_records("hoa_don", filter_json=f)
    return recs[0] if recs else None


def ingest_text(repo: BaseRepo, text: str, source: str, filename: str = "", test: bool = False,
                on_created: Callable[[str, invoice_ai.InvoiceResult], None] | None = None) -> IngestOutcome:
    is_po = invoice_ai.is_purchase_invoice_text(text)
    res = invoice_ai.extract_po(text) if is_po else invoice_ai.extract(text)
    if res.ai and res.ai.quota_exceeded:
        sync_ai_log(repo)
        return IngestOutcome("chờ", None, res)
    po_id_map = None
    if is_po and res.ok and res.data.get("po_so"):
        try:
            po_id_map = {r.get("Số PO"): r["record_id"] for r in repo.list_records("don_mua_hang", fields=["Số PO"]) if r.get("Số PO")}
        except Exception:
            po_id_map = None
    rec = invoice_ai.to_base_record(res, source, filename, test=test, po_id_map=po_id_map)
    existing = find_invoice(repo, rec["Khóa hóa đơn"])
    if existing:
        sync_ai_log(repo)
        return IngestOutcome("trùng", existing["record_id"], res)
    if is_po and res.ok:
        from .inventory import load_base_inventory_state
        from .three_way_match import explain_discrepancy, match_three_way
        st = load_base_inventory_state(repo)
        po_so = (res.data.get("po_so") or "").strip()
        po_row = next((p for p in st["pos"] if p.get("so_po") == po_so), None)
        po_items = [it for it in st["po_items"] if it.get("so_po") == po_so]
        pnks = []
        for pnk in repo.list_records("phieu_nhap_kho"):
            p_link = pnk.get("PO") or []
            p_no = st["po_id_to_no"].get(p_link[0]["id"]) if p_link and isinstance(p_link[0], dict) else None
            s_link = pnk.get("SKU") or []
            s_code = st["prod_id_to_sku"].get(s_link[0]["id"]) if s_link and isinstance(s_link[0], dict) else None
            if p_no == po_so and s_code:
                pnks.append({"so_po": p_no, "sku": s_code, "so_luong_thuc_nhan": int(pnk.get("Số lượng thực nhận") or 0)})
        tw = match_three_way(res.data, po_row, po_items, pnks)
        if tw.status != "Khớp":
            explain_discrepancy(tw, res.data)
            rec["Trạng thái duyệt"] = ["Chờ duyệt"]
            if tw.ai_review:
                rec["Cần người kiểm tra"] = True
        else:
            rec["Trạng thái duyệt"] = ["Không cần duyệt"]
        rec["Kết quả đối chiếu 3 bên"] = [tw.status]
        rec["Giải thích lệch 3 bên"] = (tw.ai_explanation or tw.summary_text)[:1500]
    rid = repo.create("hoa_don", [rec])
    rid = rid[0] if rid and rid[0] else (find_invoice(repo, rec["Khóa hóa đơn"]) or {}).get("record_id")
    sync_ai_log(repo)
    if on_created and rid:
        on_created(rid, res)
    return IngestOutcome("mới" if res.ok else "lỗi AI", rid, res)


def scan_inbox(repo: BaseRepo | None = None, on_created=None, log=print) -> list[tuple[str, str]]:
    repo = repo or BaseRepo()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    out = []
    for f in sorted(INBOX.glob("*.txt")):
        o = ingest_text(repo, f.read_text(encoding="utf-8"), "Email", f.name, on_created=on_created)
        out.append((f.name, o.status))
        log(f"  {f.name}: {o.status}")
        if o.status == "chờ":
            break  # hết hạn mức: để file lại, lần quét sau chạy tiếp
        shutil.move(str(f), PROCESSED / f.name)
    return out
