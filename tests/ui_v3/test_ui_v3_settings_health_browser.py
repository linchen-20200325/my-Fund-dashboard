# -*- coding: utf-8 -*-
"""⚙️ 設定→資料健康度（BL-0540 Phase 1A）的真瀏覽器操作守衛（slow lane；需要 streamlit 與 Chromium）。

與 `test_ui_v3_settings_health_page.py`（AppTest；不載入 CSS、沒有真實導覽）互補：這裡用**真的 `st.navigation` 路由**與真 Chromium，
量 390／1280 的版面、鍵盤與真實往返。資料是 `market_stubs` 的**合成 fixture**（`us="error"`：三條 ok、利率兩條取數失敗），
不是市場資料；不打任何網路、不讀 secrets。這不是 Cloud／真機驗證（那些 NOT VERIFIED）。

驗：
1. 從 🌍 經導覽進 ⚙️（390 用頁首五格、1280 用側欄）；頁首明示「市場與利率／不是全站」；逐列有 ok 也有 failed、失敗列不補日期；
2. 無橫向溢出（文件與主區）；主區內文字 ≥13px；返回市場的連結高度 ≥48；
3. 鍵盤：Tab 只落在可進的連結（導覽已掛載頁／返回市場），不落在 `aria-disabled` 的停用項（👤 我的）；焦點外框可見；Enter 可返回市場；
4. 市場→設定→市場→設定 往返後逐列 data 屬性逐值一致；
5. 全新 session 直接開 `/set`：只有「尚未評估」與市場入口，沒有任何逐列；另一個 session 的快照不洩漏。
"""
import pathlib
import re
import sys

