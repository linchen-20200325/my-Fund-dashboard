# -*- coding: utf-8 -*-
"""D-F3 接線的**真瀏覽器**驗證（slow；真 `st.page_link` 換頁，不是模擬離開）：換頁返回保留、重新整理回預設。

誠實限制（NOT VERIFIED）：Cloud／WebView／真機（G7）；換頁當下立刻重新整理；🔍 的下拉式欄位／運算子選單（只驗文字輸入與新增列、市場頁單選）。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1] / "tests" / "ui_v2"))
pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
import _ui_v2_chromium  # noqa: E402
import test_ui_v3_top_nav_browser as nav  # noqa: E402


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_keep") / "app.py"
    app.write_text(nav._APP, encoding="utf-8")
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


def _checked_period(page) -> str:
    return page.evaluate("""()=>{const r=[...document.querySelectorAll('[data-testid="stRadio"]')].find(x=>x.innerText.includes('3M')&&x.innerText.includes('1Y'));
      if(!r) return null; const c=r.querySelector('label[data-selected="true"]'); return c?c.innerText.trim():null}""")


def test_market_period_survives_a_real_page_change_and_resets_on_refresh(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/")
        assert _checked_period(page) == "1Y"                                   # 預設
        page.locator('[data-testid="stRadio"] label:has-text("3M")').first.click()
        page.wait_for_timeout(1200)
        assert _checked_period(page) == "3M"
        page.click('a:has-text("資料與設定")'); page.wait_for_timeout(2500)       # 真換頁（page_link 清 widget key）
        page.click('a:has-text("市場")'); page.wait_for_timeout(2500)
        assert _checked_period(page) == "3M"                                   # 返回保留
        page.reload(wait_until="networkidle"); page.wait_for_timeout(2000)
        assert _checked_period(page) == "1Y"                                   # 重新整理回預設（D-F4）
    finally:
        ctx.close()


def test_exp_condition_row_and_text_survive_a_real_page_change_and_refresh_resets(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/exp")
        page.get_by_role("button", name="新增條件").click(); page.wait_for_timeout(1200)
        val = page.locator('[data-testid="stTextInput"] input[aria-label*="值"]').last
        assert val.count() == 1
        val.fill("ZQXJ-77"); val.press("Enter"); page.wait_for_timeout(1500)
        rows_before = page.locator('[data-testid="stTextInput"] input[aria-label*="值"]').count()
        page.click('a:has-text("資料與設定")'); page.wait_for_timeout(2500)
        page.click('a:has-text("標的")'); page.wait_for_timeout(2500)
        back = page.locator('[data-testid="stTextInput"] input[aria-label*="值"]')
        assert back.count() == rows_before == 1                                # 條件列還在
        assert back.last.input_value() == "ZQXJ-77"                            # 值還在
        assert "ZQXJ-77" not in page.url                                       # 不入網址
        page.reload(wait_until="networkidle"); page.wait_for_timeout(2000)
        assert page.locator('[data-testid="stTextInput"] input[aria-label*="值"]').count() == 0   # 重新整理回預設
    finally:
        ctx.close()
