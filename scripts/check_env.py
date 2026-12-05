"""P0 — Kiểm tra môi trường. In OK / THIẾU cho từng mục, exit 0 khi tất cả OK.

Không in giá trị bí mật: biến .env chỉ in SET/MISSING.
Chạy: .venv\\Scripts\\python.exe scripts/check_env.py  [--skip-claude]
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("LARKSUITE_CLI_NO_UPDATE_NOTIFIER", "1")
os.environ.setdefault("LARKSUITE_CLI_NO_SKILLS_NOTIFIER", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"[{'OK' if ok else 'THIẾU'}] {name}" + (f" — {detail}" if detail else ""))


def run(args: list[str], timeout: int = 60, env: dict | None = None) -> subprocess.CompletedProcess:
    exe = shutil.which(args[0])
    if not exe:
        raise FileNotFoundError(args[0])
    return subprocess.run([exe, *args[1:]], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, cwd=ROOT, env=env)


def env_keys(path: Path) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            out[k.strip()] = bool(v.strip())
    return out


def main() -> int:
    skip_claude = "--skip-claude" in sys.argv

    # 1. Python
    v = sys.version_info
    check("python >= 3.10", v >= (3, 10), f"{v.major}.{v.minor}.{v.micro}")

    # 2. Node, lark-cli
    for name, args in (("node", ["node", "--version"]), ("lark-cli", ["lark-cli", "--version"])):
        try:
            p = run(args)
            check(name, p.returncode == 0, p.stdout.strip())
        except FileNotFoundError:
            check(name, False, "không tìm thấy trong PATH")

    # 3. Skill lark-base
    skill_dirs = [Path.home() / ".claude" / "skills" / "lark-base", Path.home() / ".agents" / "skills" / "lark-base",
                  ROOT / ".claude" / "skills" / "lark-base"]
    found = [d for d in skill_dirs if (d / "SKILL.md").exists()]
    check("skill lark-base", bool(found), str(found[0]) if found else "chưa cài")

    # 4. .env đủ biến theo .env.example
    env_path, ex_path = ROOT / ".env", ROOT / ".env.example"
    if not env_path.exists():
        check(".env tồn tại", False)
    else:
        check(".env tồn tại", True)
        env, ex = env_keys(env_path), env_keys(ex_path)
        missing = [k for k in ex if not env.get(k)]
        for k in ex:
            print(f"    {k}: {'SET' if env.get(k) else 'MISSING'}")
        check(".env đủ biến của .env.example", not missing, f"thiếu: {', '.join(missing)}" if missing else "")
        check("không có ANTHROPIC_API_KEY trong .env", "ANTHROPIC_API_KEY" not in env)
        check(".env nằm trong .gitignore", ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8").split())

    # 5. lark-cli auth status
    try:
        p = run(["lark-cli", "auth", "status", "--json", "--verify"])
        d = json.loads(p.stdout)
        ids = d.get("identities", {})
        user_ok = ids.get("user", {}).get("verified") is True and ids.get("user", {}).get("tokenStatus") == "valid"
        bot_ok = ids.get("bot", {}).get("verified") is True
        check("lark-cli auth (user)", user_ok, ids.get("user", {}).get("message", ""))
        check("lark-cli auth (bot)", bot_ok, ids.get("bot", {}).get("message", ""))
        check("lark-cli brand = lark (quốc tế)", d.get("brand") == "lark", str(d.get("brand")))
    except Exception as e:  # noqa: BLE001
        check("lark-cli auth status", False, type(e).__name__)

    # 6. App trong .env cùng tenant với tài khoản lark-cli (user tìm thấy bot của app)
    try:
        p = run(["lark-cli", "contact", "+search-bot", "--as", "user", "--query", "Mẫu Xanh"])
        bots = json.loads(p.stdout).get("data", {}).get("bots", [])
        check("bot 'Mẫu Xanh AI Ops' thấy được trong tenant", any(b.get("name") == "Mẫu Xanh AI Ops" for b in bots))
    except Exception as e:  # noqa: BLE001
        check("bot 'Mẫu Xanh AI Ops' thấy được trong tenant", False, type(e).__name__)

    # 7. Claude CLI (không có ANTHROPIC_API_KEY trong môi trường)
    check("ANTHROPIC_API_KEY không có trong môi trường shell", "ANTHROPIC_API_KEY" not in os.environ)
    if skip_claude:
        print("    (bỏ qua lời gọi claude -p do --skip-claude)")
    else:
        cenv = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        try:
            p = run(["claude", "-p", "ok", "--output-format", "json", "--model", "haiku"], timeout=180, env=cenv)
            d = json.loads(p.stdout) if p.stdout.strip() else {}
            check("claude -p (haiku) exit 0", p.returncode == 0 and not d.get("is_error"), f"exit={p.returncode}")
            schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"],
                      "additionalProperties": False}
            p = run(["claude", "-p", "Trả về ok=true.", "--output-format", "json", "--model", "haiku",
                     "--json-schema", json.dumps(schema)], timeout=180, env=cenv)
            d = json.loads(p.stdout) if p.stdout.strip() else {}
            so = d.get("structured_output")
            check("claude -p --json-schema → structured_output", isinstance(so, dict) and "ok" in so, str(so))
        except FileNotFoundError:
            check("claude CLI", False, "không tìm thấy trong PATH")

    # 8. venv + thư viện, git
    venv_py = ROOT / ".venv" / "Scripts" / "python.exe"
    if not venv_py.exists():
        venv_py = ROOT / ".venv" / "bin" / "python"
    if venv_py.exists():
        p = subprocess.run([str(venv_py), "-c", "import lark_oapi, dotenv, pandas, apscheduler, pydantic, pytest"],
                           capture_output=True, text=True)
        check(".venv + requirements.txt đã cài", p.returncode == 0, p.stderr.strip()[-200:])
    else:
        check(".venv + requirements.txt đã cài", False, "chưa có .venv")
    check("git init", (ROOT / ".git").is_dir())

    failed = [n for n, ok, _ in results if not ok]
    print("\nKẾT QUẢ P0:", "TẤT CẢ OK" if not failed else f"THIẾU {len(failed)} mục: {'; '.join(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
