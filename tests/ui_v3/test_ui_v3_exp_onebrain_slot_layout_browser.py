# -*- coding: utf-8 -*-
"""🔍 標的頁 OneBrain 頁底槽的版面量測（GPT 核准線框 c7579910103；G-10：320px＋雙主題補測，GPT 已說不需再批）。

只加測試，不動產品色值與版面。以真 Chromium 量 320／390／1280：整頁與主內容區無橫向溢出、頁底槽為全寬頂層區塊（不在 stColumn 內）、
槽位於「依條件篩選」之後。淺色與暗色（`?theme=dark`，先斷言 stApp 背景＝核准深色，避免參數沒生效的假綠）各做一次。
更正（先前稽核誤報「ui_v3 無 320px 證據」）：🌍 頁已有 320px 量測、暗色渲染掃描含 320；本檔補的是 🔍 標的頁。
負控：強制槽 min-width:600px、縮窄槽 max-width:50% 必須轉紅，還原必須綠；判定函式另有記憶體內負控。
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
import ui_v3_fixtures.exp_lookup_fake as fake
from ui_v3.adapters.exp_nav import load_exp_nav
from ui_v3.adapters.fund_lookup import lookup_fund
from ui_v3.pages import exp_lookup as page
from ui_v3 import app_preview


def _exp_with_result():
    page.render_css()
    page.render_page_header_unwired()
    page.render_form()
    page.render_card(lookup_fund(fake.make_loader(), 'FAKE-ZZC3A'), nav=load_exp_nav(fake.make_nav_loader(), 'FAKE-ZZC3A'))


app_preview._render_exp = _exp_with_result
app_preview.main()
"""

_MEASURE_JS = r"""
() => {
  const q = s => document.querySelector(s);
  const rc = e => { if (!e) return null; const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width}; };
  const slot = q('[data-block="onebrain-slot"]');
  const app = q('[data-testid="stApp"]');
  const blk = q('[data-testid="stMainBlockContainer"]'), cs = blk && getComputedStyle(blk), main = q('[data-testid="stMain"]');
  const tops = [...document.querySelectorAll('[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > *, [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div')];
  const browse = q('[data-testid="stSelectbox"], [data-testid="stMultiSelect"], [data-testid="stExpander"], [data-block^="browse"], [data-block*="browse"]');
  return {bg: app && getComputedStyle(app).backgroundColor, vw: window.innerWidth, docSW: document.documentElement.scrollWidth,
          mainSW: main && main.scrollWidth, mainCW: main && main.clientWidth, slot: rc(slot), browse: rc(browse),
          slotInCol: !!(slot && slot.closest('[data-testid="stColumn"]')),
          content: blk && {w: blk.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)}};
}
"""

_TOL = 2.0
_DARK_RGB = "rgb(15, 22, 38)"


def overflow_violations(m):
    bad = []
    if m["docSW"] > m["vw"]:
        bad.append(("整頁橫向溢出", m["docSW"], m["vw"]))
    if m["mainSW"] is None or m["mainSW"] > m["mainCW"] + 1:
        bad.append(("主內容區橫向溢出", m["mainSW"], m["mainCW"]))
    s = m["slot"]
    if s is None:
        bad.append(("量不到頁底槽",))
    elif s["l"] < -_TOL or s["r"] > m["vw"] + _TOL:
        bad.append(("頁底槽超出視窗", s["l"], s["r"], m["vw"]))
    return bad


def full_width_violations(m):
    s = m["slot"]
    if s is None:
        return [("量不到頁底槽",)]
    bad = []
    if m["slotInCol"]:
        bad.append(("頁底槽在欄內（不是全寬頂層區塊）",))
    if abs(s["w"] - m["content"]["w"]) > _TOL:
        bad.append(("槽寬不等於內容區全寬", s["w"], m["content"]["w"]))
    return bad


def below_browse_violations(m):
    """槽必須在「依條件篩選」控件之下（頁底）。"""
    s, b = m["slot"], m["browse"]
    if s is None or b is None:
        return [("量不到槽或篩選區", s is None, b is None)]
    return [("槽不在篩選區之下", s["t"], b["b"])] if s["t"] < b["b"] - _TOL else []


