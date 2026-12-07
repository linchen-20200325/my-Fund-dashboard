# -*- coding: utf-8 -*-
"""共用 OneBrain 未啟用槽（MK-1）與 registry 資料模式守衛（原 `test_ui_v3_assets_demo_mount.py`；No-Fake A3 退役其示範專屬測試後改名）。

留存：registry 模式組合負控、OneBrain 槽恆為靜態未啟用槽、🌍 頁在真 Chromium 390／1280 只有一個靜態槽且仍可操作。
退役（隨 `assets_demo_envelope`／💼 offline_demo 分支／導覽示範標示／頁頂橫幅一併移除）：demo_envelope 內容與無 import、示範頁無假持股／金額、客戶核准的示範字樣逐字、
示範導覽標示純文字、`_render_ast` 隔離＋橫幅在標題前、💼 示範頁的真瀏覽器量測。
這不是 Cloud／真機驗證（NOT VERIFIED）。
"""
import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))

from ui_v3.pages import onebrain_slot  # noqa: E402
from ui_v3.shell import registry  # noqa: E402


def test_registry_has_only_real_and_unwired_modes_assets_and_ai_are_unwired_and_bad_combinations_are_rejected():
    assert not hasattr(registry, "DATA_MODE_OFFLINE_DEMO") and registry._DATA_MODES == (registry.DATA_MODE_REAL, registry.DATA_MODE_UNWIRED)   # No-Fake：沒有離線示範模式
    assert [p.slug for p in registry.IA_PAGES if p.data_mode == registry.DATA_MODE_UNWIRED] == ["ast"]      # S0：舊值 ["ast","ai"]（🤖 移出導覽；Phase 7 建構子守衛仍在，見下一行）
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True)   # Phase 7 守衛：🤖 真實（real）掛載仍禁
    with pytest.raises(ValueError):
        registry.PageSlot("xx", "🧪 未掛載", False, registry.REASON_WIREFRAME_PENDING, data_mode="offline_demo")
    with pytest.raises(ValueError):
        registry.PageSlot("xx", "🧪 測試", True, data_mode="live")


def test_onebrain_slot_is_static_disabled_note_with_no_interactive_element():
    html = onebrain_slot.onebrain_slot_html()
    assert 'data-block="onebrain-slot"' in html and 'data-state="disabled"' in html and 'role="note"' in html
    assert not re.search(r"<(a|button|input|form)\b", html)
    assert "未啟用" in html


# ───────────────────────────── 瀏覽器（slow lane） ─────────────────────────────

pytestmark_slow = pytest.mark.slow


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
    sys.path.insert(0, str(_ROOT / "tests" / "ui_v2"))
    import _ui_v2_chromium
    app_src = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_HERE)!r})
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
adapter.load = lambda sources: (ms.view(), ms.table())
from ui_v3 import app_preview
app_preview.main()
"""
    app = tmp_path_factory.mktemp("uv3_static_slot") / "app_static_slot.py"
    app.write_text(app_src, encoding="utf-8")
    api = _ui_v2_chromium.import_sync_api()
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


_MEASURE = """() => {
  const main = document.querySelector('[data-testid="stMain"]');
  const top = document.querySelector('.st-key-uv3-top-nav');
  const cells = top && getComputedStyle(top).display !== 'none' ? [...top.querySelectorAll('a[data-testid="stPageLink-NavLink"], .uv3-tn-disabled')].map(e => {
      const r = e.getBoundingClientRect(); return {w: r.width, h: r.height, text: (e.innerText || '').replace(/\\s+/g, ' ').trim()}; }) : [];
  const h1 = document.querySelector('h1'); const banner = document.querySelector('[data-shell="demo-banner"]');
  const slots = [...document.querySelectorAll('[data-block="onebrain-slot"]')];
  const touch = [...document.querySelectorAll('main a, main button, [data-testid="stMain"] summary')].filter(e => e.offsetParent && !e.closest('[data-testid="stSidebar"]'))
      .map(e => { const r = e.getBoundingClientRect(); return {t: (e.innerText||'').trim().slice(0, 20), h: r.height}; });
  return {vw: document.documentElement.clientWidth, docScrollW: document.documentElement.scrollWidth, mainScrollW: main.scrollWidth, mainClientW: main.clientWidth,
          title: h1 && h1.innerText, bannerText: banner && banner.innerText, bannerBeforeTitle: !!(banner && h1 && (banner.compareDocumentPosition(h1) & Node.DOCUMENT_POSITION_FOLLOWING)),
          note: (document.querySelector('[data-shell="demo-note"]') || {}).innerText || null, footer: (document.querySelector('[data-shell="footer"]') || {}).innerText || null,
          slots: slots.map(s => ({state: s.dataset.state, text: s.innerText})), statusbar: document.querySelectorAll('.uv3-statusbar').length,
          cells, demoMarkers: [...document.querySelectorAll('[data-nav-demo]')].filter(e => e.offsetParent).map(e => e.innerText.trim()),
          soonOnAst: !!document.querySelector('[data-nav="ast"]'), touch, bodyText: document.body.innerText};
}"""


def _open(browser, base, width, path):
    ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    reqs = []
    page.on("request", lambda r: reqs.append(r.url))
    page.goto(base + path, wait_until="networkidle")
    return ctx, page, reqs


@pytest.mark.slow
@pytest.mark.parametrize("width", [390, 1280])
def test_market_page_has_exactly_one_disabled_onebrain_slot_and_stays_operable(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page, _ = _open(browser, base, width, "/")
    try:
        page.wait_for_selector('[data-block="onebrain-slot"]', timeout=60000)
        m = page.evaluate(_MEASURE)
        page.locator('[data-testid="stRadio"] label').nth(1).click()   # 頁面控制項在 AI 未啟用下照常可操作
        page.wait_for_timeout(500)
        after = page.evaluate(_MEASURE)
    finally:
        ctx.close()
    assert len(m["slots"]) == 1 and m["slots"][0]["state"] == "disabled" and "未啟用" in m["slots"][0]["text"], m["slots"]
    assert len(after["slots"]) == 1 and after["docScrollW"] <= after["vw"]
    assert m["demoMarkers"] in (["示範頁", "示範頁"], []), m["demoMarkers"]
