# -*- coding: utf-8 -*-
"""EXP-G1-RENDER：「基本資料取數失敗」在正式頁渲染輸出裡，不得被印成「查無」（slow lane；需要 streamlit）。

為什麼要這一條：`logic.upstream_failure_notes` 的 docstring 寫得很白——`fund_profile` 取數失敗時，
`EXP-6` 若照原本的空狀態走，會印「查無此 fund_code」，那是對一檔基金**斷言了一件事實**
（這個代碼不存在），而真相是我們根本沒查到。邏輯層已有測試釘著（`test_exp6_notfound_vs_failure_logic.py`），
但**渲染輸出**層（正式頁 `page.render(load_live=…)` 真的畫出來的字）此前沒有一條釘著；
舊的 demo 入口測試 `test_上游掛掉時畫面上不會出現查無此代碼那句假話` 已隨 demo 入口退役（commit 75a4e6f）。

注入點（本檔唯一的「假」，其餘全走正式路徑）：
- **失敗**：`load_live` 替身把資料集換成 `live.build_dataset(pool, settings, live.wiring_failed(訊息))`
  ——與 `source._load_funds` 在「代碼對照表讀不到」時交出的形狀相同；進頁之後的取用、
  `live.apply_live_notes`、`logic.build_page`、`page.render` 全是正式碼。「對照」那一檔經 `st.session_state`
  的 `logic.checked_key(GROUP_COMPARE, LIVE_SCENARIO)` 預先種進去（與 `page._checked` 同一把鍵）。
- **反向負控**：`STUB.WIRED`（基本資料與淨值接線成功）＋「對照」種一個**真的不在 profile 裡**的代碼，
  才允許「查無此 fund_code」出現。

只用 `_exp_live_stub`／`_exp_wired_fixture` 既有的東西；不改任何產品碼與既有測試。
"""

import html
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

import _exp_live_stub as STUB  # noqa: E402
import _exp_wired_fixture as WF  # noqa: E402
from ui_v2 import plain  # noqa: E402
from ui_v2.exp import live, logic  # noqa: E402

_FAIL_MESSAGE = "代碼對照表讀取失敗（測試注入：EXP-G1-RENDER）"
_PICKED = WF.CODES[0]            # 正式頁母體裡真的存在的一檔
_ABSENT = "ZZ9999"               # 不在 WF.CODES、也不在任何 profile 裡
_NO_SUCH = "查無"                # 比 TEXT_NO_SUCH_FUND 更寬的子字串：失敗畫面全文一次都不得出現
# 一般畫面（plain 模式）真正印出來的兩句：欄位鍵與表名已換成中文名（Phase 3 P0-①），原文只進跨頁的原始訊息。
_FAIL_ON_SCREEN = f"{logic.ERR_TEXT}：{plain.TABLE_NAMES['fund_profile']}"   # 「⛔ 取數失敗：基金基本資料」
_NO_SUCH_ON_SCREEN = plain.plain_text(logic.TEXT_NO_SUCH_FUND, page="exp", code="EXP-6")   # 「查無此 基金代碼」

# 失敗路徑：替身的 load_live 之後，把資料集換成正式 `wiring_failed` 形狀。
# （純字串模板 + replace，不用 f-string／format，免得腳本內的大括號要逐個跳脫。）
_SCRIPT = """
import sys
sys.path.insert(0, __ROOT__)
sys.path.insert(0, __HERE__)
import streamlit as st
import _exp_live_stub as STUB
from ui_v2.exp import live, logic, page

MODE = __MODE__
PICKED = __PICKED__
MESSAGE = __MESSAGE__


def load_live():
    out = STUB.load_live()
    if MODE == "fetch_fail":
        pool, settings = out["notes"]["pool"], out["notes"]["settings"]
        out = {"dataset": live.build_dataset(pool, settings, live.wiring_failed(MESSAGE)),
               "notes": dict({k: v for k, v in out["notes"].items() if k != live.UNWIRED_FOR_TESTS},
                             cells={}, wiring_error=MESSAGE)}
    return out


key = logic.checked_key(logic.GROUP_COMPARE, live.LIVE_SCENARIO)
if key not in st.session_state:
    st.session_state[key] = (PICKED,)
page.render(load_live=load_live, save_live=STUB.save_setting)
"""


