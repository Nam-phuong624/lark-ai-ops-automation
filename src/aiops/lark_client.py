"""Gọi Open API Lark bằng app trong .env (tenant_access_token) qua SDK lark-oapi. Dùng cho bot/phê duyệt.
Không in token/secret."""
from __future__ import annotations

import json
from functools import lru_cache

import lark_oapi as lark
from lark_oapi.core.enum import AccessTokenType, HttpMethod

from .config import load_settings


@lru_cache(maxsize=1)
def client() -> lark.Client:
    s = load_settings()
    return (lark.Client.builder().app_id(s.lark_app_id).app_secret(s.lark_app_secret).domain(s.lark_domain)
            .log_level(lark.LogLevel.ERROR).build())


def request(method: str, uri: str, body: dict | None = None, query: dict | None = None) -> dict:
    """Trả JSON đầy đủ {code, msg, data}. Không ném lỗi — nơi gọi kiểm tra code."""
    b = (lark.BaseRequest.builder().http_method(HttpMethod[method.upper()]).uri(uri)
         .token_types({AccessTokenType.TENANT}))
    if query:
        b = b.queries(list(query.items()))
    if body is not None:
        b = b.body(body)
    resp = client().request(b.build())
    raw = resp.raw.content if resp.raw else b"{}"
    try:
        return json.loads(raw or b"{}")
    except json.JSONDecodeError:
        return {"code": -1, "msg": raw[:200].decode("utf-8", "replace")}


def request_raw(method: str, uri: str, query: dict | None = None) -> bytes:
    """Như request() nhưng trả nội dung nhị phân (tải file đính kèm tin nhắn)."""
    b = (lark.BaseRequest.builder().http_method(HttpMethod[method.upper()]).uri(uri)
         .token_types({AccessTokenType.TENANT}))
    if query:
        b = b.queries(list(query.items()))
    resp = client().request(b.build())
    if not resp.raw or resp.raw.status_code != 200:
        raise RuntimeError(f"Tải {uri} lỗi HTTP {resp.raw.status_code if resp.raw else '?'}")
    return resp.raw.content
