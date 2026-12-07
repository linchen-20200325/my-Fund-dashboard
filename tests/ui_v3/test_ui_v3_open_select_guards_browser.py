# -*- coding: utf-8 -*-
"""真瀏覽器守衛（slow）：開啟的下拉選單、鍵盤焦點環、🎯 下拉欄位換頁返回保留。

補 #1421 / #1428 的 NOT VERIFIED 缺口。Streamlit 1.59 的 selectbox 沒有 `data-baseweb`：
控制項是 `role="group"`、開啟清單是 `*VirtualDropdown`（`role="option"`）；多選仍是 `data-baseweb="select"`。
誠實限制（NOT VERIFIED）：Cloud／WebView／真機（G7）；開啟的多選下拉（預設全選，無可列選項，本檔先取消一項再驗）；換頁當下重新整理。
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

from ui_v3.design import tokens  # noqa: E402

WIDTHS = (320, 390, 769, 1280)


def _lum(rgb):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _rgb(css: str):
    import re
    n = [float(x) for x in re.findall(r"[\d.]+", css)[:3]]
    return tuple(n)


def _hex(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def test_contrast_helper_rejects_known_bad_pair():  # 負向對照：守衛真的會紅燈
    assert contrast((246, 248, 250), (230, 237, 243)) < 4.5       # 淺底配深色模式文字＝舊缺陷
    assert contrast((23, 32, 54), (230, 237, 243)) >= 4.5


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_sel") / "app.py"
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


_OPT_JS = """()=>[...document.querySelectorAll('[role=option]')].map(e=>{
  const c=getComputedStyle(e);let p=e,bg='rgba(0, 0, 0, 0)';
  while(p){const b=getComputedStyle(p).backgroundColor;if(b!=='rgba(0, 0, 0, 0)'){bg=b;break}p=p.parentElement}
  return [e.innerText.trim(),c.color,bg]})"""


def _assert_options_readable(opts, theme):
    assert opts, "開啟後沒有任何 role=option（選單沒開或 DOM 變了）"
    surface = _hex(tokens.value_for("color.surface", "dark")) if theme == "dark" else None
    for text, fg, bg in opts:
        assert text
        ratio = contrast(_rgb(fg), _rgb(bg))
        assert ratio >= 4.5, f"{theme} 選項 {text!r} 對比 {ratio:.2f} < 4.5（{fg} on {bg}）"
        if theme == "dark":
            assert tuple(round(x) for x in _rgb(bg)) != (246, 248, 250), "深色模式下拉仍是淺底"
            assert contrast(_rgb(bg), surface) < 1.5, f"深色下拉底色 {bg} 偏離已核表面色"


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("width", WIDTHS)
def test_open_selectbox_dropdown_is_readable(base_and_browser, theme, width):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/exp" + ("?theme=dark" if theme == "dark" else ""))
        page.get_by_role("button", name="新增條件").click(); page.wait_for_timeout(1000)
        page.locator('[data-testid="stSelectbox"]').first.click(); page.wait_for_timeout(700)
        _assert_options_readable(page.evaluate(_OPT_JS), theme)
        # 控制項本身（未展開狀態的底色）也要跟著主題
        ctrl = page.evaluate("""()=>{const g=document.querySelector('[data-testid=stSelectbox] [role=group]');
          const c=getComputedStyle(g);return [c.backgroundColor,c.color]}""")
        if theme == "dark":
            assert contrast(_rgb(ctrl[0]), _rgb(ctrl[1])) >= 4.5, f"深色控制項 {ctrl}"
            assert tuple(round(x) for x in _rgb(ctrl[0])) != (246, 248, 250)
    finally:
        ctx.close()


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_open_multiselect_dropdown_is_readable(base_and_browser, theme):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/exp" + ("?theme=dark" if theme == "dark" else ""))
        ms = page.locator('[data-testid="stMultiSelect"]').first
        ms.locator('[role="button"][aria-label*="close by backspace"]').first.click()   # 取消一項，清單才有可列選項
        page.wait_for_timeout(1500)
        ms.locator("input").first.click(); page.wait_for_timeout(900)
        if not page.locator('[role="option"]').count():          # 單點未生效時改用清除全部（誠實：兩種路徑都試）
            page.keyboard.press("Escape")
            ms.locator('[aria-label*="Clear all"], [data-testid="stMultiSelectClearAll"], svg[title*="lear"]').first.click()
            page.wait_for_timeout(1500)
            ms.locator("input").first.click(); page.wait_for_timeout(900)
        _assert_options_readable(page.evaluate(_OPT_JS), theme)
    finally:
        ctx.close()


_FOCUS_JS = """()=>{const e=document.activeElement;const g=e.closest('[role=group]');const t=g||e;const c=getComputedStyle(t);
  const o=getComputedStyle(e);let p=t,bg='rgba(0, 0, 0, 0)';
  while(p){const b=getComputedStyle(p).backgroundColor;if(b!=='rgba(0, 0, 0, 0)'&&!(b.startsWith('rgba')&&!b.endsWith(', 1)'))){bg=b;break}p=p.parentElement}
  const other=[...document.querySelectorAll('[data-testid=stSelectbox] [role=group]')].find(x=>x!==g);
  return {tag:e.tagName,combo:e.getAttribute('role')==='combobox',outStyle:o.outlineStyle,outW:parseFloat(o.outlineWidth),outC:o.outlineColor,
          border:c.borderColor,shadow:c.boxShadow,bg,otherBorder:other?getComputedStyle(other).borderColor:null}}"""


def _focus_indicator(f):
    """回傳 (indicator_rgb, 說明)；沒有可見指示則 (None, ...)。"""
    if f["outStyle"] != "none" and f["outW"] >= 2:
        return _rgb(f["outC"]), "outline"
    if f["combo"] and f["otherBorder"] and f["border"] != f["otherBorder"]:
        return _rgb(f["border"]), "group-border"
    return None, "none"


def test_focus_indicator_helper_negative_control():
    assert _focus_indicator({"outStyle": "none", "outW": 3, "outC": "rgb(1,1,1)", "combo": True,
                             "border": "rgb(1,2,3)", "otherBorder": "rgb(1,2,3)"})[0] is None   # 焦點環被洗掉會被抓到
    assert _focus_indicator({"outStyle": "solid", "outW": 2, "outC": "rgb(95,211,208)", "combo": False,
                             "border": "", "otherBorder": None})[0] == (95.0, 211.0, 208.0)


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize("width", (390, 1280))
def test_keyboard_focus_ring_is_visible_on_controls(base_and_browser, theme, width):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/exp" + ("?theme=dark" if theme == "dark" else ""))
        page.get_by_role("button", name="新增條件").click(); page.wait_for_timeout(1000)
        seen = set()
        for _ in range(8):                                   # 欄位 / 比較方向 / 數值 / 按鈕…
            page.keyboard.press("Tab"); page.wait_for_timeout(200)
            f = page.evaluate(_FOCUS_JS)
            kind = "combo" if f["combo"] else f["tag"]
            if kind in seen or f["tag"] == "SPAN":
                continue
            ind, how = _focus_indicator(f)
            assert ind is not None, f"{theme}/{width} {kind} 鍵盤焦點沒有可見指示：{f}"
            ratio = contrast(ind, _rgb(f["bg"]))
            assert ratio >= 3.0, f"{theme}/{width} {kind} 焦點環（{how}）對比 {ratio:.2f} < 3：{f}"
            seen.add(kind)
        assert {"combo", "INPUT", "BUTTON"} <= seen, f"沒涵蓋到 selectbox／文字輸入／按鈕：{seen}"
    finally:
        ctx.close()


def _group_text(page, label):
    """selectbox 的目前值在 input.value（未選時為空字串，placeholder 不算值）。"""
    return page.evaluate("""(l)=>{const i=document.querySelector(`input[aria-label="${l}"]`);return i?i.value:null}""", label)


def _pick(page, label, index):
    page.locator(f'input[aria-label="{label}"]').first.click(); page.wait_for_timeout(600)
    page.locator('[role="option"]').nth(index).click(); page.wait_for_timeout(1200)


def test_exp_dropdown_field_and_operator_survive_a_real_page_change_and_refresh_resets(base_and_browser):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="zh-TW")
    try:
        page = _open(ctx, base + "/exp")
        page.get_by_role("button", name="新增條件").click(); page.wait_for_timeout(1200)
        default_field, default_op = _group_text(page, "欄位"), _group_text(page, "比較方向")
        _pick(page, "欄位", 1)
        _pick(page, "比較方向", 1)
        chosen_field, chosen_op = _group_text(page, "欄位"), _group_text(page, "比較方向")
        assert chosen_field and chosen_field != default_field
        assert chosen_op and chosen_op != default_op
        page.click('a:has-text("資料與設定")'); page.wait_for_timeout(2500)   # 真 page_link 換頁（清 widget key）
        page.click('a:has-text("標的")'); page.wait_for_timeout(2500)
        assert _group_text(page, "欄位") == chosen_field                       # 返回保留
        assert _group_text(page, "比較方向") == chosen_op
        page.reload(wait_until="networkidle"); page.wait_for_selector("h1", timeout=60000); page.wait_for_timeout(2000)
        assert page.locator('input[aria-label="欄位"]').count() == 0           # 重新整理回預設（無條件列，D-F3）
    finally:
        ctx.close()
