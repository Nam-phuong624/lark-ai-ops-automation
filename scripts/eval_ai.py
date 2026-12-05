"""P5 — Đánh giá AI đọc hóa đơn trên bộ 60 hóa đơn có nhãn → reports/ai_eval.md (TC-AI-01..03).

Chạy: python scripts/eval_ai.py [--limit 10] [--no-base]
- Gọi AI qua claude_runner (có cache: chạy lại không tốn hạn mức nếu prompt/đầu vào không đổi).
- Đồng bộ mọi lần gọi lên bảng Nhật ký AI và đặt "Kết quả đúng" theo nhãn (trừ khi --no-base).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops import claude_runner, invoice_ai  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

LABELS = ROOT / "data" / "labels" / "invoices_labels.csv"
FIELDS = ["so_hoa_don", "ky_hieu", "ngay_hoa_don", "nha_cung_cap", "mst_nguoi_ban", "tien_truoc_thue", "thue_suat",
          "tien_thue", "tong_tien", "danh_muc"]
KEY_FIELDS = ["so_hoa_don", "mst_nguoi_ban", "tong_tien"]  # TC-AI-01
THRESH = {"field": 0.95, "category": 0.90, "hard": 1.0}


def invoice_text(fname: str) -> str:
    for d in (ROOT / "data" / "inbox", ROOT / "data" / "inbox" / "processed"):
        if (d / fname).exists():
            return (d / fname).read_text(encoding="utf-8")
    raise FileNotFoundError(fname)


def norm(field: str, v):
    if v in (None, ""):
        return None
    if field in ("tien_truoc_thue", "tien_thue", "tong_tien"):
        return int(v)
    s = str(v).strip()
    if field == "mst_nguoi_ban":
        s = s.replace(" ", "")
    if field == "nha_cung_cap":
        s = " ".join(s.split()).casefold()
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-base", action="store_true")
    a = ap.parse_args()
    labels = list(csv.DictReader(LABELS.open(encoding="utf-8")))
    if a.limit:
        labels = labels[:a.limit]
    prompt = claude_runner.load_prompt("invoice_extract_classify")
    correct = defaultdict(int)
    per_cat = defaultdict(lambda: [0, 0])
    hard_total = hard_flagged = 0
    no_fix = 0
    verdicts, rows, misses, fresh_calls, cost, ms = {}, [], [], 0, 0.0, []
    for i, lab in enumerate(labels, 1):
        res = invoice_ai.extract(invoice_text(lab["file"]))
        if res.ai and not res.ai.cached:
            fresh_calls += res.ai.attempts
            cost += res.ai.cost_usd
            ms.append(res.ai.duration_ms)
        if res.ai and res.ai.quota_exceeded:
            print(f"DỪNG: hết hạn mức Claude ở {lab['file']} — chạy lại sau khi hạn mức reset (kết quả đã cache).")
            return 2
        d = res.data if res.ok else {}
        ok_fields = {f: norm(f, d.get(f)) == norm(f, lab[f]) for f in FIELDS}
        for f, ok in ok_fields.items():
            correct[f] += ok
        per_cat[lab["danh_muc"]][0] += 1
        per_cat[lab["danh_muc"]][1] += ok_fields["danh_muc"]
        flagged = bool(res.review)
        if lab["hard"] == "true":
            hard_total += 1
            hard_flagged += flagged
        all_key_ok = all(ok_fields[f] for f in KEY_FIELDS + ["danh_muc"])
        if all(ok_fields.values()) and not flagged:
            no_fix += 1
        if res.ai:
            verdicts[res.ai.call_id] = "Đúng" if all_key_ok else "Sai"
        wrong = [f"{f}: AI={d.get(f)!r} nhãn={lab[f]!r}" for f, ok in ok_fields.items() if not ok]
        if wrong or (lab["hard"] == "true" and not flagged):
            misses.append((lab["file"], lab["hard"], lab["loai_kho"], wrong, flagged))
        rows.append((lab["file"], lab["hard"] == "true", flagged, all_key_ok))
        print(f"[{i:02d}/{len(labels)}] {lab['file']} {'cache' if res.ai and res.ai.cached else 'gọi'} "
              f"{'ĐÚNG' if all_key_ok else 'SAI '} {'kiểm tra' if flagged else ''}", flush=True)

    n = len(labels)
    acc = {f: correct[f] / n for f in FIELDS}
    tc1 = all(acc[f] >= THRESH["field"] for f in KEY_FIELDS)
    tc2 = acc["danh_muc"] >= THRESH["category"]
    tc3 = hard_total > 0 and hard_flagged == hard_total
    synced = 0
    if not a.no_base:
        from aiops.ai_log import sync_ai_log
        from aiops.base_repo import BaseRepo
        synced = sync_ai_log(BaseRepo(), verdicts)

    out = ROOT / "reports" / "ai_eval.md"
    out.parent.mkdir(exist_ok=True)
    L = [f"# Đánh giá AI đọc & phân loại hóa đơn", "",
         f"- Thời điểm: {datetime.now():%Y-%m-%d %H:%M}", f"- Prompt: `invoice_extract_classify` {prompt.version}",
         f"- Model: `{invoice_ai.load_settings().claude_cli_model}` qua `claude -p` (gói Pro), cache `.ai_cache/`",
         f"- Số hóa đơn: {n} (khó: {hard_total}); lời gọi mới lần chạy này: {fresh_calls}; "
         f"tổng lời gọi trong sổ ghi: {len(claude_runner.ledger_entries(invoice_ai.TASK))}",
         f"- Chi phí quy đổi lần chạy này (ước tính, không phải tiền thật bị trừ): {cost:.4f} USD; "
         f"thời gian TB/lời gọi: {(sum(ms) / len(ms) / 1000 if ms else 0):.1f} s", "",
         "## Kết quả theo ngưỡng docs/05", "", "| Mã | Chỉ số | Kết quả | Ngưỡng | Đạt |", "|---|---|---|---|---|"]
    for f in KEY_FIELDS:
        L.append(f"| TC-AI-01 | Độ chính xác `{f}` | {acc[f]:.1%} | ≥ 95% | {'PASS' if acc[f] >= 0.95 else 'FAIL'} |")
    L.append(f"| TC-AI-02 | Độ chính xác danh mục | {acc['danh_muc']:.1%} | ≥ 90% | {'PASS' if tc2 else 'FAIL'} |")
    L.append(f"| TC-AI-03 | Hóa đơn khó được gắn cần kiểm tra | {hard_flagged}/{hard_total} | 100% | "
             f"{'PASS' if tc3 else 'FAIL'} |")
    L.append(f"| (BRD) | Hóa đơn AI xử lý không cần sửa | {no_fix / n:.1%} | ≥ 85% | "
             f"{'PASS' if no_fix / n >= 0.85 else 'FAIL'} |")
    L += ["", "## Độ chính xác theo trường", "", "| Trường | Đúng | Tỷ lệ |", "|---|---|---|"]
    L += [f"| `{f}` | {correct[f]}/{n} | {acc[f]:.1%} |" for f in FIELDS]
    L += ["", "## Độ chính xác theo danh mục", "", "| Danh mục | Số HĐ | Đúng | Tỷ lệ |", "|---|---|---|---|"]
    L += [f"| {c} | {t} | {k} | {k / t:.0%} |" for c, (t, k) in sorted(per_cat.items())]
    L += ["", "## Ca sai / ca khó", ""]
    if misses:
        L += ["| Tệp | Khó | Loại | Gắn kiểm tra | Sai lệch |", "|---|---|---|---|---|"]
        L += [f"| {f} | {h} | {k} | {'có' if fl else 'KHÔNG'} | {'; '.join(w) or '—'} |" for f, h, k, w, fl in misses]
    else:
        L.append("Không có.")
    L += ["", f"Nhật ký AI trên Base: tạo mới {synced} dòng, đã đặt 'Kết quả đúng' cho {len(verdicts)} lần gọi.", ""]
    out.write_text("\n".join(L), encoding="utf-8")

    print(f"\nPASS/FAIL (n={n}):")
    for f in KEY_FIELDS:
        print(f"  {'PASS' if acc[f] >= 0.95 else 'FAIL'} TC-AI-01 {f} {acc[f]:.1%} (≥ 95%)")
    print(f"  {'PASS' if tc2 else 'FAIL'} TC-AI-02 danh mục {acc['danh_muc']:.1%} (≥ 90%)")
    print(f"  {'PASS' if tc3 else 'FAIL'} TC-AI-03 khó được gắn kiểm tra {hard_flagged}/{hard_total}")
    print(f"  Không cần sửa: {no_fix}/{n}; lời gọi mới: {fresh_calls}; chi phí quy đổi: {cost:.4f} USD; "
          f"nhật ký Base +{synced}")
    if misses:
        print("Ca sai:", json.dumps(misses, ensure_ascii=False)[:1500])
    return 0 if (tc1 and tc2 and (tc3 or hard_total == 0)) else 1


if __name__ == "__main__":
    sys.exit(main())
