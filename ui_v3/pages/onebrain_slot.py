# -*- coding: utf-8 -*-
"""🌍／💼／🔍 共用的 OneBrain 解釋槽（MK-1；客戶 2026-11-25 授權，`#1296` comment 7147974835）。

預設是恆「未啟用」的靜態槽：不是 AI 結論、不呼叫任何模型或服務、不讀任何狀態；頁面在 AI 關閉時照常可操作。
**示範模式（offline_demo；總管 #7296239651）**：呼叫端可傳入該頁的**頁投影**（`PageSlice`，鴨子型別——本層不 import services），槽才多顯示
「此頁獲准證據 N 項」與可安全映射的缺口；沒有任何獲准證據→「證據不足」（⬜），**不出現「正常」類詞**。槽仍是 `data-state="disabled"`（AI 未啟用），
`data-evidence` 另標證據面（`none`＝沒給投影、`available`、`insufficient`）。缺口只以固定字樣呈現——**不外露原碼、卡號、拒收內容或診斷**；未知碼一律「另有未能顯示的缺口」。
字樣取 `preview_wording`（暫擬、待客戶定字）。一頁最多一個槽。純函式輸出 HTML；streamlit 只在 `render()` 內 import。
"""
from __future__ import annotations

from html import escape

from shared.ui_semantics import rules
from ui_v3.viewmodels import preview_wording as W

SLOT_BLOCK = "onebrain-slot"
_LENSES = ("risk_defense", "cashflow", "trend_watch")   # 與 OneBrain 核心的三主題逐字相同（測試鎖定；本層不 import services）
# 固定缺口碼 → 字樣鍵（依此順序列出）；表外的碼一律歸「另有未能顯示的缺口」，原碼不上畫面。
_GAP_KEYS = (("rights_unverified", "onebrain_slot_gap_rights"), ("input_inconsistent", "onebrain_slot_gap_input"),
             ("nav_window_7d_only", "onebrain_slot_gap_window"))
_GAP_OTHER = "onebrain_slot_gap_other"


def _gap_code(raw: object) -> str:
    """`卡號:缺口碼`（拒收缺口）或單純缺口碼（獲准卡自身缺口）→ 缺口碼部分；只取尾段，卡號不會被讀進任何輸出。"""
    return str(raw).rsplit(":", 1)[-1]


def slice_summary(onebrain_slice: object) -> tuple:
    """頁投影 → `(獲准證據項數, 缺口字樣鍵 tuple)`。型別不符（缺必要成員）→ TypeError（Fail Loud，不猜）。"""
    try:
        approved = tuple(onebrain_slice.approved)
        codes = [_gap_code(g) for lens in _LENSES for g in onebrain_slice.reason_gaps(lens)]
        codes += [_gap_code(g) for item in approved for g in item.data_gaps]
    except AttributeError as exc:
        raise TypeError("OneBrain 槽需要頁投影（approved／reason_gaps／data_gaps）") from exc
    known = {code: key for code, key in _GAP_KEYS}
    keys = [key for code, key in _GAP_KEYS if code in codes]
    if any(code not in known for code in codes):
        keys.append(_GAP_OTHER)
    return len(approved), tuple(keys)


def evidence_parts(onebrain_slice: object) -> tuple:
    """回傳 `(證據面狀態, HTML)`（給自帶槽外框、又不能 import 本檔的頁，例如 🔍，由呼叫端預先組好再傳入）。獲准證據 0 項＝證據不足；缺口照列（拒收缺口也要讓使用者知道有東西被擋）。"""
    n, gap_keys = slice_summary(onebrain_slice)
    if n:
        state, head = "available", W.pending_span("onebrain_slot_evidence_count", n=n)
    else:
        state, head = "insufficient", f"{escape(rules.ENTRIES['undetermined'].symbol)} {W.pending_span('onebrain_slot_insufficient')}"
    gaps = ""
    if gap_keys:
        items = "".join(f"<li>{W.pending_span(k)}</li>" for k in gap_keys)
        gaps = f'<div class="uv3-slot-gaps" data-block="onebrain-slot-gaps">{W.pending_span("onebrain_slot_gaps_title")}：<ul>{items}</ul></div>'
    html = (f'<div class="uv3-slot-evidence" data-block="onebrain-slot-evidence">{W.pending_span("onebrain_slot_demo_tag")}<br>{head}</div>'
            f'{gaps}<div class="uv3-note">{W.pending_span("onebrain_slot_ai_off")}</div>')
    return state, html


def onebrain_slot_html(onebrain_slice: object = None) -> str:
    """解釋槽。`data-state="disabled"`、`role="note"`（不是按鈕、不可互動）。沒給頁投影＝原靜態槽（位元組不變）。"""
    if onebrain_slice is None:
        return (f'<div class="uv3-onebrain-slot" data-block="{SLOT_BLOCK}" data-state="disabled" role="note">'
                f'<b>{W.pending_span("onebrain_slot_title")}</b><br>{W.pending_span("onebrain_slot_body")}</div>')
    state, block = evidence_parts(onebrain_slice)
    return (f'<div class="uv3-onebrain-slot" data-block="{SLOT_BLOCK}" data-state="disabled" data-evidence="{state}" role="note">'
            f'<b>{W.pending_span("onebrain_slot_title")}</b><br>{block}</div>')


def render(onebrain_slice: object = None) -> None:
    import streamlit as st

    st.markdown(onebrain_slot_html(onebrain_slice), unsafe_allow_html=True)
