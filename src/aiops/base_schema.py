"""Đọc schema/base_schema.json và ánh xạ kiểu logic → định nghĩa trường Lark Base (theo skill lark-base,
references/lark-base-field-schema.md). Dùng chung cho setup_base.py, load_data.py và verify_all.py."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schema" / "base_schema.json"
IDS_PATH = ROOT / "config" / "base_ids.json"

# kiểu logic → kiểu Lark khi đọc lại qua +field-list
LARK_TYPE = {"text": "text", "single_select": "select", "currency_vnd": "number", "checkbox": "checkbox",
             "link": "link", "date": "datetime", "datetime": "datetime", "number": "number", "percent": "number",
             "formula": "formula", "attachment": "attachment"}


def load_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def load_ids() -> dict:
    return json.loads(IDS_PATH.read_text(encoding="utf-8")) if IDS_PATH.exists() else {}


def save_ids(ids: dict) -> None:
    IDS_PATH.parent.mkdir(parents=True, exist_ok=True)
    IDS_PATH.write_text(json.dumps(ids, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def options_of(field: dict, schema: dict) -> list[str]:
    return field.get("options") or schema["enums"].get(field.get("enum", ""), [])


def _formula_expr(expr: str, field_names: list[str]) -> str:
    """Chuyển biểu thức logic trong schema (tên trường trần) sang cú pháp Lark: [Tên trường]."""
    m = re.fullmatch(r"IF\(\s*(.+?)\s*=\s*(.+?)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", expr)
    if m:
        fld, val, t_val, f_val = m.groups()
        val = val.strip().strip('"').strip("'")
        return f'IF([{fld.strip()}]="{val}",{t_val},{f_val})'
    out = expr
    for name in sorted(field_names, key=len, reverse=True):
        out = re.sub(rf"(?<!\[){re.escape(name)}(?!\])", f"[{name}]", out)
    return out


def lark_field(field: dict, schema: dict, table_names: dict[str, str], field_names: list[str]) -> dict:
    t, name = field["type"], field["name"]
    if t == "text":
        return {"type": "text", "name": name}
    if t == "single_select":
        return {"type": "select", "name": name, "multiple": False,
                "options": [{"name": o} for o in options_of(field, schema)]}
    if t == "currency_vnd":
        return {"type": "number", "name": name, "style": {"type": "currency", "precision": 0, "currency_code": "VND"}}
    if t == "number":
        return {"type": "number", "name": name,
                "style": {"type": "plain", "precision": field.get("precision", 0), "thousands_separator": True}}
    if t == "percent":
        return {"type": "number", "name": name, "style": {"type": "plain", "precision": 2, "percentage": True}}
    if t == "checkbox":
        return {"type": "checkbox", "name": name}
    if t == "date":
        return {"type": "datetime", "name": name, "style": {"format": "yyyy-MM-dd"}}
    if t == "datetime":
        return {"type": "datetime", "name": name, "style": {"format": "yyyy-MM-dd HH:mm"}}
    if t == "attachment":
        return {"type": "attachment", "name": name}
    if t == "link":
        return {"type": "link", "name": name, "link_table": table_names[field["target"]]}
    if t == "formula":
        return {"type": "formula", "name": name, "expression": _formula_expr(field["expr"], field_names)}
    raise ValueError(f"Kiểu chưa hỗ trợ: {t}")


def block_name(desc: str) -> str:
    """'ROAS theo kênh (cột)' → 'ROAS theo kênh'."""
    return desc.split(" (")[0].strip()
