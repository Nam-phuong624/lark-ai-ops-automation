"""TC-ENV-01, TC-DATA-01, TC-AI-04, TC-AI-05, TC-SCH-01 — dùng trong scripts/verify_all.py."""
from __future__ import annotations

import csv
import re
from pathlib import Path

from . import claude_runner
from .base_repo import BaseRepo
from .config import ROOT


def check_env() -> list[tuple[str, bool, str]]:
    from dotenv import dotenv_values
    keys = [l.split("=", 1)[0].strip() for l in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
            if "=" in l and not l.lstrip().startswith("#")]
    vals = dotenv_values(ROOT / ".env") if (ROOT / ".env").exists() else {}
    status = {k: "SET" if vals.get(k) else "MISSING" for k in keys}
    missing = [k for k, v in status.items() if v == "MISSING"]
    return [("TC-ENV-01", not missing, f"{len(keys) - len(missing)}/{len(keys)} biến SET"
                                        + (f"; MISSING: {', '.join(missing)}" if missing else ""))]


# (bảng, file nguồn, trường khóa, cột khóa, bộ lọc bản ghi nền trên Base)
DATA_SOURCES = [
    ("san_pham", "products.csv", "SKU", "sku", None),
    ("chien_dich_qc", "campaigns.csv", "Mã chiến dịch", "ma_chien_dich", None),
    ("chi_phi_qc", "ad_spend.csv", "Mã dòng", "ma_dong", None),
    ("don_hang", "orders.csv", "Mã đơn", "ma_don", "Là dữ liệu thử"),
    ("giao_dich_ngan_hang", "bank_transactions.csv", "Mã giao dịch", "ma_giao_dich", "Là dữ liệu thử"),
    ("khao_sat_as_is", "as_is_survey.csv", "Mã bước", "Mã bước", None),
    ("yeu_cau_tu_dong_hoa", "automation_backlog.csv", "Mã hạng mục", "Mã hạng mục", "Nguồn"),
]


def check_data(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    """Số bản ghi dữ liệu nền trên Base = số dòng file nguồn (không tính dữ liệu thử / hạng mục từ bot)."""
    bad, parts = [], []
    for key, fname, kf, kc, extra in DATA_SOURCES:
        src = [r[kc] for r in csv.DictReader((ROOT / "data" / "seed" / fname).open(encoding="utf-8"))]
        recs = repo.list_records(key, fields=[kf] + ([extra] if extra else []))
        if extra == "Là dữ liệu thử":
            recs = [r for r in recs if not r.get(extra)]
        elif extra == "Nguồn":
            recs = [r for r in recs if (r.get("Nguồn") or [None])[0] != "Góp ý bot"]
        base_keys = [r.get(kf) for r in recs]
        ok = len(base_keys) == len(src) and set(base_keys) == set(src)
        parts.append(f"{key} {len(base_keys)}/{len(src)}")
        if not ok:
            bad.append(key)
    return [("TC-DATA-01", not bad, "; ".join(parts) + (f" — LỆCH: {bad}" if bad else ""))]


def check_ai_log(repo: BaseRepo) -> list[tuple[str, bool, str]]:
    from .ai_log import sync_ai_log
    sync_ai_log(repo)
    calls = [e["call_id"] for e in claude_runner.ledger_entries()]
    rows = [r.get("Mã lần gọi") for r in repo.list_records("nhat_ky_ai", fields=["Mã lần gọi"])]
    missing = set(calls) - set(rows)
    dup = len(rows) - len(set(rows))
    ok = bool(calls) and not missing and not dup and len(rows) == len(calls)
    return [("TC-AI-04", ok, f"{len(calls)} lần gọi claude -p trong sổ ghi, {len(rows)} dòng nhat_ky_ai; "
                             f"thiếu {len(missing)}, trùng {dup}")]


def check_ai_policy() -> list[tuple[str, bool, str]]:
    """Quét mã: không import anthropic, không gọi API Anthropic, không đặt API key; chỉ claude_runner.py dựng lệnh
    `claude -p`."""
    viol = []
    files = [p for d in ("src", "scripts", "tests") for p in (ROOT / d).rglob("*.py")]
    for p in files:
        rel = p.relative_to(ROOT).as_posix()
        t = p.read_text(encoding="utf-8")
        if re.search(r"^\s*(import anthropic|from anthropic\b)", t, re.M):
            viol.append(f"{rel}: import anthropic")
        if re.search("api" + r"\.anthropic\.com|x-api" + "-key", t):  # ghép chuỗi để file này không tự khớp
            viol.append(f"{rel}: gọi API Anthropic")
        if re.search(r"""ANTHROPIC_API_KEY['"]?\s*\]?\s*=(?!=)""", t) or re.search(r"environ\[['\"]ANTHROPIC_API_KEY['\"]\]\s*=", t):
            viol.append(f"{rel}: đặt ANTHROPIC_API_KEY")
        if rel != "src/aiops/claude_runner.py" and not rel.startswith("tests/") and \
                re.search(r"""['"]-p['"]""", t) and re.search(r"claude", t, re.I) and "build_command" not in t:
            viol.append(f"{rel}: tự dựng lệnh claude -p ngoài claude_runner")
        if rel != "src/aiops/claude_runner.py" and re.search(r"\bbuild_command\(", t) and not rel.startswith("tests/"):
            viol.append(f"{rel}: dựng lệnh claude ngoài claude_runner")
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    if re.search(r"^\s*anthropic\b", req, re.M | re.I):
        viol.append("requirements.txt: anthropic")
    return [("TC-AI-05", not viol, f"quét {len(files)} file .py + requirements.txt: {len(viol)} vi phạm"
                                   + (f" {viol}" if viol else ""))]


def check_scheduler() -> list[tuple[str, bool, str]]:
    from .scheduler import build_scheduler
    sched = build_scheduler()
    jobs = {j.id: str(j.trigger) for j in sched.get_jobs()}
    want = {"TR-01": "interval[0:05:00]", "TR-03": "interval[0:01:00]", "TR-04": "interval[0:01:00]",
            "SC-01": "cron[hour='8', minute='0']", "SC-02": "cron[hour='8', minute='5']"}
    bad = {k: jobs.get(k) for k, v in want.items() if jobs.get(k) != v}
    return [("TC-SCH-01", not bad, f"đăng ký {sorted(jobs)}; lịch: " + ", ".join(f"{k}={jobs.get(k)}" for k in want)
             + (f"; SAI: {bad}" if bad else ""))]


def latest_code_mtime() -> float:
    files = [p for d in ("src", "scripts", "prompts") for p in (ROOT / d).rglob("*") if p.is_file()
             and p.suffix in (".py", ".md") and "__pycache__" not in p.parts]
    return max(p.stat().st_mtime for p in files)


def newest(pattern: str) -> Path | None:
    c = sorted((ROOT / "reports").glob(pattern), key=lambda p: p.stat().st_mtime)
    return c[-1] if c else None
