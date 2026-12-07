# -*- coding: utf-8 -*-
"""BL-0544 S1 手機頁首五格：真瀏覽器量測（slow lane；需要 streamlit 與 Chromium；`DEC-2026-11-07-02`）。

AppTest 不載入 CSS，靜態 CSS 字串檢查也量不到實際版面；這一檔用 Chromium 量真的 bounding box，鎖住 PR 實測時抓到的缺陷：
未掛載的四項是 `st.markdown`，Streamlit 預設讓它 shrink-to-fit → 實測只有 30～40px 寬（低於 48px 觸控下限、五格不等寬），
且 `stMarkdownContainer` 的負 margin-bottom 讓外層高度低估，190% 字體時內容被頁首裁掉。

資料：`market_stubs` 的**合成 fixture**（不是市場資料；不打任何網路）。量到的是 Shell 版面，與資料值無關。
每格驗：在視窗內、寬與高都 ≥ 48、五格等寬（±1px）且不重疊；整頁與頁首都不橫向溢出；≥769 頁首不顯示、側欄在；
未掛載三項（💼／🔍／🤖）`aria-disabled="true"` 且沒有 href；🌍 選取態不只靠顏色（粗體＋底線）；Tab 可聚焦 🌍、⚙️（BL-0540 Phase 1A 起可進）、不可聚焦未掛載項且焦點外框可見；
≤768 沒有任何貼底（fixed）元素；字放大 190%（以放大 rem 與頁首字級模擬 Android textZoom）五格仍全部可見、不裁字、不橫捲。
"""

