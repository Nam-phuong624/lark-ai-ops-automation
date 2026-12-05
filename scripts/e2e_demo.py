"""P9 — Kịch bản E2E (docs/05 mục 3) trên Lark thật → reports/e2e_<yyyymmdd>.md.

1. Tạo đơn Website MX123456 (Mới) → Hoàn tất → TR-04 → KPI ngày tăng đúng doanh thu đơn.
2. Giao dịch Thu "thanh toan mx 123456" đúng tiền → TR-03 → Khớp với đơn ở bước 1.
3. File hóa đơn 7.500.000 đ vào data/inbox → TR-01 (AI qua claude -p) → phiếu duyệt → chờ người dùng duyệt
   (--wait giây); nếu chưa duyệt thì dùng phiếu đã duyệt sẵn (hóa đơn "Đã duyệt" còn trong công nợ) → Đã duyệt.
4. Giao dịch Chi đúng MST + tổng tiền → hóa đơn biến khỏi công nợ.
5. /baocao <hôm nay> (gửi dưới danh nghĩa người dùng) → thẻ phản ánh bước 1–4.
6. /gopy … → có hạng mục backlog mới.
Cuối cùng dọn toàn bộ bản ghi thử nghiệm (đơn, giao dịch, hóa đơn, phiếu đang chờ, dòng báo cáo, hạng mục) và tính lại.

Chạy: python scripts/e2e_demo.py [--wait 60] [--keep]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from aiops import approval, scheduler  # noqa: E402
from aiops.base_repo import BaseRepo  # noqa: E402
from aiops.base_schema import load_ids  # noqa: E402
from aiops.bot_commands import today_local  # noqa: E402
from aiops.checks_bot import _ensure_bot, card_text, send_and_wait  # noqa: E402
from aiops.inbox import INBOX, PROCESSED  # noqa: E402
from aiops.reports import money  # noqa: E402

ORDER = "MX123456"
INV_FILE = "INV_E2E_7500000.txt"
INV_KEY = "0319990022|1C26TEE|0099002"
INV_TEXT = """Tiêu đề email: Hóa đơn điện tử số 0099002 — Công ty TNHH Bao bì Lá Xanh (giả lập)

