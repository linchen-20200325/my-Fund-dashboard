# -*- coding: utf-8 -*-
"""ui_v3（New UI2）獨立 **Preview App** 入口 —— 目前有 🌍 市場與趨勢（BL-0536 rendering 批；客戶 2026-11-03 授權只進 Preview）
與 ⚙️ 設定→資料健康度第一階段（BL-0540 Phase 1A；客戶 2026-11-21 裁示，僅本地 Preview、唯讀、僅市場與利率）、
以及 🔍 找基金的**本地 FAKE 頁**（Gate-M 方案 2a；客戶 2026-11-22 選方案 B，總管 #1296 comment 7073385776 核可唯一例外；頁級＋卡級永久標示 FAKE、不接任何真來源）。

⛔ 這**不是**正式入口：不切正式 Streamlit entrypoint、不 cutover、Old UI 與 `ui_v2` 不在這裡、也不在這裡暴露；
   preview ≠ 正式 App（`DEC-2026-11-02-06`、`DEC-2026-11-03-04`）。本檔不得被 `app.py`、`ui/`、`ui_v2/` 引用
   （守衛：`tests/ui_v3/test_ui_v3_preview_not_formal_guard.py`）；**不得**設為「正式 App」的 main file；
   獨立 Preview App 可使用本檔作 main file（客戶方案 B／P1，2026-11-21，Cloud 建站、部署、OAuth、Secrets 與正式切換另依各自授權）。
⛔ 除下列唯一例外外，不得 import `ui_v3.fixtures`（preview 不得顯示 fake 資料）；唯一例外＝🔍 頁只能在 `_render_exp` 函式內 import `ui_v3.fixtures.exp_lookup_fake`
   （模組層、其他函式、其他檔案、其他 fixtures 模組一律由守衛攔截）；不得 import ui_v2／Old UI。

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


def _onebrain_demo_slot_allowed(slug: str) -> bool:
    """🌍／💼／🔍 的 OneBrain 槽**可不可以讀示範 bundle**（SF-O-11；總管 #7312604351；跨頁唯一 OneBrain 一致性，**fail closed**）。

    只有同時成立才可：①🤖 頁是 `offline_demo`（示範 bundle 與 🤖 共用同一個 session 記錄；🤖 若已是 `unwired`／未知值，其他頁不得再顯示示範證據，否則同一個
    session 內 🤖 說「尚未接線」、別頁卻顯示「獲准證據 N 項」）；②該頁**自己的**來源模式是示範（💼＝`AST_SOURCE_MODE` 示範、🔍＝`EXP_SOURCE_MODE` FAKE 預覽；🌍 沒有模式）。
    其餘（含未知模式值、未知 slug）一律 False＝槽維持靜態「未啟用」，**不讀、不建示範 bundle**。這是 cutover 候選的最小安全接線，不是正式 cutover：
    預設全為示範模式時行為與先前完全相同；不新增使用者開關、不改 registry。
    """
    if AI_SOURCE_MODE != AI_SOURCE_MODE_OFFLINE_DEMO:
        return False
    if slug == "ast":
        return AST_SOURCE_MODE == AST_SOURCE_MODE_OFFLINE_DEMO
    if slug == "exp":
        return EXP_SOURCE_MODE == EXP_SOURCE_MODE_FAKE_PREVIEW
    return slug == "mkt"


def _onebrain_slice(slug: str):
    """🌍／💼／🔍 的 OneBrain 槽用的頁投影（offline_demo；總管 #7296239651）：與 🤖 頁**同一個 session bundle**（狀態沿 🤖 既有 `KEY_STATE`，未選／非法沿既有預設），
    經唯一 root 投影後取該頁；沒有投影（設定頁／畸形配置）→ None＝槽維持靜態「未啟用」。不另造 bundle、不取數、AI 恆未啟用。"""
    if not _onebrain_demo_slot_allowed(slug):
        return None   # fail closed：非示範（或模式混合／未知）→ 靜態「未啟用」槽；不 import／不讀／不建任何示範 bundle
    import streamlit as st

    from ui_v3.adapters import onebrain_bundle
    from ui_v3.pages import ai
    from ui_v3.viewmodels.ai_demo import STATE_IDS

    state = st.session_state.get(ai.KEY_STATE, STATE_IDS[0])
    if state not in STATE_IDS:
        state = STATE_IDS[0]
    record = onebrain_bundle.session_bundle(st.session_state, onebrain_bundle.MODE_DEMO, state)
    return onebrain_bundle.slice_for(onebrain_bundle.projection_or_none(record.bundle), slug)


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
    mkt.render(model, _onebrain_slice("mkt"))
    chrome.render_footer()


def _render_set(pages: dict) -> None:
    """⚙️ 頁：只讀同 session 已有的快照（`_render_mkt` 留下的）；**不呼叫 `adapter.load`、不取數**。沒有快照 → 如實顯示尚未評估＋市場入口。"""
    import streamlit as st

    from ui_v3.pages import chrome
    from ui_v3.pages import settings_health as page
    from ui_v3.viewmodels import settings_health

    snapshot = st.session_state.get(settings_health.SNAPSHOT_KEY)
    if snapshot is not None and not isinstance(snapshot, settings_health.HealthSnapshot):
        raise TypeError(f"session 快照型別錯誤：{type(snapshot).__name__}（不猜、不忽略）")
    if snapshot is not None:
        chrome.render_status(snapshot.shell_status)
    page.render(None if snapshot is None else settings_health.build_from_snapshot(snapshot), market_page=pages.get("mkt"))


# 💼 頁的資料來源模式（總管 #7303251368 F2；模組常數，**不是** widget、不讀環境變數／使用者輸入）：
#   "offline_demo"＝現行離線示範（固定常數封包情境③；頁頂示範橫幅、頁尾示範標示）；
#   "unwired"＝非 FAKE 安全分支：資料來源尚未接線，**沒有讀取任何持倉或設定**，明示「尚未接線」，不假裝「沒有 Active」或「讀取失敗」（正式入口 cutover 時採用）。
# 預設＝unwired（No-Fake 硬規則 #7368586709；總管 #7369931414 批准，限本地 preview，非正式 entrypoint／cutover／deploy）；offline_demo 只剩舊示範路徑，待清除。
AST_SOURCE_MODE_OFFLINE_DEMO = "offline_demo"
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
    onebrain_slot.render(None)


def _render_ast() -> None:
    """💼 頁（離線示範，方案甲）：固定常數封包（情境③：市值基準未開放、無證據）→ 既有 `build_assets_page` → 既有 `assets.render`。

    **不取數、不讀個人持倉／Active Sheet／設定、不呼叫 `adapter.load`、不寫 ⚙️ 快照鍵、不畫 🌍 的 Status Bar**；封包由 `assets_demo_envelope` 提供（純常數、無任何 import）。
    頁頂先畫示範橫幅（在頁標題之前），標題之後有一行限制說明；頁尾與 OneBrain 未啟用槽照規格。其餘 10 個 FAKE 情境不進畫面。
    """
    if AST_SOURCE_MODE == AST_SOURCE_MODE_UNWIRED:
        return _render_ast_unwired()
    if AST_SOURCE_MODE != AST_SOURCE_MODE_OFFLINE_DEMO:
        raise ValueError(f"未知的 AST_SOURCE_MODE：{AST_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何取數路徑）")
    from ui_v3.adapters.assets_demo_envelope import demo_envelope
    from ui_v3.adapters.assets_page import build_assets_page
    from ui_v3.pages import assets, chrome, onebrain_slot

    chrome.render_demo_banner()
    assets.render(build_assets_page(demo_envelope()))
    import streamlit as st

    st.markdown(chrome.demo_limit_note_html(), unsafe_allow_html=True)
    onebrain_slot.render(_onebrain_slice("ast"))
    chrome.render_demo_footer()


# 🤖 頁的資料來源模式（總管 #7306591948 F4；模組常數，**不是** widget、不讀環境變數／使用者輸入）：
#   "offline_demo"＝現行離線示範（固定合成證據卡；示範橫幅、示範狀態單選、頁尾示範標示）；
#   "unwired"＝非 FAKE 安全分支：資料來源尚未接線，唯一 session bundle 走 real 模式（現況＝空包），三主題確定性顯示「證據不足／尚未評估」，
#     **不造卡、不帶合成證據、不給燈號、不說「無異常」、不觸發 AI**（正式入口 cutover 時採用）。
# 預設＝unwired（No-Fake 硬規則 #7368586709；總管 #7369931414 批准，限本地 preview，非正式 entrypoint／cutover／deploy）；offline_demo 只剩舊示範路徑，待清除。
AI_SOURCE_MODE_OFFLINE_DEMO = "offline_demo"
AI_SOURCE_MODE_UNWIRED = "unwired"
AI_SOURCE_MODE = AI_SOURCE_MODE_UNWIRED


def _render_ai_unwired() -> None:
    """🤖 頁（非 FAKE 安全分支）：唯一 session bundle 的 **real** 模式（`real_ai_view`）→ 既有頁渲染（總結／主題詳情／缺口）。

    **不取數、不讀個人資料／⚙️ 快照鍵、不讀示範狀態鍵、不呼叫任何 Provider、不產生任何 AI 文字**；沒有示範橫幅與示範狀態選擇。
    session 內殘留的 demo 記錄會被 root 丟棄重建（模式不符），示範卡不會出現在這裡。
    """
    import streamlit as st

    from ui_v3.adapters.onebrain_bundle import real_ai_view
    from ui_v3.pages import ai

    ai.render_header_unwired()
    ai.render_body(real_ai_view(st.session_state))


def _render_ai() -> None:
    """🤖 頁（離線示範；CURRENT_PLAN r78 客戶限定授權）：固定合成證據卡 → 唯一 session bundle（`adapters/onebrain_bundle.py`）→ `AiDemoView` → 頁渲染。

    **不取數、不讀個人資料／⚙️ 快照鍵、不呼叫任何 Provider、不產生任何 AI 文字、不畫 🌍 的 Status Bar**；AI 恆未啟用（「啟用但失敗」只是 adapter 內的測試替身）。
    Phase 7 正式守衛仍在：`registry.PageSlot` 對 🤖 的任何非示範掛載一律 ValueError。
    """
    if AI_SOURCE_MODE == AI_SOURCE_MODE_UNWIRED:
        return _render_ai_unwired()
    if AI_SOURCE_MODE != AI_SOURCE_MODE_OFFLINE_DEMO:
        raise ValueError(f"未知的 AI_SOURCE_MODE：{AI_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何示範或取數路徑）")
    import streamlit as st

    from ui_v3.adapters.onebrain_bundle import ai_view
    from ui_v3.pages import ai

    state = ai.render_header()
    ai.render_body(ai_view(st.session_state, state))   # 唯一 session bundle（`onebrain_bundle`）；此處不另造 bundle


# 🔍 頁的資料來源模式（總管 #7302126041；模組常數，**不是** widget、不讀環境變數／使用者輸入）：
#   "fake_preview"＝現行本地 FAKE 預覽（唯一例外 import `ui_v3.fixtures.exp_lookup_fake`，永久標示 FAKE）；
#   "unwired"＝非 FAKE 安全分支：資料來源尚未接線，只做輸入檢查、明示「尚未接線」，不查詢、不顯示任何基金資料（正式入口 cutover 時採用）。
# 預設＝unwired（No-Fake 硬規則 #7368586709；總管 #7369931414 批准，限本地 preview，非正式 entrypoint／cutover／deploy）；fake_preview 只剩舊 FAKE 路徑，待清除。
EXP_SOURCE_MODE_FAKE_PREVIEW = "fake_preview"
EXP_SOURCE_MODE_UNWIRED = "unwired"
EXP_SOURCE_MODE = EXP_SOURCE_MODE_UNWIRED


def _render_exp_unwired() -> None:
    """🔍 頁（非 FAKE 安全分支）：輸入 → `lookup_unwired`（入口攔截；通過者＝「資料來源尚未接線」）→ 頁渲染。

    **沒有 loader、不 import fixtures、不呼叫 `adapter.load`、不取數、不讀寫 ⚙️ 快照鍵**；`session_state` 只存經 adapter 淨化後的 ViewModel（`fl_` 前綴鍵）。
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
    page.render_card(view, fake=False)


