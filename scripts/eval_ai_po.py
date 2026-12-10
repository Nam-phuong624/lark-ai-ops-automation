"""Giai đoạn 2 — Đánh giá AI đọc hóa đơn Mua hàng (PO) + đối chiếu 3 bên + AI giải thích lệch → reports/ai_po_eval.md.

Chạy: python scripts/eval_ai_po.py [--ingest-base]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops import claude_runner, invoice_ai  # noqa: E402
from aiops.ai_log import sync_ai_log  # noqa: E402
from aiops.approval import submit_mk_pending  # noqa: E402
from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.three_way_match import explain_discrepancy, match_three_way  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

LABELS = ROOT / "data" / "labels" / "po_invoices_labels.csv"
INBOX_PO = ROOT / "data" / "inbox_po"
SEED = ROOT / "data" / "seed"


def _rd(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ingest-base", action="store_true", help="Ghi 9 HĐ Mua hàng (PO) + phiếu duyệt lệch lên Base")
    a = ap.parse_args()

    labels = _rd(LABELS)
    pos = {r["so_po"]: r for r in _rd(SEED / "purchase_orders.csv")}
    po_items_by_po: dict[str, list[dict]] = {}
    for it in _rd(SEED / "purchase_order_items.csv"):
        po_items_by_po.setdefault(it["so_po"], []).append(it)
    receipts = _rd(SEED / "goods_receipts.csv")

    p_ext = claude_runner.load_prompt("po_invoice_extract")
    p_exp = claude_runner.load_prompt("three_way_explain")

    seen_keys: set[str] = set()
    verdicts: dict[str, str] = {}
    results = []
    ext_ok = tw_ok = exp_ok = exp_total = 0

    for i, lab in enumerate(labels, 1):
        txt = (INBOX_PO / lab["file"]).read_text(encoding="utf-8")
        res = invoice_ai.extract_po(txt)
        if res.ai and res.ai.quota_exceeded:
            print(f"DỪNG: hết hạn mức Claude ở {lab['file']}")
            return 2

        d = res.data if res.ok else {}
        want_items = json.loads(lab["chi_tiet_json"])
        got_items = d.get("chi_tiet_hang") or []
        items_match = (
            [(x["sku"], int(x["so_luong"]), int(x["don_gia"])) for x in got_items]
            == [(x["sku"], int(x["so_luong"]), int(x["don_gia"])) for x in want_items]
        )
        fields_match = (
            d.get("so_hoa_don") == lab["so_hoa_don"]
            and d.get("mst_nguoi_ban") == lab["mst_nguoi_ban"]
            and d.get("po_so") == lab["po_so"]
            and int(d.get("tong_tien") or 0) == int(lab["tong_tien"])
            and items_match
        )
        ext_ok += int(fields_match)
        if res.ai:
            verdicts[res.ai.call_id] = "Đúng" if fields_match else "Sai"

        # Kiểm tra trùng hóa đơn trước đối chiếu
        if res.key in seen_keys:
            got_3way = "Trùng"
            tw = None
        else:
            seen_keys.add(res.key)
            po_so = (d.get("po_so") or "").strip()
            tw = match_three_way(d, pos.get(po_so), po_items_by_po.get(po_so, []), receipts)
            got_3way = tw.status
            if tw.status != "Khớp":
                exp_total += 1
                explain_discrepancy(tw, d)
                ok_exp = bool(tw.ai_explanation and tw.ai_confidence is not None)
                exp_ok += int(ok_exp)
                if tw.ai:
                    verdicts[tw.ai.call_id] = "Đúng" if ok_exp else "Sai"

        ok_3 = got_3way == lab["expected_3way"]
        tw_ok += int(ok_3)
        results.append((lab["file"], lab["po_so"], fields_match, got_3way, lab["expected_3way"], ok_3,
                        tw.ai_confidence if tw else None, tw.ai_explanation if tw else ""))
        print(f"[{i:02d}/{len(labels)}] {lab['file']} extract={'OK' if fields_match else 'SAI'} "
              f"3way={got_3way} (want={lab['expected_3way']})", flush=True)

    n = len(labels)
    if a.ingest_base:
        repo = BaseRepo()
        po_id_map = {r.get("Số PO"): r["record_id"] for r in repo.list_records("don_mua_hang", fields=["Số PO"]) if r.get("Số PO")}
        have_inv = {r.get("Khóa hóa đơn") for r in repo.list_records("hoa_don", fields=["Khóa hóa đơn"])}
        created = 0
        for lab, row_res in zip(labels, results):
            if row_res[3] == "Trùng":
                continue
            txt = (INBOX_PO / lab["file"]).read_text(encoding="utf-8")
            res = invoice_ai.extract_po(txt)
            rec = invoice_ai.to_base_record(res, "Email", lab["file"], test=False, po_id_map=po_id_map)
            if rec["Khóa hóa đơn"] in have_inv:
                continue
            have_inv.add(rec["Khóa hóa đơn"])
            got_3way = row_res[3]
            rec["Kết quả đối chiếu 3 bên"] = [got_3way]
            rec["Giải thích lệch 3 bên"] = row_res[7][:1500]
            rec["Trạng thái duyệt"] = ["Không cần duyệt" if got_3way == "Khớp" else "Chờ duyệt"]
            repo.create("hoa_don", [rec])
            created += 1
        synced = sync_ai_log(repo, verdicts)
        sub = submit_mk_pending(repo, log=print)
        print(f"  Base: +{created} HĐ Mua hàng, +{synced} Nhật ký AI, gửi {sub['three_way_submitted']} phiếu lệch 3 bên.")

    out = ROOT / "reports" / "ai_po_eval.md"
    lines = [
        "# Đánh giá AI hóa đơn Mua hàng (PO) & Giải thích lệch 3 bên", "",
        f"- Thời điểm: {datetime.now():%Y-%m-%d %H:%M}",
        f"- Prompt trích xuất PO: `po_invoice_extract` {p_ext.version}",
        f"- Prompt giải thích lệch: `three_way_explain` {p_exp.version}",
        f"- Trích xuất đủ trường + dòng SKU: **{ext_ok}/{n}** ({ext_ok / n:.1%})",
        f"- Đối chiếu 3 bên & chống trùng khớp kỳ vọng: **{tw_ok}/{n}** ({tw_ok / n:.1%})",
        f"- AI giải thích lệch hợp lệ (có độ tin cậy): **{exp_ok}/{exp_total}**", "",
        "| Tệp | PO | Trích xuất SKU | Kết quả 3 bên | Kỳ vọng | Tin cậy giải thích | Giải thích AI |",
        "|---|---|---|---|---|---|---|",
    ]
    for fn, po, f_ok, g3, w3, o3, conf, exp in results:
        lines.append(f"| {fn} | {po} | {'OK' if f_ok else 'SAI'} | {g3} | {w3} | "
                     f"{conf if conf is not None else '—'} | {(exp or '—').replace('|', '/')[:140]} |")
    lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    return 0 if (ext_ok == n and tw_ok == n and exp_ok == exp_total) else 1


if __name__ == "__main__":
    sys.exit(main())