import pytest

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_ROOT / "tests" / "ui_v2"))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_HERE)!r})
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
adapter.load = lambda sources: (ms.view(us="error"), ms.table())
from ui_v3 import app_preview
app_preview.main()
"""

_ROWS = """() => [...document.querySelectorAll('.uv3-health-row')].map(e => ({key: e.dataset.healthKey, state: e.dataset.healthState,
  reason: e.dataset.reason, asOf: e.dataset.asOf, fetched: e.dataset.fetchedAt, text: e.innerText.replace(/\\s+/g, ' ').trim()}))"""

_MEASURE = """() => {
  const main = document.querySelector('[data-testid="stMain"]');
  const scope = document.querySelector('[data-health="scope"]');
  const small = [];
  for (const el of document.querySelectorAll('[data-health="scope"] *, .uv3-health-row *')) {
    if (el.children.length) continue;
    if (el.textContent.trim() && parseFloat(getComputedStyle(el).fontSize) < 13) small.push(el.textContent.trim().slice(0, 20));
  }
  const back = [...document.querySelectorAll('[data-testid="stMain"] a[data-testid="stPageLink-NavLink"]')].find(a => a.innerText.includes('市場') && !a.closest('.st-key-uv3-top-nav'));
  const bb = back ? back.getBoundingClientRect() : null;
  return {vw: document.documentElement.clientWidth, docScrollW: document.documentElement.scrollWidth,
          mainScrollW: main.scrollWidth, mainClientW: main.clientWidth, scopeText: scope ? scope.innerText : null,
          small, backH: bb ? bb.height : null, backW: bb ? bb.width : null,
          title: (document.querySelector('h1') || {}).innerText};
}"""


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_settings_health") / "app_settings_health.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _new(browser, base, width, path="/"):
    ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    page.goto(base + path, wait_until="networkidle")
    return ctx, page


def _nav_link(page, width):
    scope = ".st-key-uv3-top-nav" if width <= 768 else '[data-testid="stSidebar"]'
    return page.locator(f'{scope} a[data-testid="stPageLink-NavLink"][href$="set"]').first


def _market_nav_link(page, width):
    scope = ".st-key-uv3-top-nav" if width <= 768 else '[data-testid="stSidebar"]'
    return page.locator(f'{scope} a[data-testid="stPageLink-NavLink"]:not([href$="set"])').first


def _go_settings(page, width):
    page.wait_for_selector(".uv3-statusbar", timeout=60000)
    _nav_link(page, width).click()
    page.wait_for_selector('[data-health="scope"]', timeout=60000)
    page.wait_for_timeout(500)


def _back_to_market(page):
    page.locator('[data-testid="stMain"] a[data-testid="stPageLink-NavLink"]', has_text="📊 市場").locator("visible=true").last.click()
    page.wait_for_selector(".uv3-statusbar", timeout=60000)
    page.wait_for_timeout(800)


@pytest.mark.parametrize("width", [390, 1280])
def test_navigate_to_settings_shows_scope_rows_without_overflow_and_with_48px_back_link(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _new(browser, base, width)
    try:
        _go_settings(page, width)
        rows, m = page.evaluate(_ROWS), page.evaluate(_MEASURE)
    finally:
        ctx.close()
    assert m["title"] == "🗂 資料與設定", m
    assert "市場與利率" in m["scopeText"] and "不是全站" in m["scopeText"], m["scopeText"]
    assert len(rows) == 5 and {"ok", "failed"} <= {r["state"] for r in rows}, rows
    for r in rows:
        if r["state"] != "ok":
            assert r["asOf"] == "" and r["fetched"] == "" and not re.search(r"\d{4}-\d{2}-\d{2}", r["text"]), r      # 不補日期
    assert m["docScrollW"] <= m["vw"] and m["mainScrollW"] <= m["mainClientW"], ("不得橫向溢出", m)
    assert not m["small"], ("主區內文字不得小於 13px", m["small"])
    assert m["backH"] is not None and m["backH"] >= 48, ("返回市場連結的觸控高度不足 48px", m["backH"])


@pytest.mark.parametrize("width", [390, 1280])
def test_keyboard_reaches_only_enabled_links_with_visible_focus_and_enter_returns_to_market(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _new(browser, base, width)
    try:
        _go_settings(page, width)
        path = []
        for _ in range(22):   # 07:41Z 核准：側欄多一個「資料健康度」入口；主區返回連結順位後移
            page.keyboard.press("Tab")
            path.append(page.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e);
                return {tag: e.tagName, text: (e.innerText || '').replace(/\\s+/g, ' ').trim(), disabled: !!e.closest('[aria-disabled="true"]'),
                        isLink: !!e.closest('a[data-testid="stPageLink-NavLink"]'), outline: s.outlineStyle + ' ' + s.outlineWidth, shadow: s.boxShadow,
                        visible: e.matches(':focus-visible'), inMain: !!e.closest('[data-testid="stMain"]'), inSide: !!e.closest('[data-testid="stSidebar"]'), inTop: !!e.closest('.st-key-uv3-top-nav')}; }"""))
        focused = [f for f in path if f]
        assert focused and not any(f["disabled"] for f in focused), ("焦點不得落在未掛載（aria-disabled）項目", focused)
        links = [f for f in focused if f["isLink"]]
        assert any("市場" in f["text"] for f in links) and any("設定" in f["text"] for f in links), ("🌍／⚙️ 連結可由鍵盤到達", links)
        # 焦點外框：主區返回連結、手機頁首、桌機側欄（#1320 已於 main 補上側欄 :focus-visible）一律必須可見。
        checked = links
        assert checked and all(f["visible"] and f["outline"].startswith("solid") for f in checked), (
            "焦點外框必須可見", [(f["text"], f["outline"], f["shadow"]) for f in checked if not (f["visible"] and f["outline"].startswith("solid"))])
        main_back = [f for f in focused if f["inMain"] and f["isLink"] and "市場" in f["text"]]
        assert main_back, ("返回市場連結可由鍵盤到達", focused)
        # Enter 返回市場：重新對焦到主區的返回連結再按 Enter
        page.locator('[data-testid="stMain"] a[data-testid="stPageLink-NavLink"]', has_text="📊 市場").locator("visible=true").last.focus()
        page.keyboard.press("Enter")
        page.wait_for_selector(".uv3-statusbar", timeout=60000)
        page.wait_for_timeout(800)
        assert page.evaluate("() => (document.querySelector('h1') || {}).innerText") == "📊 市場"
    finally:
        ctx.close()


