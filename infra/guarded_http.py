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
        print(f"[guarded_http] 退避中，跳過不打（source={key}, kind={kind}, 剩餘 {left:.0f}s）：{str(url).split('?')[0][:80]}")   # 去查詢字串（沿用 infra.proxy 慣例，避免 apikey／查詢詞進 log）
        raise SourceCooldownSkip(f"{key} 退避中（kind={kind}，剩餘 {left:.0f}s）")
    return key


def _is_host_level_failure(status) -> bool:
    """只有「host 級」失敗才進冷卻：403／429／5xx／連線錯誤與逾時（無狀態碼）。
    其他 4xx（400／401／404…）是該請求本身的問題（例：晨星 screener 某宇宙 400 → 試下個宇宙），
    不得把整個 host（含備援 endpoint）冷卻；這些呼叫照既有失敗出口處理。
    過濾只在本模組內，不改 `source_backoff.kind_for_status` 的既有語意（fetch_url 路徑不變）。"""
    if status is None:
        return True
    return status in (403, 429) or status >= 500


def _after_response(key: str, status) -> None:
    if not isinstance(status, int):      # 沒有狀態碼可判（假物件／非 HTTP）→ 不當失敗，視為成功路徑
        _sb.record_success(key)
        return
    if status < 400:
        _sb.record_success(key)
    elif _is_host_level_failure(status):
        _sb.record_failure(key, _sb.kind_for_status(status))
    # 其他 4xx：不記冷卻、也不清既有冷卻（沒有證據 host 已恢復）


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
        _code = code if isinstance(code, int) else None
        if _is_host_level_failure(_code):
            _sb.record_failure(key, _sb.kind_for_status(_code) or "unreachable")
        raise
    _after_response(key, getattr(resp, "status_code", getattr(resp, "status", None)))
    return resp


def guarded_get(url, *args, **kwargs):
    import requests
    return _call(url, requests.get, url, *args, **kwargs)


def guarded_post(url, *args, **kwargs):
    import requests
    return _call(url, requests.post, url, *args, **kwargs)


def guarded_urlopen(req, *args, **kwargs):
    import urllib.request as _ur
    url = getattr(req, "full_url", req)
    return _call(str(url), _ur.urlopen, req, *args, **kwargs)
