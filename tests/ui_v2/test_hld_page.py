# -*- coding: utf-8 -*-
"""持倉體檢（HLD）渲染層測試。

需要 streamlit；本環境的系統 python3 匯入不到 streamlit，故缺 streamlit 時整檔 skip。
要跑起來：PYTHONPATH=<裝有 streamlit 的目錄> pytest tests/ui_v2/ -q --noconftest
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

from ui_v2.hld import logic, page, theme  # noqa: E402
from ui_v2_fixtures import hld as fixtures  # noqa: E402

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_APP = _ROOT / "ui_v2" / "app_hld.py"


def _run(scenario="full"):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(_APP), default_timeout=60)
    at.query_params["scenario"] = scenario
    at.run()
    return at


def _rendered(at):
    """渲染出來的畫面字串 —— 權威檢查掃的是這個，不是原始碼。

    ⚠️ **展開區的標題列也是畫面文字**。第一版這支只收 markdown／caption／button，
    於是 `HLD-4`～`HLD-8` 五塊的標題列整列掃不到 —— 紅線字表掃描會跟著瞎掉一半。
    是 `test_九塊的標題都畫出來了` 把它抓出來的。**寧可多抓，不可漏抓。**
    """
    out = []
    for element in at.markdown:
        out.append(element.value)
    for element in at.caption:
        out.append(element.value)
    for element in at.button:
        out.append(element.label)
    for element in at.expander:
        out.append(element.label)
    for element in at.text_input:
        out.append(element.label)
        if element.placeholder:
            out.append(element.placeholder)
        if element.value:
            out.append(str(element.value))
    for group in (at.title, at.text, at.error, at.warning, at.info, at.success):
        for element in group:
            out.append(element.value)
    # ⚠️ 2026-10-02（S2 第二輪 M1）：`page._esc()` 把 Markdown／HTML 語法字元改寫成字元參照，
    #    畫面上看到的是還原後的字。這裡還原一次，比的才是畫面字串，不是原始碼。
    import html as _html

    return [_html.unescape(text) if isinstance(text, str) else text for text in out]


# ───────────────────────── 分離 ─────────────────────────


def test_page只呼叫logic與fixtures與theme_自己不做判定():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in (
        "STATE_OK =",
        "def columns_for_width",
        "def main_value_state",
        "def conclusion_light",
        "def return_pct",
        "def drawdown_pct",
    ):
        assert banned not in source


def test_page沒有import舊repo模組也沒有網路字表():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    for banned in (
        "from ui.",
        "from services.",
        "from repositories.",
        "from shared.",
        "from infra.",
        "import fund_fetcher",
        "requests",
        "httpx",
        "urllib",
        "yfinance",
        "gspread",
        "feedparser",
        "subprocess",
    ):
        assert banned not in source


# ───────────────────────── 渲染 ─────────────────────────


def test_層三層四用expander且預設收合():
    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    assert "st.expander" in source
    model = logic.build_page_model(fixtures.dataset_full())
    for code in ("HLD-4", "HLD-5", "HLD-6", "HLD-7", "HLD-8"):
        assert logic.find_block(model, code)["_default_open"] is False


# ───────────────────────── 紅線（掃實際畫面字串） ─────────────────────────


# ───────────────────────── 主題 ─────────────────────────


def test_theme色票_青色兩值是客戶指定_底色已依2026_10_27裁示改淺色():
    # ~~assert theme.APP_BG == "#0e1117"~~ → 2026-10-27 殼層批（BL-0484；`DEC-2026-10-27-09`，決策者：客戶；有意識的政策變更，不是漏刪）：
    # 客戶裁示主內容區改淺色、深色只在側欄，「深色 app 底色 #0e1117」這一項的主內容區部分被取代；
    # 舊斷言在寫下當時為真，被權衡掉的是「主內容區也深色」。青色兩值仍是客戶逐字指定、仍鎖。
    assert theme.APP_BG == "#f6f8fa"
    assert theme.TEAL_DARK == "#0f6b6c"
    assert theme.TEAL_BRIGHT == "#5fd3d0"


def test_畫面用到的每一個色碼都登記在對比表裡():
    """防的是「在 page.py 裡隨手寫一個沒算過對比的色碼」。"""
    import re

    source = pathlib.Path(page.__file__).read_text(encoding="utf-8")
    hexes = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}", source)}
    known = {c.lower() for c in theme.ALL_COLORS}
    assert hexes <= known, hexes - known


# ─────────── 第 5~8 輪裁示的回補 ＋ 本輪回修（渲染層正控） ───────────


# ═══════ 情境註冊表：做出來的畫面要真的挑得到（2026-09-24 稽核必修 E） ═══════


def test_情境閘門認得的名字就是fixtures那張表():
    """閘門與 `fixtures.scenario()` 的表**不得漂移**。

    ⚠️ 漂移的後果是靜默的：多出來的名字挑不到（畫面看不見），
    少掉的名字會讓 `fixtures.scenario()` 丟 `KeyError`。
    """
    assert fixtures.ALL_SCENARIO_NAMES, "清單是空的 —— 這一條會變成空掃"
    for name in fixtures.ALL_SCENARIO_NAMES:
        assert fixtures.scenario(name), name          # 每一個名字都建得出資料
    # 那七顆草稿鈕是這份清單的**子集**，而且刻意不等於它（理由見 fixtures 該處註解）。
    assert set(fixtures.SCENARIO_NAMES) < set(fixtures.ALL_SCENARIO_NAMES)
    assert set(fixtures.SCENARIO_LABELS) == set(fixtures.SCENARIO_NAMES)


# ═══════ 同一檔基金掛在兩張保單下（總管 2026-10-02 第 2 輪裁定） ═══════


# ═══════ S2 第二輪 M1：上游錯誤訊息原文一律以純文字上畫面（總管 2026-10-02 裁定） ═══════

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # 同目錄的共用模組
import _ui_v2_chromium  # noqa: E402  瀏覽器解析（CI 找不到要 fail）

# 紅隊重現用的那一句：HTML、Markdown 粗體、連結、數學 `$`、`:red[]`、空行後的標題、超長不斷行字串。
_HOSTILE_MSG = (
    "HTTPError 503 **粗體** [點我](https://evil.example) <b>tag</b> $5 and $6 :red[紅] \n\n"
    "# 標題行\n" + "X" * 300
)
# 換行與連續空白折成一個空格之後，畫面上應該逐字看得到的樣子。
_HOSTILE_SHOWN = " ".join(_HOSTILE_MSG.split())

_HOSTILE_APP = '''
import sys
sys.path.insert(0, {root!r})
sys.path.insert(0, {fx!r})   # `ui_v2_fixtures`（tests-only 夾具；子行程不吃 conftest 的 sys.path）
import datetime
import streamlit as st
from ui_v2.hld import page
from ui_v2_fixtures import hld as fixtures

MSG = {msg!r}
# No-Fake 重寫：原示範入口（`page.render()` ＋ `?scenario=`）已退役，改走正式入口的 `load_live` 注入（同一批 tests-only 夾具資料）。
dataset = fixtures.scenario("full")["dataset"]
for holding in dataset["holding"]:
    if holding["policy_id"] == "DIRECT":
        holding["policy_id"] = "P-001"
dataset["fund_errors"] = {{"nav": {{"AAAA": MSG}}, "dividend": {{"BBBB": MSG}}}}
live_args = {{
    "direct_policy_id": "DIRECT",
    "today": datetime.date(2026, 9, 28),
    "nav_provenance": {{row["fund_code"]: {{"cache_fallback": False, "stale": None}} for row in dataset["nav"]}},
}}
st.set_page_config(page_title="hostile", layout="wide")
page.render(load_live=lambda: {{"dataset": dataset, "live_args": live_args}}, mask_error=str,
            save_live=lambda *_a: {{"status": "saved"}})
'''


def test_S2_M1_esc把換行折成一個空格_而且不留任何會被解析的字元():
    """純函式層的正控（瀏覽器那一條在下面）。⚠️ 拿掉 `_esc()` 的折行或換字，本條轉紅。"""
    out = page._esc(_HOSTILE_MSG)
    assert "\n" not in out
    bare = re.sub(r"&#\d+;", "", out)  # 字元參照本身帶 `&` `#` `;`，先拿掉再查
    for ch in "<>*[]()$:#`_~|!\\&":
        assert ch not in bare, (ch, bare[:120])
    import html as _html

    assert _html.unescape(out) == _HOSTILE_SHOWN
    # 全形空白是版面用字，不折。
    assert page._esc("甲　　乙") == "甲　　乙"


def test_S2_M1_瀏覽器_錯誤訊息原文以純文字呈現_不出h1不出連結不出粗體(tmp_path):
    """紅隊 M1 重現：`fund_errors` 帶一句含 Markdown／HTML 的訊息原文，
    第一輪瀏覽器裡出現 `<h1>`、可點連結、粗體，`$` 被吃掉。

    兩條渲染路徑都要擋：`_lines()`（HLD-0 的 lines、HLD-8 的 detail_lines，第一輪走 `st.caption`
    完全沒跳脫）與卡片的 HTML 路徑（只做了 `html.escape`，但空行讓 Markdown 跳出 HTML 區塊）。
    ⚠️ 拿掉修復（`_lines` 改回 `st.caption`，或 `_esc` 不折換行）本條轉紅。
    """
    app = tmp_path / "hostile_hld.py"
    app.write_text(
        _HOSTILE_APP.format(root=str(_ROOT), fx=str(_ROOT / "tests" / "fixtures"), msg=_HOSTILE_MSG), encoding="utf-8")
    playwright_api = _ui_v2_chromium.import_sync_api()
    with playwright_api.sync_playwright() as p:
        browser = _ui_v2_chromium.launch(p)  # 先確認瀏覽器在，再起 streamlit
        try:
            with _ui_v2_chromium.streamlit_server(app) as base:
                for width in (1400, 390):
                    tab = browser.new_page(viewport={"width": width, "height": 1200})
                    tab.goto(base, wait_until="networkidle")
                    tab.wait_for_selector("text=體檢結論燈", timeout=60000)
                    tab.wait_for_timeout(1500)
                    for summary in tab.locator("summary").all():
                        summary.click()
                    tab.wait_for_timeout(1000)
                    main = tab.locator("[data-testid=stMain]")
                    for tag in ("h1", "h2", "a", "strong", "em", "code"):
                        assert main.locator(tag).count() == 0, (width, tag)
                    text = " ".join(main.inner_text().split())
                    # No-Fake 重寫（有意識的更正，不是漏刪）：原示範入口把上游錯誤訊息**原文**印在畫面三處（`_HOSTILE_SHOWN` 逐字可見、至少三次）；
                    # 正式畫面一般層級只寫「⛔ 取數失敗」，原文移到跨頁的原始訊息、進設定與診斷頁的進階診斷
                    # （Phase 3 P0-①，`ui_v2/plain.py`）。所以這裡改驗「兩件事」：
                    #   (1) 正式畫面不帶出那句原文的任何片段（連結網址、粗體標記、`$` 數學記號都不得出現）；
                    #   (2) 同一句原文仍然被收進原始訊息（資料沒有被吞掉）— 該項在 `test_hld_live_page.py` 一側以 AppTest 驗。
                    assert "evil.example" not in text and "**粗體**" not in text and "點我" not in text, (width, text[:300])
                    # 長字串折行，不撐破版面。
                    overflow = tab.evaluate(
                        "() => document.documentElement.scrollWidth - window.innerWidth")
                    assert overflow <= 1, (width, overflow)
                    tab.close()
        finally:
            browser.close()
