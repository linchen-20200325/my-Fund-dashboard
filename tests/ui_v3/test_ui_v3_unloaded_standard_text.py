# -*- coding: utf-8 -*-
"""G5：ui_v3「資料尚未載入／尚未接線」標準提示句（客戶 2026-12-04 核准；#1296 #7407544898／#7409842452）。

固定的事實（皆有負控）：
1. `viewmodels.unloaded.UNLOADED_TEXT` 與 `ui_v2/unloaded.py::UNLOADED_TEXT` 逐字相同（ui_v3 不得 import ui_v2，故以原始碼文字比對）。
2. 💼 只有 A00 的「來源尚未接線」帶標準句（並如實標「匯入尚未啟用，不會讀取任何檔案」）；其餘來源狀態（未選定／讀取失敗／無法判定／
   完整無持倉／部分／完整）不帶。
3. 🔍：查詢結果只有「尚未接線」帶標準句；未查詢／拒收（BLOCKED）／取數失敗不帶。下方「依條件篩選」只有 NOT_LOADED 帶；
   合法空結果／載入失敗／拒收／無法判定不帶。🔍 既有停用匯入鈕與說明照舊。
4. 🤖 在「尚未接線」帶標準句（並標匯入尚未啟用）；🌍 與 ⚙️ 沒有「尚未載入」狀態字樣被改動（⚙️「尚未評估」有自己的準確指引：先到市場頁）。
⚠️ AppTest 不載入瀏覽器 CSS；390／1280 版面見瀏覽器實測（NOT 本檔）。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from test_ui_v3_settings_health_page import Env, md  # noqa: E402

from ui_v3 import app_preview  # noqa: E402
from ui_v3.adapters.fund_lookup import LookupSourceError, lookup_fund, lookup_unwired, not_queried  # noqa: E402
from ui_v3.pages import assets as assets_page  # noqa: E402
from ui_v3.pages import exp_lookup as exp  # noqa: E402
from ui_v3.pages import unloaded_note  # noqa: E402
from ui_v3.viewmodels import assets_page as avm  # noqa: E402
from ui_v3.viewmodels import exp_browse as B  # noqa: E402
from ui_v3.viewmodels import unloaded as U  # noqa: E402
from ui_v3.viewmodels.fund_lookup import LookupState  # noqa: E402

_STD = "⬜ 尚未載入合法真資料，請先匯入本機檔案或等待資料源放行。"
_IMPORT_NOTE = "匯入尚未啟用，不會讀取任何檔案。"


# ───────── 1. 與 ui_v2 逐字相同 ─────────

def test_standard_text_is_verbatim_and_equal_to_the_ui_v2_constant():
    assert U.UNLOADED_TEXT == _STD and U.IMPORT_DISABLED_NOTE == _IMPORT_NOTE
    src = (_ROOT / "ui_v2" / "unloaded.py").read_text(encoding="utf-8")
    m = re.search(r'^UNLOADED_TEXT\s*=\s*"([^"]*)"', src, re.M)
    assert m and m.group(1) == U.UNLOADED_TEXT                      # 與 ui_v2 常數逐字相等
    assert not (_ROOT / "ui_v3" / "viewmodels" / "unloaded.py").read_text(encoding="utf-8").count("ui_v2 import")   # 不 import ui_v2


def test_note_html_is_escaped_and_import_note_is_opt_in():
    assert unloaded_note.unloaded_note_html().count(_STD) == 1 and _IMPORT_NOTE not in unloaded_note.unloaded_note_html()
    assert _IMPORT_NOTE in unloaded_note.unloaded_note_html(import_note=True)
    assert 'data-block="unloaded-standard"' in unloaded_note.unloaded_note_html()


# ───────── 2. 💼 只有來源尚未接線 ─────────

def _a00(state: str):
    key = avm._A00_STATUS_KEY[state]
    cause = "market_basis_blocked" if state == avm.SRC_NOT_READ else None
    code = "x" if state == avm.SRC_READ_FAILED else None
    return avm.A00Status(source_state=state, status_key=key, failure_code=code, cause_key=cause)


def _check_ast():
    for state in avm.SOURCE_STATES:
        html = assets_page.a00_html(_a00(state))
        if state == avm.SRC_NOT_WIRED:
            assert html.count(_STD) == 1 and _IMPORT_NOTE in html, state
        else:
            assert _STD not in html and _IMPORT_NOTE not in html, state


def test_assets_a00_standard_text_only_for_not_wired():
    _check_ast()


def test_assets_a10_cause_reference_does_not_carry_the_standard_text():
    assert _STD not in assets_page._same_as_source_html(avm.SRC_NOT_WIRED)


# ───────── 3. 🔍 ─────────

def _lookup_views():
    def boom(_q):
        raise LookupSourceError()

    return {
        LookupState.NOT_QUERIED: not_queried(),
        LookupState.NOT_WIRED: lookup_unwired("0050"),
        LookupState.SOURCE_FAILED: lookup_fund(boom, "0050"),
        LookupState.BLOCKED: lookup_unwired("<script>alert(1)</script>"),
    }


def _check_exp_cards():
    views = _lookup_views()
    assert views[LookupState.BLOCKED].state is LookupState.BLOCKED and views[LookupState.NOT_WIRED].state is LookupState.NOT_WIRED
    for state, view in views.items():
        html = exp.lookup_card_html(view)
        if state is LookupState.NOT_WIRED:
            assert html.count(_STD) == 1, state
        else:
            assert _STD not in html, state


def test_exp_lookup_card_standard_text_only_for_not_wired():
    _check_exp_cards()


def _browse_view(snap):
    return B.build_browse_view(snap, B.default_controls())


def _check_exp_browse():
    snaps = {B.BrowseState.NOT_LOADED: None, B.BrowseState.LOADED_EMPTY: B.BrowseSnapshot(B.SNAPSHOT_LOADED),
             B.BrowseState.LOAD_FAILED: B.BrowseSnapshot(B.SNAPSHOT_FAILED, "r1"), B.BrowseState.REFUSED: B.BrowseSnapshot(B.SNAPSHOT_REFUSED, "r2"),
             B.BrowseState.UNDETERMINED: B.BrowseSnapshot(B.SNAPSHOT_UNDETERMINED, "r3")}
    for state, snap in snaps.items():
        view = _browse_view(snap)
        assert view.state is state
        html = exp.browse_state_html(view)
        if state is B.BrowseState.NOT_LOADED:
            assert html.count(_STD) == 1 and "尚未載入真資料（missing ≠ 0）" in html, state     # 客戶核定原文照舊
        else:
            assert _STD not in html, state


def test_exp_browse_standard_text_only_for_not_loaded_and_original_wording_is_kept():
    _check_exp_browse()


def test_exp_existing_disabled_import_slot_and_note_are_unchanged():
    html = exp.import_slot_html(B.LocalImportSlot())
    assert 'data-enabled="false"' in html and "尚未啟用" in html and _STD not in html


# ───────── 4. AppTest：五頁各自的實際畫面 ─────────

def _script_modes(**modes) -> str:
    sets = "".join(f"app_preview.{k} = {v!r}\n" for k, v in modes.items())
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\n{sets}app_preview.main()\n"


def _restore_modes(monkeypatch):
    for name in ("AI_SOURCE_MODE", "AST_SOURCE_MODE", "EXP_SOURCE_MODE"):
        monkeypatch.setattr(app_preview, name, getattr(app_preview, name))


def _visit_all(monkeypatch):
    env = Env(monkeypatch)
    _restore_modes(monkeypatch)
    at = env.session(_script_modes(AI_SOURCE_MODE="unwired", AST_SOURCE_MODE="unwired", EXP_SOURCE_MODE="unwired"))
    seen = {}
    for slug in ("mkt", "ast", "exp", "ai", "set"):
        at = env.visit(at, slug)
        assert not at.exception, (slug, at.exception)
        seen[slug] = md(at)
    return seen


def test_apptest_each_page_standard_text_counts(monkeypatch):
    seen = _visit_all(monkeypatch)
    assert seen["ast"].count(_STD) == 1 and _IMPORT_NOTE in seen["ast"]
    assert seen["ai"].count(_STD) == 1 and _IMPORT_NOTE in seen["ai"]
    assert seen["exp"].count(_STD) == 1                       # 剛進頁＝未查詢（不帶）＋下方篩選區 NOT_LOADED（帶一次）
    assert 'data-block="import-slot"' in seen["exp"] or "匯入本機檔案" in seen["exp"] or "尚未啟用" in seen["exp"]
    assert _STD not in seen["mkt"] and _STD not in seen["set"]       # 🌍／⚙️ 不改（⚙️「尚未評估」有自己的準確指引）
    assert "尚未評估" in seen["set"]


def test_mutation_removing_the_standard_text_turns_the_checks_red(monkeypatch):
    """負控：把標準句抽掉（置空）→ 各頁檢查必紅；還原後綠。"""
    import ui_v3.pages.exp_lookup as exp_mod
    monkeypatch.setattr(U, "UNLOADED_TEXT", "")
    monkeypatch.setattr(unloaded_note, "UNLOADED_TEXT", "")
    monkeypatch.setattr(exp_mod, "UNLOADED_TEXT", "")
    for check in (_check_exp_cards, _check_exp_browse):
        with pytest.raises(AssertionError):
            check()
    with pytest.raises(AssertionError):
        assert unloaded_note.unloaded_note_html().count(_STD) == 1


def test_mutation_putting_the_standard_text_on_other_states_turns_the_checks_red(monkeypatch):
    orig = exp.browse_state_html
    monkeypatch.setattr(exp, "browse_state_html", lambda v: orig(v) + _STD)       # 每個狀態都帶 → 非 NOT_LOADED 的檢查必紅
    with pytest.raises(AssertionError):
        _check_exp_browse()
    orig_a = assets_page.a00_html
    monkeypatch.setattr(assets_page, "a00_html", lambda a: orig_a(a) + _STD)
    with pytest.raises(AssertionError):
        _check_ast()


def test_mutation_removing_the_standard_text_from_the_ast_and_ai_pages_turns_the_apptest_red(monkeypatch):
    from ui_v3.pages import ai as ai_page
    monkeypatch.setattr(assets_page, "unloaded_note_html", lambda **kw: "")
    monkeypatch.setattr(ai_page, "unloaded_note_html", lambda **kw: "")
    with pytest.raises(AssertionError):
        test_apptest_each_page_standard_text_counts(monkeypatch)
