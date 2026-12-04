# -*- coding: utf-8 -*-
"""五頁共用的「尚未載入真資料」空態（No-Fake 永久硬規則 #7368586709；總管 #7376593499／B #7376634608）。

`page.render(load_live=None)` 不再有任何示範資料路徑：沒有 `load_live`（資料來源未接線）時只畫標題、提問句與這一則空態說明，
**不取數、不讀任何夾具、不寫任何狀態、不補 0**；匯入控件尚未准入，所以這裡不畫任何輸入或按鈕（不掃描、不上傳）。
純畫面：函式本體只呼叫 `st.markdown`（守衛：`tests/ui_v2/test_ui_v2_unloaded_state.py`）。
"""

from __future__ import annotations

import html

import streamlit as st

UNLOADED_TEXT = "⬜ 尚未載入合法真資料，請先匯入本機檔案或等待資料源放行。"
UNLOADED_NOTE = "這一頁目前沒有任何資料來源接線；不顯示任何數字，也不是取數失敗。"


def render_unloaded(*, title: str, answers: str, title_class: str, sub_class: str) -> None:
    """標題＋提問句＋空態說明（`data-block="ui-v2-unloaded"`、`role="status"`）。"""
    esc = lambda v: html.escape(str(v), quote=True)  # noqa: E731
    st.markdown(f'<div class="{esc(title_class)}">{esc(title)}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="{esc(sub_class)}">{esc(answers)}</div>', unsafe_allow_html=True)
    st.markdown(f'<div data-block="ui-v2-unloaded" role="status">{esc(UNLOADED_TEXT)}<br>{esc(UNLOADED_NOTE)}</div>', unsafe_allow_html=True)
