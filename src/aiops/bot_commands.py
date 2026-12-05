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
    ("/trogiup", "Danh sách lệnh này."),
]
COMMANDS = ("/trogiup", "/baocao", "/doisoat", "/hoadon", "/gopy")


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
    return None, []
