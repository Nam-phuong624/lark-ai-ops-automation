"""Module DUY NHẤT gọi AI: tiến trình con `claude -p` (Claude Code CLI, gói Pro). Không dùng thư viện anthropic/API key.

- System prompt lấy từ prompts/*.md (phần giữa hai dòng '---'); dữ liệu truyền qua stdin, bọc thẻ theo prompt.
- Kết quả đọc ở `structured_output` (bắt buộc có `--json-schema`); thiếu → lỗi, thử lại tối đa 2 lần.
- cwd = .ai_sandbox/ + `--setting-sources ""` để không nạp CLAUDE.md của dự án (đã kiểm chứng ở P5),
  `--tools ""` + `--permission-mode dontAsk` để không dùng công cụ; xóa ANTHROPIC_API_KEY khỏi env. Không dùng --bare.
- Bộ nhớ đệm .ai_cache/ theo hash(đầu vào + phiên bản prompt + model + schema). Mỗi lần gọi thật ghi 1 dòng vào
  .ai_cache/calls.jsonl (để đối chiếu với bảng nhat_ky_ai — TC-AI-04).
- Hết hạn mức: không lặp vô hạn, không chuyển sang API; trả quota_exceeded=True để nơi gọi xếp hàng chạy lại.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT, load_settings

SANDBOX = ROOT / ".ai_sandbox"
CACHE = ROOT / ".ai_cache"
LEDGER = CACHE / "calls.jsonl"
PROMPTS = ROOT / "prompts"
_LOCK = threading.Lock()  # chạy tuần tự: 1 lời gọi tại một thời điểm
QUOTA_PAT = re.compile(r"usage limit|rate limit|limit reached|hết hạn mức|quota|too many requests|429|overloaded",
                       re.I)


@dataclass
class AIResult:
    ok: bool
    data: dict | None = None
    error: str = ""
    call_id: str = ""
    model: str = ""
    prompt_version: str = ""
    duration_ms: int = 0
    cost_usd: float = 0.0
    cached: bool = False
    attempts: int = 0
    quota_exceeded: bool = False
    extra: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Prompt:
    name: str
    version: str
    system: str


def load_prompt(name: str) -> Prompt:
    text = (PROMPTS / f"{name}.md").read_text(encoding="utf-8")
    m = re.search(r"phiên bản (v[\d.]+)", text)
    version = m.group(1) if m else "v0"
    parts = re.split(r"\n---\n", text)
    system = parts[1].strip() if len(parts) >= 2 else text
    return Prompt(name=name, version=version, system=system)


def _cache_key(prompt: Prompt, model: str, schema: dict, user_text: str) -> str:
    h = hashlib.sha256()
    for part in (prompt.name, prompt.version, hashlib.sha256(prompt.system.encode()).hexdigest(), model,
                 json.dumps(schema, sort_keys=True, ensure_ascii=False), user_text):
        h.update(part.encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()[:32]


def build_command(exe: str, instruction: str, prompt: Prompt, schema: dict, model: str) -> list[str]:
    return [exe, "-p", instruction, "--output-format", "json", "--model", model,
            "--system-prompt", prompt.system, "--json-schema", json.dumps(schema, ensure_ascii=False),
            "--tools", "", "--permission-mode", "dontAsk", "--no-session-persistence", "--strict-mcp-config",
            "--setting-sources", ""]


def _record_call(entry: dict) -> None:
    CACHE.mkdir(exist_ok=True)
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run_structured(prompt: Prompt, user_text: str, schema: dict, task: str, instruction: str | None = None,
                   use_cache: bool = True, max_retries: int = 2, runner=subprocess.run) -> AIResult:
    """Gọi claude -p, trả AIResult. `runner` cho phép mock trong pytest (không gọi thật)."""
    s = load_settings()
    model = s.claude_cli_model
    key = _cache_key(prompt, model, schema, user_text)
    cfile = CACHE / f"{key}.json"
    if use_cache and cfile.exists():
        c = json.loads(cfile.read_text(encoding="utf-8"))
        return AIResult(ok=True, data=c["data"], call_id=c["call_id"], model=model, prompt_version=prompt.version,
                        duration_ms=c.get("duration_ms", 0), cost_usd=c.get("cost_usd", 0.0), cached=True)
    exe = shutil.which(s.claude_cli_path) or s.claude_cli_path
    SANDBOX.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    cmd = build_command(exe, instruction or "Đọc dữ liệu trong tin nhắn và trả kết quả đúng schema.", prompt, schema,
                        model)
    last_err, attempts = "", 0
    with _LOCK:
        for attempt in range(max_retries + 1):
            attempts = attempt + 1
            call_id = f"AI-{datetime.now():%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
            t0 = time.monotonic()
            try:
                p = runner(cmd, input=user_text, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=s.claude_cli_timeout, cwd=SANDBOX, env=env)
                out, rc, stderr = p.stdout, p.returncode, p.stderr
            except subprocess.TimeoutExpired:
                out, rc, stderr = "", -1, f"timeout {s.claude_cli_timeout}s"
            ms = int((time.monotonic() - t0) * 1000)
            try:
                d = json.loads(out) if out.strip() else {}
            except json.JSONDecodeError:
                d = {}
            so = d.get("structured_output")
            cost = float(d.get("total_cost_usd") or 0.0)
            err = ""
            if rc != 0 or d.get("is_error"):
                err = (str(d.get("result") or "") + " " + stderr)[:500].strip() or f"exit={rc}"
            elif not isinstance(so, dict):
                err = "thiếu structured_output"
            quota = bool(err) and bool(QUOTA_PAT.search(err))
            _record_call({"call_id": call_id, "task": task, "time": datetime.now(timezone.utc).isoformat(),
                          "ok": not err, "error": err[:200], "ms": ms, "cost_usd": cost, "prompt": prompt.name,
                          "prompt_version": prompt.version, "model": model, "input_preview": user_text[:200],
                          "result": json.dumps(so, ensure_ascii=False)[:3000] if isinstance(so, dict) else "",
                          "confidence": (so or {}).get("do_tin_cay") if isinstance(so, dict) else None})
            if not err:
                CACHE.mkdir(exist_ok=True)
                cfile.write_text(json.dumps({"call_id": call_id, "data": so, "duration_ms": ms, "cost_usd": cost},
                                            ensure_ascii=False), encoding="utf-8")
                return AIResult(ok=True, data=so, call_id=call_id, model=model, prompt_version=prompt.version,
                                duration_ms=ms, cost_usd=cost, attempts=attempts)
            last_err = err
            if quota:
                return AIResult(ok=False, error=err, call_id=call_id, model=model, prompt_version=prompt.version,
                                duration_ms=ms, attempts=attempts, quota_exceeded=True)
            time.sleep(1.5 * (attempt + 1))
    return AIResult(ok=False, error=last_err, call_id=call_id, model=model, prompt_version=prompt.version,
                    attempts=attempts)


def ledger_entries(task: str | None = None) -> list[dict]:
    if not LEDGER.exists():
        return []
    rows = [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if task is None or r["task"] == task]


def smoke_test(runner=subprocess.run) -> tuple[bool, str]:
    """Kiểm tra môi trường (P0, check_env.py): claude -p chạy được bằng gói Pro và trả structured_output.
    Đây là phép thử kết nối, không phải tác vụ AI nghiệp vụ nên không ghi sổ/nhat_ky_ai và không dùng cache."""
    s = load_settings()
    exe = shutil.which(s.claude_cli_path) or s.claude_cli_path
    SANDBOX.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
              "additionalProperties": False}
    probe = Prompt(name="smoke_test", version="v1", system="Trả về ok=true.")
    with _LOCK:
        try:
            p = runner(build_command(exe, "Trả về ok=true.", probe, schema, s.claude_cli_model), input="",
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=s.claude_cli_timeout, cwd=SANDBOX, env=env)
        except (FileNotFoundError, subprocess.TimeoutExpired) as e:
            return False, type(e).__name__
    try:
        d = json.loads(p.stdout) if p.stdout.strip() else {}
    except json.JSONDecodeError:
        d = {}
    so = d.get("structured_output")
    return (p.returncode == 0 and isinstance(so, dict) and so.get("ok") is True), f"exit={p.returncode} so={so}"
