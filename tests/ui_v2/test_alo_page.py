# -*- coding: utf-8 -*-
"""資產配置（ALO）渲染層測試。

需要 streamlit；本環境的系統 python3 匯入不到 streamlit，故缺 streamlit 時整檔 skip。
⚠️ **在系統 lane 被 skip 是預期，但那代表本檔在那條 lane 上一條都沒有跑過** ——
   驗收一律用裝有 streamlit 的直譯器跑（交接檔 §2）。
"""

import pathlib
import re
import sys

import pytest

# 整檔標 slow（客戶 2026-09-25 裁示）：畫面測試（AppTest 與真瀏覽器）不進 fast lane
# （pre-commit 的 `pytest -m "not slow"`），改由 CI slow lane 跑。
# 守衛：`tests/ui_v2/test_ui_v2_lane_guards.py` —— 拿掉這一行會紅。
pytestmark = pytest.mark.slow

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

pytest.importorskip("streamlit", reason="本環境系統 python3 匯入不到 streamlit")

from ui_v2.alo import page  # noqa: E402
from ui_v2_fixtures import alo as fixtures  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # 同目錄的共用模組
import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_APP = _ROOT / "ui_v2" / "app_alo.py"


def _run(scenario="full", *, save_failed=False):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(_APP), default_timeout=60)
    at.query_params["scenario"] = scenario
    if save_failed:
        at.query_params["savefail"] = "1"
    at.run()
    return at


def _rendered(at):
    """渲染出來的畫面字串 —— 權威檢查掃的是這個，不是原始碼。寧可多抓，不可漏抓。"""
    out = []
    for element in at.markdown:
        out.append(element.value)
    for element in at.caption:
        out.append(element.value)
    for element in at.button:
        out.append(element.label)
        if element.help:
            out.append(element.help)
    for element in at.expander:
        out.append(element.label)
    for element in at.text_input:
        out.append(element.label)
        if element.value:
            out.append(str(element.value))
    for element in at.radio:
        out.append(element.label)
        out.extend(str(o) for o in element.options)
    for element in at.get("download_button"):
        out.append(element.proto.label)
    return out


def _button_labels(at):
    return [b.label for b in at.button] + [d.proto.label for d in at.get("download_button")]


# ───────────────────────── 分離 ─────────────────────────


def test_page只呼叫logic_自己不做判定():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in (
        "def conclusion_light",
        "def columns_for_width",
        "def basis_value",
        "def fx_for_date",
        "math.",
        "isclose",
        "import math",
        "holding\"]",
        "setting_value(",
    ):
        assert banned not in source, banned


# ───────────────────────── 渲染 ─────────────────────────


# ───────────────────────── 畫面層：示意行、取數失敗、ALO-4 的輸入元件 ─────────────────────────


_FAIL_TEXT = "⛔ 取數失敗：" + fixtures.FETCH_FAIL_MESSAGE


def _fail_count_by_block(at):
    """逐塊數畫面上的失敗文案：燈（`alo-lamp` 那一段）、層 2 三欄（以卡頭的塊代號認欄）、層 3／4 四個展開區。"""
    import html as _html

    out = {}
    text = lambda values: _html.unescape("".join(values))  # noqa: E731
    out["ALO-0"] = sum(text([m.value]).count(_FAIL_TEXT) for m in at.markdown if "alo-lamp" in m.value)
    for column in at.columns:
        markup = [m.value for m in column.markdown]
        for code in ("ALO-1", "ALO-2", "ALO-3"):
            if any(f">{code}</span>" in m for m in markup):
                out[code] = text(markup).count(_FAIL_TEXT)
    for exp in at.expander:
        code = exp.label.split("　")[0]
        if code.startswith("ALO-"):
            out[code] = text([m.value for m in exp.markdown]).count(_FAIL_TEXT)
    return out


# ───────────────────────── 畫面層：CSS 權重（靜態） ─────────────────────────


def _specificity(selector: str):
    ids = selector.count("#")
    classes = len(re.findall(r"\.[\w-]+|\[[^\]]+\]|:(?!:)[\w-]+", selector))
    elements = len(re.findall(r"(?:^|[\s>+~])([a-zA-Z][\w-]*)", selector))
    return (ids, classes, elements)


def test_帶色調的alo規則權重高過全域的stApp_span():
    """稽核 G：`.stApp span` 曾把燈的黃字與卡片標題的青色蓋掉。每一條會設 color 的 `.alo-*` 規則，
    權重都要嚴格高過 `.stApp span`。"""
    css = page._base_css()
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    colored = [(sel.strip(), body) for sel, body in rules if ".alo-" in sel and re.search(r"(?<![-\w])color\s*:", body)]
    assert len(colored) >= 8, len(colored)
    floor = _specificity(".stApp span")
    for selectors, _body in colored:
        for selector in selectors.split(","):
            assert _specificity(selector.strip()) > floor, selector


# ───────────────────────── 畫面層：真的瀏覽器 ─────────────────────────

# 瀏覽器怎麼找、找不到時 skip 還是 fail：見 `_ui_v2_chromium.py`（CI=true 時 fail，本機 skip）。


@pytest.fixture(scope="module")
def browser_page():
    playwright_api = _ui_v2_chromium.import_sync_api()
    with playwright_api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)  # 先確認瀏覽器在，再起 streamlit
        try:
            # 起 streamlit、等健康檢查、起不來時把子行程輸出尾端放進 fail 訊息：見 `_ui_v2_chromium.streamlit_server`。
            with _ui_v2_chromium.streamlit_server(_APP) as base:
                yield browser, base
        finally:
            browser.close()


def _open(browser, base, scenario, width=1400):
    tab = browser.new_page(viewport={"width": width, "height": 1200})
    tab.goto(f"{base}/?scenario={scenario}", wait_until="networkidle")
    tab.wait_for_selector("text=差距結論燈", timeout=60000)
    tab.wait_for_timeout(1500)
    for summary in tab.locator("summary").all():
        summary.click()
    tab.mouse.move(1, 1)  # 滑鼠移開，量的是不被游標停住時的畫面
    tab.wait_for_timeout(800)
    return tab


def _rgb(hex_color):
    return "rgb({}, {}, {})".format(*(int(hex_color[i : i + 2], 16) for i in (1, 3, 5)))


_AUDIT_JS = """
() => {
  const lum = c => { const v = c / 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const parse = s => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x)); return {r:p[0], g:p[1], b:p[2], a: p.length > 3 ? p[3] : 1}; };
  const L = c => 0.2126 * lum(c.r) + 0.7152 * lum(c.g) + 0.0722 * lum(c.b);
  // 背景：由根往下把每一層（含半透明層）依 alpha 疊在頁底上，得到這個元素底下實際的顏色。
  const bgOf = el => { const chain = []; for (let e = el; e; e = e.parentElement) chain.push(e);
      let c = {r: 14, g: 17, b: 23, a: 1};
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
    // 稽核建議 5：前景 alpha < 1 時先疊在背景上再算（否則半透明字會被當成實色，對比被高估）。
    const fg = {r: raw.r * raw.a + bg.r * (1 - raw.a), g: raw.g * raw.a + bg.g * (1 - raw.a),
                b: raw.b * raw.a + bg.b * (1 - raw.a), a: 1};
    const a = L(fg), b = L(bg), r = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (r < 4.5) out.push([el.textContent.trim().slice(0, 30), st.color, r.toFixed(2)]);
  }
  return {checked: n, failures: out};
}
"""


