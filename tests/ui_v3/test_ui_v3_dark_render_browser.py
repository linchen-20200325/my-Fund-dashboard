# -*- coding: utf-8 -*-
"""暗色真渲染守衛（slow；真 Chromium）：客戶核准 #1296 c7477770308 D2／D4／D5。

- 全頁掃描：已掛載 4 頁（市場／探索／資產／設定）× 320／390／769／1280；每個可見文字節點的有效前景（含半透明合成、祖先 opacity）對有效背景 ≥4.5；
  另在頁首主選單（原生彈出層）開啟與 expander 展開狀態各量一次（不能只量初始狀態）。
- D4：外觀區塊是原生 radio（兩個選項）、每個選項觸控高度 ≥48px、選取不只靠顏色（粗體＋文字句「目前為…」）。
- 負控：把頁面背景強行改成亮色讓暗色文字落在亮底，掃描函式必須報出違規。
未驗（NOT VERIFIED）：開啟中的 selectbox 下拉（測試 app 無資料驅動的 selectbox）、焦點環逐件、Cloud／真機（G7）。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1] / "tests" / "ui_v2"))
pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")
import _ui_v2_chromium  # noqa: E402
import test_ui_v3_top_nav_browser as nav  # noqa: E402

_PAGES = ("", "exp", "ast", "set")   # 目前已掛載的四頁（「我的」未掛載，不建空殼）
_WIDTHS = (320, 390, 769, 1280)

_JS = r"""() => { const res=[]; const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 while(w.nextNode()){const t=w.currentNode.textContent.trim(); if(!t) continue; const e=w.currentNode.parentElement; if(['SCRIPT','STYLE','NOSCRIPT'].includes(e.tagName)) continue;
  const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); if(r.width===0||r.height===0||cs.visibility==='hidden') continue;
  let hidden=false,op=1,layers=[],n=e,done=false; while(n&&n!==document.documentElement){const c=getComputedStyle(n); if(c.display==='none'){hidden=true;break;} op*=parseFloat(c.opacity); if(!done&&c.backgroundColor!=='rgba(0, 0, 0, 0)'&&c.backgroundColor!=='transparent'){layers.push(c.backgroundColor); const a=(c.backgroundColor.match(/[\d.]+/g)||[]); if(a.length<4||parseFloat(a[3])>=0.999) done=true;} n=n.parentElement;}
  if(hidden) continue; if(!done) layers.push(getComputedStyle(document.body).backgroundColor); let bg=layers[layers.length-1]; for(let i=layers.length-2;i>=0;i--){bg='@'+layers[i]+'|'+bg;}
  res.push({t:t.slice(0,28),color:cs.color,bg,op,tag:e.tagName});}
 return res; }"""


def _comp(b: str) -> str:
    if not b.startswith("@"):
        return b
    top, rest = b[1:].split("|", 1)
    return nav._blend(top, _comp(rest), 1.0)


def low_contrast(rows):
    out = []
    for r in rows:
        bg = _comp(r["bg"])
        ratio = nav._ratio(nav._blend(r["color"], bg, r["op"]), bg)
        if ratio < 4.5:
            out.append((round(ratio, 2), r["t"], r["tag"]))
    return out


def test_scan_function_negative_control_reports_light_background_under_dark_text():
    rows = [{"t": "假的暗色字落在亮底", "color": "rgb(230, 237, 243)", "bg": "rgb(246, 248, 250)", "op": 1, "tag": "P"},
            {"t": "正常暗色字", "color": "rgb(230, 237, 243)", "bg": "rgb(23, 32, 54)", "op": 1, "tag": "P"}]
    assert [x[1] for x in low_contrast(rows)] == ["假的暗色字落在亮底"]


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_dark") / "app.py"
    app.write_text(nav._APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _open(browser, base, pg, width):
    ctx = browser.new_context(viewport={"width": width, "height": 900}, locale="zh-TW")
    page = ctx.new_page()
    page.goto(f"{base}/{pg}?theme=dark", wait_until="networkidle")
    page.wait_for_selector(".uv3-statusbar, h1", timeout=60000)
    page.wait_for_timeout(1500)
    return ctx, page


@pytest.mark.parametrize("width", _WIDTHS)
@pytest.mark.parametrize("pg", _PAGES)
def test_dark_every_page_text_contrast_initial_menu_and_expander(base_and_browser, pg, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, pg, width)
    try:
        assert page.evaluate("()=>getComputedStyle(document.querySelector('[data-testid=stApp]')).backgroundColor") == "rgb(15, 22, 38)"
        assert low_contrast(page.evaluate(_JS)) == []
        menu = page.locator('[data-testid="stMainMenu"] button').first
        if menu.count():
            menu.click(); page.wait_for_timeout(500)
            assert low_contrast(page.evaluate(_JS)) == []
            page.keyboard.press("Escape")
        exp = page.locator('[data-testid="stExpander"] summary').first
        if exp.count():
            exp.click(); page.wait_for_timeout(500)
            assert low_contrast(page.evaluate(_JS)) == []
    finally:
        ctx.close()


@pytest.mark.parametrize("width", _WIDTHS)
def test_d4_appearance_radio_native_touch_48_and_selection_not_colour_only(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, "set", width)
    try:
        radios = page.locator('[data-testid="stRadio"]').first
        assert radios.count() == 1
        opts = radios.locator('label[data-testid="stRadioOption"]')
        assert opts.count() == 2                                               # 明亮預設／暗色（原生 radio 兩個選項）
        assert radios.locator('input[type="radio"]').count() == 2
        for i in range(2):
            box = opts.nth(i).bounding_box()
            assert box and box["height"] >= 48 - 0.5, box                       # 觸控高度
        sel = radios.locator('label[data-selected="true"]')
        assert sel.count() == 1
        weight = int(sel.evaluate("e=>getComputedStyle(e).fontWeight"))
        assert weight >= 600                                                    # 選取＝粗體，不只靠顏色
        assert re.search("暗色", page.locator('[data-appearance="now"]').inner_text())   # 文字句也寫出目前模式
    finally:
        ctx.close()
