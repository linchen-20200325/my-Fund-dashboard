# -*- coding: utf-8 -*-
"""ui_v3（New UI2）獨立 **Preview App** 入口 —— 目前掛載 📊 市場（BL-0536 rendering 批；客戶 2026-11-03 授權只進 Preview）、
🗂 資料與設定的資料健康度第一階段（BL-0540 Phase 1A；客戶 2026-11-21 裁示，僅本地 Preview、唯讀、僅市場與利率）、
🎯 標的（原稱找基金；No-Fake 硬規則 #7368586709：**沒有任何 FAKE 路徑**；資料來源尚未接線時如實顯示空態與停用的匯入介面，不接任何真來源）。

⛔ 這**不是**正式入口：不切正式 Streamlit entrypoint、不 cutover、Old UI 與 `ui_v2` 不在這裡、也不在這裡暴露；
   preview ≠ 正式 App（`DEC-2026-11-02-06`、`DEC-2026-11-03-04`）。本檔不得被 `app.py`、`ui/`、`ui_v2/` 引用
   （守衛：`tests/ui_v3/test_ui_v3_preview_not_formal_guard.py`）；**不得**設為「正式 App」的 main file；
   獨立 Preview App 可使用本檔作 main file（客戶方案 B／P1，2026-11-21，Cloud 建站、部署、OAuth、Secrets 與正式切換另依各自授權）。
⛔ 產品程式碼不得 import 任何測試夾具（夾具只在 `tests/fixtures/`；守衛：`tests/ui_v3/test_ui_v3_fixtures_are_fake_guard.py`）；不得 import ui_v2／Old UI。

執行：repo 根目錄 `streamlit run ui_v3/app_preview.py`。`main()` 會把 repo 根目錄補進 `sys.path`（`streamlit run` 只加腳本所在資料夾）。

設計：
- 所有 import（含 streamlit）都在函式內：import 本檔零副作用（只有定義；`main()` 只在 `__main__` 才執行）。
- 只導覽 `shell.registry.registered_pages()` 的頁；沒有已核准並實作的頁 → `PreviewNotReady`（不渲染空殼）；
  登錄為已掛載、卻沒有對應 renderer → `NotImplementedError`（Fail Loud，不畫空殼）。
- 導覽：routing 用 `st.navigation(position="hidden")`，五頁導覽（桌機側欄＋手機頁首 S1 五格）與 Status Bar 由 `pages/chrome.py` 自畫（Shell；`docs/v2/80` 第 17 節）；未掛載的頁可見但不可進、不建空殼。
- 資料：由 `adapters.market_page.load()` 呼叫既有 L2→L1（不新增資料源、不新增 dependency）；FRED 金鑰沿用 `st.secrets`／環境變數 `FRED_API_KEY`。
"""
from __future__ import annotations


def _ensure_repo_root_on_path() -> None:
    import pathlib
    import sys

    root = str(pathlib.Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)


def _render_mkt() -> None:
    """🌍 頁：讀 controls → adapter 取數並組 view model → 頁渲染（頁只吃 view model）。"""
    import os

    import streamlit as st

    from ui_v3.adapters import market_page as adapter
    from ui_v3.adapters import shell_status
    from ui_v3.pages import chrome, mkt
    from ui_v3.viewmodels import settings_health

    period, view, rates_key = mkt.selected_controls()
    st.session_state.pop(settings_health.SNAPSHOT_KEY, None)   # 這次若取數失敗，不得留下上一次的快照給 ⚙️ 當成「當次」
    market_view, table = adapter.load([st.secrets, os.environ])
    model = adapter.build_market_page(market_view, table, period=period, primary_view=view, rates_key=rates_key)
    status = shell_status.from_market_model(model)
    # 同一 session 的快照：只存**這次已產生**的逐列狀態（frozen），給 ⚙️ 唯讀讀取；st.session_state 每個使用者 session 各自一份，不進全域 cache。
    st.session_state[settings_health.SNAPSHOT_KEY] = settings_health.HealthSnapshot(tuple(model.statuses), status)
    chrome.render_status(status)   # Status Bar＋側欄資料狀態區＋更新資料 CTA（來源：既有 health）
    mkt.render(model)   # OneBrain 槽恆走靜態「未啟用」（No-Fake：沒有任何示範證據來源）
    chrome.render_footer()


def _render_set(pages: dict) -> None:
    """⚙️ 頁：只讀同 session 已有的快照（`_render_mkt` 留下的）；**不呼叫 `adapter.load`、不取數**。沒有快照 → 如實顯示尚未評估＋市場入口。"""
    import streamlit as st

    from ui_v3.adapters import settings_health_center as center_adapter
    from ui_v3.pages import chrome
    from ui_v3.pages import settings_health as page
    from ui_v3.viewmodels import settings_health

    snapshot = st.session_state.get(settings_health.SNAPSHOT_KEY)
    if snapshot is not None and not isinstance(snapshot, settings_health.HealthSnapshot):
        raise TypeError(f"session 快照型別錯誤：{type(snapshot).__name__}（不猜、不忽略）")
    if snapshot is not None:
        chrome.render_status(snapshot.shell_status)
    page.render(center_adapter.build_center(snapshot), market_page=pages.get("mkt"))


