# -*- coding: utf-8 -*-
"""畫面層內部備註外露守衛｜渲染（slow lane）部分：用 AppTest 把畫面真的渲染出來，抽出使用者看得到的字再套禁詞表。
#1296 `NOTE-LEAK-GUARD`（承 `NOTE-LEAK-1364` #7426933290）。禁詞表／白名單在 `screen_text_terms.py`（單一常數檔）。

範圍：ui_v3 的 🌍（正常、台股取數失敗、美股缺值、VIX 取數失敗）／💼／🤖／🔍（初始、送出一檔查詢後）／⚙️（無快照、有快照）；
ui_v2 `tests/ui_v2/_plain_scan.py::SCRIPTS` 全部正式模式情境（五頁，含設定頁「進階診斷」）。
抽字用 `_plain_scan.screen_texts`（Markdown／Caption 去標籤後的文字＋title 屬性、元件 label／help／placeholder／選項、展開區標題）。

缺 streamlit：誠實 skip（不是綠）；靜態那一半（`test_screen_text_static.py`）仍會跑。
⚠️ 渲染只涵蓋上列情境；沒渲染到的狀態（例如 💼 有資料路徑）由靜態那一半以字樣表文字補（但動態組出的句子看不到）。
"""

import pathlib
import sys

import pytest

pytest.importorskip("streamlit", reason="缺 streamlit：渲染守衛無法執行（靜態那一半仍會跑；這個 skip 不代表畫面乾淨）")

