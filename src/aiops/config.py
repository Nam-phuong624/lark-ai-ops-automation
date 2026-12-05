"""Cấu hình đọc từ .env qua python-dotenv. Không in giá trị bí mật."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    lark_app_id: str
    lark_app_secret: str
    lark_domain: str
    owner_email: str
    claude_cli_path: str
    claude_cli_model: str
    claude_cli_timeout: int
    approval_threshold: int
    ai_confidence_threshold: float
    reconcile_confidence_threshold: float
    payment_term_days: int
    timezone: str
    report_time: str
    report_chat_name: str


def load_settings() -> Settings:
    v = {**dotenv_values(ROOT / ".env"), **{k: os.environ[k] for k in os.environ if k.startswith(("LARK_", "CLAUDE_CLI_"))}}
    g = lambda k, d="": (v.get(k) or d).strip()  # noqa: E731
    return Settings(
        lark_app_id=g("LARK_APP_ID"), lark_app_secret=g("LARK_APP_SECRET"),
        lark_domain=g("LARK_DOMAIN", "https://open.larksuite.com").rstrip("/"), owner_email=g("LARK_OWNER_EMAIL"),
        claude_cli_path=g("CLAUDE_CLI_PATH", "claude"), claude_cli_model=g("CLAUDE_CLI_MODEL", "haiku"),
        claude_cli_timeout=int(g("CLAUDE_CLI_TIMEOUT_SEC", "120")),
        approval_threshold=int(g("APPROVAL_THRESHOLD_VND", "5000000")),
        ai_confidence_threshold=float(g("AI_CONFIDENCE_THRESHOLD", "0.80")),
        reconcile_confidence_threshold=float(g("RECONCILE_CONFIDENCE_THRESHOLD", "0.90")),
        payment_term_days=int(g("PAYMENT_TERM_DAYS", "30")), timezone=g("TIMEZONE", "Asia/Ho_Chi_Minh"),
        report_time=g("REPORT_TIME", "08:00"), report_chat_name=g("REPORT_CHAT_NAME", "Mẫu Xanh – AI Ops"))
