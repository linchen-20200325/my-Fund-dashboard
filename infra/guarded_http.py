"""直呼 HTTP 來源的主機冷卻薄包裝（BL-0298）。

背景：`infra.proxy.fetch_url` 內建 `infra.source_backoff` 的進場檢查與失敗記錄，但 `repositories/fund/sources.py`
有 22 處直接 `requests.get/post`／`urlopen`，來源回 403 後每次重跑仍重打（轟炸來源；憲法 v3 02「失敗退避、不連續轟炸」）。
本模組只做三件事，**不另立冷卻表／常數**，全沿用 `infra.source_backoff`：
1. 進場：該 host 在冷卻中 → 不發封包、raise `SourceCooldownSkip`（呼叫端既有的失敗路徑本就用 `except Exception`
   處理連線例外，與「取數失敗」同一出口；不回 0／舊值）並記 log。
2. 回應 status ≥ 400 或例外 → `record_failure(kind_for_status(...))`；其餘 → `record_success`。
3. 成功路徑回傳逐值不變（回傳原 response／context manager 物件，不包裝、不複製）。
"""
from __future__ import annotations

from infra import source_backoff as _sb


class SourceCooldownSkip(Exception):
    """來源在冷卻期內，本次刻意不打（不是失敗，也不是空結果）。"""


def _enter(url: str) -> str:
    key = _sb.source_key(url)
    skip, left, kind = _sb.should_skip(key)
    if skip:
        print(f"[guarded_http] 退避中，跳過不打（source={key}, kind={kind}, 剩餘 {left:.0f}s）：{str(url)[:80]}")
        raise SourceCooldownSkip(f"{key} 退避中（kind={kind}，剩餘 {left:.0f}s）")
    return key


def _after_response(key: str, status) -> None:
    if not isinstance(status, int):      # 沒有狀態碼可判（假物件／非 HTTP）→ 不當失敗，視為成功路徑
        _sb.record_success(key)
        return
    kind = _sb.kind_for_status(status)
    if kind:
        _sb.record_failure(key, kind)
    else:
        _sb.record_success(key)


def _call(url: str, fn, *args, **kwargs):
    key = _enter(url)
    try:
        resp = fn(*args, **kwargs)
    except SourceCooldownSkip:
        raise
    except Exception as exc:  # noqa: BLE001 — 記錄後原樣重拋，呼叫端的既有處理不變
        code = getattr(exc, "code", None)            # urllib.error.HTTPError
        resp_obj = getattr(exc, "response", None)    # requests.HTTPError
        if code is None and resp_obj is not None:
            code = getattr(resp_obj, "status_code", None)
        _sb.record_failure(key, _sb.kind_for_status(code if isinstance(code, int) else None) or "unreachable")
        raise
    _after_response(key, getattr(resp, "status_code", getattr(resp, "status", None)))
    return resp


def get(url, *args, **kwargs):
    import requests
    return _call(url, requests.get, url, *args, **kwargs)


def post(url, *args, **kwargs):
    import requests
    return _call(url, requests.post, url, *args, **kwargs)


def urlopen(req, *args, **kwargs):
    import urllib.request as _ur
    url = getattr(req, "full_url", req)
    return _call(str(url), _ur.urlopen, req, *args, **kwargs)