# 💼 頁的資料來源模式（模組常數，**不是** widget、不讀環境變數／使用者輸入）：唯一合法值＝"unwired"（資料來源尚未接線；非 FAKE 安全分支：**沒有讀取任何持倉或設定**，
# 明示「尚未接線」，不假裝「沒有 Active」或「讀取失敗」）。舊 "offline_demo"（固定常數示範封包、頁頂示範橫幅）已移除（No-Fake 硬規則 #7368586709；總管 #7375300320 A3）；未知值＝Fail Loud。
AST_SOURCE_MODE_UNWIRED = "unwired"
AST_SOURCE_MODE = AST_SOURCE_MODE_UNWIRED


def _render_ast_unwired() -> None:
    """💼 頁（非 FAKE 安全分支）：`unwired_envelope()`（純常數封包、零 I/O、不 import 載入端 adapter）→ 既有 `build_assets_page` → 既有 `assets.render`。

    **不呼叫 `load`／`l2_reads`、不讀 Active／設定／Secrets、不讀 session 持倉、不寫 ⚙️ 快照鍵**；沒有示範橫幅（這不是示範，沒有任何假資料）。
    OneBrain 槽恆走靜態「未啟用」預設（不吃 session bundle：不顯示任何合成證據）。
    """
    from ui_v3.adapters.assets_page import build_assets_page, unwired_envelope
    from ui_v3.pages import assets, onebrain_slot

    assets.render(build_assets_page(unwired_envelope()))
    onebrain_slot.render()


def _render_ast() -> None:
    """💼 頁：只有 unwired 分支（`_render_ast_unwired`）。未知的 `AST_SOURCE_MODE` 一律 Fail Loud（不猜、不退回任何取數或示範路徑）。"""
    if AST_SOURCE_MODE != AST_SOURCE_MODE_UNWIRED:
        raise ValueError(f"未知的 AST_SOURCE_MODE：{AST_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何取數或示範路徑）")
    return _render_ast_unwired()


# 🤖 頁的資料來源模式（模組常數，**不是** widget、不讀環境變數／使用者輸入）：唯一合法值＝"unwired"（資料來源尚未接線；非 FAKE 安全分支：唯一 session bundle 走 real 模式
# （現況＝空包），三主題確定性顯示「證據不足／尚未評估」，**不造卡、不帶合成證據、不給燈號、不說「無異常」、不觸發 AI**）。
# 舊 "offline_demo"（固定合成證據卡、示範狀態單選）與 `test_mode=True` caller 已移除（No-Fake 硬規則 #7368586709；總管 #7375300320 A4）；未知值＝Fail Loud。
AI_SOURCE_MODE_UNWIRED = "unwired"
AI_SOURCE_MODE = AI_SOURCE_MODE_UNWIRED


def _render_ai_unwired() -> None:
    """🤖 頁（非 FAKE 安全分支）：唯一 session bundle 的 **real** 模式（`real_ai_view`）→ 既有頁渲染（總結／主題詳情／缺口）。

    **不取數、不讀個人資料／⚙️ 快照鍵、不呼叫任何 Provider、不產生任何 AI 文字**；沒有示範橫幅與示範狀態選擇。
    session 內殘留的非 real 記錄會被 root 丟棄重建（模式不符），不會顯示任何合成證據。
    """
    import streamlit as st

    from ui_v3.adapters.onebrain_bundle import real_ai_view
    from ui_v3.pages import ai

    ai.render_header_unwired()
    ai.render_body(real_ai_view(st.session_state))


def _render_ai() -> None:
    """🤖 頁：只有 unwired 分支（`_render_ai_unwired`）。未知的 `AI_SOURCE_MODE` 一律 Fail Loud（不猜、不退回任何示範或取數路徑）。
    Phase 7 正式守衛仍在：`registry.PageSlot` 對 🤖 的任何 real 掛載一律 ValueError。"""
    if AI_SOURCE_MODE != AI_SOURCE_MODE_UNWIRED:
        raise ValueError(f"未知的 AI_SOURCE_MODE：{AI_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何示範或取數路徑）")
    return _render_ai_unwired()