def _render_exp() -> None:
    """🔍 頁（預設本地 FAKE；`EXP_SOURCE_MODE == "unwired"` 時走非 FAKE 安全分支 `_render_exp_unwired`）：輸入 → FAKE 假取數函式（`ui_v3.fixtures.exp_lookup_fake`，只在此函式內 import）→ adapter → 頁渲染。

    **不呼叫 `adapter.load`、不取數、不讀寫 ⚙️ 的快照鍵、不畫 🌍 的 Status Bar**；`session_state` 只存經 adapter 淨化後的 ViewModel（`fl_` 前綴鍵）。
    頁級（頁頂橫幅）與卡級（結果卡標籤）都永久標示 FAKE。
    """
    if EXP_SOURCE_MODE == EXP_SOURCE_MODE_UNWIRED:
        return _render_exp_unwired()
    if EXP_SOURCE_MODE != EXP_SOURCE_MODE_FAKE_PREVIEW:
        raise ValueError(f"未知的 EXP_SOURCE_MODE：{EXP_SOURCE_MODE!r}（Fail Loud，不猜、不退回任何取數路徑）")
    import streamlit as st

    import ui_v3.fixtures.exp_lookup_fake as fake
    from ui_v3.adapters.exp_nav import load_exp_nav
    from ui_v3.adapters.fund_lookup import lookup_fund, not_queried
    from ui_v3.pages import exp_lookup as page
    from ui_v3.viewmodels.exp_nav import ExpNavView
    from ui_v3.viewmodels.fund_lookup import FundLookupView, LookupState

    page.render_css()
    page.render_page_header(fake.demo_codes_hint())
    raw = page.render_form()
    if raw is not None:
        st.session_state[page.KEY_VIEW] = lookup_fund(fake.make_loader(), raw)
        submitted = st.session_state[page.KEY_VIEW]
        # NAV／輔助判定 sibling（A-EXP-NAV-SIBLING-FAKE-1）：只有五欄有結果時才取；判定與格式化在來源層，這裡只傳遞
        st.session_state[page.KEY_NAV] = load_exp_nav(fake.make_nav_loader(), raw) if submitted.state is LookupState.RESULT else None
    view = st.session_state.get(page.KEY_VIEW, not_queried())
    if not isinstance(view, FundLookupView):
        raise TypeError(f"session 的查詢結果型別錯誤：{type(view).__name__}（不猜、不忽略）")
    nav = st.session_state.get(page.KEY_NAV)
    if nav is not None and not isinstance(nav, ExpNavView):
        raise TypeError(f"session 的 NAV 結果型別錯誤：{type(nav).__name__}（不猜、不忽略）")
    exp_slice = _onebrain_slice("exp")
    from ui_v3.pages import onebrain_slot
    page.render_card(view, fake=True, nav=nav, onebrain_evidence=None if exp_slice is None else onebrain_slot.evidence_parts(exp_slice))


