# -*- coding: utf-8 -*-
"""全站共用 Navigation Shell 的畫面（BL-0536 Shell 批；選型 Route C 見 `docs/v2/80` 第 17 節）。

- 導覽：`st.navigation(position="hidden")` 只負責 routing／頁登錄（沿用 `app_preview`）；側欄與手機頁首 S1 導覽由本檔自畫
  （`st.sidebar`＋`st.page_link`；頁首五格由 `st.container(key=…, horizontal=True)` 在文件流內呈現（不吸頂，隨頁面捲動移走））。
  五頁全部可見；已掛載的頁是真連結（`st.page_link`），未掛載的頁是**不可點的文字項**（`aria-disabled`、標「開發中」），
  沒有 renderer、沒有空殼頁、沒有假資料（現為「我的」）；🤖 已不在頁集，Phase 7 前不得 real 掛載（登錄表建構時就擋）。
- Status Bar：純文字「PREVIEW」＋（有缺資料時）資料狀態一句＋更新時間（不放 chip 形式元素；客戶 2026-11-03 裁示第一項）；內容全來自 `ShellStatus`（既有 health／provenance），沒有自造狀態；
  沒有取得時間就寫規則表的缺資料字樣（純文字、零 chip；`_missing_text`），不推估。⚠️ 資料全部取得時**不寫「正常」「資料齊」**（`rules.entry("ok")` 刻意無字，44 頁首資料狀態行規則）。
- 更新資料 CTA：本批沒有安全可接的正式 refresh 流程 → 不可用＋一句原因（一般使用者看得懂；不外漏工程資訊）。
- 字樣：Shell 字樣已於客戶 2026-11-03 裁示核准（`DEC-2026-11-03-11`），一律取規則表 `APPROVED_WORDING`（`W.span` 輸出純文字、不標 pending）；五頁頁名取登錄表（已核准）。只用 `streamlit`／`html`／標準庫。
"""
from __future__ import annotations

from contextvars import ContextVar, Token
from datetime import datetime
import contextvars
from html import escape
from typing import Mapping, Optional
from zoneinfo import ZoneInfo

from shared.ui_semantics import rules
from ui_v3.shell import nav
from ui_v3.viewmodels import preview_wording as W
from ui_v3.viewmodels.shell import LEVEL_OK, ShellStatus

TAIPEI = ZoneInfo("Asia/Taipei")


# ───────────────────────────── 純字串（可單元測試） ─────────────────────────────

def format_taipei(stamp: Optional[str], *, today=None, full: bool = False) -> Optional[str]:
    """取得時間（帶時區的 ISO）→ 台北時間字串；不帶時區或無法解析 → None（不猜）。
    `full`＝`YYYY-MM-DD HH:MM`；否則同一個台北日只寫 `HH:MM`，不同日寫 `MM-DD HH:MM`。"""
    if not stamp:
        return None
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    local = moment.astimezone(TAIPEI)
    if full:
        return local.strftime("%Y-%m-%d %H:%M")
    day = today if today is not None else datetime.now(TAIPEI).date()
    return local.strftime("%H:%M") if local.date() == day else local.strftime("%m-%d %H:%M")


def _missing_text() -> str:
    """沒有取得時間時的缺資料字樣（規則表符號＋字樣）。**純文字、不是 chip**：Shell chrome 不放 chip 形式元素（客戶 2026-11-03 裁示第一項）。"""
    entry = rules.entry("missing")
    return f'<span data-status-key="missing">{escape(entry.wording)}</span>'


def status_phrase_html(status: ShellStatus) -> str:
    """資料狀態一句（全部取得時回空字串：不寫「正常」）。純文字、符號取規則表缺資料符號；取數失敗另列一句，不冒充缺資料。
    計數分母＝本次檢查涵蓋的已登錄項目數（`status.total`），不寫成全系統結論。"""
    if status.level == LEVEL_OK:
        return ""
    symbol = rules.entry("missing").symbol
    if status.level == "partial":
        out = f'{escape(symbol)} {W.span("shell_status_partial", ok=status.ok_count, total=status.total)}'
    else:   # 一項也沒取得：客戶已核准的計數字樣（不另造「全缺」句型）
        out = f'{escape(symbol)} {W.span("shell_status_counts", ok=status.ok_count, total=status.total)}'
    if status.failed_count:
        out += f'（{W.span("shell_status_failed_note", n=status.failed_count)}）'
    return out


def status_bar_html(status: ShellStatus, *, today=None) -> str:
    """Status Bar：純文字一行（PREVIEW 標籤、資料狀態句、更新時間）；**不含任何 chip 形式元素或核心數字元素**（守衛鎖）。"""
    tip = escape(W.text("shell_preview_tip"))
    tag = f'<span class="uv3-tag" title="{tip}">{escape(W.text("shell_preview_tag"))}</span>'
    phrase = status_phrase_html(status)
    stamp = format_taipei(status.last_fetched_at, today=today)
    if stamp:
        updated = W.span("shell_updated", time=stamp)
    else:   # 沒有取得時間：寫缺資料字樣，不推估
        updated = W.span_html("shell_updated", time=_missing_text())
    # GPT 12/11 07:41Z：計數是「市場與利率」的局部觀測槽，不是全站、也不是正式需求母集 → 標明範圍與「本次局部狀態」
    scoped = f'{W.span("shell_status_scope_prefix")}：{phrase}（{W.span("shell_status_local_note")}）' if phrase else ""
    parts = [tag] + ([f"<span>{scoped}</span>"] if scoped else []) + [f"<span>{updated}</span>"]
    return f'<div class="uv3-statusbar" role="status" data-shell="status-bar">{"".join(parts)}</div>'


