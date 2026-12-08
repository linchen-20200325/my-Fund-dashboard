# -*- coding: utf-8 -*-
"""設定與診斷（set）、資產配置（alo）正式頁：真瀏覽器量燈色／標題色／逐段文字 WCAG 對比。slow lane；需要 streamlit＋Chromium。

補回 `tests/ui_v2/test_set_page.py`／`test_alo_page.py` 在 75a4e6fc（示範入口退役）刪掉的四條瀏覽器層測試
（AI2 2026-12-08 裁示：退役成立，但失去覆蓋的現行頁面行為要在 live 頁補回；P 對照見 #1460 comment 7507651006）：

| 退役測試 | 本檔 |
|---|---|
| set #18 瀏覽器量到燈三色與卡片標題色 | `test_set_瀏覽器量到燈與狀態字與卡片標題的實際顏色` |
| alo #43 瀏覽器量到燈的黃字／狀態字／卡片標題色 | `test_alo_瀏覽器量到燈與狀態字與卡片標題的實際顏色` |
| set #20 逐段文字實際前景／背景對比 ≥ 4.5 | `test_set_瀏覽器逐一量每一段文字的實際前景與背景對比` |
| alo #44 同上 | `test_alo_瀏覽器逐一量每一段文字的實際前景與背景對比` |

與退役版的差別（都是現行事實，不是放寬）：
- 走**正式模式**（`page.render(load_live=...)`），資料全是測試內組的合成替身（沿用 `tests/fixtures/ui_v2_fixtures` 夾具，只在測試用）。
- 2026-10-27（`DEC-2026-10-27-09`）起主內容區是淺色主題；稽核腳本的「頁底」預設色改為淺色頁底，且背景一律由元素往上疊實際 computed style。
- 對比門檻不降：一般文字 ≥ 4.5（WCAG 1.4.3）；停用中的控制項依 WCAG 例外不計。
"""

import pathlib
import sys

import pytest

# 整檔標 slow：畫面測試不進 fast lane（守衛：tests/ui_v2/test_ui_v2_lane_guards.py）。
pytestmark = pytest.mark.slow

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_HERE))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

_SETTLE_MS = 2500

# ───────────────────────── 正式頁的測試用入口（合成替身；不碰 source、不打網路） ─────────────────────────

_SET_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_ROOT / "tests" / "fixtures")!r})
import streamlit as st
from services.v2_tables import masking, settings_store as ss
from ui_v2.set import page, spec
from ui_v2_fixtures import set as F


def load():
    name = st.query_params.get("scenario", "ok")
    ds = F.scenario_with(name, save_failed=st.query_params.get("savefail") == "1")
    ds["spec"] = spec.dataset_spec(live=True)
    notes = {{
        "mask_token": masking.MASK, "pending_tables": list(ss.PENDING_TABLES),
        "wired_tiers": list(ss.WIRED_TIERS), "pages_reading_settings": list(ss.PAGES_READING_SETTINGS),
        "gate": {{"state": "ok", "message": "", "remaining_sec": 0}},
        "service_account": {{"configured": True, "message": ""}},
        "title": {{"state": "ok", "text": "測試設定本"}},
        "table_errors": {{}}, "structure": {{}}, "source_cooldowns": [], "runtime": {{}},
    }}
    return {{"dataset": ds, "notes": notes}}


page.render(load_live=load, save_live=lambda *a, **k: {{"status": "saved"}}, refetch_live=lambda *a, **k: {{}})
"""

_ALO_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r})
sys.path.insert(0, {str(_HERE)!r})
import test_alo_live_page as T
from ui_v2.alo import page


def load():
    import copy
    import streamlit as st
    ds = copy.deepcopy(T._DATASET)
    if st.query_params.get("case") == "inband":      # 容許帶放寬到 20pp → 全部在帶內（灰燈）
        for row in ds["user_setting"]:
            if row["setting_key"] == "alo_tolerance_pp":
                row["setting_value"] = 20.0
    return {{"dataset": ds, "notes": {{}}}}


page.render(load_live=load)
"""

