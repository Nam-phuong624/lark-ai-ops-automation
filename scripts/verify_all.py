"""P10 — Chạy toàn bộ "Kiểm tra tự động" trong docs/05_test_plan.md mục 1, trên Lark thật, đúng thứ tự:
ENV → BASE → DATA → AI → REC → RPT → APV → BOT → BKL → SCH → E2E → SEC.

In `PASS <mã> <mô tả>` / `FAIL <mã> <lý do>` cho từng mục; dòng cuối `ALL CHECKS PASSED` (exit 0) khi tất cả đạt.
- Trước khi kiểm tra, chạy một lượt các việc định kỳ (SC-02 đối soát + công nợ theo ngày hôm nay, TR-04 KPI, TR-05 phê
  duyệt) — đúng như scheduler làm mỗi phút/mỗi sáng — để Base phản ánh ngày hiện tại.
- AI (TC-AI-01..03): chạy scripts/eval_ai.py (dùng cache .ai_cache theo hash đầu vào + phiên bản prompt + model;
  chỉ gọi claude -p cho đầu vào chưa có trong cache).
- E2E: dùng reports/e2e_*.md nếu mới hơn lần sửa mã gần nhất và PASS; nếu không, chạy lại scripts/e2e_demo.py.
Chạy: python scripts/verify_all.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

EXPECTED = ["TC-ENV-01", "TC-BASE-01", "TC-BASE-02", "TC-BASE-03", "TC-DATA-01", "TC-AI-01", "TC-AI-02", "TC-AI-03",
            "TC-AI-04", "TC-AI-05", "TC-REC-01", "TC-REC-02", "TC-REC-03", "TC-RPT-01", "TC-RPT-02", "TC-RPT-03",
            "TC-RPT-04", "TC-APV-01", "TC-APV-02", "TC-APV-03", "TC-BOT-01", "TC-BOT-02", "TC-BOT-03", "TC-BOT-04",
            "TC-BOT-05", "TC-BKL-01", "TC-SCH-01", "TC-E2E-01", "TC-SEC-01"]
results: list[tuple[str, bool, str]] = []


def doc_codes() -> list[str]:
    """Danh sách mã trong docs/05 mục 1 (mở rộng 'TC-BOT-01..05')."""
    text = (ROOT / "docs" / "05_test_plan.md").read_text(encoding="utf-8").split("## 2.")[0]
    out = []
    for m in re.finditer(r"^\| (TC-[A-Z0-9]+)-(\d+)(?:\.\.(\d+))? \|", text, re.M):
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        out += [f"{m.group(1)}-{i:02d}" for i in range(a, b + 1)]
    return out


def emit(rows):
    for code, ok, msg in rows:
        results.append((code, ok, msg))
        print(f"{'PASS' if ok else 'FAIL'} {code} {msg}", flush=True)


def guard(codes: list[str], fn):
    try:
        emit(fn())
    except Exception as e:  # noqa: BLE001 — một nhóm lỗi không làm dừng các nhóm sau
        emit([(c, False, f"lỗi khi kiểm tra: {type(e).__name__}: {str(e)[:250]}") for c in codes])


def run_script(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, env={**os.environ, "PYTHONUTF8": "1"})


def ai_checks():
    p = run_script(["scripts/eval_ai.py"], 3600)
    lines = [l.strip() for l in p.stdout.splitlines() if re.match(r"\s*(PASS|FAIL) TC-AI-0[123]", l)]
    out = []
    for code in ("TC-AI-01", "TC-AI-02", "TC-AI-03"):
        ls = [l for l in lines if f" {code} " in l]
        out.append((code, bool(ls) and all(l.startswith("PASS") for l in ls),
                    "; ".join(l.split(code, 1)[1].strip() for l in ls) + " (reports/ai_eval.md)" if ls else
                    f"eval_ai.py không in kết quả (exit {p.returncode}): {p.stdout[-300:]} {p.stderr[-300:]}"))
    return out


def e2e_check():
    from aiops.checks_misc import latest_code_mtime, newest
    rep = newest("e2e_*.md")
    fresh = rep is not None and rep.stat().st_mtime > latest_code_mtime()
    if not (fresh and "TC-E2E-01: PASS" in rep.read_text(encoding="utf-8")):
        p = run_script(["scripts/e2e_demo.py", "--wait", "0"], 3600)
        rep = newest("e2e_*.md")
        print("   (đã chạy lại e2e_demo.py:", p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-200:],
              ")", flush=True)
    txt = rep.read_text(encoding="utf-8") if rep else ""
    steps = re.findall(r"^\| (\d\. [^|]+) \| (PASS|FAIL) \|", txt, re.M)
    ok = "TC-E2E-01: PASS" in txt and len(steps) == 6 and all(s[1] == "PASS" for s in steps)
    return [("TC-E2E-01", ok, f"{sum(s[1] == 'PASS' for s in steps)}/6 bước PASS — "
                              f"{rep.relative_to(ROOT) if rep else 'chưa có báo cáo'}")]


def sec_check():
    p = run_script(["scripts/check_secrets.py"], 300)
    last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else p.stderr[-200:]
    return [("TC-SEC-01", p.returncode == 0 and last.startswith("PASS TC-SEC-01"), last.replace("PASS TC-SEC-01 ", "")
             .replace("FAIL TC-SEC-01 ", ""))]


def main() -> int:
    t0 = time.time()
    if doc_codes() != EXPECTED:
        print(f"FAIL danh sách kiểm tra khác docs/05: {doc_codes()}")
        return 1
    print(f"Danh sách {len(EXPECTED)} mã kiểm tra khớp docs/05 mục 1.", flush=True)
    from aiops import scheduler
    from aiops.base_repo import BaseRepo
    from aiops.checks_base import check_base
    from aiops.checks_bot import check_bot
    from aiops.checks_misc import check_ai_log, check_ai_policy, check_data, check_env, check_scheduler
    from aiops.checks_p6 import check_reconcile, check_reports
    from aiops.checks_p7 import check_approval
    repo = BaseRepo()

    guard(["TC-ENV-01"], check_env)
    guard(["TC-BASE-01", "TC-BASE-02", "TC-BASE-03"], lambda: check_base(verbose=False))
    guard(["TC-DATA-01"], lambda: check_data(repo))
    guard(["TC-AI-01", "TC-AI-02", "TC-AI-03"], ai_checks)
    guard(["TC-AI-04"], lambda: check_ai_log(repo))
    guard(["TC-AI-05"], check_ai_policy)
    print("   (chạy một lượt SC-02, TR-04, TR-05 như scheduler)", flush=True)
    for job in (lambda: scheduler.job_bank(repo, force=True), lambda: scheduler.job_orders(repo, force=True),
                lambda: scheduler.job_approval(repo)):
        try:
            job()
        except Exception as e:  # noqa: BLE001
            print(f"   ! việc định kỳ lỗi: {e}", flush=True)
    guard(["TC-REC-01", "TC-REC-02", "TC-REC-03"], lambda: check_reconcile(repo))
    guard(["TC-RPT-01", "TC-RPT-02", "TC-RPT-03", "TC-RPT-04"], lambda: check_reports(repo))
    guard(["TC-APV-01", "TC-APV-02", "TC-APV-03"], lambda: check_approval(repo))
    guard(["TC-BOT-01", "TC-BOT-02", "TC-BOT-03", "TC-BOT-04", "TC-BOT-05", "TC-BKL-01"], lambda: check_bot(repo))
    guard(["TC-SCH-01"], check_scheduler)
    guard(["TC-E2E-01"], e2e_check)
    guard(["TC-SEC-01"], sec_check)

    got = [c for c, _, _ in results]
    missing = [c for c in EXPECTED if c not in got]
    n_pass = sum(ok for _, ok, _ in results)
    print(f"\nTổng: {n_pass}/{len(results)} mục PASS; đủ {len(EXPECTED)} mã theo docs/05: {not missing}"
          f"{f' (thiếu {missing})' if missing else ''}; {time.time() - t0:.0f}s")
    if n_pass == len(results) and not missing:
        print("ALL CHECKS PASSED")
        return 0
    print("SOME CHECKS FAILED: " + ", ".join(c for c, ok, _ in results if not ok))
    return 1


if __name__ == "__main__":
    sys.exit(main())
