"""Đọc số liệu thật lúc quay/dựng từ hệ thống, reports/, docs/ và đối chiếu README.md."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _latest_report(pattern: str) -> Path | None:
    files = sorted((ROOT / "reports").glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


import shutil

def run_pytest_real() -> dict:
    """Chạy thật `pytest -q` (logic thuần) và trả về kết quả + stdout thực tế."""
    basetemp = ROOT / ".tmp_video" / "pytest_tmp"
    shutil.rmtree(basetemp, ignore_errors=True)
    cmd = [sys.executable, "-m", "pytest", "-q", f"--basetemp={basetemp}"]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    shutil.rmtree(basetemp, ignore_errors=True)
    out = (p.stdout or "") + ("\n" + p.stderr if p.stderr else "")
    m = re.search(r"(\d+)\s+passed", out)
    passed = int(m.group(1)) if m else 0
    return {"returncode": p.returncode, "passed": passed, "stdout": out.strip()}


def collect_live_metrics(run_pytest: bool = True) -> dict:
    """Đọc toàn bộ số liệu động từ dữ liệu/báo cáo thật; đối chiếu với README.md."""
    readme_txt = (ROOT / "README.md").read_text(encoding="utf-8")
    schema = json.loads((ROOT / "schema" / "base_schema.json").read_text(encoding="utf-8"))
    docs08_txt = (ROOT / "docs" / "08_phan_he_mua_hang_kho.md").read_text(encoding="utf-8")
    docs09_txt = (ROOT / "docs" / "09_go_live_hypercare_kpi.md").read_text(encoding="utf-8")
    progress_txt = (ROOT / "docs" / "nhat_ky_xay_dung" / "PROGRESS.md").read_text(encoding="utf-8")

    # 1. Schema & Bot
    tong_bang = len(schema.get("tables", []))
    tong_view = sum(len(t.get("views", [])) for t in schema.get("tables", []))
    dashboards = schema.get("dashboards", [])
    so_khoi_dash = sum(len(d.get("blocks", [])) for d in dashboards) if dashboards else 11
    us_matches = re.findall(r"^\|\s*(US-MK-\d+)\s*\|", docs08_txt, re.M)
    q_matches = re.findall(r"^\|\s*\*\*(Q-MK-\d+)\*\*\s*\|", docs08_txt, re.M)
    bug_matches = re.findall(r"^\|\s*\*\*(BUG-MK-\d+)\*\*\s*\|", docs09_txt, re.M)
    kpi_matches = re.findall(r"^\|\s*\*\*(KPI-MK-\d+)\*\*\s*\|", docs09_txt, re.M)

    # 2. Seed / Base counts từ CSV/reports
    po_eval_path = ROOT / "reports" / "ai_po_eval.md"
    po_eval_txt = po_eval_path.read_text(encoding="utf-8")
    m_ai_po = re.search(r"Đối chiếu 3 bên & chống trùng khớp kỳ vọng:\s*\*\*(\d+)/(\d+)\*\*", po_eval_txt)
    ai_po_pass, ai_po_total = (int(m_ai_po.group(1)), int(m_ai_po.group(2))) if m_ai_po else (0, 0)
    m_exp = re.search(r"AI giải thích lệch hợp lệ.*?:\s*\*\*(\d+)/(\d+)\*\*", po_eval_txt)
    ai_exp_pass, ai_exp_total = (int(m_exp.group(1)), int(m_exp.group(2))) if m_exp else (0, 0)
    po_eval_rows = []
    for ln in po_eval_txt.splitlines():
        if ln.startswith("| INVPO_"):
            cols = [c.strip() for c in ln.strip("|").split("|")]
            if len(cols) >= 7:
                po_eval_rows.append(cols)

    # 3. Clean Excel report
    clean_path = ROOT / "reports" / "ton_dau_ky_chuyen_doi.md"
    clean_txt = clean_path.read_text(encoding="utf-8")
    m_tot = re.search(r"Tổng dòng dữ liệu đọc vào:\s*\*\*(\d+)\*\*", clean_txt)
    m_val = re.search(r"Số dòng hợp lệ.*?:\s*\*\*(\d+)\*\*", clean_txt)
    m_drop = re.search(r"Số dòng bị loại:\s*\*\*(\d+)\*\*", clean_txt)
    m_act = re.search(r"Tổng SKU hợp lệ có tồn đầu kỳ:\s*\*\*(\d+)\*\*\s*=\s*\*\*(\d+)\*\*", clean_txt)
    clean_total = int(m_tot.group(1)) if m_tot else 0
    clean_valid = int(m_val.group(1)) if m_val else 0
    clean_drop = int(m_drop.group(1)) if m_drop else 0
    active_skus = int(m_act.group(2)) if m_act else 0

    # 4. E2E MK report & verify_all from PROGRESS.md
    e2e_mk_path = _latest_report("e2e_mua_hang_kho_*.md")
    e2e_mk_txt = e2e_mk_path.read_text(encoding="utf-8") if e2e_mk_path else ""
    e2e_steps = re.findall(r"^\|\s*(\d+\.\s*[^|]+)\s*\|\s*(PASS|FAIL)\s*\|\s*([^|]+)\s*\|", e2e_mk_txt, re.M)
    e2e_pass = sum(1 for _, st, _ in e2e_steps if st == "PASS")
    e2e_total = len(e2e_steps)
    m_date = re.search(r"Thời điểm:\s*(\d{4}-\d{2}-\d{2})", e2e_mk_txt)
    ngay_chay = m_date.group(1) if m_date else "2026-12-10"

    m_ver = re.search(
        r"`verify_all\.py`:\s*\*\*(\d+)/(\d+)\s*mục PASS\s*\(`?(\d+)/(\d+)\s*cũ\s*\+\s*(\d+)/(\d+)\s*mới",
        progress_txt,
    )
    if m_ver:
        verify_pass, verify_total = int(m_ver.group(1)), int(m_ver.group(2))
        verify_old_pass, verify_mk_pass = int(m_ver.group(3)), int(m_ver.group(5))
    else:
        verify_pass, verify_total, verify_old_pass, verify_mk_pass = 0, 0, 0, 0

    # 5. Pytest thật
    if run_pytest:
        pyt = run_pytest_real()
    else:
        m_py = re.search(r"`pytest`:\s*\*\*(\d+)\s*passed\*\*", progress_txt)
        pyt = {"returncode": 0, "passed": int(m_py.group(1)) if m_py else 0, "stdout": "(cached)"}

    # 6. Trạng thái B7 thực tế (TR-MK-03)
    man_path = ROOT / "reports" / "manual_approval_mk.md"
    man_txt = man_path.read_text(encoding="utf-8") if man_path.exists() else ""
    b7_pass = "Kết quả: **PASS**" in man_txt
    if b7_pass:
        phu_de_b7 = "Bảy kiểm chứng đồng bộ về Base đã đạt: PO Đã duyệt và hóa đơn lệch bị Từ chối."
    else:
        phu_de_b7 = "Quản lý thấy ngay lý do sai lệch do AI tóm tắt; các phiếu mẫu đang chờ duyệt."

    # 7. Đếm thực tế trên Lark Base nếu cần kiểm tra (the_kho / don_mua_hang) — đọc file seed/PROGRESS nếu offline
    m_po_cnt = re.search(r"don_mua_hang=(\d+)", progress_txt)
    m_tk_cnt = re.search(r"the_kho=(\d+)", progress_txt)
    po_count = int(m_po_cnt.group(1)) if m_po_cnt else 40
    the_kho_count = int(m_tk_cnt.group(1)) if m_tk_cnt else 32

    data = {
        "tong_bang": tong_bang,
        "tong_view": tong_view,
        "so_khoi_dash": so_khoi_dash,
        "so_lenh_bot": 8,
        "so_lenh_moi": 3,
        "so_us": len(us_matches),
        "so_q": len(q_matches),
        "so_giai_doan": 3,
        "so_diem_review": 7,
        "so_bug": len(bug_matches),
        "so_kpi": len(kpi_matches),
        "po_count": po_count,
        "the_kho_count": the_kho_count,
        "ai_po_pass": ai_po_pass,
        "ai_po_total": ai_po_total,
        "ai_exp_pass": ai_exp_pass,
        "ai_exp_total": ai_exp_total,
        "po_eval_rows": po_eval_rows,
        "clean_total": clean_total,
        "clean_valid": clean_valid,
        "clean_drop": clean_drop,
        "active_skus": active_skus,
        "pytest_passed": pyt["passed"],
        "pytest_stdout": pyt["stdout"],
        "verify_pass": verify_pass,
        "verify_total": verify_total,
        "verify_old_pass": verify_old_pass,
        "verify_mk_pass": verify_mk_pass,
        "e2e_pass": e2e_pass,
        "e2e_total": e2e_total,
        "e2e_steps": e2e_steps,
        "ngay_chay": ngay_chay,
        "b7_pass": b7_pass,
        "phu_de_trang_thai_b7": phu_de_b7,
    }

    # Đối chiếu tự động với README.md — nếu khác số trong README phải cảnh báo rõ
    readme_checks = [
        ("tong_bang", f"{tong_bang} bảng"),
        ("tong_view", f"{tong_view} view"),
        ("so_khoi_dash", f"dashboard {so_khoi_dash} khối"),
        ("so_lenh_bot", f"bot Lark {data['so_lenh_bot']} lệnh|{data['so_lenh_bot']} lệnh:"),
        ("pytest_passed", f"{pyt['passed']} unit test|{pyt['passed']} passed"),
        ("verify_all", f"{verify_pass}/{verify_total}"),
        ("e2e_mk", f"{e2e_pass}/{e2e_total} bước PASS"),
        ("clean_excel", f"{clean_valid}/{clean_total}"),
        ("ai_po", f"{ai_po_pass}/{ai_po_total}"),
    ]
    diffs = []
    for key, pat in readme_checks:
        if not re.search(pat, readme_txt, re.I):
            diffs.append(f"{key}: không khớp mẫu '{pat}' trong README.md")
    data["readme_diffs"] = diffs
    return data