pytestmark = pytest.mark.slow

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _p in (str(_HERE), str(_ROOT), str(_ROOT / "tests"), str(_ROOT / "tests" / "ui_v2"), str(_ROOT / "tests" / "ui_v3"),
           str(_ROOT / "tests" / "fixtures")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _plain_scan as SCAN  # noqa: E402
import screen_text_checks as C  # noqa: E402
import screen_text_terms as T  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

_HEAD = f"""
import sys
sys.path[:0] = {[str(_ROOT), str(_ROOT / 'tests' / 'ui_v3'), str(_ROOT / 'tests'), str(_ROOT / 'tests' / 'fixtures')]!r}
"""


def _mkt(view_kwargs: str, body: str = "m._render_mkt()") -> str:
    """🌍 腳本。AppTest 在**同一個行程**執行腳本字串，所以 `adapter.load` 的覆寫必須在腳本結束時還原（BL-0606：
    舊版永久覆寫，污染同一 pytest 行程內後面的 `tests/ui_v3/test_ui_v3_market_page_adapter.py`）。try/finally：腳本丟例外也還原。"""
    indented = "\n".join("    " + ln for ln in body.splitlines())
    return _HEAD + f"""
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
_orig_load = adapter.load
adapter.load = lambda sources: (ms.view(**{view_kwargs}), ms.table())
try:
    from ui_v3 import app_preview as m
{indented}
finally:
    adapter.load = _orig_load
"""


_V3 = _HEAD + "from ui_v3 import app_preview as m\n"
V3_SCRIPTS = {
    "v3 🌍 正常": _mkt("{}"),
    "v3 🌍 台股取數失敗": _mkt('{"tw": "error"}'),
    "v3 🌍 美股缺值": _mkt('{"us": "missing"}'),
    "v3 🌍 VIX取數失敗": _mkt('{"vx": "error"}'),
    "v3 💼": _V3 + "m._render_ast()\n",
    "v3 🤖": _V3 + "m._render_ai()\n",
    "v3 🔍 初始": _V3 + "m._render_exp()\n",
    "v3 ⚙️ 無快照": _V3 + "m._render_set({})\n",
    # 先跑一次 🌍（留下 session 快照；暫時把 Status Bar 換成空函式，避免同一個 widget key 在同一次執行畫兩次），再畫 ⚙️。
    "v3 ⚙️ 有快照": _mkt("{}", "from ui_v3.pages import chrome as _c\n_real = _c.render_status\n"
                          "_c.render_status = lambda *a, **k: None\nm._render_mkt()\n_c.render_status = _real\n"
                          "m._render_set({})"),
}


def _run(script: str, *, exp_submit: str = None):
    at = AppTest.from_string(script, default_timeout=90)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    if exp_submit is not None:
        from ui_v3.pages import exp_lookup as page

        at.text_input(key=page.KEY_INPUT).set_value(exp_submit)
        at.button[0].click()
        at.run()
        assert not at.exception, [e.value for e in at.exception]
    return at


def _texts(at):
    return [" ".join(t.split()) for t in SCAN.screen_texts(at)]


@pytest.fixture(scope="module")
def screens():
    out = {}
    for name, script in V3_SCRIPTS.items():
        out[name] = _texts(_run(script))
    out["v3 🔍 送出一檔查詢後"] = _texts(_run(V3_SCRIPTS["v3 🔍 初始"], exp_submit="0050"))
    for page, scripts in SCAN.SCRIPTS.items():
        for name, script in scripts.items():
            out[f"v2 {page}-{name}"] = _texts(_run(script))
    return out


def test_每個情境都真的渲染出文字_不是空掃(screens):
    assert len(screens) >= 9 + 1 + 20
    thin = {k: len(v) for k, v in screens.items() if len(v) < 3}
    assert thin == {}, thin


def test_畫面文字沒有內部備註外露(screens):
    leaks = []
    for name, texts in screens.items():
        for t in texts:
            hits = C.find_leaks(t)
            if hits:
                leaks.append((name, hits, t[:140]))
    assert leaks == [], leaks


def test_白名單不過期_每一列render_required都在畫面上找得到(screens):
    blob = "\n".join(t for texts in screens.values() for t in texts)
    stale = [(e.id, e.sentence[:50]) for e in T.MAINTAINED + T.PENDING_RULING if e.render_required and not C.on_screen(e, blob)]
    assert stale == [], f"白名單過期（字樣已改或已刪；裁決後請把該列移除）：{stale}"


def test_source與note欄不在任何畫面文字上(screens):
    srcs = C.source_strings(C.collect_wording())
    assert len(srcs) > 20
    hit = [(name, s[:60]) for name, texts in screens.items() for t in texts for s in srcs if s in t]
    assert hit == [], hit


def test_負控_畫面多一句HOLD或DEC_守衛必紅(screens):
    """把一句新的內部字樣加進某一頁的畫面文字 → 檢查器必須抓到（守衛不是空轉）。"""
    for extra in ("建議 HOLD", "依 DEC-1 辦理"):
        polluted = screens["v3 🤖"] + [extra]
        assert any(C.find_leaks(t) for t in polluted), extra


# ───────── BL-0606：腳本不得把 ui_v3.adapters.market_page.load 永久覆寫（污染同行程後續測試）─────────

def test_market_page_load_is_restored_after_the_mkt_script_runs():
    from ui_v3.adapters import market_page as adapter

    original = adapter.load
    _run(_mkt("{}"))
    assert adapter.load is original, "🌍 腳本結束後 market_page.load 不是原函式（BL-0606：測試間污染）"


def test_market_page_load_is_restored_even_when_the_script_raises():
    from ui_v3.adapters import market_page as adapter

    original = adapter.load
    at = AppTest.from_string(_mkt("{}", "raise RuntimeError('boom')"), default_timeout=90)
    at.run()
    assert at.exception, "負控：腳本本體確實丟了例外"
    assert adapter.load is original


def test_negative_control_old_permanent_override_would_be_detected():
    """舊寫法（永久覆寫、不還原）：守衛的判定方式必須報得出來。"""
    from ui_v3.adapters import market_page as adapter

    original = adapter.load
    old_style = _HEAD + "\nfrom ui_v3.adapters import market_page as adapter\nadapter.load = lambda sources: None\n"
    try:
        AppTest.from_string(old_style, default_timeout=90).run()
        assert adapter.load is not original
    finally:
        adapter.load = original