# set 情境：燈色語意（灰／黃／紅），與 `ui_v2/set/theme.py` 色票逐值對。
_SET_SCENARIOS = (("ok", "STATE_GRAY"), ("stale", "STATE_WARN"), ("failed", "STATE_ERR"))
_SET_AUDIT_SCENARIOS = (("ok", False), ("first", True), ("failed", False), ("stale", False),
                        ("settingfail", True), ("undef", False), ("badkind", True))


def _rgb(hex_color):
    return "rgb({}, {}, {})".format(*(int(hex_color[i : i + 2], 16) for i in (1, 3, 5)))


# 逐段文字實際前景／背景對比：背景由根往下把每一層（含半透明層）依 alpha 疊起來；
# 頁底預設為淺色主題的 app 底色（#f6f8fa；`.streamlit/config.toml` `backgroundColor`）。前景 alpha < 1 先疊背景再算。
_AUDIT_JS = """
() => {
  const lum = c => { const v = c / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const parse = s => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x)); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1}; };
  const L = c => 0.2126 * lum(c.r) + 0.7152 * lum(c.g) + 0.0722 * lum(c.b);
  const bgOf = el => { const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e);
      let c = {r: 246, g: 248, b: 250, a: 1};
      for (const e of chain.reverse()) { const x = parse(getComputedStyle(e).backgroundColor);
        if (x && x.a > 0) c = {r: x.r * x.a + c.r * (1 - x.a), g: x.g * x.a + c.g * (1 - x.a),
                               b: x.b * x.a + c.b * (1 - x.a), a: 1}; }
      return c; };
  const out = []; let n = 0;
  const main = document.querySelector('[data-testid=stMain]') || document.body;
  for (const el of main.querySelectorAll('*')) {
    const own = [...el.childNodes].some(x => x.nodeType === 3 && x.textContent.trim());
    if (!own) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || el.getClientRects().length === 0) continue;
    if (el.closest('button:disabled, [disabled], [aria-disabled=true]')) continue;
    const raw = parse(st.color), bg = bgOf(el); n++;
    const fg = {r: raw.r * raw.a + bg.r * (1 - raw.a), g: raw.g * raw.a + bg.g * (1 - raw.a),
                b: raw.b * raw.a + bg.b * (1 - raw.a), a: 1};
    const a = L(fg), b = L(bg), r = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (r < 4.5) out.push([el.textContent.trim().slice(0, 30), st.color, r.toFixed(2)]);
  }
  return {checked: n, failures: out};
}
"""


@pytest.fixture(scope="module")
def chromium_browser():
    """整個模組共用一個 Chromium（同行程不能開兩個 playwright 同步環境）。"""
    playwright_api = _ui_v2_chromium.import_sync_api()
    with playwright_api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)  # 先確認瀏覽器在，再起 streamlit
        try:
            yield browser
        finally:
            browser.close()


def _page_fixture(app_source, file_name):
    """每個頁面一個 module 範圍的 fixture：寫入口檔、起 streamlit 子行程，回 (browser, base_url)。"""

    @pytest.fixture(scope="module")
    def browser_page(chromium_browser, tmp_path_factory):
        app = tmp_path_factory.mktemp("live_page_app") / file_name
        app.write_text(app_source, encoding="utf-8")
        # 起 streamlit、等健康檢查、起不來時把子行程輸出尾端放進 fail 訊息：見 `_ui_v2_chromium.streamlit_server`。
        with _ui_v2_chromium.streamlit_server(app) as base:
            yield chromium_browser, base

    return browser_page


set_page = _page_fixture(_SET_APP, "set_live_color_app.py")
alo_page = _page_fixture(_ALO_APP, "alo_live_color_app.py")


def _open(browser, base, query, lamp_selector, width=1400):
    tab = browser.new_page(viewport={"width": width, "height": 1200})
    tab.goto(f"{base}/{query}", wait_until="networkidle")
    tab.wait_for_selector(lamp_selector, timeout=60000)
    tab.wait_for_timeout(_SETTLE_MS)
    for summary in tab.locator("summary").all():
        summary.click()
    tab.mouse.move(1, 1)
    tab.wait_for_timeout(800)
    assert tab.locator('[data-testid="stException"]').count() == 0, query
    return tab


