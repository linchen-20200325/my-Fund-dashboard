# -*- coding: utf-8 -*-
"""🤖 AI 投資總結頁的**離線示範** renderer（CURRENT_PLAN r78；客戶 2026-11-27 逐字：限定以 `offline_demo` 掛載至 UI2 共用導覽）。

⛔ 這不是 Phase 7、不是 AI 結論、不是真實資料。頁只吃 `viewmodels.ai_demo.AiDemoView`（由 `adapters/onebrain_demo.py` 用 OneBrain 證據輸入器組出的固定合成示意）；
本檔不 import `services`、不取數、不呼叫任何 Provider、不產生任何 AI 文字。
- 三主題（風險防禦／現金流／趨勢觀察）共用同一份獲准證據，只是不同視圖；被拒收的卡只顯示固定原因碼。
- 「AI 未啟用／失敗」時證據、反證、缺口與可信邊界照常顯示（確定性視圖不依賴 AI）。
- 字樣全為 `preview_wording` 的暫時字樣（待客戶定字）；狀態符號字首取規則表。「card→主題」對應為示範暫定，**不是契約**。

純函式（`*_html`）不 import streamlit，可離線單測；streamlit 只在 `render_*` 內 import。
"""
from __future__ import annotations

from html import escape
from typing import Optional

from shared.ui_semantics import rules
from ui_v3.pages import chrome
from ui_v3.shell.registry import IA_PAGES
from ui_v3.viewmodels import preview_wording as W
from ui_v3.viewmodels import ai_demo as _vm
from ui_v3.viewmodels.ai_demo import LENSES, STATE_IDS, STATE_UNWIRED, AiDemoView, TopicView

PAGE_TITLE = next(p.title for p in IA_PAGES if p.slug == "ai")
KEY_STATE = "ai_demo_state"      # session 內保存的示範狀態（STATE_IDS 之一）
KEY_TOPIC = "ai_demo_topic"      # None＝總結；否則為 LENSES 之一
TOPIC_KEYS = {"risk_defense": "ai_topic_risk_defense", "cashflow": "ai_topic_cashflow", "trend_watch": "ai_topic_trend_watch"}
_AI_STATUS_KEYS = {"disabled": "ai_status_disabled", "error": "ai_status_error", "no_evidence": "ai_status_no_evidence",
                   "failed": "ai_status_failed", "text_rejected": "ai_status_text_rejected", "ok": "ai_status_ok"}
_AI_STATUS_UNKNOWN_KEY = "ai_status_unknown"   # 未知狀態碼：顯示「無法判定」，原碼不上畫面（也不進屬性）


def _sym(entry: str) -> str:
    """狀態符號字首取規則表（`⬜` 等已核准符號不寫進暫時字樣）。"""
    return rules.ENTRIES[entry].symbol


def chip_html(topic: TopicView) -> str:
    if topic.has_evidence:
        return f'<span class="uv3-ai-chip" data-concl="partial">{W.pending_span("ai_chip_partial")}</span>'
    return f'<span class="uv3-ai-chip" data-concl="insufficient">{escape(_sym("undetermined"))} {W.pending_span("ai_chip_insufficient")}</span>'


def banner_html() -> str:
    return f'<div class="uv3-demo-banner" role="note" data-shell="demo-banner">{W.pending_span("ai_demo_banner")}</div>'


def footer_html() -> str:
    return f'<div class="uv3-footer" data-shell="footer">{W.pending_span("ai_demo_footer")}</div>'


def unwired_span(key: str) -> str:
    """非 FAKE 安全分支的暫時字樣（`ai_demo.UNWIRED_WORDING`；標 `data-pending-wording`，與 `W.pending_span` 同款虛線底線）。"""
    return f'<span class="uv3-pending" data-pending-wording="{escape(key)}">{escape(_vm.unwired_text(key))}</span>'


