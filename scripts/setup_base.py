"""P3 — Dựng Lark Base "Mẫu Xanh – AI Ops" theo schema/base_schema.json bằng lark-cli (--as user).

Idempotent: tìm Base/bảng/trường/view/dashboard/khối theo tên trước khi tạo; chạy lại không tạo bản trùng.
Lưu id vào config/base_ids.json. Chạy: python scripts/setup_base.py
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from aiops import larkcli  # noqa: E402
from aiops.base_schema import block_name, lark_field, load_ids, load_schema, options_of, save_ids  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

LOG: list[str] = []


def log(msg: str) -> None:
    LOG.append(msg)
    print(msg, flush=True)


def items(resp: dict) -> list[dict]:
    """Lấy danh sách phần tử từ phản hồi lark-cli (data.items | data.<list> | data là list)."""
    d = resp.get("data", resp)
    if isinstance(d, list):
        return d
    if isinstance(d, dict):
        for k in ("items", "tables", "fields", "views", "dashboards", "blocks", "records"):
            if isinstance(d.get(k), list):
                return d[k]
        for v in d.values():
            if isinstance(v, list) and (not v or isinstance(v[0], dict)):
                return v
    return []


def iid(x: dict, *keys: str) -> str:
    for k in (*keys, "id"):
        if x.get(k):
            return x[k]
    raise KeyError(f"không thấy id trong {list(x)}")


def iname(x: dict) -> str:
    for k in ("name", "table_name", "field_name", "view_name", "title"):
        if x.get(k):
            return x[k]
    return ""


# ------------------------------------------------------------------ Base
def find_or_create_base(schema: dict, first_table: dict, ids: dict) -> tuple[str, bool]:
    name = schema["base_name"]
    tok = ids.get("base_token")
    if tok:
        try:
            r = larkcli.run("base", "+base-get", "--base-token", tok)
            got = (r.get("data") or {}).get("name") or (r.get("data") or {}).get("base", {}).get("name")
            if got in (None, name):
                return tok, False
        except larkcli.LarkCliError as e:
            log(f"  base_token trong config không dùng được ({e.message}); tìm theo tên")
    try:
        r = larkcli.run("base", "+title-resolve", "--title", name)
        d = r.get("data", {})
        cands = d if isinstance(d, list) else (items(r) or [d])
        exact = [c for c in cands if (c.get("title") or c.get("name")) == name]
        if len(exact) == 1:
            return exact[0].get("base_token") or exact[0].get("token") or exact[0].get("obj_token"), False
        if len(exact) > 1:
            raise SystemExit(f"Có {len(exact)} Base cùng tên '{name}' — cần người dùng chọn (xem BLOCKERS)")
    except larkcli.LarkCliError as e:
        if "No Base matched" not in e.message:
            raise
    fields = [lark_field(f, schema, {}, []) for f in first_table["fields"] if f["type"] not in ("link", "formula")]
    r = larkcli.run("base", "+base-create", "--name", name, "--time-zone", "Asia/Bangkok",  # Lark không nhận Asia/Ho_Chi_Minh; cùng UTC+7
                    "--table-name", first_table["name"], "--fields", json.dumps(fields, ensure_ascii=False))
    d = r.get("data", {})
    tok = d.get("base_token") or d.get("base", {}).get("base_token") or d.get("app_token")
    log(f"  Đã tạo Base '{name}'")
    return tok, True


# ------------------------------------------------------------------ bảng & trường
def list_tables(tok: str) -> dict[str, str]:
    r = larkcli.run("base", "+table-list", "--base-token", tok)
    return {iname(t): iid(t, "table_id") for t in items(r)}


def list_fields(tok: str, tid: str) -> dict[str, dict]:
    r = larkcli.run("base", "+field-list", "--base-token", tok, "--table-id", tid)
    return {iname(f): f for f in items(r)}


def ensure_tables(tok: str, schema: dict) -> dict[str, str]:
    existing = list_tables(tok)
    for t in schema["tables"]:
        if t["name"] in existing:
            continue
        fields = [lark_field(f, schema, {}, []) for f in t["fields"] if f["type"] not in ("link", "formula")]
        larkcli.run("base", "+table-create", "--base-token", tok, "--name", t["name"],
                    "--fields", larkcli.json_arg(fields, f"fields_{t['key']}"))
        log(f"  + bảng {t['name']}")
    existing = list_tables(tok)
    wanted = {t["name"] for t in schema["tables"]}
    extra = [n for n in existing if n not in wanted]
    for n in extra:  # bảng mặc định do Base tự tạo (trong Base của dự án) → xóa
        larkcli.run("base", "+table-delete", "--base-token", tok, "--table-id", existing[n], "--yes")
        log(f"  - xóa bảng mặc định '{n}'")
    return {t["key"]: existing[t["name"]] for t in schema["tables"]}


def ensure_fields(tok: str, schema: dict, tids: dict[str, str]) -> None:
    names = {t["key"]: t["name"] for t in schema["tables"]}
    for phase in ("plain", "link", "formula"):
        for t in schema["tables"]:
            have = list_fields(tok, tids[t["key"]])
            todo = []
            for f in t["fields"]:
                kind = f["type"] if f["type"] in ("link", "formula") else "plain"
                if kind == phase and f["name"] not in have:
                    todo.append(lark_field(f, schema, names, [x["name"] for x in t["fields"]]))
            if todo:
                extra = ["--i-have-read-guide"] if phase == "formula" else []
                larkcli.run("base", "+field-create", "--base-token", tok, "--table-id", tids[t["key"]],
                            "--json", larkcli.json_arg(todo, f"newfields_{t['key']}"), *extra)
                log(f"  + {t['name']}: {len(todo)} trường ({phase}) — {', '.join(x['name'] for x in todo)}")
            if phase == "plain":
                for f in t["fields"]:
                    if f["type"] == "single_select" and f["name"] in have:
                        cur_opts = have[f["name"]].get("options") or []
                        cur_names = {o.get("name") for o in cur_opts}
                        add_names = [o for o in options_of(f, schema) if o not in cur_names]
                        if add_names:
                            merged = cur_opts + [{"name": o} for o in add_names]
                            larkcli.run("base", "+field-update", "--base-token", tok, "--table-id", tids[t["key"]],
                                        "--field-id", iid(have[f["name"]], "field_id"),
                                        "--json", json.dumps({"name": f["name"], "type": "select",
                                                              "multiple": False, "options": merged}, ensure_ascii=False),
                                        "--yes")
                            log(f"  ~ {t['name']}.{f['name']}: thêm lựa chọn {', '.join(add_names)}")
        # trường thừa do bảng mặc định sinh ra (vd. trường chính mặc định) — chỉ xóa khi tên không có trong schema
    for t in schema["tables"]:
        have = list_fields(tok, tids[t["key"]])
        wanted = {f["name"] for f in t["fields"]}
        for n, f in have.items():
            if n not in wanted and not f.get("is_primary"):
                # trường liên kết hai chiều tự sinh hoặc trường mặc định: chỉ xóa trường mặc định không phải link
                if f.get("type") != "link":
                    larkcli.run("base", "+field-delete", "--base-token", tok, "--table-id", tids[t["key"]],
                                "--field-id", iid(f, "field_id"), "--yes")
                    log(f"  - xóa trường thừa '{n}' ở {t['name']}")


def delete_blank_records(tok: str, schema: dict, tids: dict[str, str]) -> None:
    from aiops.base_repo import BaseRepo
    repo = BaseRepo({"base_token": tok, "tables": {k: {"table_id": v} for k, v in tids.items()}})
    for t in schema["tables"]:
        recs = repo.list_records(t["key"])
        blank = [r["record_id"] for r in recs
                 if all(v in (None, "", [], False) for k, v in r.items() if k != "record_id")]
        if blank:
            repo.delete(t["key"], blank)
            log(f"  - xóa {len(blank)} dòng trống mặc định ở {t['name']}")


# ------------------------------------------------------------------ view
VIEW_CONFIG = {
    ("chien_dich_qc", "Đang chạy"): {"filter": {"logic": "and", "conditions": [["Ngày kết thúc", ">", "Yesterday"]]}},
    ("chi_phi_qc", "Theo ngày"): {"sort": [{"field": "Ngày", "desc": True}]},
    ("don_hang", "Hôm nay"): {"filter": {"logic": "and", "conditions": [["Ngày đặt", "==", "Today"]]}},
    ("don_hang", "Theo trạng thái"): {"group": [{"field": "Trạng thái", "desc": False}]},
    ("giao_dich_ngan_hang", "Cần xử lý"): {"filter": {"logic": "and", "conditions": [
        ["Trạng thái đối soát", "intersects", ["Lệch", "Không tìm thấy", "Cần kiểm tra"]]]}},
    ("hoa_don", "Chờ duyệt"): {"filter": {"logic": "and", "conditions": [["Trạng thái duyệt", "intersects", ["Chờ duyệt"]]]}},
    ("hoa_don", "Cần kiểm tra"): {"filter": {"logic": "and", "conditions": [["Cần người kiểm tra", "==", True]]}},
    ("cong_no_phai_tra", "Quá hạn"): {"filter": {"logic": "and", "conditions": [["Số ngày quá hạn", ">", 0]]},
                                      "sort": [{"field": "Số ngày quá hạn", "desc": True}]},
    ("bao_cao_ngay", "7 ngày gần nhất"): {"sort": [{"field": "Ngày", "desc": True}]},
    ("bao_cao_ngay", "Lệch số liệu"): {"filter": {"logic": "and", "conditions": [["Kết quả đối chiếu", "intersects", ["Lệch"]]]}},
    ("nhat_ky_ai", "Lỗi / Sai"): {"filter": {"logic": "or", "conditions": [["Lỗi", "non_empty"],
                                                                          ["Kết quả đúng", "intersects", ["Sai"]]]}},
    ("yeu_cau_tu_dong_hoa", "Ưu tiên"): {"sort": [{"field": "Điểm ưu tiên", "desc": True}]},
    ("yeu_cau_tu_dong_hoa", "Tiến độ"): {"group": [{"field": "Trạng thái", "desc": False}]},
    ("khao_sat_as_is", "Điểm nghẽn"): {"filter": {"logic": "and", "conditions": [["Điểm nghẽn", "==", True]]}},
    ("don_hang", "Chờ xuất bù"): {"filter": {"logic": "and", "conditions": [["Trạng thái kho", "intersects", ["Chờ xuất bù"]]]}},
    ("hoa_don", "Mua hàng (PO)"): {"filter": {"logic": "and", "conditions": [["Loại hóa đơn", "intersects", ["Mua hàng (PO)"]]]}},
    ("nha_cung_cap", "Đang hợp tác"): {"filter": {"logic": "and", "conditions": [["Đang hợp tác", "==", True]]}},
    ("don_mua_hang", "Theo trạng thái"): {"group": [{"field": "Trạng thái", "desc": False}]},
    ("don_mua_hang", "Chờ nhận hàng"): {"filter": {"logic": "and", "conditions": [
        ["Trạng thái", "intersects", ["Đã duyệt", "Nhận một phần"]]]}},
    ("chi_tiet_po", "Còn chờ nhận"): {"filter": {"logic": "and", "conditions": [["Số lượng còn chờ", ">", 0]]}},
    ("phieu_nhap_kho", "Có hàng lỗi"): {"filter": {"logic": "and", "conditions": [["Số lượng lỗi", ">", 0]]}},
    ("the_kho", "Tồn kho theo SKU"): {"group": [{"field": "SKU", "desc": False}]},
}


def ensure_views(tok: str, schema: dict, tids: dict[str, str]) -> dict:
    out = {}
    for t in schema["tables"]:
        tid = tids[t["key"]]
        have = {iname(v): iid(v, "view_id") for v in items(larkcli.run("base", "+view-list", "--base-token", tok,
                                                                          "--table-id", tid))}
        out[t["key"]] = {}
        for v in t.get("views", []):
            if v["name"] not in have:
                r = larkcli.run("base", "+view-create", "--base-token", tok, "--table-id", tid,
                                "--json", json.dumps({"name": v["name"], "type": v["type"]}, ensure_ascii=False))
                created = items(r) or [r.get("data", {})]
                vid = iid(created[0], "view_id") if created and created[0] else None
                log(f"  + view {t['name']} / {v['name']} ({v['type']})")
                have = {iname(x): iid(x, "view_id") for x in items(larkcli.run(
                    "base", "+view-list", "--base-token", tok, "--table-id", tid))} if not vid else {**have, v["name"]: vid}
            vid = have[v["name"]]
            out[t["key"]][v["name"]] = vid
            cfg = VIEW_CONFIG.get((t["key"], v["name"]), {})
            if "filter" in cfg:
                larkcli.run("base", "+view-set-filter", "--base-token", tok, "--table-id", tid, "--view-id", vid,
                            "--json", json.dumps(cfg["filter"], ensure_ascii=False))
            if "sort" in cfg:
                larkcli.run("base", "+view-set-sort", "--base-token", tok, "--table-id", tid, "--view-id", vid,
                            "--json", json.dumps({"sort_config": cfg["sort"]}, ensure_ascii=False))
            if "group" in cfg:
                larkcli.run("base", "+view-set-group", "--base-token", tok, "--table-id", tid, "--view-id", vid,
                            "--json", json.dumps({"group_config": cfg["group"]}, ensure_ascii=False))
    return out


# ------------------------------------------------------------------ dashboard
def _ms(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone(timedelta(hours=7))).timestamp() * 1000)


def dashboard_blocks(anchor: date) -> list[tuple[str, str, dict]]:
    week_ago = anchor - timedelta(days=7)
    not_all = {"field_name": "Kênh", "operator": "isNot", "value": "Tất cả"}
    return [
        ("Doanh thu thuần 7 ngày theo kênh", "column", {
            "table_name": "Báo cáo ngày", "series": [{"field_name": "Doanh thu thuần", "rollup": "SUM"}],
            "group_by": [{"field_name": "Ngày", "mode": "integrated", "sort": {"type": "group", "order": "asc"}},
                         {"field_name": "Kênh", "mode": "integrated"}],
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Ngày", "operator": "isGreater", "value": ["ExactDate", _ms(week_ago)]},
                {"field_name": "Ngày", "operator": "isLess", "value": ["ExactDate", _ms(anchor + timedelta(days=1))]},
                not_all]}}),
        ("ROAS theo kênh", "column", {
            "table_name": "Báo cáo ngày", "series": [{"field_name": "ROAS", "rollup": "AVERAGE"}],
            "group_by": [{"field_name": "Kênh", "mode": "integrated"}],
            "filter": {"conjunction": "and", "conditions": [not_all]}}),
        ("Tỷ lệ hủy hoàn theo kênh", "column", {
            "table_name": "Báo cáo ngày", "series": [{"field_name": "Tỷ lệ hủy hoàn", "rollup": "AVERAGE"}],
            "group_by": [{"field_name": "Kênh", "mode": "integrated"}],
            "filter": {"conjunction": "and", "conditions": [not_all]}}),
        ("Dòng tiền ròng theo ngày", "line", {
            "table_name": "Báo cáo ngày", "series": [{"field_name": "Dòng tiền ròng", "rollup": "SUM"}],
            "group_by": [{"field_name": "Ngày", "mode": "integrated", "sort": {"type": "group", "order": "asc"}}],
            "filter": {"conjunction": "and", "conditions": [{"field_name": "Kênh", "operator": "is", "value": "Tất cả"}]}}),
        ("Số giao dịch cần xử lý", "statistics", {
            "table_name": "Giao dịch ngân hàng", "count_all": True,
            "filter": {"conjunction": "or", "conditions": [
                {"field_name": "Trạng thái đối soát", "operator": "is", "value": v}
                for v in ("Lệch", "Không tìm thấy", "Cần kiểm tra")]}}),
        ("Tổng công nợ quá hạn", "statistics", {
            "table_name": "Công nợ phải trả", "series": [{"field_name": "Còn nợ", "rollup": "SUM"}],
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Số ngày quá hạn", "operator": "isGreater", "value": 0}]},
            "number_format": {"formatName": "digital", "precision": 0}}),
        ("Tỷ lệ AI đúng", "statistics", {
            "table_name": "Nhật ký AI", "series": [{"field_name": "Điểm đúng", "rollup": "AVERAGE"}],
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Kết quả đúng", "operator": "isNot", "value": "Chưa kiểm"}]},
            "number_format": {"formatName": "percentage_rounded", "precision": 1}}),
        ("Giá trị tồn kho", "statistics", {
            "table_name": "Thẻ kho", "series": [{"field_name": "Giá trị", "rollup": "SUM"}],
            "number_format": {"formatName": "digital", "precision": 0}}),
        ("SKU dưới điểm đặt hàng", "statistics", {
            "table_name": "Sản phẩm", "count_all": True,
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Cần đặt hàng", "operator": "is", "value": True}]}}),
        ("PO quá hạn giao", "statistics", {
            "table_name": "Đơn mua hàng (PO)", "count_all": True,
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Quá hạn giao", "operator": "is", "value": True}]}}),
        ("Tỷ lệ khớp 3 bên", "statistics", {
            "table_name": "Hóa đơn đầu vào", "series": [{"field_name": "Điểm khớp 3 bên", "rollup": "AVERAGE"}],
            "filter": {"conjunction": "and", "conditions": [
                {"field_name": "Loại hóa đơn", "operator": "is", "value": "Mua hàng (PO)"}]},
            "number_format": {"formatName": "percentage_rounded", "precision": 1}}),
    ]


# Bố cục lưới 12 cột (x, y, w, h): hàng chỉ số, rồi biểu đồ rộng (trái) + biểu đồ theo kênh (phải).
# +dashboard-arrange tự xếp làm biểu đồ 7 ngày quá cao và dòng tiền quá hẹp nên đặt vị trí cố định.
DASHBOARD_LAYOUT = {
    "Số giao dịch cần xử lý": (0, 0, 4, 2), "Tổng công nợ quá hạn": (4, 0, 4, 2), "Tỷ lệ AI đúng": (8, 0, 4, 2),
    "Doanh thu thuần 7 ngày theo kênh": (0, 2, 8, 5), "Tỷ lệ hủy hoàn theo kênh": (8, 2, 4, 5),
    "Dòng tiền ròng theo ngày": (0, 7, 8, 5), "ROAS theo kênh": (8, 7, 4, 5),
    "Giá trị tồn kho": (0, 12, 3, 2), "SKU dưới điểm đặt hàng": (3, 12, 3, 2),
    "PO quá hạn giao": (6, 12, 3, 2), "Tỷ lệ khớp 3 bên": (9, 12, 3, 2),
}


def apply_layout(tok: str, did: str) -> None:
    for b in items(larkcli.run("base", "+dashboard-block-list", "--base-token", tok, "--dashboard-id", did)):
        want = DASHBOARD_LAYOUT.get(iname(b))
        if not want:
            continue
        pos = dict(zip(("x", "y", "w", "h"), want))
        if b.get("position") != pos:
            larkcli.run("base", "+dashboard-block-update", "--base-token", tok, "--dashboard-id", did,
                        "--block-id", iid(b, "block_id"), "--position", json.dumps(pos))
            log(f"  ~ vị trí khối {iname(b)} → {want}")


def ensure_dashboard(tok: str, schema: dict, anchor: date) -> dict:
    out = {}
    for dsh in schema["dashboards"]:
        have = {iname(d): iid(d, "dashboard_id", "block_id") for d in items(
            larkcli.run("base", "+dashboard-list", "--base-token", tok))}
        if dsh["name"] not in have:
            r = larkcli.run("base", "+dashboard-create", "--base-token", tok, "--name", dsh["name"])
            log(f"  + dashboard {dsh['name']}")
            have = {iname(d): iid(d, "dashboard_id", "block_id") for d in items(
                larkcli.run("base", "+dashboard-list", "--base-token", tok))}
        did = have[dsh["name"]]
        blocks = {iname(b) for b in items(larkcli.run("base", "+dashboard-block-list", "--base-token", tok,
                                                      "--dashboard-id", did))}
        wanted = {block_name(b) for b in dsh["blocks"]}
        created = False
        for name, typ, cfg in dashboard_blocks(anchor):
            if name in blocks or name not in wanted:
                continue
            try:
                larkcli.run("base", "+dashboard-block-create", "--base-token", tok, "--dashboard-id", did,
                            "--name", name, "--type", typ, "--data-config", json.dumps(cfg, ensure_ascii=False))
            except larkcli.LarkCliError as e:
                if len(cfg.get("group_by", [])) > 1:  # cột chồng không được chấp nhận → 1 chiều nhóm
                    log(f"  ! {name}: nhóm 2 chiều bị từ chối ({e.message[:120]}); dùng 1 chiều Kênh")
                    cfg = {**cfg, "group_by": [{"field_name": "Kênh", "mode": "integrated"}]}
                    larkcli.run("base", "+dashboard-block-create", "--base-token", tok, "--dashboard-id", did,
                                "--name", name, "--type", typ, "--data-config", json.dumps(cfg, ensure_ascii=False))
                else:
                    raise
            created = True
            log(f"  + khối dashboard {name} ({typ})")
        apply_layout(tok, did)
        out[dsh["name"]] = did
    return out


def main() -> None:
    schema = load_schema()
    ids = load_ids()
    anchor = date.fromisoformat((ROOT / "data" / "seed" / "_anchor_date.txt").read_text(encoding="utf-8").strip())
    log("== Base")
    tok, new = find_or_create_base(schema, schema["tables"][0], ids)
    ids["base_token"], ids["base_name"] = tok, schema["base_name"]
    save_ids(ids)
    log("== Bảng")
    tids = ensure_tables(tok, schema)
    ids["tables"] = {t["key"]: {"table_id": tids[t["key"]], "name": t["name"]} for t in schema["tables"]}
    save_ids(ids)
    log("== Trường")
    ensure_fields(tok, schema, tids)
    log("== Dòng trống mặc định")
    delete_blank_records(tok, schema, tids)
    log("== View")
    ids["views"] = ensure_views(tok, schema, tids)
    save_ids(ids)
    log("== Dashboard")
    ids["dashboards"] = ensure_dashboard(tok, schema, anchor)
    save_ids(ids)
    changes = [l for l in LOG if l.strip().startswith(("+", "-", "Đã tạo"))]
    print(f"\nXONG. Số thay đổi lần chạy này: {len(changes)}")


if __name__ == "__main__":
    main()
