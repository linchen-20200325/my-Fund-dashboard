# -*- coding: utf-8 -*-
"""💼 持有頁骨架（v3.1 線框）的真瀏覽器版面量測：A50 級別欄＋第三層「完整判斷依據」展開後，320／390／1280 都不得橫向捲動；摘要觸控高度 ≥48px；預設收合。

資料是 `assets_page_support` 的 FAKE 輸入（不是持倉資料、不讀任何帳本）；真頁面目前沒有持倉列（來源未接線），所以用獨立最小 app 直接呼叫 renderer。
負控：把第三層內容撐寬的 CSS 注入必須轉紅。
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

_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_HERE)!r}); sys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})
import assets_page_support as sup
from ui_v3.adapters.assets_page import build_assets_page
from ui_v3.pages import assets
hs = [sup.fake_holding(i + 1, ccy="USD") for i in range(3)]
hs[0]["policy_tier"] = "core"; hs[1]["policy_tier"] = "satellite"
assets.render(build_assets_page(sup.fake_result(evidence=sup.fake_evidence(holdings=hs))))
"""

_MEASURE = r"""() => {
  const main = document.querySelector('[data-testid="stMain"]');
  const d = [...document.querySelectorAll('details')];
  const sums = d.map(e => e.querySelector('summary').getBoundingClientRect().height);
  const closed = d.map(e => !e.open);
  d.forEach(e => { e.open = true; });
  return {vw: window.innerWidth, docSW: document.documentElement.scrollWidth, mainSW: main.scrollWidth, mainCW: main.clientWidth,
          n: d.length, sums, closed, tiers: document.querySelectorAll('[data-field="policy_tier"]').length,
          judgement: !!document.querySelector('[data-block="judgement"]')};
}"""


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_ast_tier") / "app_ast_tier.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _measure(base_and_browser, width, css=None):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    try:
        page.goto(base, wait_until="networkidle")
        page.wait_for_selector('[data-block="judgement"]', state="attached", timeout=60000)
        page.wait_for_timeout(500)
        m = page.evaluate(_MEASURE)
        if css:
            page.add_style_tag(content=css)
            page.wait_for_timeout(300)
            m.update(docSW=page.evaluate("document.documentElement.scrollWidth"),
                     mainSW=page.evaluate("document.querySelector('[data-testid=stMain]').scrollWidth"))
        else:
            page.wait_for_timeout(200)
            m.update(docSW=page.evaluate("document.documentElement.scrollWidth"),
                     mainSW=page.evaluate("document.querySelector('[data-testid=stMain]').scrollWidth"))
        return m
    finally:
        ctx.close()


@pytest.mark.parametrize("width", [320, 390, 1280])
def test_tier_column_and_judgement_layer_collapsed_by_default_no_horizontal_scroll_and_48px_summaries(base_and_browser, width):
    m = _measure(base_and_browser, width)
    assert m["judgement"] and m["n"] == 3 and all(m["closed"]), m                       # A50／第三層／A60 皆預設收合
    assert all(h >= 48 for h in m["sums"]), m["sums"]
    assert m["tiers"] == 3, m                                                           # 每持倉一個級別格（核心／衛星／未定）
    assert m["docSW"] <= m["vw"] and m["mainSW"] <= m["mainCW"] + 1, m                  # 展開後無橫向溢出


def test_overflow_negative_control_turns_red_at_320(base_and_browser):
    m = _measure(base_and_browser, 320, css=".uv3-j-body{overflow:visible !important;max-height:none !important}.uv3-j-field{white-space:nowrap !important;min-width:900px !important}")
    assert m["docSW"] > m["vw"] or m["mainSW"] > m["mainCW"] + 1, m
