# -*- coding: utf-8 -*-
"""基金代碼 → 本地快取檔名的唯一格式閘（B1；DG-2 身份邊界）。

`cache/nav/{code}.json`、`nav_history` 快取檔名都由代碼直接拼接；上游 `fund_keys` 雖有格式閘，
但這兩處自身沒有——任何繞過上游的呼叫端（含含 `/`、`..`、空白、控制字元的值）會變成路徑片段。
不合格＝**Fail Loud（ValueError）**，不靜默改寫、不截斷、不退成別檔（附錄 A §1）。

文法與全專案同一代碼文法一致：`[A-Z0-9]{3,30}`，可帶平台後綴 `-[A-Z0-9]{2,20}`；先 strip＋upper。"""
from __future__ import annotations

import re

_CACHE_CODE_RE = re.compile(r"^[A-Z0-9]{3,30}(?:-[A-Z0-9]{2,20})?$")


def safe_cache_code(code: object) -> str:
    """回正規化後（strip＋upper）的安全代碼；不合格 raise ValueError（訊息不含完整原值，只含長度與前 8 碼的 repr）。"""
    text = code.strip().upper() if isinstance(code, str) else ""
    if not _CACHE_CODE_RE.match(text):
        shown = repr(code[:8]) if isinstance(code, str) else type(code).__name__
        raise ValueError(f"快取代碼格式不合格（須為 [A-Z0-9]{{3,30}} 可帶 -[A-Z0-9]{{2,20}}）：{shown}…")
    return text
