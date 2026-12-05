"""P3 — liệt kê bảng + số trường qua API và đối chiếu schema (TC-BASE-01..03)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from aiops.checks_base import check_base  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
res = check_base()
for code, ok, msg in res:
    print(f"{'PASS' if ok else 'FAIL'} {code} {msg}")
sys.exit(0 if all(ok for _, ok, _ in res) else 1)
