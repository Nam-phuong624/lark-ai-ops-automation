import json

from aiops import approval


def rec(**kw):
    base = {"record_id": "rec1", "Khóa hóa đơn": "0312345678|C26TAA|0001234", "Số hóa đơn": "0001234",
            "Nhà cung cấp": "Công ty TNHH Thử (giả lập)", "MST người bán": "0312345678", "Tổng tiền": 1_000_000,
            "Danh mục chi phí": ["Vận chuyển"], "Độ tin cậy AI": 0.95, "Trạng thái duyệt": ["Chờ duyệt"]}
    base.update(kw)
    return base


def test_approval_reasons_br01():
    assert approval.approval_reasons(rec()) == []
    assert approval.approval_reasons(rec(**{"Tổng tiền": 5_000_000})) == ["Tổng tiền ≥ 5.000.000 đ"]
    assert "Độ tin cậy AI < 0,80" in approval.approval_reasons(rec(**{"Độ tin cậy AI": 0.79}))
    assert "Thiếu MST" in approval.approval_reasons(rec(**{"MST người bán": None}))


def test_form_values_maps_widget_ids_and_types():
    r = rec(**{"Tổng tiền": 7_500_000})
    vals = approval.form_values(r, {"tong_tien": "widget3", "ly_do": "widget6"})
    by_id = {v["id"]: v for v in vals}
    assert by_id["widget3"] == {"id": "widget3", "type": "number", "value": 7_500_000}
    assert by_id["widget6"]["value"] == "Tổng tiền ≥ 5.000.000 đ"
    assert by_id["danh_muc"]["value"] == "Vận chuyển"
    assert len(vals) == len(approval.WIDGETS)


def test_instance_uuid_is_stable_and_unique():
    a = approval.instance_uuid("A|B|1")
    assert a == approval.instance_uuid("A|B|1") and a != approval.instance_uuid("A|B|2")
    assert len(a) == 36
    assert approval.instance_uuid("A|B|1", "rec1") != approval.instance_uuid("A|B|1", "rec2")


def test_status_updates_only_changes():
    recs = [rec(record_id="r1", **{"Mã phiếu duyệt": "I1"}), rec(record_id="r2", **{"Mã phiếu duyệt": "I2"}),
            rec(record_id="r3", **{"Mã phiếu duyệt": "I3"}),
            rec(record_id="r4", **{"Mã phiếu duyệt": "I4", "Trạng thái duyệt": ["Đã duyệt"]})]
    st = {"I1": "APPROVED", "I2": "REJECTED", "I3": "PENDING", "I4": "APPROVED"}
    assert approval.status_updates(recs, st) == {"r1": {"Trạng thái duyệt": ["Đã duyệt"]},
                                                 "r2": {"Trạng thái duyệt": ["Từ chối"]}}


def test_definition_body_shape():
    b = approval.definition_body("ou_x")
    assert [n["id"] for n in b["node_list"]][0] == "START" and b["node_list"][-1]["id"] == "END"
    assert b["node_list"][1]["approver"] == [{"type": "Personal", "user_id": "ou_x"}]
    form = json.loads(b["form"]["form_content"])
    keys = {t["key"] for loc in b["i18n_resources"] for t in loc["texts"]}
    assert all(w["name"] in keys for w in form) and b["approval_name"] in keys
    assert sum(loc["is_default"] for loc in b["i18n_resources"]) == 1
