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
    res = invoice_ai.extract(text)
    if res.ai and res.ai.quota_exceeded:
        sync_ai_log(repo)
        return IngestOutcome("chờ", None, res)
    rec = invoice_ai.to_base_record(res, source, filename, test=test)
    existing = find_invoice(repo, rec["Khóa hóa đơn"])
    if existing:
        sync_ai_log(repo)
        return IngestOutcome("trùng", existing["record_id"], res)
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
