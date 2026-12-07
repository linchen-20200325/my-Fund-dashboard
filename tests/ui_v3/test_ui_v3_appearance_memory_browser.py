# -*- coding: utf-8 -*-
"""D3 暗色切片：外觀偏好記憶的**真瀏覽器**四情境（客戶核准 #1296 c7477770308；G c7477543523 第 8 條；阻擋式驗收）。

四情境（每一格都真的在 Chromium 量測，不是推論）：
1. **刷新**：設定頁切到暗色 → 網址出現 `theme=dark` → 同網址重新整理仍是暗色；
2. **換頁**：`st.page_link` 預設清空網址參數；暗色下點導覽到另一頁，頁面仍是暗色（S1 session_state），網址被重新鏡像回 `theme=dark`，換頁後等渲染完再刷新仍是暗色；
3. **新分頁**：沒有參數的新分頁（同瀏覽器、同站）是明亮；帶 `?theme=dark` 的連結是暗色（分享連結會帶外觀偏好）；
4. **OAuth 清參數**：非法／重複／大小寫不符／超長的 theme 值一律明亮、不報錯；OAuth 參數（code／state）本機制不讀、不新增、不複製（AppTest 版見 `test_ui_v3_appearance_memory_apptest.py`）。

誠實限制（NOT VERIFIED，不寫成已驗證）：換頁**當下立刻**重新整理（渲染完成、網址被重新寫回之前）可能回到明亮——本檔只驗「渲染完成後」；
Cloud／WebView／真機（G7）未驗。顏色只是輔助：目前模式另有文字句子「目前為…」與選取 pill 的粗體。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_ROOT / "tests" / "ui_v2"))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _ui_v2_chromium  # noqa: E402

from ui_v3.design import tokens  # noqa: E402

_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_HERE)!r})
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
adapter.load = lambda sources: (ms.view(), ms.table())
from ui_v3 import app_preview
app_preview.main()
"""

_BG = "() => getComputedStyle(document.querySelector('[data-testid=stApp]')).backgroundColor"
_DARK_RGB = "rgb(15, 22, 38)"       # #0f1626（核准 page.bg 深色）
_LIGHT_RGB = "rgb(245, 247, 251)"   # #f5f7fb


def _hex_to_rgb(h: str) -> str:
    return "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_appearance") / "app.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _open(ctx, url):
    page = ctx.new_page()
    page.goto(url, wait_until="networkidle")
    page.wait_for_selector("h1", timeout=60000)
    page.wait_for_timeout(1500)
    return page


def _settle(page, ms=2000):
    page.wait_for_timeout(ms)


def _bg(page):
    return page.evaluate(_BG)


def _theme_param(page):
    from urllib.parse import parse_qs, urlparse
    return parse_qs(urlparse(page.url).query)


def test_constants_match_approved_dark_page_bg():
    assert _hex_to_rgb(tokens.PALETTE_DARK["color.page.bg"]) == _DARK_RGB and _hex_to_rgb(tokens.PALETTE["color.page.bg"]) == _LIGHT_RGB


def test_switch_refresh_navigate_and_new_tab_scenarios(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/set")
        assert _bg(page) == _LIGHT_RGB and _theme_param(page) == {}                  # 預設明亮、網址乾淨
        # 切到暗色（原生單選；點選項文字）
        page.get_by_text("暗色", exact=False).first.click()
        _settle(page)
        assert _bg(page) == _DARK_RGB and _theme_param(page) == {"theme": ["dark"]}   # 即刻暗色、網址鏡像
        # 情境 1：同網址刷新
        page.reload(wait_until="networkidle"); _settle(page)
        assert _bg(page) == _DARK_RGB and _theme_param(page) == {"theme": ["dark"]}
        # 情境 2：換頁（page_link 預設清參數）→ 仍暗色，網址被重新鏡像；等渲染完成後再刷新仍暗色
        page.click('a:has-text("市場")'); _settle(page)
        assert _bg(page) == _DARK_RGB and _theme_param(page) == {"theme": ["dark"]}
        page.reload(wait_until="networkidle"); _settle(page)
        assert _bg(page) == _DARK_RGB
        page.click('a:has-text("資料與設定")'); _settle(page)
        assert _bg(page) == _DARK_RGB and _theme_param(page) == {"theme": ["dark"]}
        # 情境 3：新分頁
        fresh = _open(ctx, base + "/set")                                            # 沒有參數 → 明亮（不能宣稱所有新分頁都記得）
        assert _bg(fresh) == _LIGHT_RGB and _theme_param(fresh) == {}
        shared = _open(ctx, base + "/set?theme=dark")                                # 帶參數的連結 → 暗色
        assert _bg(shared) == _DARK_RGB
        # 切回明亮：網址的 theme 被刪除
        page.get_by_text("明亮", exact=False).first.click(); _settle(page)
        assert _bg(page) == _LIGHT_RGB and _theme_param(page) == {}
    finally:
        ctx.close()


@pytest.mark.parametrize("raw", ["DARK", "darkk", "dark;color:red", "x" * 3000])
def test_illegal_theme_values_render_light_without_error_in_real_browser(base_and_browser, raw):
    """情境 4（一部分）：非法值 fail closed＝明亮、不報錯；網址上的原始值被清掉、不出現在頁面文字。"""
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/set?theme=" + raw)
        assert _bg(page) == _LIGHT_RGB
        assert page.locator("[data-testid=stException]").count() == 0
        assert raw not in page.inner_text("body")
        assert "theme" not in _theme_param(page)
    finally:
        ctx.close()


def test_duplicate_theme_keys_render_light(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/set?theme=dark&theme=light")
        assert _bg(page) == _LIGHT_RGB
    finally:
        ctx.close()


def test_oauth_params_are_not_read_added_or_copied_by_the_appearance_mechanism(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/set?theme=dark&code=c0de&state=st4te")
        assert _bg(page) == _DARK_RGB
        q = _theme_param(page)
        assert q.get("theme") == ["dark"] and q.get("code") == ["c0de"] and q.get("state") == ["st4te"]   # 機制本身不刪、不改、不複製
        page.click('a:has-text("市場")'); _settle(page)                                                # 換頁（導覽預設清參數）：敏感參數不被保留
        q = _theme_param(page)
        assert "code" not in q and "state" not in q and q.get("theme") == ["dark"], q
    finally:
        ctx.close()