def unwired_note_html() -> str:
    """頁頂說明（取代示範橫幅）：只說「資料來源尚未接線、三主題尚未評估」。不是示範、沒有任何合成內容。"""
    return f'<div class="uv3-demo-note" role="note" data-shell="unwired-note">{unwired_span("unwired_note")}</div>'


def unwired_footer_html() -> str:
    return f'<div class="uv3-footer" data-shell="footer">{unwired_span("unwired_footer")}</div>'


def _prov_value_html(row, name: str) -> str:
    """來源／資料日／取得時間的一格：有值＝原字串（取得時間轉台北時間；無法轉換→「無法判定」，不猜）；沒帶＝資料未備；帶了但格式不合＝無法判定（原字串不上畫面）。"""
    value = getattr(row, name)
    if value is not None:
        if name == "fetched_at":
            shown = chrome.format_taipei(value, full=True)
            if shown is None:
                return f'<span data-status-key="undetermined">{escape(rules.entry("undetermined").wording)}</span>'
            return escape(shown)
        return escape(value)
    if name in row.invalid:
        return f'<span data-status-key="undetermined" data-prov-invalid="{name}">{escape(rules.entry("undetermined").wording)}</span>'
    return f'<span data-status-key="missing" data-prov-missing="{name}">{escape(rules.entry("missing").wording)}</span>'


def _prov_block_html(rows, title_key: str, block: str) -> str:
    """來源／資料日／取得時間的逐項區塊（支持與反證共用同一個渲染；純函式）。沒有列＝空字串。"""
    if not rows:
        return ""
    items = "".join(
        f'<li data-prov-index="{r.ref_index}"><strong>{escape(_vm.provenance_text("prov_item", n=r.ref_index + 1))}'
        f'{" " + escape(r.metric) if r.metric else ""}</strong>'
        f'<div class="uv3-row">{W.span("health_field_source")} {_prov_value_html(r, "source")}</div>'
        f'<div class="uv3-row">{W.span("health_field_as_of")} {_prov_value_html(r, "as_of")}</div>'
        f'<div class="uv3-row">{W.span("health_field_fetched")} {_prov_value_html(r, "fetched_at")}</div></li>' for r in rows)
    return (f'<div data-block="{block}"><p class="uv3-note"><span class="uv3-pending" data-pending-wording="{title_key}">'
            f'{escape(_vm.provenance_text(title_key))}</span></p><ul>{items}</ul></div>')


def provenance_html(topic: TopicView) -> str:
    """支持證據項的來源／資料日／取得時間（逐項）；沒有證據項或沒有 provenance 列＝空字串（不畫空區塊、不寫「無異常」）。純函式。"""
    return _prov_block_html(topic.provenance, "prov_title", "provenance")


def counter_provenance_html(topic: TopicView) -> str:
    """反證項的來源／資料日／取得時間（逐項；放在「反證」區內，與支持側分開、不混用欄位）。沒有反證項＝空字串（不寫「沒有反證」——沒有列不等於沒搜尋到）。純函式。"""
    return _prov_block_html(topic.counter_provenance, "prov_counter_title", "counter-provenance")


def _no_gaps_html(view: AiDemoView) -> str:
    """沒有任何缺口碼時的說明：示範頁＝「無已知缺口」；**資料來源尚未接線時不得說「無已知缺口」**（沒有來源本身就是缺口）。"""
    return unwired_span("unwired_gap") if view.state == STATE_UNWIRED else W.pending_span("ai_no_gaps")


def summary_card_html(topic: TopicView) -> str:
    return (f'<section class="uv3-ai-card" data-topic="{topic.lens}"><div class="uv3-ai-head"><h2>{W.pending_span(TOPIC_KEYS[topic.lens])}</h2>{chip_html(topic)}</div>'
            f'<p class="uv3-ai-concl">{escape(topic.conclusion)}</p></section>')


