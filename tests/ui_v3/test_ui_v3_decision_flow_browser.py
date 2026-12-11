# -*- coding: utf-8 -*-
"""BL-0614 (10)A 頁尾決策流一行（本人 2026-12-11 核方向；字樣候選 Copy 待核）真瀏覽器鎖（slow）。

🌍／🎯／💼 頁尾各一行「決策流：市場 ▸ 標的 ▸ 持有 ▸ 我的」：目前頁 aria-current、其他已掛載頁＝真連結、「我的」灰且不可點（aria-disabled、不是連結）；
位置在頁底 OneBrain 靜態槽之上（槽仍是最後一個區塊）；觸控目標 ≥48px；320／390／1280 不橫捲；點連結真換頁。
誠實限制（NOT VERIFIED）：Cloud／WebView／真機（G7）。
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

PAGES = {"mkt": "/", "exp": "/exp", "ast": "/ast"}
STEPS = ("mkt", "exp", "ast", "my")

_MEASURE = r"""
() => {
  const flow = document.querySelector('.st-key-uv3-decision-flow');
  if (!flow) return null;
  const items = [...flow.querySelectorAll('[data-flow], a')];
  const steps = {};
  flow.querySelectorAll('[data-flow]').forEach(e => { if (e.dataset.flow !== 'title') steps[e.dataset.flow] = {
      current: e.getAttribute('aria-current') === 'page', disabled: e.getAttribute('aria-disabled') === 'true',
      isLink: !!e.closest('a'), h: e.getBoundingClientRect().height}; });
  flow.querySelectorAll('a').forEach(a => {
      const raw = (a.getAttribute('href') || '').replace(/^\.?\/+|\/+$/g, '');   // 預設頁（市場）的相對 href 是空字串
      const seg = raw === '' ? 'mkt' : raw;
      if (!(seg in steps)) steps[seg] = {current: false, disabled: false, isLink: true, h: a.getBoundingClientRect().height}; });
  const links = [...flow.querySelectorAll('a')].map(a => ({text: a.innerText.trim(), href: a.getAttribute('href'), h: a.getBoundingClientRect().height}));
  const slot = document.querySelector('[data-block="onebrain-slot"]');
  const fr = flow.getBoundingClientRect(), sr = slot ? slot.getBoundingClientRect() : null;
  const below = [...document.querySelectorAll('[data-testid="stMain"] [data-testid="stMarkdownContainer"], [data-testid="stMain"] a')]
      .filter(e => sr && e.getBoundingClientRect().top >= sr.bottom - 1 && e.getBoundingClientRect().height > 0 && !e.closest('[data-shell="footer"]') && !e.querySelector('[data-shell="footer"]'))
      .map(e => (e.innerText || '').trim().slice(0, 30));
  return {steps, links, flowTop: fr.top, flowBottom: fr.bottom, slotTop: sr ? sr.top : null, slotBottom: sr ? sr.bottom : null,
          below, docScrollW: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth,
          flowRight: fr.right, flowLeft: fr.left};
}
"""


def violations(m, current: str, *, slot_expected=True) -> list:
    """純函式（供負控）：把量測結果轉成違規清單。"""
    bad = []
    if m is None:
        return [("頁尾沒有決策流",)]
    if set(m["steps"]) != set(STEPS):
        bad.append(("步驟不是 市場／標的／持有／我的 四步", sorted(m["steps"])))
    for slug, s in m["steps"].items():
        if slug == current and not s["current"]:
            bad.append(("目前頁沒有 aria-current", slug))
        if slug == "my" and (not s["disabled"] or s["isLink"]):
            bad.append(("「我的」必須灰且不可點（aria-disabled、非連結）", slug))
        if slug not in (current, "my") and not s["isLink"]:
            bad.append(("已掛載的其他頁必須是真連結", slug))
        if (s["disabled"] or s["current"]) and s["h"] < 48:
            bad.append(("觸控高度不足 48px", slug, s["h"]))
    for l in m["links"]:
        if l["h"] < 48 or l["href"] is None:
            bad.append(("連結觸控高度不足 48px 或沒有 href 屬性", l))
    if slot_expected and (m["slotTop"] is None or m["flowBottom"] > m["slotTop"] + 1):
        bad.append(("決策流必須在 OneBrain 靜態槽之上", m["flowBottom"], m["slotTop"]))
    if m["below"]:
        bad.append(("OneBrain 槽之下還有內容（頁底槽必須最後；僅允許頁尾說明）", m["below"]))
    if m["docScrollW"] > m["vw"] + 1 or m["flowRight"] > m["vw"] + 1 or m["flowLeft"] < -1:
        bad.append(("橫向溢出", m["docScrollW"], m["vw"]))
    return bad


def _good(current="mkt"):
    steps = {s: {"current": s == current, "disabled": s == "my", "isLink": s not in (current, "my"), "h": 48} for s in STEPS}
    return {"steps": steps, "links": [{"text": "x", "href": "/exp", "h": 48}], "flowTop": 10, "flowBottom": 50, "slotTop": 60, "slotBottom": 100,
            "below": [], "docScrollW": 390, "vw": 390, "flowRight": 380, "flowLeft": 10}


def test_violation_function_negative_controls():
    assert violations(_good(), "mkt") == []
    assert violations(None, "mkt")
    g = _good(); g["steps"]["my"]["isLink"] = True; assert violations(g, "mkt")                   # 「我的」變成連結
    g = _good(); g["steps"]["exp"]["isLink"] = False; assert violations(g, "mkt")                 # 其他頁不是連結
    g = _good(); g["steps"]["mkt"]["current"] = False; assert violations(g, "mkt")                # 沒有 aria-current
    g = _good(); g["links"][0]["h"] = 30; assert violations(g, "mkt")                             # 觸控不足
    g = _good(); g["flowBottom"] = 90; assert violations(g, "mkt")                                # 在槽之下
    g = _good(); g["below"] = ["決策流"]; assert violations(g, "mkt")                                  # 槽之下還有內容
    g = _good(); g["docScrollW"] = 500; assert violations(g, "mkt")                               # 橫捲
    g = _good(); del g["steps"]["ast"]; assert violations(g, "mkt")                               # 少一步


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_flow") / "app.py"
    app.write_text(nav._APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _open(browser, base, path, width):
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width < 800 else 900}, locale="zh-TW", has_touch=width < 800)
    page = ctx.new_page()
    page.goto(base + path, wait_until="networkidle")
    page.wait_for_selector('[data-block="onebrain-slot"]', timeout=60000)
    page.wait_for_timeout(1500)
    return ctx, page


@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("slug", sorted(PAGES))
def test_flow_on_each_investment_page(base_and_browser, slug, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, PAGES[slug], width)
    try:
        assert violations(page.evaluate(_MEASURE), slug) == []
    finally:
        ctx.close()


def test_flow_link_really_navigates_and_my_is_inert(base_and_browser):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, "/", 1280)
    try:
        assert page.locator('.st-key-uv3-decision-flow [data-flow="my"]').count() == 1
        before = page.url
        page.locator('.st-key-uv3-decision-flow [data-flow="my"]').click(force=True)
        page.wait_for_timeout(1200)
        assert page.url == before                                          # 「我的」不可點：不換頁
        page.locator('.st-key-uv3-decision-flow a:has-text("標的")').first.click()
        page.wait_for_selector('[data-block="onebrain-slot"]', timeout=60000)
        page.wait_for_timeout(1500)
        assert page.url.rstrip("/").endswith("/exp")                       # 真連結換頁
        assert violations(page.evaluate(_MEASURE), "exp") == []
    finally:
        ctx.close()


# ── D1 退修：決策流連結鍵盤焦點環（確定性：直接把焦點放到連結，不依賴 Tab 掃描順序）──
def focus_ring_violations(style: dict) -> list:
    """純函式（供負控）：焦點時的 computed outline 必須是實線、≥2px、非 none。"""
    bad = []
    if style.get("outlineStyle") in (None, "none", "hidden"):
        bad.append(("焦點時沒有 outline", style))
    if style.get("outlineStyle") not in (None, "none", "hidden") and style.get("outlineStyle") != "solid":
        bad.append(("焦點環不是實線", style))
    try:
        if float(str(style.get("outlineWidth", "0")).replace("px", "")) < 2:
            bad.append(("焦點環寬度不足 2px", style))
    except ValueError:
        bad.append(("焦點環寬度無法判讀", style))
    return bad


def test_focus_ring_violation_function_negative_controls():
    assert focus_ring_violations({"outlineStyle": "solid", "outlineWidth": "2px"}) == []
    assert focus_ring_violations({"outlineStyle": "none", "outlineWidth": "0px"})
    assert focus_ring_violations({"outlineStyle": "solid", "outlineWidth": "1px"})
    assert focus_ring_violations({"outlineStyle": "dashed", "outlineWidth": "2px"})
    assert focus_ring_violations({})


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_flow_link_has_visible_keyboard_focus_ring(base_and_browser, mode):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, "/" if mode == "light" else "/?theme=dark", 1280)
    try:
        link = page.locator('.st-key-uv3-decision-flow a').first
        page.keyboard.press("Shift")                       # 先有一次鍵盤互動 → 之後的 script focus 屬 :focus-visible
        link.focus()
        assert link.evaluate("e => e.matches(':focus-visible')") is True
        style = link.evaluate("e => { const s = getComputedStyle(e); return {outlineStyle: s.outlineStyle, outlineWidth: s.outlineWidth}; }")
        assert focus_ring_violations(style) == [], style
    finally:
        ctx.close()