import pathlib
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
adapter.load = lambda sources: (ms.view(), ms.table())
from ui_v3 import app_preview
app_preview.main()
"""

_MEASURE = r"""
() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const nav = document.querySelector('.st-key-uv3-top-nav');
  const out = {vw, docScrollW: document.documentElement.scrollWidth, mainScrollW: document.querySelector('[data-testid="stMain"]').scrollWidth,
               mainClientW: document.querySelector('[data-testid="stMain"]').clientWidth,
               navDisplay: nav ? getComputedStyle(nav).display : null,
               sidebarDisplay: (document.querySelector('[data-testid="stSidebar"]') ? getComputedStyle(document.querySelector('[data-testid="stSidebar"]')).display : null)};
  if (!nav) return out;
  const hdr = document.querySelector('[data-testid="stHeader"]');
  const hr = hdr ? hdr.getBoundingClientRect() : null;
  out.navPosition = getComputedStyle(nav).position; out.navTop = nav.getBoundingClientRect().top;
  out.header = hr ? {top: hr.top, bottom: hr.bottom, left: hr.left, right: hr.right} : null;
  if (hr) { const hit = document.elementFromPoint((hr.left + hr.right) / 2, (hr.top + hr.bottom) / 2);
            out.headerCovered = !!hit && !hdr.contains(hit) && hit !== hdr; out.headerHitNav = !!hit && nav.contains(hit); }
  out.navScrollW = nav.scrollWidth; out.navClientW = nav.clientWidth;
  const nr = nav.getBoundingClientRect(); out.navBottom = nr.bottom; out.navScrollH = nav.scrollHeight; out.navClientH = nav.clientHeight;
  out.cells = [...nav.querySelectorAll('a[data-testid="stPageLink-NavLink"], .uv3-tn-disabled')].map(e => {
    const b = e.getBoundingClientRect(); const s = getComputedStyle(e);
    // 字被裁：文字 range 超出格子左右緣，或超出頁首下緣（頁首 overflow 會裁；emoji 字形框上緣的內部留白不算）
    let over = 0; const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    while (w.nextNode()) { if (!w.currentNode.textContent.trim()) continue; const r = document.createRange(); r.selectNodeContents(w.currentNode);
      for (const q of r.getClientRects()) { if (q.right > b.right + 1 || q.left < b.left - 1 || q.bottom > nr.bottom + 1) over++; } }
    return {text: e.innerText.replace(/\s+/g, ' ').trim(), href: e.getAttribute('href'), ariaDisabled: e.getAttribute('aria-disabled'), x: b.x, r: b.right, y: b.y, bt: b.bottom,
            w: b.width, h: b.height, fw: s.fontWeight, deco: s.textDecorationLine, bb: s.borderBottomWidth, overflowingText: over};
  });
  out.fixed = [...document.querySelectorAll('*')].filter(e => getComputedStyle(e).position === 'fixed' && e.getBoundingClientRect().height > 0
      && e.getBoundingClientRect().bottom >= vh - 2 && e.getBoundingClientRect().height < vh - 10).map(e => e.tagName + '.' + (e.className || '').toString().slice(0, 30));
  return out;
}
"""

# S0（客戶 c7471691818 核准）：舊值 ["市場","資產","找基金","AI","設定"] → 新值如下；契約錨點 docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md（C 的 #1397）。
# 「我的」可見不可進（既有『開發中』）；『AI』頁已自頁集移除（Phase 7 錨點等效移動，見 test_ui_v3_page_registry_guard）。
_NAMES = ["市場", "標的", "持有", "我的", "資料與設定"]
_SOON = {"持有": "開發中", "標的": "開發中", "我的": "開發中", "資料與設定": "開發中"}


@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_top_nav") / "app_top_nav.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def _open(browser, base, width, zoom=None):
    ctx = browser.new_context(viewport={"width": width, "height": 844}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    page.goto(base + "/", wait_until="networkidle")
    page.wait_for_selector(".uv3-statusbar", timeout=60000)
    if zoom:
        k = zoom / 100
        page.add_style_tag(content=(
            f"html{{font-size:{16 * k}px !important}}"
            f".st-key-uv3-top-nav a[data-testid='stPageLink-NavLink'] p,.st-key-uv3-top-nav .uv3-tn-disabled{{font-size:{12 * k}px !important}}"
            f".st-key-uv3-top-nav .uv3-tn-icon{{font-size:{20 * k}px !important}}.st-key-uv3-top-nav .uv3-tn-soon{{font-size:{10 * k}px !important}}"))
    page.wait_for_timeout(1500)
    return ctx, page


@pytest.mark.parametrize("width", [374, 375, 390, 768])
def test_mobile_top_nav_five_equal_visible_cells_at_least_48px(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, width)
    try:
        m = page.evaluate(_MEASURE)
    finally:
        ctx.close()
    assert m["navDisplay"] == "flex" and m["sidebarDisplay"] == "none", m
    cells = m["cells"]
    assert len(cells) == 5, cells
    for cell, name in zip(cells, _NAMES):
        assert name in cell["text"], (name, cell)
        assert cell["x"] >= -0.5 and cell["r"] <= m["vw"] + 0.5, ("五格必須全部在視窗內", cell)
        assert cell["w"] >= 48 and cell["h"] >= 48, ("觸控目標不得小於 48px（含未掛載項）", cell)
        assert cell["overflowingText"] == 0, ("文字被裁", cell)
    widths = [c["w"] for c in cells]
    assert max(widths) - min(widths) <= 1.0, ("五格必須等寬", widths)
    assert all(cells[i]["r"] <= cells[i + 1]["x"] + 0.5 for i in range(4)), "五格不得重疊"
    assert m["navScrollW"] <= m["navClientW"] and m["docScrollW"] <= m["vw"] and m["mainScrollW"] <= m["mainClientW"], ("不得橫向捲動", m)
    assert not m["fixed"], ("手機不得有貼底 fixed 元素", m["fixed"])
    # 頁首是文件流內一排（非 sticky／fixed）：位置在頁面開頭，且與 Streamlit 自帶 stHeader 互不重疊、stHeader 沒被蓋住
    assert m["navPosition"] not in ("sticky", "fixed", "absolute"), m["navPosition"]
    assert m["header"] is not None
    assert m["navTop"] >= m["header"]["bottom"] - 0.5 and m["navTop"] < 200, ("頁首在 stHeader 之下、頁面開頭", m["navTop"], m["header"])
    assert not m["headerCovered"] and not m["headerHitNav"], "stHeader 被蓋住"


def test_mobile_top_nav_states_and_aria(base_and_browser):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, 390)
    try:
        m = page.evaluate(_MEASURE)
        demo_markers = page.evaluate("""() => [...document.querySelectorAll('.st-key-uv3-top-nav .uv3-tn-demo')].map(e => ({text: e.innerText.trim(), slug: e.getAttribute('data-nav-demo'),
            sibling: !!e.closest('[class*="st-key-uv3-nav-"]').querySelector('a[data-testid="stPageLink-NavLink"]'), aria: e.closest('[aria-disabled]') !== null}))""")
        page.keyboard.press("Tab")
        focus_path = []
        for _ in range(8):
            focus_path.append(page.evaluate("""() => { const e = document.activeElement; if (!e) return null; const s = getComputedStyle(e);
                return {inNav: !!e.closest('.st-key-uv3-top-nav'), text: (e.innerText || '').replace(/\\s+/g, ' ').trim(), outline: s.outlineStyle + ' ' + s.outlineWidth,
                        visible: e.matches(':focus-visible')}; }"""))
            page.keyboard.press("Tab")
    finally:
        ctx.close()
    now, exp, ast, my, settings = m["cells"]       # S0 五頁順序：📊 → 🎯 → 💼 → 👤 → 🗂（舊：🌍 → 💼 → 🔍 → 🤖 → ⚙️）；可進的是 🌍、💼（2026-11-25 離線示範頁）、🔍、⚙️（BL-0540 Phase 1A #7056447977；🔍 為 Gate-M 方案 2a 的本地 FAKE 頁 #7073385776）
    assert now["href"] is not None and now["ariaDisabled"] is None
    assert int(now["fw"]) >= 600 and now["deco"] == "underline" and float(now["bb"].replace("px", "")) >= 2, ("選取態不能只靠顏色", now)
    assert settings["href"] is not None and settings["ariaDisabled"] is None, ("⚙️ 是真連結", settings)
    assert exp["href"] is not None and exp["ariaDisabled"] is None, ("🔍 是真連結（本地 FAKE 頁）", exp)
    assert ast["href"] is not None and ast["ariaDisabled"] is None, ("💼 是真連結（離線示範頁），不是停用項", ast)
    assert demo_markers == [], ("只有 💼、🤖 帶『示範頁』標示（連結的同層兄弟、非 aria-disabled）", demo_markers)
    assert _SOON[_NAMES[2]] not in ast["text"], ("💼 不得冒充『開發中』", ast)
    # S0：👤 我的＝可見不可進（既有『開發中』停用項；aria-disabled、無 href、不可聚焦）
    assert my["href"] is None and my["ariaDisabled"] == "true" and _SOON[_NAMES[3]] in my["text"], ("👤 我的必須是可見不可進的停用項", my)
    in_nav = [f for f in focus_path if f and f["inNav"]]
    assert len(in_nav) == 4 and "市場" in in_nav[0]["text"] and "標的" in in_nav[1]["text"] and "持有" in in_nav[2]["text"] and "資料與設定" in in_nav[3]["text"], ("頁首可進四格依序可聚焦、停用的『我的』不可聚焦（示範標示本身不可聚焦）", focus_path)
    assert all(f["visible"] and f["outline"].startswith("solid") for f in in_nav), ("焦點外框必須可見", in_nav)


@pytest.mark.parametrize("width", [769, 1280])
def test_desktop_keeps_sidebar_and_hides_top_nav(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, width)
    try:
        m = page.evaluate(_MEASURE)
    finally:
        ctx.close()
    assert m["navDisplay"] == "none" and m["sidebarDisplay"] == "block", m
    assert m["docScrollW"] <= m["vw"], m


@pytest.mark.parametrize("width", [374, 390])
def test_top_nav_survives_190_percent_text_without_clipping_or_scrolling(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, width, zoom=190)
    try:
        m = page.evaluate(_MEASURE)
    finally:
        ctx.close()
    cells = m["cells"]
    assert len(cells) == 5
    for cell in cells:
        assert cell["x"] >= -0.5 and cell["r"] <= m["vw"] + 0.5 and cell["w"] >= 48 and cell["h"] >= 48, cell
        assert cell["overflowingText"] == 0, ("190% 字體文字被裁", cell)
    assert m["navScrollW"] <= m["navClientW"] and m["navScrollH"] <= m["navClientH"] + 1, ("頁首不得捲動（橫或直）", m)
    assert m["docScrollW"] <= m["vw"], m


def test_top_nav_scrolls_away_with_the_page_flow(base_and_browser):
    """客戶定案「非 sticky」：頁首隨文流移走是預期；這裡只鎖住它沒有變成吸頂或貼底的 overlay（不斷言吸頂）。"""
    base, browser = base_and_browser
    ctx, page = _open(browser, base, 390)
    try:
        before = page.evaluate("document.querySelector('.st-key-uv3-top-nav').getBoundingClientRect().top")
        page.evaluate("document.querySelector('[data-testid=\"stMain\"]').scrollTop = 600")
        page.wait_for_timeout(400)
        after = page.evaluate("document.querySelector('.st-key-uv3-top-nav').getBoundingClientRect().top")
        fixed = page.evaluate(_MEASURE)["fixed"]
    finally:
        ctx.close()
    assert after < before - 300, ("頁首應隨文流移走", before, after)
    assert not fixed


# ───────────── D3② 明亮側欄：真渲染對比（客戶核准 #1296 c7475982071；DEC-2026-12-07-02） ─────────────
_SIDEBAR_MEASURE = r"""
() => {
  const sb = document.querySelector('[data-testid="stSidebar"]');
  const out = {sb: sb ? getComputedStyle(sb).display : null};
  if (!sb || getComputedStyle(sb).display === 'none') return out;
  out.bg = getComputedStyle(sb).backgroundColor; out.borderRight = getComputedStyle(sb).borderRightColor;
  out.items = [...sb.querySelectorAll('a[data-testid="stPageLink-NavLink"], .uv3-nav-disabled')].map(e => {
    const s = getComputedStyle(e); const p = e.querySelector('p') || e;
    return {text: e.innerText.replace(/\s+/g, ' ').trim(), color: getComputedStyle(p).color, bg: s.backgroundColor, fw: s.fontWeight,
            blw: s.borderLeftWidth, blc: s.borderLeftColor, disabled: e.classList.contains('uv3-nav-disabled')};
  });
  // O c7476743386：不只 NavLink——側欄內所有「可見」文字節點（brand、資料狀態、cta-note、按鈕…）逐一量
  out.texts = []; const w = document.createTreeWalker(sb, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const t = w.currentNode.textContent.trim(); if (!t) continue; const e = w.currentNode.parentElement;
    const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    if (r.width === 0 || r.height === 0 || cs.visibility === 'hidden') continue;
    let hidden = false, op = 1, bg = null, n = e;
    while (n && n !== document.documentElement) { const c = getComputedStyle(n); if (c.display === 'none') { hidden = true; break; }
      op *= parseFloat(c.opacity); if (bg === null && c.backgroundColor !== 'rgba(0, 0, 0, 0)' && c.backgroundColor !== 'transparent') bg = c.backgroundColor; n = n.parentElement; }
    if (hidden) continue;
    out.texts.push({t: t.slice(0, 24), color: cs.color, bg: bg || out.bg, op}); }
  return out;
}
"""


def _rgb(s):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def _blend(fg, bg, op=1.0):
    """含 alpha（rgba 第四值）與祖先 opacity 的實際前景色（疊在 bg 上）。"""
    import re
    nums = [float(x) for x in re.findall(r"[\d.]+", fg)]
    a = (nums[3] if len(nums) > 3 else 1.0) * op
    f, b = _rgb(fg), _rgb(bg)
    return "rgb(%d, %d, %d)" % tuple(round(f[i] * a + b[i] * (1 - a)) for i in range(3))


def _lum(c):
    ch = [x / 255 for x in c]
    ch = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def _ratio(a, b):
    la, lb = sorted((_lum(_rgb(a)), _lum(_rgb(b))), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def sidebar_render_violations(m):
    """真渲染守衛：文字 ≥4.5、必要圖形（側欄邊線、目前頁色條）≥3；目前頁不只靠顏色（粗體＋4px 色條）。"""
    out = []
    if m.get("sb") in (None, "none"):
        return [("側欄未顯示", m.get("sb"))]
    if _ratio(m["borderRight"], m["bg"]) < 3:
        out.append(("側欄邊線對比 <3", _ratio(m["borderRight"], m["bg"])))
    for it in m["items"]:
        eff_bg = m["bg"] if it["bg"] in ("rgba(0, 0, 0, 0)", "transparent") else it["bg"]
        if _ratio(it["color"], eff_bg) < 4.5:
            out.append(("文字對比 <4.5", it["text"], _ratio(it["color"], eff_bg)))
        if int(it["fw"]) >= 700 and not it["disabled"]:
            if float(it["blw"].replace("px", "")) < 4 or _ratio(it["blc"], eff_bg) < 3:
                out.append(("目前頁色條不足", it["text"]))
    for tx in m.get("texts", []):
        eff = _blend(tx["color"], tx["bg"], tx["op"])
        if _ratio(eff, tx["bg"]) < 4.5:
            out.append(("側欄文字對比 <4.5", tx["t"], _ratio(eff, tx["bg"])))
    if len(m.get("texts", [])) < 8:
        out.append(("側欄可見文字節點太少，量測可能失效", len(m.get("texts", []))))
    if not any(int(i["fw"]) >= 700 and not i["disabled"] for i in m["items"]):
        out.append(("找不到粗體目前頁", None))
    return out


@pytest.mark.parametrize("width", [769, 1280])
def test_light_sidebar_real_render_contrast(base_and_browser, width):
    base, browser = base_and_browser
    ctx, page = _open(browser, base, width)
    try:
        m = page.evaluate(_SIDEBAR_MEASURE)
        assert sidebar_render_violations(m) == [], m
        assert _rgb(m["bg"]) == (255, 255, 255), m          # 明亮預設
        # 負控：把側欄文字改回舊淡色（#aab6cf on 白 ≈2.1）→ 同一守衛必須抓到
        page.add_style_tag(content='[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] p{color:#aab6cf !important}')
        assert any(v[0] in ("文字對比 <4.5", "側欄文字對比 <4.5") for v in sidebar_render_violations(page.evaluate(_SIDEBAR_MEASURE)))
        # 負控 2（O 補件）：只把 brand／cta-note／資料狀態 這類非 NavLink 文字改成淡色，擴量後必須抓到（舊守衛只量 NavLink 會漏）
        page.add_style_tag(content='.uv3-brand,.uv3-cta-note,.uv3-side-block .uv3-label{color:#aab6cf !important}')
        assert any(v[0] == "側欄文字對比 <4.5" and v[1] in ("基金投資儀表板", "預覽版尚未開放更新資料", "資料狀態")
                   for v in sidebar_render_violations(page.evaluate(_SIDEBAR_MEASURE)))
    finally:
        ctx.close()


def test_light_sidebar_320px_has_no_sidebar_and_top_nav_text_passes(base_and_browser):
    """320px 以下側欄依既有規則整個隱藏（改頁首五格）；真渲染量頁首文字對比與無橫向捲動。"""
    base, browser = base_and_browser
    ctx, page = _open(browser, base, 320)
    try:
        assert page.evaluate(_SIDEBAR_MEASURE)["sb"] in (None, "none")
        cells = page.evaluate("""() => { const nav = document.querySelector('.st-key-uv3-top-nav');
          const bg = getComputedStyle(nav).backgroundColor;
          return {bg, w: document.documentElement.scrollWidth, vw: document.documentElement.clientWidth,
            cells: [...nav.querySelectorAll('a[data-testid="stPageLink-NavLink"], .uv3-tn-disabled')].map(e => ({t: e.innerText.trim(), c: getComputedStyle(e.querySelector('p') || e).color}))}; }""")
        assert cells["w"] <= cells["vw"], cells
        bad = [(c["t"], _ratio(c["c"], cells["bg"])) for c in cells["cells"] if _ratio(c["c"], cells["bg"]) < 4.5]
        assert bad == [], cells
    finally:
        ctx.close()