def _color(tab, selector):
    return tab.eval_on_selector(selector, "e => getComputedStyle(e).color")


# ═══════════════════════ set ═══════════════════════


def test_set_瀏覽器量到燈與狀態字與卡片標題的實際顏色(set_page):
    """燈字與狀態字的實際顏色等於該情境語意色票（灰／黃／紅），卡片標題是青色深（不隨燈色變）。

    負控：把 `ui_v2/set/page.py` 的 `.set-lamp-text` 規則顏色拿掉或改別色 → `color` 不再等於色票 → 轉紅。
    """
    from ui_v2.set import theme

    browser, base = set_page
    for name, token in _SET_SCENARIOS:
        tab = _open(browser, base, f"?scenario={name}", ".set-stword")
        want = _rgb(getattr(theme, token))
        assert _color(tab, ".set-stword") == want, (name, token)
        # 正式模式下「ok」那一枚燈沒有描述字（只有狀態字）；有描述字（逾期／失敗）才量它。
        if tab.eval_on_selector(".set-lamp-text", "e => e.textContent.trim()"):
            assert _color(tab, ".set-lamp-text") == want, (name, token)
        else:
            assert name == "ok", name
        assert _color(tab, ".set-card-title") == _rgb(theme.TEAL_DARK), name
        tab.close()


def test_set_瀏覽器逐一量每一段文字的實際前景與背景對比(set_page):
    """驗的是 page 實際畫出來的前景／背景組合，不只色票常數。停用中的控制項不在門檻內（WCAG 1.4.3 例外）。"""
    browser, base = set_page
    for name, save_failed in _SET_AUDIT_SCENARIOS:
        query = f"?scenario={name}" + ("&savefail=1" if save_failed else "")
        tab = _open(browser, base, query, ".set-stword")
        result = tab.evaluate(_AUDIT_JS)
        tab.close()
        assert result["checked"] >= 40, (name, result["checked"])   # 空掃防呆：實測頁面文字節點遠多於此
        assert not result["failures"], (name, result["failures"][:8])


# ═══════════════════════ alo ═══════════════════════


def test_alo_瀏覽器量到燈與狀態字與卡片標題的實際顏色(alo_page):
    """正式頁 ALO-0 的兩種燈（`DEC-2026-10-17-03` 第 (3) 題；`ui_v2/symbols.py`）：

    - 超出容許帶 → 「◆ 狀態：需要注意」，**不著色**（中性文字色 `TEXT_PRIMARY`，不再是退役示範頁的黃字 `STATE_WARN`）；
    - 全在帶內 → 灰（`STATE_GRAY`），狀態字與描述字同色；
    - 兩種的卡片標題都是青色深。
    負控：把 `symbols.py` 的 ◆ 改燈（黃→中性）拿掉 → 需要注意那枚變回 `STATE_WARN` → 轉紅；
    把 `.alo-stword` 規則的 `color: var(--alo-tone)` 拿掉 → 灰燈那枚變中性 → 轉紅。
    """
    from ui_v2.alo import theme

    browser, base = alo_page
    for query, word, want in (("", "狀態：需要注意", theme.TEXT_PRIMARY),
                              ("?case=inband", "狀態：", theme.STATE_GRAY)):
        tab = _open(browser, base, query, ".alo-stword")
        assert tab.eval_on_selector(".alo-stword", "e => e.textContent").startswith(word), query
        assert _color(tab, ".alo-stword") == _rgb(want), query
        assert _color(tab, ".alo-lamp-text") == _rgb(want), query
        assert _color(tab, ".alo-card-title") == _rgb(theme.TEAL_DARK), query
        if query == "":
            assert tab.eval_on_selector(".alo-glyph", "e => e.textContent.trim()") == "◆"
        tab.close()


def test_alo_瀏覽器逐一量每一段文字的實際前景與背景對比(alo_page):
    browser, base = alo_page
    for query in ("", "?case=inband"):
        tab = _open(browser, base, query, ".alo-stword")
        result = tab.evaluate(_AUDIT_JS)
        tab.close()
        assert result["checked"] >= 40, (query, result["checked"])
        assert not result["failures"], (query, result["failures"][:8])
