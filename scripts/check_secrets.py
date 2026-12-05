"""TC-SEC-01 — quét repo tìm bí mật; xác nhận .env nằm trong .gitignore và không bị git theo dõi.

Quét mọi file git theo dõi hoặc sẽ commit (git ls-files -co --exclude-standard), tìm:
  - mẫu khóa/token phổ biến (Anthropic, Lark tenant/user/app token, private key, AWS…);
  - phép gán bí mật dạng `secret = "…"`;
  - giá trị thật của LARK_APP_SECRET trong .env (đọc trong bộ nhớ, không in ra).
Chỉ in tên file + dòng + loại mẫu, không in nội dung khớp.
Chạy: python scripts/check_secrets.py  → dòng cuối PASS/FAIL, exit 0/1.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PATTERNS = {
    "anthropic_key": re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
    "openai_style_key": re.compile(r"\bsk-[A-Za-z0-9]{32,}"),
    "lark_tenant_token": re.compile(r"\bt-[a-z0-9]{30,}"),
    "lark_user_token": re.compile(r"\bu-[A-Za-z0-9_\-]{30,}"),
    "bearer_token": re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{30,}"),
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "aws_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "secret_assignment": re.compile(
        r"(?i)\b(app_?secret|api_?key|access_?token|client_?secret|password)\b\s*[=:]\s*['\"][A-Za-z0-9_\-]{16,}['\"]"),
}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".ico", ".zip"}


def repo_files() -> list[Path]:
    p = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8")
    return [ROOT / f for f in p.stdout.splitlines() if f.strip()]


def env_secret_values() -> list[str]:
    try:
        from dotenv import dotenv_values
    except ImportError:
        return []
    vals = dotenv_values(ROOT / ".env") if (ROOT / ".env").exists() else {}
    return [v for k, v in vals.items() if v and len(v) >= 12 and re.search(r"SECRET|TOKEN|KEY", k)]


def main() -> int:
    problems: list[str] = []
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines() if (ROOT / ".gitignore").exists() else []
    if ".env" not in [l.strip() for l in ignore]:
        problems.append(".env không có trong .gitignore")
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", ".env"], cwd=ROOT, capture_output=True).returncode
    if tracked == 0:
        problems.append(".env đang bị git theo dõi")
    secrets = env_secret_values()
    files = repo_files()
    for f in files:
        if f.suffix.lower() in SKIP_SUFFIX or not f.is_file() or f.name == ".env":
            continue
        try:
            text = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        rel = f.relative_to(ROOT).as_posix()
        for i, line in enumerate(text.splitlines(), 1):
            for name, pat in PATTERNS.items():
                if pat.search(line):
                    problems.append(f"{rel}:{i} khớp mẫu {name}")
            if any(s in line for s in secrets):
                problems.append(f"{rel}:{i} chứa giá trị bí mật trong .env")
    print(f"Đã quét {len(files)} file (git theo dõi + sẽ commit); .env trong .gitignore: "
          f"{'.env' in [l.strip() for l in ignore]}; .env bị theo dõi: {tracked == 0}; "
          f"so khớp {len(secrets)} giá trị bí mật của .env (không in).")
    for p in problems:
        print("  -", p)
    print("PASS TC-SEC-01 không thấy bí mật trong repo" if not problems else
          f"FAIL TC-SEC-01 {len(problems)} vấn đề")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
