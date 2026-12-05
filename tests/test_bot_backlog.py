import json
from datetime import date
from types import SimpleNamespace

from aiops import backlog, bot_commands as bc, claude_runner
from aiops.checks_bot import card_text


class FakeRepo:
    def __init__(self, tables):
        self.tables = tables
        self.created = []

    def list_records(self, key, fields=None, filter_json=None):
        rows = self.tables.get(key, [])
        if filter_json:
            cond = json.loads(filter_json)["conditions"][0]
            rows = [r for r in rows if cond[2] in str(r.get(cond[0], ""))]
        return rows

    def create(self, key, records):
        self.created.append((key, records))
        return ["recNEW"]


def test_parse_command():
    assert bc.parse_command("@_user_1 /baocao 2026-11-20") == ("/baocao", "2026-11-20")
    assert bc.parse_command("/HOADON abc\nxyz") == ("/hoadon", "abc\nxyz")
    assert bc.parse_command("xin chào")[0] is None
    assert bc.parse_command("/khonglenh")[0] is None


def test_help_card_lists_all_commands():
    (kind, card), = bc.cmd_help()
    txt = json.dumps(card, ensure_ascii=False)
    assert kind == "card" and all(c in txt for c in bc.COMMANDS)


def _row(day, kenh, **kw):
    base = {"Khóa": f"{day}|{kenh}", "Kênh": [kenh], "Doanh thu": 0, "Doanh thu hoàn": 0, "Doanh thu thuần": 0,
            "Số đơn": 0, "Số đơn hủy": 0, "Số đơn hoàn": 0, "Chi phí QC": 0, "ROAS": None, "Chi phí mỗi đơn": None,
            "Kết quả đối chiếu": ["Khớp"]}
    base.update(kw)
    return base


def test_report_card_totals_and_lech():
    day = "2026-11-20"
    rows = [_row(day, "Shopee", **{"Doanh thu": 1_000_000, "Doanh thu thuần": 900_000, "Số đơn": 3, "ROAS": 2.5,
                                   "Chi phí QC": 400_000, "Kết quả đối chiếu": ["Lệch"], "Chênh lệch kế toán": 50_000}),
            _row(day, "Website", **{"Doanh thu": 200_000, "Doanh thu thuần": 200_000, "Số đơn": 1}),
            {"Khóa": f"{day}|Tất cả", "Kênh": ["Tất cả"], "Tiền vào": 700_000, "Tiền ra": 100_000,
             "Dòng tiền ròng": 600_000}]
    (kind, card), = bc.cmd_report(FakeRepo({"bao_cao_ngay": rows}), day)
    txt = card_text({"body": {"content": json.dumps(card, ensure_ascii=False)}})
    assert "1.100.000 đ" in txt and "4 đơn" in txt and "600.000 đ" in txt and "Lệch" in txt
    assert "ROAS 2.50" in txt and "ROAS —" in txt  # mẫu số 0 → để trống
    assert card["header"]["template"] == "red"


def test_report_no_data_and_bad_date():
    assert bc.cmd_report(FakeRepo({}), "2099-01-01")[0][0] == "text"
    assert "không hợp lệ" in bc.cmd_report(FakeRepo({}), "abc")[0][1]


def test_recon_card_counts():
    txs = [{"Mã giao dịch": "GD1", "Loại": ["Thu"], "Số tiền": 100, "Trạng thái đối soát": ["Khớp"]},
           {"Mã giao dịch": "GD2", "Loại": ["Thu"], "Số tiền": 200, "Trạng thái đối soát": ["Lệch"],
            "Nội dung chuyển khoản": "MX1", "Ghi chú đối soát": "Lệch tiền"},
           {"Mã giao dịch": "GD3", "Loại": ["Thu"], "Số tiền": 300, "Trạng thái đối soát": ["Không tìm thấy"]}]
    pay = [{"Mã công nợ": "K1", "Nhà cung cấp": "NCC (giả lập)", "Còn nợ": 1000, "Số ngày quá hạn": 3}]
    txt = json.dumps(bc.recon_card(txs, pay), ensure_ascii=False)
    assert "Khớp: 1" in txt and "Lệch: 1" in txt and "Không tìm thấy: 1" in txt and "GD2" in txt and "quá hạn 1" in txt


FB = {"hop_le": True, "ten_hang_muc": "Tự tổng hợp số đơn 3 sàn vào báo cáo sáng", "bo_phan": "Vận hành",
      "mo_ta_thao_tac_hien_tai": "Copy số đơn 3 sàn sang Excel", "so_lan_moi_tuan": 5, "phut_moi_lan": 20,
      "uoc_tinh": False, "do_kho_1_5": 2, "giai_phap_de_xuat": "Bot", "cau_hoi_lam_ro": ["Sàn nào?"],
      "do_tin_cay": 0.9}


def fake_runner(payload):
    def run(cmd, **kw):
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({"structured_output": payload,
                                                                           "total_cost_usd": 0.001}))
    return run


def test_backlog_normalize_and_record(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_runner, "CACHE", tmp_path)
    monkeypatch.setattr(claude_runner, "LEDGER", tmp_path / "calls.jsonl")
    res = backlog.normalize("Mỗi sáng em copy số đơn", use_cache=False, runner=fake_runner(FB))
    assert res.ok and res.data["bo_phan"] == "Vận hành"
    assert backlog.next_code(["HM001", "HM012", None, "X"]) == "HM013"
    rec = backlog.to_record(res.data, "HM013", date(2026, 12, 5))
    assert all(rec.get(f) not in (None, "", []) for f in backlog.REQUIRED_FIELDS)
    assert rec["Nguồn"] == ["Góp ý bot"] and rec["Trạng thái"] == ["Đề xuất"]


def test_backlog_rejects_bad_schema(tmp_path, monkeypatch):
    monkeypatch.setattr(claude_runner, "CACHE", tmp_path)
    monkeypatch.setattr(claude_runner, "LEDGER", tmp_path / "calls.jsonl")
    res = backlog.normalize("x" * 20, use_cache=False, runner=fake_runner({**FB, "bo_phan": "Phòng IT"}))
    assert not res.ok and "schema" in res.error


def test_feedback_card_invalid():
    res = backlog.FeedbackResult(True, {**FB, "hop_le": False, "ly_do_khong_hop_le": "phàn nàn chung"})
    assert "phàn nàn chung" in json.dumps(bc.feedback_card(None, res), ensure_ascii=False)


def test_scheduler_registers_all_jobs():
    from aiops.checks_misc import check_scheduler
    (code, ok, msg), = check_scheduler()
    assert ok, msg


def test_ai_policy_scan_clean():
    from aiops.checks_misc import check_ai_policy
    (code, ok, msg), = check_ai_policy()
    assert ok, msg