HÓA ĐƠN GIÁ TRỊ GIA TĂNG — Ký hiệu: 1C26TEE — Số: 0099002 — Ngày {d} tháng {m} năm {y}
Đơn vị bán: Công ty TNHH Bao bì Lá Xanh (giả lập) — MST: 0319990022
1. Hộp carton 3 lớp in logo (thùng 500 cái) — Số lượng: 5 — Thành tiền: 6.818.182
Cộng tiền hàng: 6.818.182
Thuế suất GTGT: 10% — Tiền thuế: 681.818 — Tổng thanh toán: 7.500.000"""
FEEDBACK = "Cuối tuần em đối chiếu tay phí vận chuyển của 3 hãng giao hàng với file Excel mất khoảng 45 phút"
TX_THU, TX_CHI = "GDE2E01", "GDE2E02"


def sel(v):
    return (v[0] if v else None) if isinstance(v, list) else v


def flt(field, value):
    return json.dumps({"logic": "and", "conditions": [[field, "==", value]]}, ensure_ascii=False)


class E2E:
    def __init__(self, wait: int):
        self.repo = BaseRepo()
        self.today = today_local()
        self.day = self.today.isoformat()
        self.wait = wait
        self.steps: list[tuple[str, bool, str]] = []
        self.created: dict[str, list[str]] = {"don_hang": [], "giao_dich_ngan_hang": [], "hoa_don": [],
                                              "yeu_cau_tu_dong_hoa": []}
        self.new_instance = None
        self.ctx = {}

    def step(self, name, ok, detail):
        self.steps.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'} {name}: {detail}", flush=True)

    def report_row(self, kenh):
        rows = self.repo.list_records("bao_cao_ngay", filter_json=flt("Khóa", f"{self.day}|{kenh}"))
        return rows[0] if rows else {}

    # ---------- bước 1 ----------
    def s1_order(self):
        r = self.repo
        old = r.list_records("don_hang", filter_json=flt("Mã đơn", ORDER))
        if old:
            r.delete("don_hang", [x["record_id"] for x in old])
            scheduler.job_orders(r, force=True)
        before = int(self.report_row("Website").get("Doanh thu") or 0)
        sku = next(x for x in r.list_records("san_pham", fields=["SKU", "Giá bán"]) if x["SKU"] == "SP001")
        qty, price = 2, int(sku["Giá bán"])
        rid = r.create("don_hang", [{"Mã đơn": ORDER, "Ngày đặt": f"{self.day} 00:00", "Kênh": ["Website"],
                                     "SKU": [{"id": sku["record_id"]}], "Số lượng": qty, "Đơn giá": price,
                                     "Cách gán chiến dịch": ["Tự nhiên"], "Trạng thái": ["Mới"],
                                     "Đã thu tiền": False, "Là dữ liệu thử": True}])[0]
        self.created["don_hang"].append(rid)
        scheduler.job_orders(r)  # đơn "Mới": chưa tính doanh thu
        mid = int(self.report_row("Website").get("Doanh thu") or 0)
        r.update("don_hang", {rid: {"Trạng thái": ["Hoàn tất"], "Ngày hoàn tất": f"{self.day} 00:00"}})
        t0 = time.time()
        out = scheduler.job_orders(r)  # TR-04 phát hiện đổi trạng thái
        after = int(self.report_row("Website").get("Doanh thu") or 0)
        self.ctx["rev"] = qty * price
        ok = out is not None and mid == before and after - before == qty * price
        self.step("1. Đơn Website Mới → Hoàn tất → KPI", ok,
                  f"{ORDER} {qty}×{money(price)}; doanh thu Website {self.day}: trước {money(before)}, khi Mới "
                  f"{money(mid)}, sau Hoàn tất {money(after)} (+{money(after - before)}, kỳ vọng +{money(qty * price)}); "
                  f"TR-04 chạy {time.time() - t0:.0f}s")

    # ---------- bước 2 ----------
    def s2_thu(self):
        r = self.repo
        rid = r.create("giao_dich_ngan_hang", [{"Mã giao dịch": TX_THU, "Ngày": f"{self.day} 00:00", "Loại": ["Thu"],
                                                "Số tiền": self.ctx["rev"], "Nội dung chuyển khoản": "thanh toan mx 123456",
                                                "Đối tác": "Khách lẻ", "Trạng thái đối soát": ["Chưa đối soát"],
                                                "Là dữ liệu thử": True}])[0]
        self.created["giao_dich_ngan_hang"].append(rid)
        out = scheduler.job_bank(r)  # TR-03: có giao dịch "Chưa đối soát"
        tx = r.list_records("giao_dich_ngan_hang", filter_json=flt("Mã giao dịch", TX_THU))[0]
        order = r.list_records("don_hang", filter_json=flt("Mã đơn", ORDER))[0]
        linked = [x.get("id") if isinstance(x, dict) else x for x in (tx.get("Đơn khớp") or [])]
        ok = out is not None and sel(tx.get("Trạng thái đối soát")) == "Khớp" and linked == [order["record_id"]] \
            and bool(order.get("Đã thu tiền"))
        self.step("2. Thu 'thanh toan mx 123456' → Khớp", ok,
                  f"{TX_THU} {money(self.ctx['rev'])}: {sel(tx.get('Trạng thái đối soát'))}, đơn khớp "
                  f"{'MX123456' if linked == [order['record_id']] else linked}, Đã thu tiền={order.get('Đã thu tiền')}")

    # ---------- bước 3 ----------
    def s3_invoice(self):
        r = self.repo
        old = r.list_records("hoa_don", filter_json=flt("Khóa hóa đơn", INV_KEY))
        for x in old:
            self._cancel(x.get("Mã phiếu duyệt"))
        if old:
            r.delete("hoa_don", [x["record_id"] for x in old])
        (PROCESSED / INV_FILE).unlink(missing_ok=True)
        y, m, d = self.day.split("-")
        (INBOX / INV_FILE).write_text(INV_TEXT.format(d=d, m=m, y=y), encoding="utf-8")
        t0 = time.time()
        scan = scheduler.job_inbox(r)  # TR-01
        dt = time.time() - t0
        recs = r.list_records("hoa_don", filter_json=flt("Khóa hóa đơn", INV_KEY))
        rec = recs[0] if recs else {}
        if rec:
            self.created["hoa_don"].append(rec["record_id"])
        code = rec.get("Mã phiếu duyệt")
        inst = approval.get_instance(code) if code else {}
        self.new_instance = code
        ok_ai = rec.get("Tổng tiền") == 7_500_000 and rec.get("MST người bán") == "0319990022"
        ok_apv = sel(rec.get("Trạng thái duyệt")) == "Chờ duyệt" and inst.get("status") == "PENDING"
        detail = (f"TR-01 {scan} trong {dt:.0f}s; AI đọc tổng {rec.get('Tổng tiền')}, MST {rec.get('MST người bán')}; "
                  f"phiếu {str(code)[:8]}… trạng thái Lark {inst.get('status')}, Base {sel(rec.get('Trạng thái duyệt'))}")
        chosen = None
        if ok_ai and ok_apv and self.wait > 0:
            print(f"   Chờ tối đa {self.wait}s để người dùng duyệt phiếu {code} trong Lark…", flush=True)
            end = time.time() + self.wait
            while time.time() < end:
                time.sleep(15)
                scheduler.job_approval(r)  # TR-05
                cur = r.list_records("hoa_don", filter_json=flt("Khóa hóa đơn", INV_KEY))[0]
                if sel(cur.get("Trạng thái duyệt")) == "Đã duyệt":
                    chosen = cur
                    detail += "; người dùng đã duyệt phiếu mới → Base 'Đã duyệt'"
                    break
        if not chosen:
            scheduler.job_bank(r, force=True)
            payable = {x.get("Mã công nợ") for x in r.list_records("cong_no_phai_tra", fields=["Mã công nợ"])}
            pre = [x for x in r.list_records("hoa_don", fields=approval.INVOICE_FIELDS + ["Ngày hóa đơn"])
                   if sel(x.get("Trạng thái duyệt")) == "Đã duyệt" and x.get("Mã phiếu duyệt")
                   and x.get("Khóa hóa đơn") in payable]
            for x in pre:
                if approval.get_instance(x["Mã phiếu duyệt"]).get("status") == "APPROVED":
                    chosen = x
                    detail += (f"; chưa duyệt phiếu mới trong {self.wait}s → dùng phiếu đã duyệt sẵn "
                               f"{x['Mã phiếu duyệt'][:8]}… (HĐ {x.get('Số hóa đơn')}, Lark APPROVED, Base Đã duyệt)")
                    break
            else:
                detail += "; KHÔNG có phiếu đã duyệt sẵn (cần làm BLOCKERS B3)"
        self.ctx["chosen"] = chosen
        self.step("3. Hóa đơn 7.500.000 đ → AI → phiếu duyệt → Đã duyệt", ok_ai and ok_apv and chosen is not None,
                  detail)

    # ---------- bước 4 ----------
    def s4_chi(self):
        r, inv = self.repo, self.ctx.get("chosen")
        if not inv:
            self.step("4. Chi đúng MST + tổng tiền → hết công nợ", False, "bỏ qua: bước 3 chưa có hóa đơn đã duyệt")
            return
        key = inv["Khóa hóa đơn"]
        pay = {x.get("Mã công nợ"): x for x in r.list_records("cong_no_phai_tra")}
        before = pay.get(key)
        amount = int(before.get("Còn nợ")) if before else int(inv.get("Tổng tiền"))
        rid = r.create("giao_dich_ngan_hang", [{
            "Mã giao dịch": TX_CHI, "Ngày": f"{self.day} 00:00", "Loại": ["Chi"], "Số tiền": amount,
            "Nội dung chuyển khoản": f"TT HD {inv.get('Số hóa đơn')} MST {inv.get('MST người bán')}",
            "Đối tác": inv.get("Nhà cung cấp") or "", "Trạng thái đối soát": ["Chưa đối soát"],
            "Là dữ liệu thử": True}])[0]
        self.created["giao_dich_ngan_hang"].append(rid)
        self.ctx["chi"] = amount
        scheduler.job_bank(r)  # TR-03
        tx = r.list_records("giao_dich_ngan_hang", filter_json=flt("Mã giao dịch", TX_CHI))[0]
        after = {x.get("Mã công nợ") for x in r.list_records("cong_no_phai_tra", fields=["Mã công nợ"])}
        ok = before is not None and sel(tx.get("Trạng thái đối soát")) == "Khớp" and key not in after
        self.step("4. Chi đúng MST + tổng tiền → hết công nợ", ok,
                  f"{TX_CHI} {money(amount)} cho HĐ {inv.get('Số hóa đơn')}: {sel(tx.get('Trạng thái đối soát'))}; "
                  f"trong công nợ trước: {before is not None}, sau: {key in after}")

    # ---------- bước 5 ----------
    def s5_report(self, chat_id):
        scheduler.job_orders(self.repo, force=True)  # dòng tiền ngày hôm nay gồm Thu/Chi vừa thêm
        web, al = self.report_row("Website"), self.report_row("Tất cả")
        exp_in, exp_out = self.ctx["rev"], self.ctx.get("chi", 0)
        dt, m, _ = send_and_wait(chat_id, f"/baocao {self.day}", 30)
        txt = card_text(m) if m else ""
        need = [money(int(web.get("Doanh thu thuần") or 0)), money(int(al.get("Tiền vào") or 0)),
                money(int(al.get("Tiền ra") or 0))]
        ok = (dt is not None and all(n in txt for n in need) and int(web.get("Doanh thu") or 0) >= exp_in
              and int(al.get("Tiền vào") or 0) >= exp_in and int(al.get("Tiền ra") or 0) >= exp_out)
        self.step(f"5. /baocao {self.day} phản ánh bước 1–4", ok,
                  f"thẻ sau {dt}s; Website doanh thu {money(int(web.get('Doanh thu') or 0))}, tiền vào "
                  f"{money(int(al.get('Tiền vào') or 0))} (≥ {money(exp_in)}), tiền ra {money(int(al.get('Tiền ra') or 0))} "
                  f"(≥ {money(exp_out)}); thẻ chứa đủ số: {all(n in txt for n in need)}")

    # ---------- bước 6 ----------
    def s6_feedback(self, chat_id):
        before = {x.get("Mã hạng mục") for x in self.repo.list_records("yeu_cau_tu_dong_hoa", fields=["Mã hạng mục"])}
        dt, m, _ = send_and_wait(chat_id, f"/gopy {FEEDBACK}", 90)
        items = self.repo.list_records("yeu_cau_tu_dong_hoa")
        new = [x for x in items if x.get("Mã hạng mục") not in before]
        self.created["yeu_cau_tu_dong_hoa"] += [x["record_id"] for x in new]
        it = new[0] if new else {}
        ok = dt is not None and len(new) == 1 and sel(it.get("Nguồn")) == "Góp ý bot" and \
            it.get("Mã hạng mục") in (card_text(m) if m else "")
        self.step("6. /gopy → hạng mục backlog mới", ok,
                  f"thẻ sau {dt}s; hạng mục {it.get('Mã hạng mục')} '{it.get('Tên hạng mục')}' "
                  f"({sel(it.get('Bộ phận'))}, {it.get('Số lần mỗi tuần')} lần/tuần × {it.get('Phút mỗi lần')} phút)")

    # ---------- dọn ----------
    def _cancel(self, code):
        if not code:
            return
        try:
            if approval.get_instance(code).get("status") == "PENDING":
                ids = load_ids()
                c = approval.cancel_instance(ids["approval"]["approval_code"], code, ids["chat"]["owner_open_id_app"])
                print(f"Rút phiếu thử {code[:8]}…: code={c.get('code')} → {approval.get_instance(code).get('status')}",
                      flush=True)
        except approval.ApprovalError:
            pass

    def cleanup(self):
        r = self.repo
        self._cancel(self.new_instance)
        for key, rids in self.created.items():
            if rids:
                r.delete(key, rids)
        (PROCESSED / INV_FILE).unlink(missing_ok=True)
        (INBOX / INV_FILE).unlink(missing_ok=True)
        stale = [x["record_id"] for x in r.list_records("bao_cao_ngay", fields=["Khóa"])
                 if str(x.get("Khóa", "")).startswith(self.day)]
        if stale:
            r.delete("bao_cao_ngay", stale)
        scheduler.job_orders(r, force=True)
        scheduler.job_bank(r, force=True)
        print("Đã dọn dữ liệu thử:", {k: len(v) for k, v in self.created.items()}, f"+ {len(stale)} dòng báo cáo",
              flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", type=int, default=60, help="giây chờ người dùng duyệt phiếu mới ở bước 3")
    ap.add_argument("--keep", action="store_true", help="không dọn dữ liệu thử")
    a = ap.parse_args()
    e = E2E(a.wait)
    chat_id = load_ids()["chat"]["chat_id"]
    t0 = time.time()
    proc = _ensure_bot()
    try:
        for name, fn in (("1. Đơn Website", e.s1_order), ("2. Giao dịch Thu", e.s2_thu), ("3. Hóa đơn 7,5 triệu", e.s3_invoice),
                         ("4. Giao dịch Chi", e.s4_chi), ("5. /baocao", lambda: e.s5_report(chat_id)),
                         ("6. /gopy", lambda: e.s6_feedback(chat_id))):
            try:
                fn()
            except Exception as ex:  # noqa: BLE001 — ghi FAIL và chạy tiếp các bước sau
                e.step(name, False, f"lỗi: {str(ex)[:300]}")
    finally:
        if proc:
            proc.terminate()
        if not a.keep:
            e.cleanup()
    ok = all(s[1] for s in e.steps) and len(e.steps) == 6
    out = ROOT / "reports" / f"e2e_{e.today:%Y%m%d}.md"
    out.parent.mkdir(exist_ok=True)
    lines = ["# Kết quả E2E (docs/05 mục 3)", "", f"- Thời điểm: {datetime.now():%Y-%m-%d %H:%M}",
             f"- Ngày nghiệp vụ: {e.day}; thời gian chạy {time.time() - t0:.0f}s; dữ liệu thử đã dọn: {not a.keep}", "",
             "| Bước | Kết quả | Chi tiết |", "|---|---|---|"]
    lines += [f"| {n} | {'PASS' if k else 'FAIL'} | {d.replace('|', '/')} |" for n, k, d in e.steps]
    lines += ["", f"**TC-E2E-01: {'PASS' if ok else 'FAIL'}** ({sum(s[1] for s in e.steps)}/6 bước PASS)", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{'PASS' if ok else 'FAIL'} TC-E2E-01 {sum(s[1] for s in e.steps)}/6 bước — {out.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