# 🔍 頁的資料來源模式（模組常數，**不是** widget、不讀環境變數／使用者輸入）：唯一合法值＝"unwired"（資料來源尚未接線：只做輸入檢查、明示「尚未接線」，
# 不查詢、不顯示任何基金資料；F3 依條件篩選骨架在此分支）。舊 "fake_preview" 已移除（No-Fake 硬規則 #7368586709；總管 #7369931414／#7374033234）；未知值＝Fail Loud。
EXP_SOURCE_MODE_UNWIRED = "unwired"
EXP_SOURCE_MODE = EXP_SOURCE_MODE_UNWIRED


def _render_exp_unwired() -> None:
    """🔍 頁（非 FAKE 安全分支）：輸入 → `lookup_unwired`（入口攔截；通過者＝「資料來源尚未接線」）→ 頁渲染。

    **沒有 loader、不呼叫 `adapter.load`、不取數、不讀寫 ⚙️ 快照鍵**；`session_state` 只存經 adapter 淨化後的 ViewModel（`fl_` 前綴鍵）。
    """
    import streamlit as st

    from ui_v3.adapters.fund_lookup import lookup_unwired, not_queried
    from ui_v3.pages import exp_lookup as page
    from ui_v3.viewmodels.fund_lookup import FundLookupView

    page.render_css()
    page.render_page_header_unwired()
    raw = page.render_form()
    if raw is not None:
        st.session_state[page.KEY_VIEW] = lookup_unwired(raw)
    view = st.session_state.get(page.KEY_VIEW, not_queried())
    if not isinstance(view, FundLookupView):
        raise TypeError(f"session 的查詢結果型別錯誤：{type(view).__name__}（不猜、不忽略）")
    from ui_v3.pages import chrome

    page.render_card(view, before_slot=chrome.render_decision_flow)


def _render_exp() -> None:
    """🔍 頁：只有 unwired 分支（`_render_exp_unwired`）。未知的 `EXP_SOURCE_MODE` 一律 Fail Loud（不猜、不退回任何取數或假資料路徑）。"""
    if EXP_SOURCE_MODE != EXP_SOURCE_MODE_UNWIRED:
        raise ValueError(f"未知的 EXP_SOURCE_MODE：{EXP_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何取數路徑）")
    return _render_exp_unwired()


def _holder_renderer(fn, pages: dict):
    return lambda: fn(pages)


def main() -> None:
    """註冊已掛載的頁並啟動導覽。沒有已掛載的頁 → `PreviewNotReady`。"""
    _ensure_repo_root_on_path()
    import streamlit as st

    from ui_v3.shell.registry import assert_preview_ready

    pages = assert_preview_ready()
    st_pages: dict = {}   # `_render_set` 要連回 🌍 的 st.Page；頁建好後才填，執行時才讀
    renderers = {"mkt": _render_mkt, "ast": _render_ast, "exp": _render_exp, "set": _holder_renderer(_render_set, st_pages)}
    missing = [p.slug for p in pages if p.slug not in renderers]
    if missing:
        raise NotImplementedError(f"已掛載的頁沒有 renderer：{missing}（不畫空殼）")
    from ui_v3.pages import chrome

    st.set_page_config(page_title=pages[0].title, page_icon="📊", layout="wide", initial_sidebar_state="expanded")
    st_pages.update({p.slug: st.Page(renderers[p.slug], title=p.title, url_path=p.slug, default=i == 0) for i, p in enumerate(pages)})
    entry_token = chrome.use_health_entry(st_pages.get("set"))   # 側欄「資料健康度」入口（唯一 /set；本次 run 的 contextvar，不進 session_state）
    navigation = st.navigation(list(st_pages.values()), position="hidden")   # routing 只用 Streamlit；導覽畫面由 Shell 自畫
    # 外觀模式（客戶 2026-12-07 核准 #1296 c7477770308；G 八條）：每次渲染先由 `theme_pref` 決定（S1 session_state＋S2 單一網址鍵 `theme` 鏡像；非法值 fail closed＝淺色），
    # 再設為本次 script run 的 token 模式（contextvar，不是全域狀態）；渲染結束 reset，避免殘留到同一執行緒的下一次 run。
    from ui_v3.design import tokens
    from ui_v3.shell import theme_pref

    mode_token = tokens.use_mode(theme_pref.resolve_theme(st.session_state, st.query_params).mode)
    try:
        current_slug = next((p.slug for p in pages if p.title == navigation.title), None)
        flow_token = chrome.use_flow(st_pages, current_slug)   # 頁尾決策流脈絡（BL-0614 (10)A）；run 結束 reset
        try:
            chrome.render_navigation(st_pages, current_slug)   # 五頁導覽（側欄＋手機頁首 S1 五格）；未掛載的頁可見但不可進，不建空殼
            navigation.run()
        finally:
            chrome.reset_flow(flow_token)
    finally:
        tokens.reset_mode(mode_token)
        chrome.reset_health_entry(entry_token)


if __name__ == "__main__":
    main()
