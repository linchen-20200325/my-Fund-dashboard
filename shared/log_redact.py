# -*- coding: utf-8 -*-
"""公開 Actions log 的持倉代碼遮罩（G1 預掃 R-1；單一實作，不另造第二套）。

`GITHUB_ACTIONS=true` 時，已登記的基金代碼（持倉／追蹤／選股池）在輸出前一律換成固定占位字；本機（非 CI）照印，行為零變化。
- 只改「輸出」，不改任何取數或通知邏輯；占位字不帶長度或片段。
- 登記＝呼叫端在讀到代碼清單時 `register(codes)`；未登記的字串不動（遮罩是白名單替換，不做猜測式刪除）。
"""
from __future__ import annotations

import os
import re
import sys
from typing import Iterable

MASK = "(代碼已遮罩)"
_CODES: set[str] = set()
_RX: "re.Pattern[str] | None" = None


def in_ci() -> bool:
    return os.environ.get("GITHUB_ACTIONS", "").strip().lower() == "true"


def register(codes: Iterable[object]) -> None:
    """登記要遮罩的代碼（長度 < 3 或非字串忽略）。可重複呼叫。"""
    global _RX
    for c in codes or ():
        if isinstance(c, str) and len(c.strip()) >= 3:
            _u = c.strip().upper()
            _CODES.add(_u)
            _base = _u.split("-", 1)[0]          # 平台後綴碼（ABC123-XX）的 base 代碼單獨出現也要遮（G1 F2）
            if len(_base) >= 3:
                _CODES.add(_base)
    _RX = None


def clear() -> None:
    global _RX
    _CODES.clear()
    _RX = None


def _rx() -> "re.Pattern[str] | None":
    global _RX
    if _RX is None and _CODES:
        alts = "|".join(re.escape(c) for c in sorted(_CODES, key=len, reverse=True))
        _RX = re.compile(rf"(?<![A-Za-z0-9])(?:{alts})(?![A-Za-z0-9])", re.IGNORECASE)
    return _RX


def redact(text: object) -> str:
    """CI 才遮；本機原樣。"""
    s = str(text)
    if not in_ci():
        return s
    rx = _rx()
    return rx.sub(MASK, s) if rx else s


def redact_print(*args: object, sep: str = " ", end: str = "\n", file=None, flush: bool = False) -> None:
    """與 `print` 同介面；輸出前 `redact`。"""
    print(redact(sep.join(str(a) for a in args)), end=end, file=file or sys.stdout, flush=flush)
