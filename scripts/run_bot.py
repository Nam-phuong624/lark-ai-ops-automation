"""Chạy bot Lark "Mẫu Xanh AI Ops" (long connection). Dừng: Ctrl+C.

Chạy: python scripts/run_bot.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from aiops.bot import run  # noqa: E402

if __name__ == "__main__":
    run()