@pytest.fixture(autouse=True)
def _clean_stub():
    STUB.reset()
    yield
    STUB.reset()


def _render(mode: str, picked: str):
    from streamlit.testing.v1 import AppTest

    script = (_SCRIPT.replace("__ROOT__", repr(str(_ROOT))).replace("__HERE__", repr(str(_HERE)))
              .replace("__MODE__", repr(mode)).replace("__PICKED__", repr(picked))
              .replace("__MESSAGE__", repr(_FAIL_MESSAGE)))
    at = AppTest.from_string(script, default_timeout=60)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _raw_texts(at) -> str:
    return "\n".join(e["text"] for e in at.session_state[plain.RAW_STATE]["exp"]["entries"])


# 會把一句話印到畫面上的 AppTest 元件。⛔ 只掃 markdown／caption 會放過 `st.info`／`st.warning`／`st.error`／
# `st.success` 等（非作者稽核 P 實測：塞一條 `st.info("查無")` 進去，舊版掃描仍全綠），所以全列出來。
_TEXT_ELEMENTS = ("markdown", "caption", "info", "warning", "error", "success", "text", "title", "header",
                  "subheader", "code", "latex", "exception")


def _screen_text(at) -> str:
    """整頁畫得出來的字：上列各文字元件（markdown 的 HTML 實體還原）＋ 按鈕／展開區／勾選框標籤。"""
    out = []
    for name in _TEXT_ELEMENTS:
        for element in getattr(at, name):
            out.append(html.unescape(element.value) if name == "markdown" else str(element.value))
    out += [e.label for e in at.button] + [e.label for e in at.expander] + [e.label for e in at.checkbox]
    return "\n".join(out)


def test_掃描涵蓋各種文字元件_塞進任何一種都掃得到():
    """掃描器自身的正負控：每一種元件塞一句「查無」，`_screen_text` 都要掃得到（否則上面的「0 次查無」是空話）。"""
    from streamlit.testing.v1 import AppTest

    script = "import streamlit as st\n" + "\n".join(
        f'st.{name}("{_NO_SUCH}-{name}")' for name in
        ("markdown", "caption", "info", "warning", "error", "success", "text", "title", "header", "subheader"))
    at = AppTest.from_string(script, default_timeout=30)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    text = _screen_text(at)
    for name in ("markdown", "caption", "info", "warning", "error", "success", "text", "title", "header",
                 "subheader"):
        assert f"{_NO_SUCH}-{name}" in text, f"掃描沒有涵蓋 st.{name}"
    # 負控：乾淨的頁掃不到。
    clean = AppTest.from_string('import streamlit as st\nst.info("一切正常")', default_timeout=30)
    clean.run()
    assert _NO_SUCH not in _screen_text(clean)


def test_基本資料取數失敗_正式頁印取數失敗字樣_全文零次查無():
    at = _render("fetch_fail", _PICKED)
    text = _screen_text(at)
    # 失敗字樣：一般畫面印「⛔ 取數失敗：基金基本資料」；訊息原文依 Phase 3 P0-① 移到跨頁的原始訊息（不吞）。
    assert logic.ERR_TEXT in text, "正式頁沒有印出「⛔ 取數失敗」"
    assert _FAIL_ON_SCREEN in text, f"失敗的表名沒有出現在畫面上：{_FAIL_ON_SCREEN}"
    assert _FAIL_MESSAGE in _raw_texts(at), "失敗訊息原文沒有進原始訊息（被吞掉了）"
    # 假話不得出現：整頁 0 次「查無」，也不得出現 EXP-6 空狀態整句。
    assert text.count(_NO_SUCH) == 0, f"取數失敗卻印了「{_NO_SUCH}」：{text.count(_NO_SUCH)} 次"
    assert logic.TEXT_NO_SUCH_FUND not in text
    assert _NO_SUCH_ON_SCREEN not in text