def sidebar_status_html(status: ShellStatus) -> str:
    """側欄資料區：只留最後更新時間（取得時間，完整）並標明來源範圍；**不重複計數**（計數只在 Status Bar 的局部字樣與資料健康度頁）。純文字，不放 chip。"""
    stamp = format_taipei(status.last_fetched_at, full=True)
    when = escape(stamp) if stamp else _missing_text()
    return (f'<div class="uv3-side-block" data-shell="side-status">'
            f'<div class="uv3-row"><span class="uv3-label">{W.span("shell_updated_label")}</span>'
            f'{W.span("shell_status_scope_prefix")} {when}</div></div>')


def disabled_side_html(item: nav.NavItem) -> str:
    """未掛載頁的側欄項：可見、不可點（沒有連結、沒有 renderer）。`aria-label` 讓螢幕閱讀器念出「開發中」。"""
    label = escape(f"{item.title}（{W.text(item.soon_key)}）")
    return (f'<div class="uv3-nav-disabled" role="link" aria-disabled="true" aria-label="{label}" data-nav="{escape(item.slug)}">'
            f'<span>{escape(item.icon)}</span><span>{escape(item.name)}</span>'
            f'<span class="uv3-nav-soon">{W.span(item.soon_key)}</span></div>')


def disabled_top_html(item: nav.NavItem) -> str:
    label = escape(f"{item.title}（{W.text(item.soon_key)}）")
    return (f'<div class="uv3-tn-disabled" role="link" aria-disabled="true" aria-label="{label}" data-nav="{escape(item.slug)}">'
            f'<span class="uv3-tn-icon">{escape(item.icon)}</span><span>{W.span(item.short_key)}</span>'
            f'<span class="uv3-tn-soon">{W.span(item.soon_key)}</span></div>')


# ───────────────────────────── Streamlit 畫面 ─────────────────────────────