def dark_applied_violations(m):
    return [] if m.get("bg") == _DARK_RGB else [("暗色沒有套用", m.get("bg"))]


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_exp_slot") / "app_exp_slot.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _measure(base_and_browser, width, *, css=None, theme=None):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width <= 768 else 800}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    try:
        # 🔍 頁是 app_preview 的第三頁（url_path=exp）；先進入該頁再等槽出現。
        page.goto(f"{base}/exp" + (f"?theme={theme}" if theme else ""), wait_until="networkidle")
        page.wait_for_selector('[data-block="onebrain-slot"]', state="attached", timeout=60000)
        page.wait_for_timeout(1200)
        if css:
            page.add_style_tag(content=css)
            page.wait_for_timeout(400)
        return page.evaluate(_MEASURE_JS)
    finally:
        ctx.close()


@pytest.mark.parametrize("theme", [None, "dark"], ids=["light", "dark"])
@pytest.mark.parametrize("width", [320, 390, 1280])
def test_exp_page_no_overflow_full_width_slot_below_browse(base_and_browser, width, theme):
    m = _measure(base_and_browser, width, theme=theme)
    assert m["vw"] == width
    if theme == "dark":
        assert dark_applied_violations(m) == [], m
    assert overflow_violations(m) == [], m
    assert full_width_violations(m) == [], m
    assert below_browse_violations(m) == [], m


def test_dark_precondition_is_not_vacuous(base_and_browser):
    assert dark_applied_violations(_measure(base_and_browser, 1280)), "不帶 theme 參數卻通過暗色前提＝暗色斷言是空的"


@pytest.mark.parametrize("theme", [None, "dark"], ids=["light", "dark"])
def test_mutation_wide_slot_turns_320_overflow_red(base_and_browser, theme):
    assert overflow_violations(_measure(base_and_browser, 320, theme=theme)) == []
    bad = overflow_violations(_measure(base_and_browser, 320, theme=theme, css='[data-block="onebrain-slot"]{min-width:600px !important}'))
    assert bad, "強制 min-width:600px 後橫捲量測沒有轉紅"
    assert overflow_violations(_measure(base_and_browser, 320, theme=theme)) == []


# Streamlit 對 markdown 內容有自己的 max-width 規則；用高特異性選擇器＋width 才能真的縮窄（先前只用 class＋max-width 沒生效，被本測試的前置斷言抓到）
_NARROW_CSS = '[data-testid="stMain"] [data-testid="stMarkdownContainer"] div[data-block="onebrain-slot"][data-state]{width:50% !important;max-width:50% !important}'


@pytest.mark.parametrize("width", [320, 1280])
def test_mutation_narrow_slot_turns_full_width_red(base_and_browser, width):
    assert full_width_violations(_measure(base_and_browser, width)) == []
    assert full_width_violations(_measure(base_and_browser, width, css=_NARROW_CSS))


_OK = {"vw": 320, "docSW": 320, "mainSW": 320, "mainCW": 320, "slotInCol": False, "content": {"w": 288},
       "slot": {"l": 16, "r": 304, "t": 1000, "b": 1100, "w": 288}, "browse": {"l": 16, "r": 304, "t": 600, "b": 900, "w": 288}}


def test_judge_negative_controls_offline():
    assert overflow_violations(_OK) == [] and full_width_violations(_OK) == [] and below_browse_violations(_OK) == []
    assert overflow_violations(dict(_OK, docSW=700)) and overflow_violations(dict(_OK, mainSW=700)) and overflow_violations(dict(_OK, slot=None))
    assert overflow_violations(dict(_OK, slot=dict(_OK["slot"], r=900, w=884)))
    assert full_width_violations(dict(_OK, slotInCol=True))
    assert full_width_violations(dict(_OK, slot=dict(_OK["slot"], w=150, r=166)))
    assert below_browse_violations(dict(_OK, slot=dict(_OK["slot"], t=300)))      # 槽在篩選區之上＝舊位置
    assert below_browse_violations(dict(_OK, browse=None))
    assert dark_applied_violations(dict(_OK, bg=_DARK_RGB)) == [] and dark_applied_violations(dict(_OK, bg="rgb(245, 247, 251)"))
