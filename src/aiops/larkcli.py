"""Gọi lark-cli (npm @larksuite/cli) từ Python, đọc JSON theo hợp đồng của skill lark-shared (ok == true).

Gọi thẳng `node <npm>/node_modules/@larksuite/cli/scripts/run.js` thay vì shim .cmd để tránh lỗi trích dẫn của cmd.exe
với JSON tiếng Việt. Tham số đường dẫn (@file) phải là đường dẫn tương đối trong thư mục dự án.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TMP_DIR = ROOT / ".tmp_lark"


class LarkCliError(RuntimeError):
    def __init__(self, args, payload, stderr=""):
        self.payload = payload or {}
        err = self.payload.get("error", {}) if isinstance(self.payload, dict) else {}
        self.code = err.get("code")
        self.message = err.get("message") or err.get("msg") or str(payload)[:500]
        super().__init__(f"lark-cli {' '.join(map(str, args[:3]))} lỗi code={self.code}: {self.message} {stderr[-300:]}")


def _command() -> list[str]:
    appdata = os.environ.get("APPDATA")
    if appdata:
        run_js = Path(appdata) / "npm" / "node_modules" / "@larksuite" / "cli" / "scripts" / "run.js"
        node = shutil.which("node")
        if run_js.exists() and node:
            return [node, str(run_js)]
    exe = shutil.which("lark-cli")
    if not exe:
        raise FileNotFoundError("lark-cli")
    return [exe]


_CMD = None


def run(*args: str, as_: str | None = "user", timeout: int = 180, retries: int = 4, raw: bool = False):
    """Chạy lệnh lark-cli, trả dict JSON (hoặc chuỗi nếu raw). Thử lại khi bị giới hạn tần suất/xung đột."""
    global _CMD
    if _CMD is None:
        _CMD = _command()
    argv = [*map(str, args)]
    if as_:
        argv += ["--as", as_]
    env = {**os.environ, "LARKSUITE_CLI_NO_UPDATE_NOTIFIER": "1", "LARKSUITE_CLI_NO_SKILLS_NOTIFIER": "1"}
    env.pop("ANTHROPIC_API_KEY", None)
    delay = 1.5
    for attempt in range(retries + 1):
        p = subprocess.run([*_CMD, *argv], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=ROOT, env=env)
        if raw:
            return p.stdout
        out = p.stdout.strip() or p.stderr.strip()
        try:
            data = json.loads(out) if out else {}
        except json.JSONDecodeError:
            # một số lệnh in nhiều dòng; lấy đối tượng JSON cuối cùng
            data = {}
            for line in reversed(out.splitlines()):
                try:
                    data = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
            if not data:
                data = {"ok": False, "error": {"message": out[:500] or p.stderr[-500:]}}
        if p.returncode == 0 and isinstance(data, dict) and data.get("ok", True) is not False:
            return data
        err = LarkCliError(argv, data, p.stderr)
        transient = str(err.code) in {"1254291", "1254607", "99991400", "1254290"} or "rate" in err.message.lower() \
            or "too many" in err.message.lower() or "timeout" in err.message.lower()
        if transient and attempt < retries:
            time.sleep(delay)
            delay *= 2
            continue
        raise err


def json_arg(obj, name: str = "payload") -> str:
    """Ghi JSON lớn ra file tạm (đường dẫn tương đối) để truyền dạng @file."""
    TMP_DIR.mkdir(exist_ok=True)
    f = TMP_DIR / f"{name}.json"
    f.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return "@" + f.relative_to(ROOT).as_posix()
