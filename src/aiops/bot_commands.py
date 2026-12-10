"""Xử lý lệnh bot (TR-02): /trogiup, /baocao [yyyy-mm-dd], /doisoat, /hoadon <văn bản|file>, /gopy <nội dung>.

Mỗi lệnh trả về danh sách tin trả lời: ("text", str) hoặc ("card", dict thẻ tương tác Lark). Phần gửi/nhận tin nằm
ở bot.py; module này không biết gì về WebSocket nên test được bằng repo giả.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .base_schema import load_ids
from .config import load_settings
from .kpi import CHANNELS
from .reports import day_summary, money

HELP_LINES = [
    ("/baocao [yyyy-mm-dd]", "Thẻ KPI một ngày (mặc định hôm qua): doanh thu, đơn, hủy/hoàn, chi phí QC, ROAS, "
                             "chi phí/đơn, dòng tiền, chênh lệch kế toán/sàn."),
    ("/doisoat", "Các giao dịch ngân hàng Lệch / Không tìm thấy / Cần kiểm tra và công nợ quá hạn."),
    ("/hoadon <nội dung hóa đơn>", "AI đọc hóa đơn (dán văn bản hoặc gửi file .txt kèm chú thích /hoadon), ghi vào "
                                   "Base; hóa đơn ≥ 5 triệu, tin cậy thấp hoặc thiếu MST sẽ có phiếu duyệt."),
    ("/gopy <mô tả việc lặp lại>", "AI chuẩn hóa góp ý thành hạng mục tự động hóa (nguồn \"Góp ý bot\")."),
    ("/tonkho [SKU]", "Tồn hiện tại, điểm đặt hàng, số lượng đang về theo SKU (hoặc SKU dưới điểm đặt hàng)."),
    ("/muahang", "Danh sách SKU cần đặt hàng kèm số lượng gợi ý và NCC chính."),
    ("/nhapkho <số PO>", "Tóm tắt PO và số lượng từng SKU còn chờ nhận."),
    ("/trogiup", "Danh sách lệnh này."),
]
COMMANDS = ("/trogiup", "/baocao", "/doisoat", "/hoadon", "/gopy", "/tonkho", "/muahang", "/nhapkho")


def today_local() -> date:
    return datetime.now(ZoneInfo(load_settings().timezone or "Asia/Bangkok")).date()


def parse_command(text: str) -> tuple[str | None, str]:
    """'@_user_1 /baocao 2026-11-20' → ('/baocao', '2026-11-20'). Không phải lệnh → (None, text)."""
    t = re.sub(r"@_user_\d+\s*", "", text or "").strip()
    m = re.match(r"^(/[a-zA-Z]+)\b\s*(.*)$", t, re.S)
    if not m or m.group(1).lower() not in COMMANDS:
        return None, t
    return m.group(1).lower(), m.group(2).strip()


def card(title: str, md_blocks: list[str], template: str = "green", note: str = "", button: bool = True) -> dict:
    els = []
    for i, md in enumerate(md_blocks):
        if i:
            els.append({"tag": "hr"})
        els.append({"tag": "div", "text": {"tag": "lark_md", "content": md}})
    url = load_ids().get("base_url")
    if button and url:
        els.append({"tag": "action", "actions": [
            {"tag": "button", "text": {"tag": "plain_text", "content": "Mở Base Mẫu Xanh"}, "type": "primary",
             "url": url}]})
    if note:
        els.append({"tag": "note", "elements": [{"tag": "plain_text", "content": note}]})
    return {"config": {"wide_screen_mode": True},
            "header": {"template": template, "title": {"tag": "plain_text", "content": title}}, "elements": els}


def _sel(v):
    return (v[0] if v else None) if isinstance(v, list) else v


def _n(v) -> int:
    return int(v or 0)


# ---------- /trogiup ----------
def cmd_help() -> list:
    md = "\n".join(f"**{c}** — {d}" for c, d in HELP_LINES)
    return [("card", card("Mẫu Xanh AI Ops — trợ giúp", [md], "blue",
                          note="Dữ liệu giả lập phục vụ demo. Báo cáo tự động gửi lúc 08:00 mỗi ngày."))]


# ---------- /baocao ----------
def report_card(s: dict) -> dict:
    day = s["day"]
    lines = []
    for k in CHANNELS:
        r = s["channels"].get(k)
        if not r:
            continue
        roas = r.get("ROAS")
        cpo = r.get("Chi phí mỗi đơn")
        rate = r.get("Tỷ lệ hủy hoàn")
        lines.append(f"**{k}**: doanh thu thuần {money(_n(r.get('Doanh thu thuần')))} (doanh thu "
                     f"{money(_n(r.get('Doanh thu')))}, hoàn {money(_n(r.get('Doanh thu hoàn')))}) · "
                     f"{_n(r.get('Số đơn'))} đơn, hủy {_n(r.get('Số đơn hủy'))}, hoàn {_n(r.get('Số đơn hoàn'))}"
                     f"{f' ({float(rate):.1%})' if rate is not None else ''} · QC {money(_n(r.get('Chi phí QC')))}, "
                     f"ROAS {('%.2f' % float(roas)) if roas is not None else '—'}, "
                     f"chi phí/đơn {money(cpo) if cpo is not None else '—'}")
    tot = lambda f: sum(_n(r.get(f)) for r in s["channels"].values())  # noqa: E731
    head = (f"**Tổng 4 kênh**: doanh thu thuần **{money(tot('Doanh thu thuần'))}** · {tot('Số đơn')} đơn · "
            f"hủy {tot('Số đơn hủy')} · hoàn {tot('Số đơn hoàn')} · chi phí QC {money(tot('Chi phí QC'))}")
    a = s.get("all") or {}
    cash = (f"**Dòng tiền**: tiền vào {money(_n(a.get('Tiền vào')))} · tiền ra {money(_n(a.get('Tiền ra')))} · "
            f"ròng **{money(_n(a.get('Dòng tiền ròng')))}**")
    if s["lech"]:
        warn = "**⚠ Lệch đối chiếu**: " + "; ".join(
            f"{k} (kế toán {money(_n(s['channels'][k].get('Chênh lệch kế toán')))}"
            f"{', sàn: ' + s['channels'][k].get('Chênh lệch sàn') if s['channels'][k].get('Chênh lệch sàn') else ''})"
            for k in s["lech"])
    else:
        warn = "**Đối chiếu**: khớp file kế toán và file sàn ở mọi kênh."
    return card(f"Báo cáo ngày {day}", [head, "\n".join(lines), cash, warn],
                "red" if s["lech"] else "green", note="Nguồn: bảng Báo cáo ngày (Base). KPI theo docs/04.")


def cmd_report(repo, arg: str) -> list:
    if arg:
        try:
            day = date.fromisoformat(arg.split()[0]).isoformat()
        except ValueError:
            return [("text", f"Ngày không hợp lệ: '{arg}'. Dùng dạng /baocao 2026-11-20")]
    else:
        day = (today_local() - timedelta(days=1)).isoformat()
    s = day_summary(repo, day)
    if not s["channels"] and not s["all"]:
        return [("text", f"Chưa có số liệu báo cáo cho ngày {day}.")]
    return [("card", report_card(s))]


# ---------- /doisoat ----------
def recon_card(txs: list[dict], payables: list[dict]) -> dict:
    by = {}
    for t in txs:
        by.setdefault(_sel(t.get("Trạng thái đối soát")) or "Chưa đối soát", []).append(t)
    summary = " · ".join(f"{k}: {len(by.get(k, []))}" for k in
                         ("Khớp", "Lệch", "Không tìm thấy", "Cần kiểm tra", "Chưa đối soát"))
    blocks = [f"**Giao dịch ngân hàng** ({len(txs)}): {summary}"]
    for st in ("Lệch", "Không tìm thấy", "Cần kiểm tra"):
        items = sorted(by.get(st, []), key=lambda t: t.get("Mã giao dịch") or "")
        if items:
            rows = [f"- {t.get('Mã giao dịch')} · {_sel(t.get('Loại'))} {money(_n(t.get('Số tiền')))} · "
                    f"\"{(t.get('Nội dung chuyển khoản') or '')[:50]}\"" +
                    (f" — {t.get('Ghi chú đối soát')[:80]}" if t.get("Ghi chú đối soát") else "") for t in items[:12]]
            more = f"\n… và {len(items) - 12} giao dịch khác" if len(items) > 12 else ""
            blocks.append(f"**{st}** ({len(items)}):\n" + "\n".join(rows) + more)
    over = [p for p in payables if _n(p.get("Số ngày quá hạn")) > 0]
    owed = sum(_n(p.get("Còn nợ")) for p in payables)
    pl = [f"- {p.get('Mã công nợ')} · {p.get('Nhà cung cấp')} · còn nợ {money(_n(p.get('Còn nợ')))} · quá hạn "
          f"{_n(p.get('Số ngày quá hạn'))} ngày" for p in sorted(over, key=lambda p: -_n(p.get("Số ngày quá hạn")))[:10]]
    blocks.append(f"**Công nợ phải trả**: {len(payables)} hóa đơn, còn nợ {money(owed)}; quá hạn {len(over)}"
                  + ("\n" + "\n".join(pl) if pl else ""))
    bad = sum(len(by.get(k, [])) for k in ("Lệch", "Không tìm thấy", "Cần kiểm tra"))
    return card("Đối soát ngân hàng & công nợ", blocks, "orange" if bad or over else "green",
                note="Nguồn: bảng Giao dịch ngân hàng và Công nợ phải trả (Base), cập nhật mỗi phút.")


def cmd_reconcile(repo) -> list:
    txs = repo.list_records("giao_dich_ngan_hang", fields=["Mã giao dịch", "Loại", "Số tiền", "Nội dung chuyển khoản",
                                                           "Trạng thái đối soát", "Ghi chú đối soát"])
    pay = repo.list_records("cong_no_phai_tra", fields=["Mã công nợ", "Nhà cung cấp", "Còn nợ", "Số ngày quá hạn"])
    return [("card", recon_card(txs, pay))]


# ---------- /hoadon ----------
def invoice_card(outcome, approval_code: str | None) -> dict:
    res = outcome.result
    d = res.data or {}
    if outcome.status == "chờ":
        return card("Chưa đọc được hóa đơn", ["Hạn mức AI tạm hết. Hóa đơn sẽ được đọc lại tự động khi hạn mức "
                                              "được làm mới."], "orange", button=False)
    status = {"mới": "Đã ghi vào Base", "trùng": "Hóa đơn đã có trong Base (không tạo trùng)",
              "lỗi AI": "AI không đọc được — đã tạo bản ghi Cần người kiểm tra"}[outcome.status]
    fields = [("Số hóa đơn", d.get("so_hoa_don")), ("Ký hiệu", d.get("ky_hieu")), ("Ngày", d.get("ngay_hoa_don")),
              ("Nhà cung cấp", d.get("nha_cung_cap")), ("MST", d.get("mst_nguoi_ban") or "(thiếu)"),
              ("Tiền trước thuế", money(d["tien_truoc_thue"]) if d.get("tien_truoc_thue") is not None else None),
              ("Thuế suất", d.get("thue_suat")),
              ("Tiền thuế", money(d["tien_thue"]) if d.get("tien_thue") is not None else None),
              ("Tổng tiền", money(d["tong_tien"]) if d.get("tong_tien") is not None else None),
              ("Danh mục", d.get("danh_muc")), ("Độ tin cậy AI", d.get("do_tin_cay"))]
    md = "\n".join(f"**{k}**: {v}" for k, v in fields if v not in (None, ""))
    appr = (f"**Trạng thái duyệt**: Chờ duyệt — phiếu `{approval_code}` ({'; '.join(res.approval_reasons)})"
            if res.approval_needed and approval_code else
            "**Trạng thái duyệt**: Chờ duyệt (" + "; ".join(res.approval_reasons) + ")" if res.approval_needed
            else "**Trạng thái duyệt**: Không cần duyệt")
    blocks = [f"**{status}**", md or "(không có trường nào)", appr]
    if res.review:
        blocks.append("**Cần người kiểm tra**: " + ("; ".join(res.reasons) or "AI đánh dấu"))
    return card(f"Hóa đơn {d.get('so_hoa_don') or ''}".strip(), blocks,
                "orange" if res.review or res.approval_needed else "green")


def cmd_invoice(repo, text: str, submit_approval) -> list:
    from .inbox import ingest_text
    if len(text) < 30:
        return [("text", "Hãy dán nội dung hóa đơn sau lệnh, ví dụ: /hoadon HÓA ĐƠN GIÁ TRỊ GIA TĂNG … "
                         "(hoặc gửi file .txt có chú thích /hoadon).")]
    out = ingest_text(repo, text, "Bot")
    code = None
    if out.status == "mới" and out.result.approval_needed and out.record_id:
        code = submit_approval(out.record_id)
    elif out.status == "trùng" and out.record_id:
        code = None
    return [("card", invoice_card(out, code))]


# ---------- /gopy ----------
def feedback_card(code: str | None, res) -> dict:
    if not res.ok:
        return card("Chưa ghi nhận góp ý", [f"AI chưa xử lý được góp ý ({res.error[:150]}). Bạn thử lại sau nhé."],
                    "orange", button=False)
    d = res.data
    if not code:
        return card("Góp ý chưa thành hạng mục", [
            "Góp ý này chưa phải một việc lặp lại có thể tự động hóa" +
            (f": {d.get('ly_do_khong_hop_le')}" if d.get("ly_do_khong_hop_le") else ".") +
            "\nHãy mô tả việc bạn làm lặp lại: làm gì, bao lâu một lần, mất bao nhiêu phút."], "orange", button=False)
    hours = d["so_lan_moi_tuan"] * d["phut_moi_lan"] * 4.33 / 60
    md = (f"**Mã hạng mục**: {code}\n**Tên**: {d['ten_hang_muc']}\n**Bộ phận**: {d['bo_phan']}\n"
          f"**Mô tả**: {d['mo_ta_thao_tac_hien_tai']}\n**Tần suất**: {d['so_lan_moi_tuan']:g} lần/tuần × "
          f"{d['phut_moi_lan']:g} phút{' (ước tính)' if d['uoc_tinh'] else ''} ≈ {hours:.1f} giờ/tháng\n"
          f"**Độ khó**: {d['do_kho_1_5']}/5 · **Giải pháp đề xuất**: {d['giai_phap_de_xuat']}\n"
          f"**Trạng thái**: Đề xuất · **Nguồn**: Góp ý bot")
    blocks = [md]
    if d.get("cau_hoi_lam_ro"):
        blocks.append("**BA cần hỏi thêm**:\n" + "\n".join(f"- {q}" for q in d["cau_hoi_lam_ro"]))
    return card(f"Đã ghi nhận góp ý — {code}", blocks, "green")


def cmd_feedback(repo, text: str) -> list:
    from .backlog import create_from_feedback
    if len(text) < 10:
        return [("text", "Hãy mô tả việc lặp lại sau lệnh, ví dụ: /gopy Mỗi sáng em copy số đơn từ 3 sàn sang Excel "
                         "mất 20 phút")]
    code, res = create_from_feedback(repo, text, today_local())
    return [("card", feedback_card(code, res))]


# ---------- /tonkho, /muahang, /nhapkho (Phân hệ Mua hàng - Kho) ----------
def stock_card(plan_rows: list[dict], sku_arg: str = "") -> dict:
    sku_q = sku_arg.strip().upper()
    if sku_q:
        rows = [r for r in plan_rows if r["sku"].upper() == sku_q]
        if not rows:
            return card(f"Tồn kho — {sku_q}", [f"Không tìm thấy SKU `{sku_q}` đang kinh doanh."], "orange")
        r = rows[0]
        md = (f"**SKU**: {r['sku']} — {r['ten_san_pham']}\n"
              f"**Tồn hiện tại**: {r['ton_hien_tai']} · **Điểm đặt hàng**: {r['diem_dat_hang']} "
              f"(tồn an toàn {r['ton_toi_thieu']})\n"
              f"**Bán BQ 28 ngày**: {r['ban_bq_28d']}/ngày · **Lead time NCC**: {r['lead_time']} ngày\n"
              f"**Số lượng đang về**: {r['sl_dang_ve']} · **SL gợi ý đặt**: {r['sl_goi_y']}\n"
              f"**Trạng thái**: {r['ghi_chu']} · **NCC chính**: {r['ten_ncc']}")
        return card(f"Tồn kho {r['sku']}", [md], "orange" if r["duoi_rop"] else "green",
                    note="Tồn kho = tổng thẻ kho theo SKU (BR-MK-01).")

    low = [r for r in plan_rows if r["duoi_rop"]]
    lines = [f"**Tổng SKU kinh doanh**: {len(plan_rows)} · **Dưới điểm đặt hàng**: {len(low)}"]
    show = low if low else sorted(plan_rows, key=lambda x: x["ton_hien_tai"])[:10]
    lines.append("\n".join(
        f"- **{r['sku']}** ({r['ten_san_pham'][:28]}): tồn **{r['ton_hien_tai']}** / ROP {r['diem_dat_hang']} · "
        f"đang về {r['sl_dang_ve']} · _{r['ghi_chu']}_" for r in show[:12]
    ))
    return card("Tình hình tồn kho", lines, "orange" if low else "green",
                note="Dùng `/tonkho <SKU>` để xem chi tiết một mã hàng.")


def purchasing_card(plan_rows: list[dict]) -> dict:
    low = [r for r in plan_rows if r["duoi_rop"]]
    if not low:
        return card("Đề xuất mua hàng", ["Hiện chưa có SKU nào dưới điểm đặt hàng."], "green")
    need_buy = [r for r in low if r["sl_goi_y"] > 0]
    covered = [r for r in low if r["sl_goi_y"] == 0 and r["sl_dang_ve"] > 0]
    blocks = []
    if need_buy:
        blocks.append("**Cần đặt hàng ngay** (chu kỳ phủ 14 ngày):\n" + "\n".join(
            f"- **{r['sku']}** — {r['ten_san_pham'][:26]}: tồn {r['ton_hien_tai']} (ROP {r['diem_dat_hang']}), "
            f"đang về {r['sl_dang_ve']} → gợi ý đặt **{r['sl_goi_y']}** ({r['ten_ncc']})"
            for r in need_buy[:12]
        ))
    if covered:
        blocks.append("**Đã có PO đang về** (SL gợi ý = 0):\n" + "\n".join(
            f"- **{r['sku']}**: tồn {r['ton_hien_tai']} (ROP {r['diem_dat_hang']}), "
            f"đang về {r['sl_dang_ve']} — đã có PO đang về"
            for r in covered[:10]
        ))
    return card("Đề xuất mua hàng (/muahang)", blocks, "orange" if need_buy else "green",
                note="Công thức Q-MK-02: ceil(BQ 28 ngày × (lead time + 14) + tồn an toàn − tồn − đang về).")


def receiving_card(summary: dict) -> dict:
    lines = "\n".join(
        f"- **{ln['sku']}**: đặt {ln['dat']} · đã nhận {ln['da_nhan']} · **còn chờ {ln['con_cho']}** "
        f"(đơn giá {money(ln['don_gia'])})"
        for ln in summary["lines"]
    )
    head = (f"**Số PO**: {summary['so_po']} · **Trạng thái**: {summary['trang_thai']}\n"
            f"**NCC**: {summary['nha_cung_cap']} · **Giao dự kiến**: {summary['ngay_giao_du_kien'] or '—'}\n"
            f"**Tổng tiền**: {money(summary['tong_tien'])} · **Còn chờ nhận**: {summary['tong_con_cho']}/{summary['tong_dat']} SP")
    return card(f"Nhận hàng PO {summary['so_po']}", [head, lines or "(chưa có dòng hàng)"],
                "green" if summary["tong_con_cho"] == 0 else "blue",
                note="Thủ kho ghi nhận phiếu nhập vào bảng Phiếu nhập kho trên Base.")


def _load_plan(repo) -> list[dict]:
    from .inventory import load_base_inventory_state, plan_replenishment
    from .reports import load_base_orders
    st = load_base_inventory_state(repo)
    orders, _, _ = load_base_orders(repo)
    anchor = today_local()
    # Nếu dữ liệu neo cũ hơn hôm nay, dùng max(anchor_file, ngay_hoan_tat) để test 28 ngày chuẩn trên demo
    anchor_file = load_settings()  # chỉ giữ import; kiểm tra _anchor_date.txt
    from .config import ROOT
    af = ROOT / "data" / "seed" / "_anchor_date.txt"
    if af.exists():
        try:
            anchor = date.fromisoformat(af.read_text(encoding="utf-8").strip())
        except ValueError:
            pass
    return plan_replenishment(st["products"], orders, st["ledger"], st["pos"], st["po_items"], st["suppliers"], anchor)


def cmd_stock(repo, arg: str) -> list:
    return [("card", stock_card(_load_plan(repo), arg))]


def cmd_purchasing(repo) -> list:
    return [("card", purchasing_card(_load_plan(repo)))]


def cmd_receiving(repo, arg: str) -> list:
    from .inventory import load_base_inventory_state
    from .purchasing import summarize_po_receiving
    po_no = arg.strip().upper()
    if not po_no:
        return [("text", "Hãy nhập số PO sau lệnh, ví dụ: /nhapkho PO-202612-031")]
    st = load_base_inventory_state(repo)
    po = next((p for p in st["pos"] if (p.get("so_po") or "").upper() == po_no), None)
    if not po:
        return [("text", f"Không tìm thấy PO `{po_no}` trên hệ thống.")]
    items = [it for it in st["po_items"] if it["so_po"] == po["so_po"]]
    sup = next((s["ten_ncc"] for s in st["suppliers"] if s["ma_ncc"] == po["ma_ncc"]), "")
    return [("card", receiving_card(summarize_po_receiving(po, items, sup)))]


def handle(repo, text: str, submit_approval=lambda rid: None) -> tuple[str | None, list]:
    """Trả (lệnh, danh sách trả lời). Lệnh None → tin không phải lệnh (bot bỏ qua trong nhóm)."""
    cmd, arg = parse_command(text)
    if cmd == "/trogiup":
        return cmd, cmd_help()
    if cmd == "/baocao":
        return cmd, cmd_report(repo, arg)
    if cmd == "/doisoat":
        return cmd, cmd_reconcile(repo)
    if cmd == "/hoadon":
        return cmd, cmd_invoice(repo, arg, submit_approval)
    if cmd == "/gopy":
        return cmd, cmd_feedback(repo, arg)
    if cmd == "/tonkho":
        return cmd, cmd_stock(repo, arg)
    if cmd == "/muahang":
        return cmd, cmd_purchasing(repo)
    if cmd == "/nhapkho":
        return cmd, cmd_receiving(repo, arg)
    return None, []