def render_navigation(pages: Mapping[str, object], current_slug: Optional[str] = None) -> None:
    """畫側欄（桌機／平板）與 S1 頁首五格（手機）。`pages`：已掛載頁的 `slug → st.Page`。兩者都在 DOM，CSS 依斷點二選一。"""
    import streamlit as st

    items = nav.nav_items()
    st.markdown(nav.shell_css(), unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(f'<div class="uv3-brand">{W.span("shell_app_title")}</div>', unsafe_allow_html=True)
        for item in items:
            if item.available:
                with st.container(key=_now_key("side", item.slug, current_slug)):
                    st.page_link(pages[item.slug], label=item.name, icon=item.icon or None)
            else:
                st.markdown(disabled_side_html(item), unsafe_allow_html=True)
        health_page = _HEALTH_ENTRY.get()   # app_preview 每次 run 登錄（所有頁的側欄都有，不依賴 Status Bar） ⚙️ 的 st.Page（沒有就不畫入口）
        if health_page is not None:
            with st.container(key="uv3-health-entry"):
                st.page_link(health_page, label=W.text("health_title"), icon="🗂", width="stretch")   # 資料健康度入口：≥48px、鍵盤可達；沒有計數或判斷
    with st.container(key=nav.TOP_KEY, horizontal=True, gap="small"):
        for item in items:
            if item.available:
                with st.container(key=_now_key("top", item.slug, current_slug)):
                    st.page_link(pages[item.slug], label=W.text(item.short_key), icon=item.icon or None, width="stretch")
            else:
                st.markdown(disabled_top_html(item), unsafe_allow_html=True)


def _now_key(where: str, slug: str, current_slug: Optional[str]) -> str:
    """目前頁的容器 key 帶 `uv3-nav-now`（CSS 以它畫粗體＋色條／上緣線＋底線；Streamlit 的 page_link 沒有 aria-current 可依）。"""
    return f"uv3-nav-{'now-' if slug == current_slug else ''}{where}-{slug}"


_HEALTH_ENTRY: "contextvars.ContextVar[object]" = contextvars.ContextVar("uv3_health_entry_page", default=None)   # ⚙️ 的 st.Page（入口連結用）；每次 script run 設定、結束 reset，不進 session_state


def use_health_entry(page: object):
    """本次 script run 的「資料健康度」入口頁（`st.Page`）；回傳 token 給 `reset_health_entry`。"""
    return _HEALTH_ENTRY.set(page)


def reset_health_entry(token) -> None:
    _HEALTH_ENTRY.reset(token)


def render_status(status: ShellStatus, *, key: str = "uv3_shell_refresh") -> None:
    """Status Bar（主區頂端一行）＋側欄資料狀態區＋更新資料 CTA。`status` 來自 adapter（既有 health／provenance）。"""
    import streamlit as st

    st.markdown(status_bar_html(status), unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(sidebar_status_html(status), unsafe_allow_html=True)
        st.button(W.text("shell_refresh_cta"), key=key, disabled=not status.refresh_available, width="stretch")
        if not status.refresh_available:
            st.markdown(f'<div class="uv3-cta-note">{W.span("shell_refresh_unavailable")}</div>', unsafe_allow_html=True)


# ───────────────────────────── 頁尾決策流（BL-0614 (10)A；本人 2026-12-11 核方向）─────────────────────────────
# r06 共同決策流在已掛載頁的承接：頁尾一行「決策流：市場 ▸ 標的 ▸ 持有 ▸ 我的」。目前頁粗體（aria-current）、已掛載頁＝真連結（st.page_link）、
# 未掛載頁（現為「我的」）＝灰字不可點（aria-disabled＋既有「開發中」）。位置＝頁底 OneBrain 靜態槽之上（槽仍是最後一個區塊）；
# 只在 `use_flow()` 設定過的 script run 內才畫（頁函式單獨被測試呼叫時不畫）。不帶 query、不新增持久化。
FLOW_SLUGS = ("mkt", "exp", "ast", "my")
FLOW_KEY = "uv3-decision-flow"
_FLOW_CTX: ContextVar[Optional[tuple]] = ContextVar("uv3_decision_flow_ctx", default=None)


def use_flow(pages: Mapping[str, object], current_slug: Optional[str]) -> Token:
    """設定本次 script run 的決策流脈絡（已掛載頁、目前頁）；回傳 token 供 `reset_flow`。"""
    return _FLOW_CTX.set((dict(pages), current_slug))


def reset_flow(token: Token) -> None:
    _FLOW_CTX.reset(token)


def flow_css() -> str:
    return (f"<style>.st-key-{FLOW_KEY}{{flex-wrap:wrap !important;align-items:center !important;gap:.25rem .5rem !important;margin:.5rem 0}}"
            f".st-key-{FLOW_KEY} a,.st-key-{FLOW_KEY} .uv3-flow-step{{min-height:{nav.TOUCH_MIN_PX}px;display:inline-flex;align-items:center;box-sizing:border-box}}"
            f".st-key-{FLOW_KEY} a:focus-visible{{outline:2px solid currentColor;outline-offset:-3px}}"   # D1：鍵盤焦點可見（比照導覽列：2px 實線、currentColor 內縮環；只在 :focus-visible）
            f".st-key-{FLOW_KEY} .uv3-flow-now{{font-weight:700}}"
            f".st-key-{FLOW_KEY} .uv3-flow-off{{opacity:.7}}</style>")


def flow_step_html(item: nav.NavItem, *, current: bool) -> str:
    """目前頁（粗體、aria-current）或未掛載頁（灰字、不可點、aria-disabled）的一格；已掛載的其他頁走 `st.page_link`。"""
    label = f'{escape(item.icon)} {W.span(item.short_key)}'
    if current:
        return f'<span class="uv3-flow-step uv3-flow-now" aria-current="page" data-flow="{escape(item.slug)}">{label}</span>'
    return (f'<span class="uv3-flow-step uv3-flow-off" role="link" aria-disabled="true" data-flow="{escape(item.slug)}">'
            f'{label} <span class="uv3-nav-soon">{W.span(item.soon_key)}</span></span>')


def render_decision_flow() -> None:
    """頁尾決策流一行（見上）。沒有脈絡、或某步不在導覽表 → 不畫那一步（不猜）。"""
    import streamlit as st

    ctx = _FLOW_CTX.get()
    if ctx is None:
        return
    pages, current = ctx
    items = {i.slug: i for i in nav.nav_items()}
    st.markdown(flow_css(), unsafe_allow_html=True)
    with st.container(key=FLOW_KEY, horizontal=True, gap="small"):
        st.markdown(f'<span class="uv3-flow-step uv3-label" data-flow="title">{W.span("flow_title")}</span>', unsafe_allow_html=True)
        first = True
        for slug in FLOW_SLUGS:
            item = items.get(slug)
            if item is None:
                continue
            if not first:
                st.markdown('<span class="uv3-flow-step" aria-hidden="true">▸</span>', unsafe_allow_html=True)
            first = False
            if slug == current:
                st.markdown(flow_step_html(item, current=True), unsafe_allow_html=True)
            elif item.available and slug in pages:
                st.page_link(pages[slug], label=W.text(item.short_key), icon=item.icon or None)
            else:
                st.markdown(flow_step_html(item, current=False), unsafe_allow_html=True)


def render_footer() -> None:
    """長說明移到頁尾（不搶首屏）：Preview 與暫時字樣的說明。"""
    import streamlit as st

    st.markdown(f'<div class="uv3-footer" data-shell="footer">{W.span("shell_preview_tip")}</div>', unsafe_allow_html=True)
