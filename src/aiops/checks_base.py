"""Kiểm tra Base thật qua API (TC-BASE-01..03). Trả danh sách (mã, đạt?, chi tiết)."""
from __future__ import annotations

from . import larkcli
from .base_schema import LARK_TYPE, block_name, load_ids, load_schema


def _items(r):
    d = r.get("data", r)
    if isinstance(d, list):
        return d
    for k in ("items", "tables", "fields", "views", "dashboards", "blocks"):
        if isinstance(d.get(k), list):
            return d[k]
    return next((v for v in d.values() if isinstance(v, list)), [])


def _name(x):
    return x.get("name") or x.get("table_name") or x.get("field_name") or x.get("view_name") or ""


def check_base(verbose: bool = True) -> list[tuple[str, bool, str]]:
    schema, ids = load_schema(), load_ids()
    tok = ids.get("base_token")
    res = []
    if not tok:
        return [("TC-BASE-01", False, "chưa có config/base_ids.json")]
    base = larkcli.run("base", "+base-get", "--base-token", tok).get("data", {})
    bname = base.get("name") or base.get("base", {}).get("name")
    tables = {_name(t): (t.get("table_id") or t.get("id")) for t in _items(larkcli.run("base", "+table-list", "--base-token", tok))}
    want = [t["name"] for t in schema["tables"]]
    ok1 = bname == schema["base_name"] and sorted(tables) == sorted(want) and len(tables) == len(want)
    res.append(("TC-BASE-01", ok1, f"Base '{bname}', {len(tables)} bảng; thiếu={sorted(set(want) - set(tables))}, "
                                    f"thừa={sorted(set(tables) - set(want))}"))
    bad, total, lines = [], 0, []
    for t in schema["tables"]:
        tid = tables.get(t["name"])
        if not tid:
            bad.append(f"{t['name']}: không có bảng")
            continue
        fields = {_name(f): f.get("type") for f in _items(larkcli.run("base", "+field-list", "--base-token", tok,
                                                                          "--table-id", tid))}
        miss = [f"{f['name']}({LARK_TYPE[f['type']]}≠{fields.get(f['name'])})" for f in t["fields"]
                if fields.get(f["name"]) != LARK_TYPE[f["type"]]]
        total += len(t["fields"])
        lines.append(f"    {t['name']}: {len(fields)} trường trên Base / {len(t['fields'])} theo schema"
                     + (f" — sai: {miss}" if miss else " — khớp tên + kiểu"))
        bad += [f"{t['name']}.{m}" for m in miss]
    if verbose:
        print("\n".join(lines))
    res.append(("TC-BASE-02", not bad, f"{total} trường đối chiếu; sai/thiếu: {bad or 0}"))
    vbad = []
    for t in schema["tables"]:
        tid = tables.get(t["name"])
        have = {_name(v): v.get("type") or v.get("view_type") for v in _items(larkcli.run(
            "base", "+view-list", "--base-token", tok, "--table-id", tid))} if tid else {}
        for v in t.get("views", []):
            if v["name"] not in have:
                vbad.append(f"{t['name']}/{v['name']}")
    dashes = {_name(d): (d.get("dashboard_id") or d.get("block_id") or d.get("id"))
              for d in _items(larkcli.run("base", "+dashboard-list", "--base-token", tok))}
    for dsh in schema["dashboards"]:
        did = dashes.get(dsh["name"])
        if not did:
            vbad.append(f"dashboard {dsh['name']}")
            continue
        blocks = {_name(b) for b in _items(larkcli.run("base", "+dashboard-block-list", "--base-token", tok,
                                                       "--dashboard-id", did))}
        vbad += [f"khối {block_name(b)}" for b in dsh["blocks"] if block_name(b) not in blocks]
    nviews = sum(len(t.get("views", [])) for t in schema["tables"])
    nblocks = sum(len(d["blocks"]) for d in schema["dashboards"])
    res.append(("TC-BASE-03", not vbad, f"{nviews} view + {len(schema['dashboards'])} dashboard / {nblocks} khối; "
                                        f"thiếu: {vbad or 0}"))
    return res
