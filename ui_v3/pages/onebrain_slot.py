# -*- coding: utf-8 -*-
"""🌍／💼 共用的 OneBrain 解釋槽（MK-1；客戶 2026-11-25 授權，`#1296` comment 7147974835）。

**恆「未啟用」的靜態槽**：不是 AI 結論、不呼叫任何模型或服務、不讀任何狀態、不接受任何證據投影；頁面在 AI 關閉時照常可操作。
No-Fake（永久硬規則 #7368586709）：原「示範模式」的頁投影／獲准證據項數／缺口字樣分支已整段移除——產品樹沒有任何會顯示合成證據的路徑；
真實證據面待 Phase 7（OneBrain Gate）另案、以真資料為準重新設計。一頁最多一個槽。字樣取 `preview_wording`（暫擬、待客戶定字）。純函式輸出 HTML；streamlit 只在 `render()` 內 import。
"""
from __future__ import annotations

from ui_v3.viewmodels import preview_wording as W

SLOT_BLOCK = "onebrain-slot"


def onebrain_slot_html() -> str:
    """解釋槽。`data-state="disabled"`、`role="note"`（不是按鈕、不可互動）。恆為靜態「未啟用」說明。"""
    return (f'<div class="uv3-onebrain-slot" data-block="{SLOT_BLOCK}" data-state="disabled" role="note">'
            f'<b>{W.pending_span("onebrain_slot_title")}</b><br>{W.pending_span("onebrain_slot_body")}</div>')


def render() -> None:
    import streamlit as st

    from ui_v3.pages import chrome

    chrome.render_decision_flow()   # BL-0614 (10)A：頁尾決策流一行在槽之上（槽仍是最後一個區塊；沒有脈絡時什麼都不畫）
    st.markdown(onebrain_slot_html(), unsafe_allow_html=True)
