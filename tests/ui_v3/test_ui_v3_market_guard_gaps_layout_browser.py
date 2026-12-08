# -*- coding: utf-8 -*-
"""O（非作者 QA）守衛缺口 (iii)(iv)：市場頁（含頁底槽）版面**量測**（slow lane；需要 streamlit 與 Chromium；只加測試，不改 production）。

契約：`docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md` §2 第 3、4 列與 §3；`docs/design/new_ui2_current_target_r06_2026_12_07.md` §2
（「頁底全寬單一 OneBrain 槽」「手機…320px 自然折行無橫捲、內容單欄」）。
⚠️ **S0 §3 明文：320px 是「目標，須實測，不宣稱已驗」**。本檔是**量測**，不是「320px 已驗」的證明；測試名稱、回報、PR 說明都不得寫「已驗」。
結果只代表「本機／CI Chromium＋合成 fixture（`market_stubs`，人造數值）」，**不是** Cloud、WebView 或真機（G7）。

量測項（皆以 Chromium 的 `getBoundingClientRect`／`scrollWidth`）：
1. 320px：`document.documentElement.scrollWidth <= window.innerWidth`（整頁無橫向捲動）；主內容區 `stMain.scrollWidth` 亦不超出其 `clientWidth`；頁底槽左右都在視窗內。
2. 320px：頂層 8:4 兩欄**堆疊**——主圖欄與依據欄 top 不同（依據欄在主圖欄之下）、left 相近、兩欄各佔滿內容寬（不並排）。
3. （正向對照）1280px：兩欄並排（top 相同、依據欄在右、寬度比約 2:1），證明第 2 項量到的是對的兩欄。
4. (iv) 全寬：頁底槽不在任何 `stColumn` 內，且槽寬等於內容區寬（`stMainBlockContainer` 寬減左右 padding），320 與 1280 兩個寬度都量。

突變（測試內 `page.add_style_tag` 現編，不改產品檔；每條都先量基線為綠）：
- 強制槽 `min-width:600px` → 320 橫捲量測必須紅。
- 強制 `stHorizontalBlock` 不折行（`flex-wrap:nowrap`）且欄 `min-width:0` → 320 堆疊量測必須紅。
- 強制槽 `max-width:50%`（縮窄）→ 全寬量測必須紅；槽搬進欄內以 CSS 無法現編，故「不在 stColumn 內」只有判定函式層級負控。
還原（不加 CSS 的新頁面）→ 綠。

暗色（O 驗收 #1435 7529517344 缺口 1；本檔下半「暗色」段）：同樣的量測與突變在 `?theme=dark` 下再做一次。每個暗色測試先斷言**暗色真的套用**
（`stApp` 背景＝核准深色 page.bg `rgb(15, 22, 38)`），避免「參數沒生效、其實量到淺色」的假綠；負控：不帶參數的頁面該斷言必須報違規。
只加測試，不動產品程式、色值與版面。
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

import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail；本機找不到 skip）

_APP = f"""
import sys
sys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_HERE)!r})
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
_view, _table = ms.view(), ms.table()
adapter.load = lambda sources: (_view, _table)
from ui_v3 import app_preview
app_preview.main()
"""

_MEASURE_JS = r"""
() => {
  const q = s => document.querySelector(s);
  const rc = e => { if (!e) return null; const r = e.getBoundingClientRect(); return {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width}; };
  const col = e => e && e.closest('[data-testid="stColumn"]');
  const chart = q('[data-testid="stMain"] svg.uv3-chart'), card = q('[data-card="MKT-1"]'), slot = q('[data-block="onebrain-slot"]');
  const app = q('[data-testid="stApp"]');
  const blk = q('[data-testid="stMainBlockContainer"]'), cs = blk && getComputedStyle(blk), main = q('[data-testid="stMain"]');
  return {bg: app && getComputedStyle(app).backgroundColor, vw: window.innerWidth, docSW: document.documentElement.scrollWidth, mainSW: main && main.scrollWidth, mainCW: main && main.clientWidth,
          mainCol: rc(col(chart)), sideCol: rc(col(card)), slot: rc(slot), slotInCol: !!col(slot),
          content: blk && {w: blk.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)}};
}
"""

_TOL = 2.0   # px：子像素與捲軸／邊框誤差
_DARK_RGB = "rgb(15, 22, 38)"   # #0f1626（核准 page.bg 深色；與 appearance_memory_browser 同值）


# ───────────────────────── 判定函式（量測值 → 違規清單；負控共用） ─────────────────────────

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


def stack_violations(m):
    """窄螢幕：兩欄必須上下堆疊（依據欄在主圖欄之下、left 相近、各佔滿內容寬）。"""
    a, b = m["mainCol"], m["sideCol"]
    if a is None or b is None:
        return [("量不到頂層兩欄",)]
    bad = []
    if b["t"] < a["b"] - _TOL:
        bad.append(("兩欄沒有上下堆疊（依據欄 top 在主圖欄底之上）", a["t"], a["b"], b["t"]))
    if abs(a["l"] - b["l"]) > _TOL:
        bad.append(("兩欄 left 不相近", a["l"], b["l"]))
    cw = m["content"]["w"]
    if a["w"] < cw - _TOL * 2 or b["w"] < cw - _TOL * 2:
        bad.append(("兩欄沒有各佔滿內容寬", a["w"], b["w"], cw))
    return bad


def side_by_side_violations(m):
    """寬螢幕對照：兩欄並排、約 2:1。"""
    a, b = m["mainCol"], m["sideCol"]
    if a is None or b is None:
        return [("量不到頂層兩欄",)]
    bad = []
    if abs(a["t"] - b["t"]) > _TOL:
        bad.append(("兩欄 top 不同（沒有並排）", a["t"], b["t"]))
    if b["l"] < a["r"] - _TOL:
        bad.append(("依據欄不在主圖欄右側", a["r"], b["l"]))
    if not 1.7 <= a["w"] / b["w"] <= 2.3:
        bad.append(("寬度比不約 2:1", a["w"], b["w"]))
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


# ───────────────────────── fixtures ─────────────────────────

@pytest.fixture(scope="module")
def base_and_browser(tmp_path_factory):
    api = _ui_v2_chromium.import_sync_api()
    app = tmp_path_factory.mktemp("uv3_market_guard_gaps") / "app_market_guard_gaps.py"
    app.write_text(_APP, encoding="utf-8")
    with _ui_v2_chromium.streamlit_server(app) as base, api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)
        try:
            yield base, browser
        finally:
            browser.close()


def dark_applied_violations(m):
    """暗色量測的前提：頁面真的是暗色（否則量到的是淺色，暗色測試會假綠）。"""
    if m.get("bg") != _DARK_RGB:
        return [("暗色沒有套用", m.get("bg"))]
    return []


def _measure(base_and_browser, width, *, css=None, theme=None):
    base, browser = base_and_browser
    ctx = browser.new_context(viewport={"width": width, "height": 844 if width <= 768 else 800}, locale="zh-TW", has_touch=width <= 768)
    page = ctx.new_page()
    try:
        page.goto(f"{base}/" + (f"?theme={theme}" if theme else ""), wait_until="networkidle")
        page.wait_for_selector('[data-block="onebrain-slot"]', state="attached", timeout=60000)
        page.wait_for_timeout(1200)
        if css:
            page.add_style_tag(content=css)
            page.wait_for_timeout(400)
        return page.evaluate(_MEASURE_JS)
    finally:
        ctx.close()


# ───────────────────────── 量測（正向） ─────────────────────────

def test_measure_320_no_horizontal_scroll_for_the_market_page_including_the_bottom_slot(base_and_browser):
    m = _measure(base_and_browser, 320)
    assert m["vw"] == 320
    assert overflow_violations(m) == [], m


def test_measure_320_top_level_columns_stack(base_and_browser):
    m = _measure(base_and_browser, 320)
    assert stack_violations(m) == [], m


def test_measure_1280_columns_sit_side_by_side_control(base_and_browser):
    m = _measure(base_and_browser, 1280)
    assert side_by_side_violations(m) == [], m


@pytest.mark.parametrize("width", [320, 1280])
def test_measure_bottom_slot_is_full_content_width_and_top_level(base_and_browser, width):
    m = _measure(base_and_browser, width)
    assert full_width_violations(m) == [], m


# ───────────────────────── 突變（CSS 注入）：必須紅；還原必須綠 ─────────────────────────

def test_mutation_forcing_the_slot_wider_than_the_viewport_turns_the_320_overflow_measure_red(base_and_browser):
    assert overflow_violations(_measure(base_and_browser, 320)) == []
    bad = overflow_violations(_measure(base_and_browser, 320, css='[data-block="onebrain-slot"]{min-width:600px !important}'))
    assert bad, "強制 min-width:600px 後橫捲量測沒有轉紅"
    assert overflow_violations(_measure(base_and_browser, 320)) == []              # 還原


def test_mutation_forcing_columns_not_to_wrap_turns_the_320_stack_measure_red(base_and_browser):
    assert stack_violations(_measure(base_and_browser, 320)) == []
    css = '[data-testid="stHorizontalBlock"]{flex-wrap:nowrap !important}[data-testid="stColumn"]{min-width:0 !important}'
    bad = stack_violations(_measure(base_and_browser, 320, css=css))
    assert bad, "強制欄不折行後堆疊量測沒有轉紅"
    assert stack_violations(_measure(base_and_browser, 320)) == []                 # 還原


@pytest.mark.parametrize("width", [320, 1280])
def test_mutation_narrowing_the_slot_turns_the_full_width_measure_red(base_and_browser, width):
    assert full_width_violations(_measure(base_and_browser, width)) == []
    bad = full_width_violations(_measure(base_and_browser, width, css='.uv3-onebrain-slot{max-width:50% !important}'))
    assert bad, "縮窄槽後全寬量測沒有轉紅"
    assert full_width_violations(_measure(base_and_browser, width)) == []          # 還原


# ───────────────────────── 判定函式負控（記憶體內現編；不需瀏覽器） ─────────────────────────

_OK = {"vw": 320, "docSW": 320, "mainSW": 320, "mainCW": 320, "slotInCol": False, "content": {"w": 288},
       "mainCol": {"l": 16, "r": 304, "t": 100, "b": 500, "w": 288}, "sideCol": {"l": 16, "r": 304, "t": 516, "b": 900, "w": 288},
       "slot": {"l": 16, "r": 304, "t": 1000, "b": 1100, "w": 288}}


def test_judge_negative_controls_offline():
    assert overflow_violations(_OK) == [] and stack_violations(_OK) == [] and full_width_violations(_OK) == []
    assert overflow_violations(dict(_OK, docSW=700))
    assert overflow_violations(dict(_OK, mainSW=700))
    assert overflow_violations(dict(_OK, slot=dict(_OK["slot"], r=900, w=884)))
    assert overflow_violations(dict(_OK, slot=None))
    side = dict(_OK, sideCol={"l": 330, "r": 600, "t": 100, "b": 500, "w": 270})
    assert stack_violations(side)                                               # 並排＝沒堆疊
    assert stack_violations(dict(_OK, sideCol=dict(_OK["sideCol"], l=100)))     # left 不相近
    assert stack_violations(dict(_OK, sideCol=dict(_OK["sideCol"], w=100, r=116)))   # 沒佔滿內容寬
    assert full_width_violations(dict(_OK, slotInCol=True))
    assert full_width_violations(dict(_OK, slot=dict(_OK["slot"], w=150, r=166)))
    wide = {"mainCol": {"l": 16, "r": 640, "t": 300, "b": 900, "w": 624}, "sideCol": {"l": 656, "r": 964, "t": 300, "b": 900, "w": 308}}
    assert side_by_side_violations(wide) == []
    assert side_by_side_violations(dict(wide, sideCol={"l": 16, "r": 324, "t": 920, "b": 1300, "w": 308}))   # 堆疊＝沒並排


# ───────────────────────── 暗色（?theme=dark）：同一組量測與突變 ─────────────────────────

def test_dark_applied_judge_negative_control_offline():
    assert dark_applied_violations(dict(_OK, bg=_DARK_RGB)) == []
    assert dark_applied_violations(dict(_OK, bg="rgb(245, 247, 251)"))     # 淺色背景＝暗色沒套用 → 必須報出
    assert dark_applied_violations(_OK)                                    # 沒有 bg 欄 → 必須報出


def test_dark_precondition_is_not_vacuous_without_the_theme_param_the_page_is_light(base_and_browser):
    assert dark_applied_violations(_measure(base_and_browser, 1280)), "不帶 theme 參數卻通過暗色前提＝暗色斷言是空的"
    assert dark_applied_violations(_measure(base_and_browser, 1280, theme="dark")) == []


def test_dark_measure_320_no_horizontal_scroll_for_the_market_page_including_the_bottom_slot(base_and_browser):
    m = _measure(base_and_browser, 320, theme="dark")
    assert dark_applied_violations(m) == [], m
    assert m["vw"] == 320
    assert overflow_violations(m) == [], m


def test_dark_measure_320_top_level_columns_stack(base_and_browser):
    m = _measure(base_and_browser, 320, theme="dark")
    assert dark_applied_violations(m) == [], m
    assert stack_violations(m) == [], m


def test_dark_measure_1280_columns_sit_side_by_side_8_to_4(base_and_browser):
    m = _measure(base_and_browser, 1280, theme="dark")
    assert dark_applied_violations(m) == [], m
    assert side_by_side_violations(m) == [], m


@pytest.mark.parametrize("width", [320, 1280])
def test_dark_measure_bottom_slot_is_full_content_width_and_top_level(base_and_browser, width):
    m = _measure(base_and_browser, width, theme="dark")
    assert dark_applied_violations(m) == [], m
    assert full_width_violations(m) == [], m


def test_dark_mutation_forcing_the_slot_wider_than_the_viewport_turns_the_320_overflow_measure_red(base_and_browser):
    assert overflow_violations(_measure(base_and_browser, 320, theme="dark")) == []
    bad = overflow_violations(_measure(base_and_browser, 320, theme="dark", css='[data-block="onebrain-slot"]{min-width:600px !important}'))
    assert bad, "暗色下強制 min-width:600px 後橫捲量測沒有轉紅"


def test_dark_mutation_forcing_columns_not_to_wrap_turns_the_320_stack_measure_red(base_and_browser):
    assert stack_violations(_measure(base_and_browser, 320, theme="dark")) == []
    css = '[data-testid="stHorizontalBlock"]{flex-wrap:nowrap !important}[data-testid="stColumn"]{min-width:0 !important}'
    bad = stack_violations(_measure(base_and_browser, 320, theme="dark", css=css))
    assert bad, "暗色下強制欄不折行後堆疊量測沒有轉紅"


@pytest.mark.parametrize("width", [320, 1280])
def test_dark_mutation_narrowing_the_slot_turns_the_full_width_measure_red(base_and_browser, width):
    assert full_width_violations(_measure(base_and_browser, width, theme="dark")) == []
    bad = full_width_violations(_measure(base_and_browser, width, theme="dark", css='.uv3-onebrain-slot{max-width:50% !important}'))
    assert bad, "暗色下縮窄槽後全寬量測沒有轉紅"


def test_dark_mutation_forcing_the_two_columns_to_6_6_turns_the_1280_side_by_side_ratio_measure_red(base_and_browser):
    """暗色下 8:4 比例本身的負控：把兩欄強制成 1:1，寬度比量測（約 2:1）必須轉紅。"""
    assert side_by_side_violations(_measure(base_and_browser, 1280, theme="dark")) == []
    css = '[data-testid="stColumn"]{flex:1 1 0 !important;width:auto !important;min-width:0 !important}'
    bad = side_by_side_violations(_measure(base_and_browser, 1280, theme="dark", css=css))
    assert bad, "暗色下強制 1:1 後 8:4 比例量測沒有轉紅"
