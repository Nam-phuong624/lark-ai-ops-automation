"""Truy cập bản ghi Lark Base qua lark-cli (--as user): đọc theo trang, tạo/cập nhật theo lô ≤ 200, tuần tự."""
from __future__ import annotations

from . import larkcli
from .base_schema import load_ids

BATCH = 200


class BaseRepo:
    def __init__(self, ids: dict | None = None, as_: str = "user"):
        self.ids = ids or load_ids()
        self.tok = self.ids["base_token"]
        self.as_ = as_

    def tid(self, key: str) -> str:
        return self.ids["tables"][key]["table_id"]

    def _run(self, *args):
        return larkcli.run("base", *args, "--base-token", self.tok, as_=self.as_)

    def list_records(
        self,
        key: str,
        fields: list[str] | None = None,
        filter_json: str | None = None,
        view_id: str | None = None,
    ) -> list[dict]:
        """Trả [{'record_id':..., <tên trường>: giá trị}] — đọc hết các trang (json, 200 dòng/trang)."""
        out, offset = [], 0
        while True:
            args = ["+record-list", "--table-id", self.tid(key), "--format", "json", "--limit", "200",
                    "--offset", str(offset)]
            if view_id:
                args += ["--view-id", view_id]
            for f in fields or []:
                args += ["--field-id", f]
            if filter_json:
                args += ["--filter-json", filter_json]
            d = self._run(*args).get("data", {})
            names, rows, rids = d.get("fields", []), d.get("data", []), d.get("record_id_list", [])
            for rid, row in zip(rids, rows):
                out.append({"record_id": rid, **dict(zip(names, row))})
            if not d.get("has_more"):
                return out
            offset += len(rows)

    def create(self, key: str, records: list[dict]) -> list[str]:
        ids = []
        for i in range(0, len(records), BATCH):
            chunk = records[i:i + BATCH]
            r = self._run("+record-batch-create", "--table-id", self.tid(key),
                          "--json", larkcli.json_arg({"create_records": chunk}, f"create_{key}"))
            d = r.get("data", {})
            ids += d.get("record_id_list") or [x.get("record_id") for x in d.get("records", [])]
        return ids

    def update(self, key: str, updates: dict[str, dict]) -> None:
        items = list(updates.items())
        for i in range(0, len(items), BATCH):
            chunk = dict(items[i:i + BATCH])
            self._run("+record-batch-update", "--table-id", self.tid(key),
                      "--json", larkcli.json_arg({"update_records": chunk}, f"update_{key}"))

    def delete(self, key: str, record_ids: list[str]) -> None:
        for i in range(0, len(record_ids), 100):
            args = []
            for rid in record_ids[i:i + 100]:
                args += ["--record-id", rid]
            self._run("+record-delete", "--table-id", self.tid(key), *args, "--yes")
