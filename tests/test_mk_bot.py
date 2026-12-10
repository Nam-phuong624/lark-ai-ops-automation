"""Unit test cho 3 lệnh bot mới (/tonkho, /muahang, /nhapkho) và tương thích 5 lệnh cũ."""
from aiops import bot_commands


def test_parse_new_commands():
    assert bot_commands.parse_command("/tonkho SP003") == ("/tonkho", "SP003")
    assert bot_commands.parse_command("@_user_1 /muahang") == ("/muahang", "")
    assert bot_commands.parse_command("/nhapkho PO-202611-031") == ("/nhapkho", "PO-202611-031")
    assert bot_commands.parse_command("/trogiup") == ("/trogiup", "")


def test_cards_render_cleanly():
    plan = [
        {"sku": "SP001", "ten_san_pham": "Sữa rửa mặt", "ton_hien_tai": 13, "diem_dat_hang": 15,
         "ton_toi_thieu": 5, "ban_bq_28d": 1.2, "lead_time": 4, "sl_dang_ve": 90, "sl_goi_y": 0,
         "duoi_rop": True, "gui_the_ngay": False, "ghi_chu": "đã có PO đang về", "ten_ncc": "Sao Mai"},
        {"sku": "SP003", "ten_san_pham": "Serum C", "ton_hien_tai": 3, "diem_dat_hang": 6,
         "ton_toi_thieu": 3, "ban_bq_28d": 0.75, "lead_time": 3, "sl_dang_ve": 5, "sl_goi_y": 8,
         "duoi_rop": True, "gui_the_ngay": True, "ghi_chu": "cần đặt hàng", "ten_ncc": "Thiên Nhiên"},
    ]
    c_stock = bot_commands.stock_card(plan, "SP003")
    assert "SP003" in c_stock["header"]["title"]["content"]
    c_buy = bot_commands.purchasing_card(plan)
    md = "\n".join(e["text"]["content"] for e in c_buy["elements"] if e.get("tag") == "div")
    assert "gợi ý đặt **8**" in md and "đã có PO đang về" in md

    c_recv = bot_commands.receiving_card({
        "so_po": "PO-202611-031", "nha_cung_cap": "Sao Mai", "trang_thai": "Đã duyệt",
        "ngay_giao_du_kien": "2026-12-02", "tong_tien": 8100000,
        "tong_dat": 90, "tong_da_nhan": 0, "tong_con_cho": 90,
        "lines": [{"sku": "SP001", "dat": 90, "da_nhan": 0, "con_cho": 90, "don_gia": 90000}],
    })
    assert "PO-202611-031" in c_recv["header"]["title"]["content"]
