"""P8 — TC-BOT-01..05, TC-BKL-01: gửi lệnh thật vào nhóm (danh nghĩa người dùng) và đọc phản hồi của bot.

Chạy: python scripts/check_bot.py   (tự bật bot nếu chưa chạy)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.checks_bot import check_bot  # noqa: E402

res = check_bot(BaseRepo())
for code, ok, msg in res:
    print(f"{'PASS' if ok else 'FAIL'} {code} {msg}")
sys.exit(0 if all(ok for _, ok, _ in res) else 1)