def refused_html(view: AiDemoView) -> str:
    if not view.refused:
        return ""
    rows = "".join(f"<li>{escape(r.card_id)} → <code>{escape(','.join(r.reason_codes))}</code>（{W.pending_span('ai_refused_note')}）</li>" for r in view.refused)
    return f'<section class="uv3-ai-card" data-block="refused"><h2>{W.pending_span("ai_refused_title")}</h2><ul>{rows}</ul></section>'


def global_gaps_html(view: AiDemoView) -> str:
    items = "".join(f"<li><code>{escape(g)}</code></li>" for g in view.global_gaps) or f"<li>{_no_gaps_html(view)}</li>"
    return f'<section class="uv3-ai-card" data-block="global-gaps"><h2>{W.pending_span("ai_global_gaps_title")}</h2><ul>{items}</ul></section>'


def detail_html(view: AiDemoView, topic: TopicView) -> str:
    ev = "".join(f"<li>{escape(n)}</li>" for n in topic.evidence_notes) or f"<li>{escape(_sym('undetermined'))} {W.pending_span('ai_no_support')}</li>"
    gaps = "".join(f"<li><code>{escape(g)}</code></li>" for g in topic.data_gaps) or f"<li>{_no_gaps_html(view)}</li>"
    window = topic.window_hours if topic.window_hours is not None else "—"
    ai_code = topic.ai_status if topic.ai_status in _AI_STATUS_KEYS else "unknown"
    ai = escape(_sym("undetermined")) + " " + W.pending_span(_AI_STATUS_KEYS.get(ai_code, _AI_STATUS_UNKNOWN_KEY))
    boundary = escape(W.text("ai_boundary_line", cards=topic.n_cards, sources=topic.n_sources, window=window))
    return (f'<section class="uv3-ai-card" data-view="detail" data-topic="{topic.lens}" data-state="{escape(view.state)}">'
            f'<div class="uv3-ai-head"><h2>{W.pending_span(TOPIC_KEYS[topic.lens])}</h2>{chip_html(topic)}</div><p class="uv3-ai-concl">{escape(topic.conclusion)}</p>'
            f'<details class="uv3-ai-sec" data-sec="evidence"><summary>{W.pending_span("ai_sec_evidence")}</summary><ul>{ev}</ul>{provenance_html(topic)}</details>'
            f'<details class="uv3-ai-sec" data-sec="counter"><summary>{W.pending_span("ai_sec_counter")}</summary><p>{escape(topic.contradiction_text) or "—"}</p>{counter_provenance_html(topic)}</details>'
            f'<details class="uv3-ai-sec" data-sec="gaps"><summary>{W.pending_span("ai_sec_gaps")}</summary><ul>{gaps}</ul></details>'
            f'<details class="uv3-ai-sec" data-sec="boundary"><summary>{W.pending_span("ai_sec_boundary")}</summary><p>{boundary}</p></details>'
            f'<div class="uv3-ai-status" data-ai="{ai_code}">{ai}</div></section>')


def _css() -> str:
    from ui_v3.design import theme

    border, text2 = theme.v("color.card.border"), theme.v("color.text.secondary")
    return f"""<style>
.uv3-ai-card{{border:1px solid {border};border-radius:8px;padding:10px 12px;margin:0 0 10px 0}}
.uv3-ai-card h2{{font-size:18px;margin:0;padding:0}}
.uv3-ai-card code{{font-size:13px}}
.uv3-ai-head{{display:flex;flex-wrap:wrap;align-items:center;gap:8px}}
.uv3-ai-chip{{display:inline-block;font-weight:600;border:1px solid currentColor;border-radius:999px;padding:2px 10px;font-size:14px}}
.uv3-ai-concl{{color:{text2};margin:.3rem 0 0 0;overflow-wrap:anywhere}}
.uv3-ai-sec{{border:1px solid {border};border-radius:6px;margin:8px 0 0 0;padding:0 10px}}
.uv3-ai-sec > summary{{min-height:48px;display:flex;align-items:center;font-weight:600;cursor:pointer}}
[data-testid="stMain"] [data-testid="stButton"] button{{min-height:48px}}
[data-testid="stMain"] [data-testid="stRadio"] label{{min-height:48px;align-items:center}}
.uv3-ai-status{{border:1px dashed {border};border-radius:6px;padding:6px 10px;margin-top:8px;font-size:14px;color:{text2}}}
</style>"""