def test_基本資料取數失敗_EXP6這一塊自己也印失敗而不是查無():
    """全頁掃描之外再鎖「EXP-6 那一塊」：它是四塊裡最容易走到查無分支的一塊。"""
    at = _render("fetch_fail", _PICKED)
    text = _screen_text(at)
    assert f"本塊目前要顯示的是 {_PICKED}" in text, "對照那一檔沒有進到 EXP-6（測試前提不成立）"
    # EXP-6 塊標題列「單檔基礎資料　—　⛔ 取數失敗」：失敗是掛在這一塊自己身上的，不只是別塊轉述。
    assert f"{plain.BLOCK_NAMES['EXP-6']}\u3000—\u3000{logic.ERR_TEXT}" in text
    assert logic.TEXT_NO_SUCH_FUND not in text
    assert _NO_SUCH_ON_SCREEN not in text


def test_反向負控_代碼真的不在profile時才印查無此fund_code():
    STUB.WIRED.append(True)   # 基本資料與淨值接線成功：沒有任何取數失敗
    text = _screen_text(_render("ok", _ABSENT))
    assert _NO_SUCH_ON_SCREEN in text, "代碼真的不在 profile，卻沒有印「查無此 基金代碼」（plain 模式的 TEXT_NO_SUCH_FUND）"
    # 兩處都要有：塊標題列摘要（summary_text）與塊內說明（notes）——兩處出自 `_build_exp6` 不同分支，
    # 只斷言「有出現」會被另一處蓋住（本組實測：只改 notes 那一句，單純 `in` 仍綠）。
    assert text.count(_NO_SUCH_ON_SCREEN) == 2, text.count(_NO_SUCH_ON_SCREEN)
    assert f"{plain.BLOCK_NAMES['EXP-6']}\u3000—\u3000{_NO_SUCH_ON_SCREEN}" in text
    assert f"本塊目前要顯示的是 {_ABSENT}" in text
    # 反面：這一條裡沒有取數失敗，所以失敗字樣與訊息不得出現（否則兩個分支沒有被分開）。
    assert _FAIL_MESSAGE not in text
    assert logic.ERR_TEXT not in text
    assert _FAIL_ON_SCREEN not in text


def test_反向負控的另一面_代碼在profile裡時既無查無也無失敗():
    STUB.WIRED.append(True)
    text = _screen_text(_render("ok", _PICKED))
    assert f"本塊目前要顯示的是 {_PICKED}" in text
    assert text.count(_NO_SUCH) == 0
    assert logic.ERR_TEXT not in text
    assert live.TEXT_POOL_FAILED not in text


# ═══════ 補回示範入口退役後失去覆蓋的現行頁面行為（A-DEMO-RETIRE-COVERAGE-3 第 16 項）═══════

_REASSURE = ("請稍後再試", "系統忙碌", "發生一些問題")   # 安撫語：不說原因、只叫人等


def test_基本資料取數失敗_畫面沒有安撫語_說的是哪一張表失敗():
    """P 表第 16 項（exp #22，負向）：取數失敗頁可見文字不得出現「請稍後再試／系統忙碌／發生一些問題」這類安撫語；
    取而代之的是照實寫「⛔ 取數失敗：基金基本資料」（哪一張表）。

    負控：在 `ui_v2/exp/page.py` 取數失敗那一塊多印 `st.caption("請稍後再試")` → 本測試轉紅。
    掃描器自身的正負控見本檔上方 `test_掃描涵蓋各種文字元件…`（每種元件塞字都掃得到）。
    """
    at = _render("fetch_fail", _PICKED)
    text = _screen_text(at)
    assert _FAIL_ON_SCREEN in text, "前提不成立：失敗頁沒有印出哪一張表失敗"
    assert [w for w in _REASSURE if w in text] == [], [w for w in _REASSURE if w in text]
    assert [w for w in _REASSURE if w in _raw_texts(at)] == []        # 原始訊息裡也沒有（原文是上游訊息，不是安撫語）