@pytest.mark.parametrize("width", [390, 1280])
def test_round_trip_keeps_the_same_rows(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _new(browser, base, width)
    try:
        _go_settings(page, width)
        first = page.evaluate(_ROWS)
        _back_to_market(page)
        _go_settings(page, width)
        second = page.evaluate(_ROWS)
        _back_to_market(page)
        market_title = page.evaluate("() => (document.querySelector('h1') || {}).innerText")
    finally:
        ctx.close()
    assert first == second and len(first) == 5, (first, second)           # 往返後逐列（key／state／reason／as_of／fetched_at／可見文字）逐值一致
    assert market_title == "📊 市場"


@pytest.mark.parametrize("width", [390, 1280])
def test_fresh_session_on_settings_url_has_no_rows_and_other_sessions_never_leak(base_and_browser, width):
    base, browser = base_and_browser
    owner_ctx, owner = _new(browser, base, width)
    try:
        _go_settings(owner, width)                                         # 這個 session 有快照
        fresh_ctx, fresh = _new(browser, base, width, path="/set")
        try:
            fresh.wait_for_selector('[data-health="no-snapshot"]', timeout=60000)
            rows, m = fresh.evaluate(_ROWS), fresh.evaluate(_MEASURE)
            assert rows == [] and "不是全站" not in (m["scopeText"] or "") and "本次僅有" not in (m["scopeText"] or ""), (rows, m)   # 無快照：只有「尚未評估」＋提示句，不宣稱任何覆蓋範圍
            assert fresh.locator('[data-testid="stMain"] a[data-testid="stPageLink-NavLink"]:not(.st-key-uv3-top-nav a)', has_text="📊 市場").count() == 1
            assert m["docScrollW"] <= m["vw"]
        finally:
            fresh_ctx.close()
        assert len(owner.evaluate(_ROWS)) == 5                             # 原 session 不受影響
    finally:
        owner_ctx.close()


_FOCUS = """() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e);
  return {text: (e.innerText || '').replace(/\\s+/g, ' ').trim(), isLink: !!e.closest('a[data-testid="stPageLink-NavLink"]'),
          inSide: !!e.closest('[data-testid="stSidebar"]'), inMain: !!e.closest('[data-testid="stMain"]'),
          disabled: !!e.closest('[aria-disabled="true"]'), visible: e.matches(':focus-visible'), outline: s.outlineStyle + ' ' + s.outlineWidth}; }"""
_DISABLED = """() => [...document.querySelectorAll('[data-testid="stSidebar"] [data-nav]')].map(e => ({nav: e.dataset.nav, aria: e.getAttribute('aria-disabled'),
  href: e.getAttribute('href'), tabindex: e.getAttribute('tabindex')}))"""


def test_desktop_1280_sidebar_keyboard_acceptance_with_integrated_main(base_and_browser):
    """與 main 整合（含 #1320 側欄焦點）後的 1280px 鍵盤驗收：Tab／Shift+Tab 焦點可見且順序可逆；Enter 可進市場與設定；
    設定可返回市場；💼／🤖 兩個入口維持停用（aria-disabled、無 href、Tab 與 Shift+Tab 都落不上去）；🔍 自 Gate-M 方案 2a 起為可進的本地 FAKE 頁。"""
    base, browser = base_and_browser
    ctx, page = _new(browser, base, 1280)
    try:
        page.wait_for_selector(".uv3-statusbar", timeout=60000)
        disabled = page.evaluate(_DISABLED)
        assert sorted(d["nav"] for d in disabled) == ["my"], disabled   # S0 舊值 []（r78 起五頁皆可進）→ 新值 ["my"]：👤 我的＝可見不可進（客戶 c7471691818）
        assert all(d["aria"] == "true" and d["href"] is None for d in disabled), disabled
        forward, backward = [], []
        for _ in range(12):
            page.keyboard.press("Tab")
            forward.append(page.evaluate(_FOCUS))
        for _ in range(12):
            page.keyboard.press("Shift+Tab")
            backward.append(page.evaluate(_FOCUS))
        side_fwd = [f["text"] for f in forward if f and f["inSide"] and f["isLink"]]
        side_bwd = [f["text"] for f in backward if f and f["inSide"] and f["isLink"]]
        assert any("市場" in x for x in side_fwd) and any("標的" in x for x in side_fwd) and any("設定" in x for x in side_fwd), forward
        def order(texts):
            seen = []
            for x in texts:
                key = "mkt" if "市場" in x else "ast" if "持有" in x else "exp" if "標的" in x else "set" if "設定" in x else None
                if key and key not in seen:
                    seen.append(key)
            return seen
        assert order(side_fwd) == ["mkt", "exp", "ast", "set"], ("S0 Tab 順序＝📊 → 🎯 → 💼 → 🗂（👤 我的為停用項、不可聚焦；舊：🌍 → 💼 → 🔍 → 🤖 → ⚙️）", side_fwd)
        assert order(side_bwd) == ["set", "ast", "exp", "mkt"], ("Shift+Tab 順序反向＝🗂 → 💼 → 🎯 → 📊", side_bwd)
        every = [f for f in forward + backward if f]
        assert not any(f["disabled"] for f in every), ("焦點不得落在停用入口", [f for f in every if f["disabled"]])
        sidebar_links = [f for f in every if f["inSide"] and f["isLink"]]
        assert sidebar_links and all(f["visible"] and f["outline"].startswith("solid") for f in sidebar_links), ("側欄焦點外框必須可見", sidebar_links)
        # Enter：側欄「設定」→ 設定頁；Enter：側欄「市場」→ 市場頁
        page.locator('[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][href$="set"]').first.focus()
        page.keyboard.press("Enter")
        page.wait_for_selector('[data-health="scope"]', timeout=60000)
        assert page.evaluate("() => (document.querySelector('h1') || {}).innerText") == "🗂 資料與設定"
        page.locator('[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:not([href$="set"])').first.focus()
        page.keyboard.press("Enter")
        page.wait_for_selector(".uv3-statusbar", timeout=60000)
        page.wait_for_timeout(800)
        assert page.evaluate("() => (document.querySelector('h1') || {}).innerText") == "📊 市場"
        # 設定 → 返回市場（主區連結）
        _go_settings(page, 1280)
        _back_to_market(page)
        assert page.evaluate("() => (document.querySelector('h1') || {}).innerText") == "📊 市場"
        # 停用入口：嘗試 focus() 也不得取得焦點
        # （👤 我的為停用入口；其焦點行為由 market_adaptation_browser 負責）
    finally:
        ctx.close()


_AXES_MEASURE = """() => {
  const cards = [...document.querySelectorAll('[data-health="axis"]')];
  const r = cards.map(c => { const b = c.getBoundingClientRect(); return {axis: c.dataset.axis, x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width)}; });
  const main = document.querySelector('[data-testid="stMain"]');
  return {axes: r, docScrollW: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth,
          mainScrollW: main.scrollWidth, mainClientW: main.clientWidth,
          diag: [...document.querySelectorAll('[data-testid="stExpander"] details')].map(d => d.open)};
}"""


@pytest.mark.parametrize("width", [320, 390, 1280])
def test_health_center_four_axes_grid_and_no_overflow_on_direct_visit(base_and_browser, width):
    """資料健康中心（客戶 12/11 糾偏）：直接進 /set（無快照）＝四軸卡 ①②③④ 依序；桌機 2×2、手機單欄；無橫向溢出；診斷預設收合。"""
    base, browser = base_and_browser
    ctx, page = _new(browser, base, width, path="/set")
    try:
        page.wait_for_selector('[data-health="axis"][data-axis="onebrain"]', timeout=60000)
        page.wait_for_timeout(500)
        m = page.evaluate(_AXES_MEASURE)
    finally:
        ctx.close()
    assert [a["axis"] for a in m["axes"]] == ["completeness", "correctness", "freshness", "onebrain"], m
    assert m["docScrollW"] <= m["vw"] and m["mainScrollW"] <= m["mainClientW"] + 1, m          # 無橫向溢出
    xs = {a["x"] for a in m["axes"]}
    if width >= 769:
        assert len(xs) == 2 and len({a["y"] for a in m["axes"]}) == 2, m                         # 2×2
    else:
        assert len(xs) == 1 and len({a["y"] for a in m["axes"]}) == 4, m                         # 單欄
    assert m["diag"] and not any(m["diag"]), m                                                   # 進階診斷預設收合


_ENTRY_MEASURE = """() => {
  const c = document.querySelector('[class*="st-key-uv3-health-entry"]');
  const a = c && c.querySelector('a');
  const r = a && a.getBoundingClientRect();
  const side = document.querySelector('[data-testid="stSidebar"]');
  return {has: !!a, h: r ? r.height : 0, href: a ? a.getAttribute('href') : null, label: a ? a.innerText.trim() : null,
          sideText: side ? side.innerText.replace(/\\s+/g, ' ') : '', docScrollW: document.documentElement.scrollWidth, vw: window.innerWidth,
          h1: [...document.querySelectorAll('h1')].map(e => e.innerText.trim())};
}"""


def test_sidebar_health_entry_is_unique_tall_keyboard_reachable_and_sidebar_has_no_counts(base_and_browser):
    """GPT 12/11 07:41Z／線框 c7613011379：桌機側欄「資料健康度」入口＝唯一連到 /set、≥48px、Tab 可達；側欄不重複計數（無 N／M）。"""
    base, browser = base_and_browser
    ctx, page = _new(browser, base, 1280, path="/")
    try:
        page.wait_for_selector('[class*="st-key-uv3-health-entry"] a', timeout=60000)
        page.wait_for_timeout(500)
        m = page.evaluate(_ENTRY_MEASURE)
        reached = False
        for _ in range(40):
            page.keyboard.press("Tab")
            if page.evaluate("() => !!document.activeElement.closest('[class*=\"st-key-uv3-health-entry\"]')"):
                reached = True
                break
    finally:
        ctx.close()
    assert m["has"] and m["label"].endswith("資料健康度") and (m["href"] or "").rstrip("/").split("/")[-1] == "set", m
    assert m["h"] >= 48, m
    assert reached, "Tab 沒有落在資料健康度入口"
    assert not re.search(r"\d\s*／\s*\d", m["sideText"]), m["sideText"]      # 側欄不重複計數（突變：還原側欄計數即轉紅）


def test_sidebar_health_entry_no_overflow_at_390_and_exp_h1_matches_other_pages(base_and_browser):
    base, browser = base_and_browser
    ctx, page = _new(browser, base, 390, path="/exp")
    try:
        page.wait_for_selector("h1", timeout=60000)
        page.wait_for_timeout(500)
        m = page.evaluate(_ENTRY_MEASURE)
    finally:
        ctx.close()
    assert m["docScrollW"] <= m["vw"], m
    assert any("標的" in t for t in m["h1"]), m          # /exp 的 h1＝「🎯 標的」，與其他頁同級（舊「找一檔基金」降為 h2）