def render_header() -> str:
    """頁頭（示範橫幅、標題、限制說明）＋示範狀態選擇；回傳目前狀態（STATE_IDS 之一）。狀態另存一份（widget 自己的 key 離開本頁後會被 Streamlit 丟掉）。"""
    import streamlit as st

    st.markdown(_css(), unsafe_allow_html=True)
    st.markdown(banner_html(), unsafe_allow_html=True)
    st.title(PAGE_TITLE, anchor=False)
    st.markdown(f'<div class="uv3-demo-note" data-shell="demo-note">{W.pending_span("ai_demo_limit_note")}</div>', unsafe_allow_html=True)
    saved = st.session_state.get(KEY_STATE, STATE_IDS[0])
    state = st.radio(W.text("ai_state_legend"), STATE_IDS, index=STATE_IDS.index(saved) if saved in STATE_IDS else 0,
                     key=KEY_STATE + "_widget", format_func=lambda s: W.text(f"ai_state_{s}"))
    st.session_state[KEY_STATE] = state
    return state


def render_header_unwired() -> None:
    """非 FAKE 安全分支的頁頭：標題＋「資料來源尚未接線」說明。**沒有示範橫幅、沒有示範狀態選擇、不讀也不寫示範狀態鍵**。"""
    import streamlit as st

    st.markdown(_css(), unsafe_allow_html=True)
    st.title(PAGE_TITLE, anchor=False)
    st.markdown(unwired_note_html(), unsafe_allow_html=True)


def _open_topic(lens: str) -> None:
    import streamlit as st

    st.session_state[KEY_TOPIC] = lens


def _back() -> None:
    import streamlit as st

    st.session_state[KEY_TOPIC] = None


def render_body(view: AiDemoView) -> None:
    """總結／主題詳情。主題用 session_state 保存；按鈕用 on_click（不手動 rerun）。"""
    import streamlit as st

    topic: Optional[str] = st.session_state.get(KEY_TOPIC)
    if topic is not None and topic not in LENSES:
        st.session_state[KEY_TOPIC] = topic = None
    if topic is None:
        if view.state == STATE_UNWIRED:   # 沒有示範狀態、沒有指紋（空包沒有獲准證據）：只陳述尚未接線
            st.markdown(f'<p class="uv3-note" data-view="summary" data-unwired="1">{unwired_span("unwired_summary")}</p>', unsafe_allow_html=True)
        else:
            st.markdown(f'<p class="uv3-note" data-view="summary" data-fp="{escape(view.fingerprint)}">'
                        f'{escape(W.text("ai_summary_line", state=W.text(f"ai_state_{view.state}"), fp=view.fingerprint))}</p>', unsafe_allow_html=True)
        for t in view.topics:
            st.markdown(summary_card_html(t), unsafe_allow_html=True)
            st.button(W.text("ai_open_topic", topic=W.text(TOPIC_KEYS[t.lens])), key=f"ai_open_{t.lens}", width="stretch",
                      on_click=_open_topic, args=(t.lens,))
        st.markdown(refused_html(view) + global_gaps_html(view), unsafe_allow_html=True)
        st.markdown(f'<p class="uv3-note">{W.pending_span("ai_no_ai_note")}</p>', unsafe_allow_html=True)
    else:
        st.button(W.text("ai_back"), key="ai_back", width="stretch", on_click=_back)
        st.markdown(detail_html(view, view.topic(topic)), unsafe_allow_html=True)
    st.markdown(unwired_footer_html() if view.state == STATE_UNWIRED else footer_html(), unsafe_allow_html=True)