def _holder_renderer(fn, pages: dict):
    return lambda: fn(pages)


def main() -> None:
    """註冊已掛載的頁並啟動導覽。沒有已掛載的頁 → `PreviewNotReady`。"""
    _ensure_repo_root_on_path()
    import streamlit as st

    from ui_v3.shell.registry import assert_preview_ready

    pages = assert_preview_ready()
    st_pages: dict = {}   # `_render_set` 要連回 🌍 的 st.Page；頁建好後才填，執行時才讀
    renderers = {"mkt": _render_mkt, "ast": _render_ast, "exp": _render_exp, "ai": _render_ai, "set": _holder_renderer(_render_set, st_pages)}
    missing = [p.slug for p in pages if p.slug not in renderers]
    if missing:
        raise NotImplementedError(f"已掛載的頁沒有 renderer：{missing}（不畫空殼）")
    from ui_v3.pages import chrome

    st.set_page_config(page_title=pages[0].title, page_icon="🌍", layout="wide", initial_sidebar_state="expanded")
    st_pages.update({p.slug: st.Page(renderers[p.slug], title=p.title, url_path=p.slug, default=i == 0) for i, p in enumerate(pages)})
    navigation = st.navigation(list(st_pages.values()), position="hidden")   # routing 只用 Streamlit；導覽畫面由 Shell 自畫
    chrome.render_navigation(st_pages, next((p.slug for p in pages if p.title == navigation.title), None))   # 五頁導覽（側欄＋手機頁首 S1 五格）；未掛載的頁可見但不可進，不建空殼
    navigation.run()


if __name__ == "__main__":
    main()
