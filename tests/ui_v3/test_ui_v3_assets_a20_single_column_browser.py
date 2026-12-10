# -*- coding: utf-8 -*-
"""💼 持有頁四項摘要（A20）手機單欄、桌機四欄的版面量測（r06 §2「手機單欄」；82 §1.1／§11.4 GPT F4／F6）。

以真 Chromium 量 320／390（單欄、無橫向溢出）與 1280（四欄）。負控：把手機改回 2 欄的 CSS 必須轉紅，還原必須綠。
只量版面；不改任何字樣、Missing 占位或數值。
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
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})
from ui_v3 import app_preview
app_preview.main()
"""

_MEASURE_JS = r"""
() => {
  const g = document.querySelector('.uv3-a20');
  const cells = g ? [...g.children] : [];
  const cols = g ? getComputedStyle(g).gridTemplateColumns.split(' ').filter(Boolean).length : null;
  const tops = new Set(cells.map(c => Math.round(c.getBoundingClientRect().top)));
  const main = document.querySelector('[data-testid="stMain"]');
  return {vw: window.innerWidth, docSW: document.documentElement.scrollWidth, cols, nCells: cells.length,
          rows: tops.size, mainSW: main && main.scrollWidth, mainCW: main && main.clientWidth};
}
"""


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_ast_a20") / "app_ast_a20.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _measure(base_and_browser, width, *, css=None):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width <= 768 else 800}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    try:
        page.goto(f"{base}/ast", wait_until="networkidle")
        page.wait_for_selector(".uv3-a20", state="attached", timeout=60000)
        page.wait_for_timeout(800)
        if css:
            page.add_style_tag(content=css)
            page.wait_for_timeout(300)
        return page.evaluate(_MEASURE_JS)
    finally:
        ctx.close()


def a20_violations(m, width):
    bad = []
    if m["nCells"] != 4:
        bad.append(("四項摘要不是 4 格", m["nCells"]))
    want = 1 if width <= 768 else 4
    if m["cols"] != want:
        bad.append(("欄數不符", m["cols"], want))
    if m["docSW"] > m["vw"] or (m["mainSW"] is not None and m["mainSW"] > m["mainCW"] + 1):
        bad.append(("橫向溢出", m["docSW"], m["vw"]))
    return bad


@pytest.mark.parametrize("width", [320, 390, 1280])
def test_a20_single_column_on_mobile_four_on_desktop(base_and_browser, width):
    m = _measure(base_and_browser, width)
    assert m["vw"] == width
    assert a20_violations(m, width) == [], m
    if width <= 768:
        assert m["rows"] == 4, m                 # 單欄：四格各佔一列


def test_negative_control_two_columns_on_mobile_is_flagged(base_and_browser):
    m = _measure(base_and_browser, 390, css=".uv3-a20{grid-template-columns:repeat(2,minmax(0,1fr)) !important}")
    assert a20_violations(m, 390), "手機改回 2 欄卻沒被報出＝守衛是空的"


def test_pure_violation_function_flags_bad_inputs():
    good = {"vw": 390, "docSW": 390, "cols": 1, "nCells": 4, "rows": 4, "mainSW": 390, "mainCW": 390}
    assert a20_violations(good, 390) == []
    assert a20_violations({**good, "cols": 2}, 390)
    assert a20_violations({**good, "nCells": 3}, 390)
    assert a20_violations({**good, "docSW": 500}, 390)
    assert a20_violations({**good, "cols": 1}, 1280)
