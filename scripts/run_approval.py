"""P7 — Lark Approval: đảm bảo định nghĩa "Mẫu Xanh – Duyệt chi hóa đơn", tạo phiếu cho hóa đơn "Chờ duyệt",
đồng bộ trạng thái phiếu về Base, rồi in TC-APV-01..03.

Chạy: python scripts/run_approval.py            (thiết lập + tạo phiếu + đồng bộ + kiểm tra)
      python scripts/run_approval.py --check    (chỉ đồng bộ + kiểm tra — dùng sau khi bấm duyệt/từ chối)
Idempotent: định nghĩa lưu ở config/base_ids.json; phiếu có uuid theo khóa hóa đơn.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from aiops import approval  # noqa: E402
from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.checks_p7 import check_approval  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def main() -> int:
    repo = BaseRepo()
    if "--check" not in sys.argv:
        info = approval.setup()
        n = approval.submit_pending(repo, info["approval_code"], info["owner_open_id_app"])
        print(f"Tạo phiếu mới: {n}")
    counts = approval.sync_status(repo)
    print(f"Trạng thái các phiếu đang chờ trên Base (theo Lark): {counts}")
    res = check_approval(repo)
    for code, ok, msg in res:
        print(f"{'PASS' if ok else 'FAIL'} {code} {msg}")
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
