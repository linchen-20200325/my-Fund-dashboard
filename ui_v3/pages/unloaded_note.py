# -*- coding: utf-8 -*-
"""「資料尚未載入／尚未接線」標準提示的 HTML 片段（純函式；字樣一律取 `viewmodels.unloaded`，本檔不硬寫中文）。

只在該頁「尚未載入／尚未接線」的狀態呼叫；拒收、取數失敗、合法空結果、未查詢等狀態不得呼叫。不新增控件、不啟用匯入。
"""
from __future__ import annotations

from html import escape

from ui_v3.viewmodels.unloaded import IMPORT_DISABLED_NOTE, UNLOADED_TEXT


def unloaded_standard_text() -> str:
    """只有標準句本身（已跳脫；給已有外框的狀態卡內使用）。"""
    return escape(UNLOADED_TEXT)


def unloaded_note_html(*, import_note: bool = False) -> str:
    """標準句（`import_note=True` 時，接一句「匯入尚未啟用、不會讀取任何檔案」；該頁沒有匯入控件時使用）。"""
    text = UNLOADED_TEXT + (" " + IMPORT_DISABLED_NOTE if import_note else "")
    return f'<div class="uv3-note" data-block="unloaded-standard" role="status">{escape(text)}</div>'
