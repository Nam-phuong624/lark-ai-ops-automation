"""Chạy lịch tự động (TR-01, TR-03, TR-04, TR-05, SC-01, SC-02). Dừng: Ctrl+C.

Chạy: python scripts/run_scheduler.py                 (chạy thường trực)
      python scripts/run_scheduler.py --list          (in các việc đã đăng ký + lần chạy kế tiếp, rồi thoát)
      python scripts/run_scheduler.py --once TR-05    (chạy ngay một/vài việc rồi thoát)
"""
import logging
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

from aiops.config import ROOT  # noqa: E402
from aiops.scheduler import JOB_FUNCS, build_scheduler  # noqa: E402


def main() -> int:
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        handlers=[logging.FileHandler(ROOT / "logs" / "scheduler.log", encoding="utf-8"),
                                  logging.StreamHandler(sys.stdout)])
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    if "--once" in sys.argv:
        for code in sys.argv[sys.argv.index("--once") + 1:]:
            print(code, "→", str(JOB_FUNCS[code]())[:500])
        return 0
    sched = build_scheduler()
    if "--list" in sys.argv:
        now = datetime.now(sched.timezone)
        for job in sched.get_jobs():
            print(f"{job.id}: {job.name} | {job.trigger} | lần kế tiếp {job.trigger.get_next_fire_time(None, now)}")
        return 0
    print("Scheduler Mẫu Xanh đang chạy:", ", ".join(j.id for j in sched.get_jobs()))
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
