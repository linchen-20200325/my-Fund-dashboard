# -*- coding: utf-8 -*-
"""🔍「依條件篩選」正式 UI 骨架（F3）的呈現與真實流程測試。**零 FAKE 基金、零假淨值**：全程只有空封包與無資料狀態。

涵蓋：五狀態呈現互不混用；未載入時沒有 N／M／0 檔；條件列新增／填值／刪除／重設；欄位與排序；本機匯入介面停用；
`unwired` 非 FAKE 分支才有本區（預設 FAKE 預覽輸出不變）；零 fixtures、零 I/O、session 鍵只有 `fl_` 系。
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import fund_lookup_support as S
from fund_lookup_support import no_real_network  # noqa: F401 — autouse 網路守衛
from exp_page_support import exp_key_ok, exp_keys
from test_ui_v3_no_engineering_leak_guard import _Visible, leaks
from test_ui_v3_settings_health_page import Env, md
from ui_v3 import app_preview
from ui_v3_fixtures import exp_lookup_fake as fake
from ui_v3.pages import exp_lookup as page
from ui_v3.viewmodels import exp_browse as B
from ui_v3.viewmodels import exp_lookup_wording as W

ROOT = pathlib.Path(__file__).resolve().parents[2]
NOT_LOADED_TEXT = "尚未載入真資料（missing ≠ 0）"      # 客戶 2026-12-03 核定原文（逐字）
_NUMBERS = re.compile(r"\d+\s*檔")
_FORBIDDEN_CLAIMS = re.compile(r"查無|不存在|沒有符合的基金|最佳|推薦|排名|保證|0\s*檔")


def _vis(html: str) -> str:
    v = _Visible()
    v.feed(html)
    return " ".join(v.parts)


def _view(snapshot=None, controls=None):
    return B.build_browse_view(snapshot, controls or B.default_controls())


# ───────── 純函式 HTML：五狀態互不混用 ─────────

def test_the_client_verbatim_not_loaded_sentence_is_exact_and_marked_pending():
    assert W.text("browse_not_loaded") == NOT_LOADED_TEXT
    html = page.browse_state_html(_view(None))
    assert NOT_LOADED_TEXT in html and 'data-state="not_loaded"' in html and 'data-pending-wording="browse_not_loaded"' in html


def test_not_loaded_state_shows_no_counts_no_zero_no_not_matched_claim_and_no_rows():
    html = page.browse_state_html(_view(None)) + page.browse_results_html(_view(None))
    text = _vis(html)
    assert 'data-row="counts"' not in html and 'data-rows="0"' in html
    assert not _NUMBERS.search(text) and not _FORBIDDEN_CLAIMS.search(text.replace("也不代表「沒有符合的基金」", "")), text
    assert "<table" not in html and "<tr" not in html                             # 不畫 0 列的假表頭


def test_each_state_has_its_own_text_and_marker_and_they_never_share_a_sentence():
    snaps = {"not_loaded": None, "loaded_empty": B.BrowseSnapshot(B.SNAPSHOT_LOADED), "load_failed": B.BrowseSnapshot(B.SNAPSHOT_FAILED, "r1"),
             "refused": B.BrowseSnapshot(B.SNAPSHOT_REFUSED, "r2"), "undetermined": B.BrowseSnapshot(B.SNAPSHOT_UNDETERMINED, "r3")}
    texts = {}
    for name, snap in snaps.items():
        html = page.browse_state_html(_view(snap))
        assert f'data-state="{name}"' in html
        texts[name] = re.search(r'data-row="state-line">(.*?)</b>', html, re.S).group(1)
    assert len(set(texts.values())) == 5
    assert "沒有任何基金" in _vis(texts["loaded_empty"]) and "不是資料集為空" in _vis(texts["load_failed"])
    only_loaded = page.browse_state_html(_view(snaps["loaded_empty"]))
    assert 'data-row="counts"' in only_loaded and "尚未設定條件" in only_loaded        # 只有「載入成功」才有 EXP-0 文案（合法真 0）
    for name in ("load_failed", "refused", "undetermined"):
        assert 'data-row="counts"' not in page.browse_state_html(_view(snaps[name]))


def test_reason_code_is_rendered_escaped_and_only_for_failure_states():
    html = page.browse_state_html(_view(B.BrowseSnapshot(B.SNAPSHOT_REFUSED, "<b>x</b>")))
    assert "<b>x</b>" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_condition_notes_explain_each_ineffective_row_and_never_correct_or_hide_it():
    ctl = B.BrowseControls(conditions=(B.ConditionRow(), B.ConditionRow("nav_value"), B.ConditionRow("fund_name", "gt", "x"),
                                       B.ConditionRow("nav_value", "gt", ""), B.ConditionRow("nav_value", "gt", "abc"),
                                       B.ConditionRow("nav_date", "lt", "2026/1/1"), B.ConditionRow("nav_value", "gt", "1")))
    html = page.condition_notes_html(ctl)
    states = re.findall(r'data-cond-state="(\w+)" data-cond-index="(\d+)"', html)
    assert states == [("field_unset", "1"), ("operator_unset", "2"), ("operator_not_allowed", "3"), ("value_missing", "4"),
                      ("value_invalid", "5"), ("value_invalid", "6")]
    text = _vis(html)
    assert "資料未備：數值未填" in text and "數字" in text and "日期（YYYY-MM-DD）" in text and "不自動修正" in text
    assert 'data-effective="1"' in html and "已暫存 1 個有效條件（尚未套用於任何資料）" in text


def test_no_condition_shows_the_approved_empty_sentence_and_no_staged_count():
    html = page.condition_notes_html(B.default_controls())
    assert "尚未設定條件" in html and 'data-note="staged"' not in html


def test_columns_and_sort_notes():
    html = page.columns_notes_html(B.BrowseControls(visible_columns=()), sort_was_reset=True)
    text = _vis(html)
    assert "目前只顯示基金名稱" in text and "排序回到「不排序」" in text and "缺值一律排在最後，不當作 0" in text
    assert 'data-note="sort-reset"' not in page.columns_notes_html(B.default_controls(), sort_was_reset=False)


def test_import_slot_is_disabled_discloses_why_and_promises_no_scan_or_read():
    html = page.import_slot_html(B.LocalImportSlot())
    text = _vis(html)
    assert 'data-enabled="false"' in html and 'data-reason="not_admitted"' in html
    assert "尚未啟用" in text and "不會自動掃描本機或 NAS" in text and "不會讀取、上傳或解析任何檔案" in text


def test_visible_text_has_no_engineering_leak_and_no_ranking_or_advice_words():
    text = _vis(page.browse_title_html() + page.browse_state_html(_view(None)) + page.condition_notes_html(B.default_controls())
                + page.columns_notes_html(B.default_controls(), sort_was_reset=False) + page.browse_results_html(_view(None))
                + page.import_slot_html(B.LocalImportSlot()))
    assert leaks(text) == [], leaks(text)
    assert not re.search(r"最佳|推薦|排名|保證|買進|賣出", text)


# ───────── 原始碼層：零 I/O、零 fixtures、零 file_uploader ─────────

def test_page_source_has_no_file_read_upload_scan_network_or_fixture_reference_in_the_browse_section():
    src = (ROOT / "ui_v3" / "pages" / "exp_lookup.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and (n.name.startswith(("browse_", "condition_", "columns_", "import_slot")) or n.name in
             {"render_browse", "_controls_from_session", "_add_condition", "_remove_condition", "_reset_controls", "_row_keys"})]
    assert {f.name for f in funcs} >= {"render_browse", "browse_state_html", "import_slot_html", "_controls_from_session"}
    code = "\n".join(ast.unparse(f) for f in funcs)
    for banned in ("file_uploader", "open(", "os.", "pathlib", "glob", "listdir", "walk(", "requests", "urlopen", "socket", "subprocess", "fixtures",
                   "exp_lookup_fake", "FAKE", "environ", "secrets", "download_button", "write_text", "to_csv", "pickle"):
        assert banned not in code, banned
    imports = {n.module for f in funcs for n in ast.walk(f) if isinstance(n, ast.ImportFrom)} | {a.name for f in funcs for n in ast.walk(f) if isinstance(n, ast.Import) for a in n.names}
    assert imports <= {"streamlit"}, imports


# ───────── 真實流程（AppTest）：unwired 非 FAKE 分支 ─────────

def _script(mode: str) -> str:
    return (f"import sys\nsys.path.insert(0, {str(ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview.EXP_SOURCE_MODE = {mode!r}\napp_preview.main()\n")


def _unwired(monkeypatch):
    monkeypatch.setattr(app_preview, "EXP_SOURCE_MODE", app_preview.EXP_SOURCE_MODE)      # 腳本會改模組常數：先登記還原
    touched = []
    monkeypatch.setattr(fake, "make_loader", lambda: touched.append("loader") or (lambda q: touched.append(q) or {}))
    monkeypatch.setattr(fake, "make_nav_loader", lambda: touched.append("nav") or (lambda q: touched.append(q) or None))
    env = Env(monkeypatch)
    return env, env.visit(env.session(_script("unwired")), "exp"), touched


def test_the_default_exp_page_is_the_unwired_skeleton_with_no_fake(monkeypatch):
    assert app_preview.EXP_SOURCE_MODE == "unwired"
    env = Env(monkeypatch)
    at = env.visit(env.session(), "exp")                          # 不傳任何模式：就是產品預設
    assert not at.exception, at.exception
    text = md(at)
    assert NOT_LOADED_TEXT in _vis(text) and 'data-block="browse-state"' in text and 'data-tag="fake"' not in text and fake.FAKE_NAME not in text


def test_unwired_page_shows_the_client_sentence_and_the_whole_skeleton_with_no_fund_data(monkeypatch):
    env, at, touched = _unwired(monkeypatch)
    assert not at.exception, at.exception
    text, vis = md(at), _vis(md(at))
    assert NOT_LOADED_TEXT in vis and 'data-block="browse-state" data-state="not_loaded"' in text
    for block in ('data-block="cond-title"', 'data-block="cols-title"', 'data-block="results"', 'data-block="import-slot"'):
        assert block in text, block
    assert touched == [] and env.calls == 0                                           # fixtures 一次都沒建立；沒有取市場資料
    assert 'data-note="sort-reset"' not in text and 'data-note="only-name"' not in text            # 初始狀態：不排序且全欄顯示，不得出現任何「已重設」說明
    assert 'data-tag="fake"' not in text and 'data-block="page-fake"' not in text and fake.FAKE_NAME not in text
    assert 'data-row="counts"' not in text and not _NUMBERS.search(vis.replace("12 個月", ""))
    assert not _FORBIDDEN_CLAIMS.search(vis.replace("也不代表「沒有符合的基金」", "")), vis
    assert [b.key for b in at.button if b.disabled] == [page.KEY_BROWSE_IMPORT]       # 唯一停用的鈕＝本機匯入
    assert all(exp_key_ok(k) for k in exp_keys(at)), exp_keys(at)



def test_add_fill_remove_and_reset_conditions_update_notes_without_any_data_effect(monkeypatch):
    env, at, touched = _unwired(monkeypatch)
    at.button(key="fl_bc_add").click().run()
    at.button(key="fl_bc_add").click().run()
    assert not at.exception, at.exception
    assert sorted(k for k in at.session_state.filtered_state if k.startswith("fl_bc_field_")) == ["fl_bc_field_0", "fl_bc_field_1"]
    vis = _vis(md(at))
    assert "第 1 列：尚未選擇欄位" in vis and "第 2 列：尚未選擇欄位" in vis
    at.selectbox(key="fl_bc_field_0").select("nav_value").run()
    at.selectbox(key="fl_bc_op_0").select("gt").run()
    assert "第 1 列：資料未備：數值未填" in _vis(md(at))
    at.text_input(key="fl_bc_val_0").input("abc").run()
    assert "第 1 列：條件數值不是有效的數字" in _vis(md(at))
    at.text_input(key="fl_bc_val_0").input("12.5").run()
    vis = _vis(md(at))
    assert "已暫存 1 個有效條件（尚未套用於任何資料）" in vis and NOT_LOADED_TEXT in vis and 'data-row="counts"' not in md(at)   # 有條件也不出現 N／M
    at.button(key="fl_bc_rm_0").click().run()
    assert "fl_bc_field_0" not in at.session_state.filtered_state and "第 1 列：尚未選擇欄位" in _vis(md(at))             # 刪除第一列後，原第二列成為第 1 列
    at.button(key="fl_bc_reset").click().run()
    assert not at.exception, at.exception
    assert not any(k.startswith("fl_bc_field_") for k in at.session_state.filtered_state)
    assert "尚未設定條件" in _vis(md(at)) and 'data-note="staged"' not in md(at)
    assert touched == [] and env.calls == 0 and all(exp_key_ok(k) for k in exp_keys(at))


def test_operator_not_allowed_row_is_kept_and_explained(monkeypatch):
    env, at, _ = _unwired(monkeypatch)
    at.button(key="fl_bc_add").click().run()
    at.selectbox(key="fl_bc_field_0").select("ccy").run()
    at.selectbox(key="fl_bc_op_0").select("gt").run()
    at.text_input(key="fl_bc_val_0").input("x").run()
    assert "這個欄位不支援所選的比較方向" in _vis(md(at)) and 'data-effective' not in md(at)


def test_columns_sort_hide_sort_field_resets_note_and_empty_columns_note(monkeypatch):
    env, at, _ = _unwired(monkeypatch)
    assert at.multiselect(key=page.KEY_BROWSE_COLS).value == list(B.FIELD_KEYS) and at.selectbox(key=page.KEY_BROWSE_SORT).value == page.SORT_NONE
    at.selectbox(key=page.KEY_BROWSE_SORT).select("nav_value").run()
    assert 'data-note="sort-reset"' not in md(at)
    at.multiselect(key=page.KEY_BROWSE_COLS).unselect("nav_value").run()
    assert not at.exception, at.exception
    assert 'data-note="sort-reset"' in md(at) and "排序回到「不排序」" in _vis(md(at))
    at.multiselect(key=page.KEY_BROWSE_COLS).set_value([]).run()
    assert "目前只顯示基金名稱" in _vis(md(at))
    at.button(key="fl_bc_reset").click().run()
    assert at.multiselect(key=page.KEY_BROWSE_COLS).value == list(B.FIELD_KEYS) and at.selectbox(key=page.KEY_BROWSE_SORT).value == page.SORT_NONE
    assert at.selectbox(key=page.KEY_BROWSE_DIR).value == "asc"


def test_lookup_form_and_browse_section_coexist_and_a_lookup_does_not_change_the_browse_state(monkeypatch):
    env, at, touched = _unwired(monkeypatch)
    at.text_input(key=page.KEY_INPUT).set_value("ABC123")
    at.button[0].click()
    at.run()
    assert not at.exception, at.exception
    text = md(at)
    assert 'data-state="not_wired"' in text and 'data-block="browse-state" data-state="not_loaded"' in text   # 單檔入口尚未接線＋下區未載入：各自獨立
    assert touched == []


def test_every_browse_session_key_is_in_the_fl_namespace_and_nothing_persists(monkeypatch):
    env, at, _ = _unwired(monkeypatch)
    at.button(key="fl_bc_add").click().run()
    at.selectbox(key="fl_bc_field_0").select("nav_value").run()
    keys = exp_keys(at)
    assert all(exp_key_ok(k) for k in keys), keys
    assert {k for k in keys if k.startswith("fl_bc_")} >= {page.KEY_BROWSE_IDS, page.KEY_BROWSE_COLS, page.KEY_BROWSE_SORT}


def test_negative_control_exp_key_guard_still_rejects_lookalike_session_keys():
    """D3 暗色切片：`exp_key_ok` 新增的 Shell 外觀鍵例外是**精確等於**，相近名稱、大小寫變體、前綴一律仍被擋（守衛未放寬成前綴規則）。"""
    from exp_page_support import exp_key_ok

    assert exp_key_ok("ui_v3_theme_mode") and exp_key_ok("ob_bundle") and exp_key_ok("fl_x")
    for bad in ("ui_v3_theme_mode2", "UI_V3_THEME_MODE", "ui_v3_theme", "ui_v3_theme_mode_x", "theme", "ob_bundle2", "x_ui_v3_theme_mode"):
        assert not exp_key_ok(bad), bad


def test_exp_key_guard_allows_only_shadow_of_fl_keys_with_negative_controls():
    """D-F3 接線：影子鍵例外只放行「`uv3_keep__` ＋ `fl_` 系 key」；任意 `uv3_keep__x`、他頁鍵的影子、巢狀影子、前綴變體、大小寫變體一律擋。"""
    from exp_page_support import exp_key_ok

    assert exp_key_ok("uv3_keep__fl_bc_cols") and exp_key_ok("uv3_keep__fl_query_input")
    for bad in ("uv3_keep__x", "uv3_keep__uv3_mkt_view", "uv3_keep__uv3_keep__fl_x", "uv3_keep_fl_x", "UV3_KEEP__fl_x", "uv3_keep__", "xuv3_keep__fl_x"):
        assert not exp_key_ok(bad), bad
