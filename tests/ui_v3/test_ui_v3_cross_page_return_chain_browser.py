# -*- coding: utf-8 -*-
"""S0 §7／r06 §2「跨頁返回保留篩選」連鎖鎖（slow；真 `st.page_link`）：🌍 設期間 → 🔍 加條件並輸入 → ⚙️ → 🌍 → 🔍，
兩頁各自的值在連續多次換頁後都還在；整條路徑網址只允許 `theme`（G 7477543523 條件 3／4）、不含任何篩選值或私人資料；重新整理回預設。

既有 `test_ui_v3_filter_keep_wiring_browser.py` 只驗單頁來回；本檔補「兩頁交錯、經過第三頁」的連鎖與網址守衛（含負控）。
誠實限制（NOT VERIFIED）：Cloud／WebView／真機（G7）；捲動位置（非必達）。
"""
from __future__ import annotations

import pathlib
import sys
from urllib.parse import parse_qs, urlsplit

import pytest

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1] / "tests" / "ui_v2"))
pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
import _ui_v2_chromium  # noqa: E402
import test_ui_v3_top_nav_browser as nav  # noqa: E402

_ALLOWED_QUERY = {"theme"}
_MARK = "ZQXJ-77"


def url_violations(url: str, secrets=(_MARK, "3M")) -> list:
    """網址只允許 query 鍵 `theme`；任何篩選值／私人字串出現在網址任何位置都算違規（純函式，供負控）。"""
    parts = urlsplit(url)
    bad = [("query 鍵不在白名單", k) for k in parse_qs(parts.query) if k not in _ALLOWED_QUERY]
    bad += [("值出現在網址", s) for s in secrets if s in url]
    if parts.fragment:
        bad.append(("fragment 不應帶狀態", parts.fragment))
    return bad


def test_url_guard_negative_controls():
    assert url_violations("http://x/exp?theme=dark") == []
    assert url_violations("http://x/") == []
    assert url_violations("http://x/exp?period=3M")                       # 篩選鍵進網址 → 違規
    assert url_violations("http://x/exp?q=ZQXJ-77")
    assert url_violations("http://x/exp#ZQXJ-77")
    assert url_violations("http://x/mkt?theme=dark&token=abc")             # 非白名單鍵


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_chain") / "app.py"
    app.write_text(nav._APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _period(page):
    return page.evaluate("""()=>{const r=[...document.querySelectorAll('[data-testid="stRadio"]')].find(x=>x.innerText.includes('3M')&&x.innerText.includes('1Y'));
      if(!r) return null; const c=r.querySelector('label[data-selected="true"]'); return c?c.innerText.trim():null}""")


def _go(page, name):
    page.click(f'a:has-text("{name}")')
    page.wait_for_timeout(2500)


def test_two_pages_survive_a_three_page_chain_and_url_stays_clean(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = ctx.new_page()
        page.goto(base + "/", wait_until="networkidle")
        page.wait_for_selector("h1", timeout=60000)
        page.wait_for_timeout(1500)
        assert _period(page) == "1Y"
        page.locator('[data-testid="stRadio"] label:has-text("3M")').first.click()
        page.wait_for_timeout(1200)
        assert _period(page) == "3M"
        assert url_violations(page.url) == []

        _go(page, "標的")                                                   # 🌍 → 🔍
        page.get_by_role("button", name="新增條件").click()
        page.wait_for_timeout(1200)
        val = page.locator('[data-testid="stTextInput"] input[aria-label*="值"]').last
        val.fill(_MARK)
        val.press("Enter")
        page.wait_for_timeout(1500)
        assert url_violations(page.url) == []

        _go(page, "資料與設定")                                              # 🔍 → ⚙️（第三頁）
        assert url_violations(page.url) == []

        _go(page, "市場")                                                   # ⚙️ → 🌍：期間仍是 3M
        assert _period(page) == "3M"
        assert url_violations(page.url) == []

        _go(page, "標的")                                                   # 🌍 → 🔍：條件列與值仍在
        back = page.locator('[data-testid="stTextInput"] input[aria-label*="值"]')
        assert back.count() == 1 and back.last.input_value() == _MARK
        assert url_violations(page.url) == []

        page.reload(wait_until="networkidle")
        page.wait_for_timeout(2000)
        assert page.locator('[data-testid="stTextInput"] input[aria-label*="值"]').count() == 0   # 重新整理回預設
        _go(page, "市場")
        assert _period(page) == "1Y"
    finally:
        ctx.close()
