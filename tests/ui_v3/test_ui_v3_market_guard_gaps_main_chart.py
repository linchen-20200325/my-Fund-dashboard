# -*- coding: utf-8 -*-
"""O（非作者 QA）市場頁守衛缺口 (i)：8:4 版位的頁級適用條件。

規格（以 #1435 留言 c7513683055＝P 對 S0／r06 全文的判定為準）：`docs/design/new_ui2_current_target_r06_2026_12_07.md` §2
（「8:4 只在該頁有主圖／側重點時適用，無則不強加」；客戶 `c7480646034` A2）、`docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md` §2 第 3 列與「8:4 適用條件」段。

**「不強加」是頁級條件（頁有沒有主圖／側重點），不是「資料空就改版面」**：
- 市場頁恆有主圖位；資料全失敗的空態**仍維持 8:4**（左欄空態列、右欄依據卡 MKT-1～3 照畫、順序不變），與契約一致。本檔**沒有**、也不得寫「無主圖／主圖缺值 → 非 8:4」。
- 頁級「無主圖」的頁（依 S0 的 AI2 讀法＝標的、持有；該讀法自註可被客戶推翻）不得強加 8:4。實作事實（`git grep` 實測）：全 `ui_v3` 只有 `pages/mkt.py` 用 `st.columns([8, 4])`。
  本檔把這個事實鎖成守衛（AST 掃描 `ui_v3/**/*.py`＋持有 unwired 頁與標的結果頁的執行期掃描）。

**NV（未驗／契約沒有）**：產品裡沒有「這一頁有沒有主圖」的頁級屬性或登錄欄位可供測試讀取——所以「哪些頁算無主圖頁」只能用「現況只有市場頁有 8:4」的事實加上 AI2 讀法來鎖，
**不是契約逐頁清單**；日後若標的／持有出現真主圖，須客戶 Gate 後同步改本檔的 `PAGES_WITH_MAIN_CHART`。Cloud／視覺未驗。

突變（皆在測試內現編，不改產品檔）：
- M1 把「有無主圖」判定恆為無圖（`primary_chart_html` 恆回 None）→「有主圖」守衛必須紅。
- M2 把判定恆為有圖（無資料時回假 svg）→「空態」守衛必須紅（會畫出假圖）。
- M5 在 AST 層對「別的檔也用 columns([8, 4])」的合成原始碼 → 必須紅；M6 在執行期讓持有頁多包一個 `st.columns([8, 4])` → 必須紅。
- 每個突變測試先在同一 run 內證明未突變基線為綠（還原＝綠）。
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import mkt
from ui_v3.viewmodels import preview_wording as W

_ROOT = Path(__file__).resolve().parents[2]
APP = str(_ROOT / "ui_v3" / "app_preview.py")
_EVIDENCE = ("MKT-1", "MKT-2", "MKT-3")
#: 現況只有市場頁有主圖＋8:4（NV：不是契約逐頁清單，見檔頭）。值是 repo 相對路徑。
PAGES_WITH_MAIN_CHART = frozenset({"ui_v3/pages/mkt.py"})
_FAKE_SVG = '<svg class="uv3-chart" role="img" aria-label="假圖"></svg>'


# ───────────────────────── 量測：頂層欄 ─────────────────────────

def _codes(node) -> list:
    found = []
    for c in getattr(node, "children", {}).values():
        if getattr(c, "type", None) == "markdown":
            found += re.findall(r'data-card="(MKT-\d)"', str(c.value))
        found += _codes(c)
    return found


def _texts(node) -> list:
    out = []
    for c in getattr(node, "children", {}).values():
        if getattr(c, "type", None) == "markdown":
            out.append(str(c.value))
        out += _texts(c)
    return out


def _top_columns(at) -> list:
    """頁面頂層（at.main 直屬）中子節點全是 column、且 ≥2 欄者 → [(權重, 依據卡代碼, 含主圖 svg, 含空態列)]；找不到回 []（巢狀欄不算）。"""
    chart_empty = W.text("chart_empty")
    for box in at.main.children.values():
        kids = list(getattr(box, "children", {}).values())
        if len(kids) >= 2 and all(getattr(k, "type", None) == "column" for k in kids):
            rows = []
            for k in kids:
                texts = _texts(k)
                rows.append((k.proto.weight, tuple(_codes(k)), any("uv3-chart" in t for t in texts), any(chart_empty in t for t in texts)))
            return rows
    return []


def _is_84(w0, w1) -> bool:
    return abs(w0 - 8 / 12) < 1e-6 and abs(w1 - 4 / 12) < 1e-6


def _common(cols) -> list:
    out = []
    if len(cols) != 2:
        return [("頂層欄數不是 2", len(cols))]
    if not _is_84(cols[0][0], cols[1][0]):
        out.append(("欄寬不是 8:4", cols[0][0], cols[1][0]))
    (_, main_codes, _, _), (_, side_codes, _, _) = cols
    if tuple(c for c in side_codes if c in _EVIDENCE) != _EVIDENCE:
        out.append(("依據卡不在右欄、消失或順序改變", side_codes))
    if any(c in _EVIDENCE for c in main_codes):
        out.append(("依據卡殘留在左欄", main_codes))
    return out


def with_chart_violations(cols: list) -> list:
    """有主圖：頂層 8:4、主圖（svg）在左欄且右欄沒有、沒有空態列、依據卡 MKT-1～3 在右欄且順序不變。"""
    out = _common(cols)
    if len(cols) == 2:
        if not cols[0][2] or cols[1][2]:
            out.append(("有資料時主圖必須在左 8 欄且右欄沒有", cols[0][2], cols[1][2]))
        if cols[0][3]:
            out.append(("有資料卻畫了空態列",))
    return out


def empty_state_violations(cols: list) -> list:
    """市場頁空態（資料全失敗＝無任何畫線序列）：**仍是 8:4**（契約：市場頁恆有主圖位；不是「資料空就換版面」）。
    左欄是空態列、任何欄都沒有假 svg；依據卡不消失、不誤置、順序不變。"""
    out = _common(cols)
    if len(cols) == 2:
        if cols[0][2] or cols[1][2]:
            out.append(("空態卻畫出 svg 圖", cols[0][2], cols[1][2]))
        if not cols[0][3] or cols[1][3]:
            out.append(("空態列必須且只能在左欄（圖卡位置）", cols[0][3], cols[1][3]))
    return out


# ───────────────────────── 頁級：8:4 只在有主圖的頁（AST） ─────────────────────────

def _has_84_columns(source: str) -> bool:
    """原始碼裡有沒有 `<x>.columns([8, 4])`（第一個參數是兩元素字面 list／tuple、值恰為 8 與 4）。"""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "columns" and node.args:
            arg = node.args[0]
            if isinstance(arg, (ast.List, ast.Tuple)) and [getattr(e, "value", None) for e in arg.elts] == [8, 4]:
                return True
    return False


def page_level_84_violations(sources: dict) -> list:
    """`sources`＝{repo 相對路徑: 原始碼}。8:4 只准出現在 `PAGES_WITH_MAIN_CHART`；也要求主圖頁本身仍有（否則掃描空轉）。"""
    out = [("無主圖頁強加 8:4", path) for path, src in sorted(sources.items()) if path not in PAGES_WITH_MAIN_CHART and _has_84_columns(src)]
    for path in PAGES_WITH_MAIN_CHART:
        if not _has_84_columns(sources.get(path, "")):
            out.append(("主圖頁沒有 8:4（掃描空轉或版位被改）", path))
    return out


def _repo_sources() -> dict:
    return {str(p.relative_to(_ROOT)): p.read_text(encoding="utf-8") for p in sorted((_ROOT / "ui_v3").rglob("*.py"))}


def test_only_pages_with_a_main_chart_use_8_4_columns_static():
    sources = _repo_sources()
    assert len(sources) > 20                                                   # 掃描範圍不是空的
    assert page_level_84_violations(sources) == []


def test_mutation_M5_another_page_file_forcing_8_4_is_flagged():
    sources = _repo_sources()
    assert page_level_84_violations(sources) == []                             # 基線綠
    bad = dict(sources, **{"ui_v3/pages/exp_lookup.py": sources["ui_v3/pages/exp_lookup.py"] + "\n_x = st.columns([8, 4])\n"})
    assert page_level_84_violations(bad) == [("無主圖頁強加 8:4", "ui_v3/pages/exp_lookup.py")]
    bad2 = dict(sources, **{"ui_v3/pages/assets.py": sources["ui_v3/pages/assets.py"] + "\n_x = st.columns((8, 4))\n"})
    assert page_level_84_violations(bad2)                                      # tuple 寫法也抓
    gone = dict(sources, **{"ui_v3/pages/mkt.py": sources["ui_v3/pages/mkt.py"].replace("st.columns([8, 4])", "st.columns([1, 1])")})
    assert page_level_84_violations(gone)                                      # 主圖頁的 8:4 被拿掉也報（掃描不空轉）
    assert not _has_84_columns("x = st.columns([8, 4, 1])") and not _has_84_columns("x = st.columns(4)")   # 負對照：非 8:4 不誤報


# ───────────────────────── 頁級：執行期（持有 unwired 頁、標的結果頁） ─────────────────────────

_ASSETS_SCRIPT = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview._render_ast_unwired()\n"
_EXP_SCRIPT = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})\n"
               "import ui_v3_fixtures.exp_lookup_fake as fake\nfrom ui_v3.adapters.exp_nav import load_exp_nav\nfrom ui_v3.adapters.fund_lookup import lookup_fund\n"
               "from ui_v3.pages import exp_lookup as R\nR.render_card(lookup_fund(fake.make_loader(), 'FAKE-ZZC1'), nav=load_exp_nav(fake.make_nav_loader(), 'FAKE-ZZC1'))\n")


def _any_84_container(at) -> bool:
    def walk(node):
        kids = list(getattr(node, "children", {}).values())
        if len(kids) == 2 and all(getattr(k, "type", None) == "column" for k in kids) and _is_84(kids[0].proto.weight, kids[1].proto.weight):
            return True
        return any(walk(k) for k in kids)
    return walk(at.main)


@pytest.mark.parametrize("script", [_ASSETS_SCRIPT, _EXP_SCRIPT], ids=["持有(unwired)", "標的(結果)"])
def test_pages_without_a_main_chart_render_no_8_4_container(script):
    at = streamlit_testing.AppTest.from_string(script, default_timeout=60).run()
    assert not at.exception
    assert any("uv3" in str(m.value) or "fl-" in str(m.value) for m in at.markdown)   # 頁真的有渲染（不是空跑）
    assert not _any_84_container(at)


def test_mutation_M6_wrapping_the_holdings_page_in_8_4_columns_is_flagged(monkeypatch):
    from ui_v3.pages import assets
    base = streamlit_testing.AppTest.from_string(_ASSETS_SCRIPT, default_timeout=60).run()
    assert not _any_84_container(base)                                         # 基線綠
    real = assets.render

    def forced(model):
        import streamlit as st
        left, right = st.columns([8, 4])
        with left:
            real(model)
        with right:
            st.markdown("x")

    monkeypatch.setattr(assets, "render", forced)
    mutated = streamlit_testing.AppTest.from_string(_ASSETS_SCRIPT, default_timeout=60).run()
    assert not mutated.exception and _any_84_container(mutated)
    monkeypatch.undo()
    assert not _any_84_container(streamlit_testing.AppTest.from_string(_ASSETS_SCRIPT, default_timeout=60).run())   # 還原＝綠


# ───────────────────────── 市場頁：有主圖＝規格；空態仍 8:4 ─────────────────────────

def _run(monkeypatch, *, no_data: bool, patch=None):
    kw = dict(tw="error", us="error", vx="error") if no_data else {}
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(**kw), ms.table()))
    if patch:
        patch(monkeypatch)
    at = streamlit_testing.AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    return _top_columns(at)


def test_market_with_main_chart_is_8_4_chart_left_evidence_right(monkeypatch):
    cols = _run(monkeypatch, no_data=False)
    assert with_chart_violations(cols) == [], cols


def test_market_empty_state_keeps_8_4_with_empty_row_left_and_evidence_cards_intact(monkeypatch):
    """契約讀法（P #1435 c7513683055）：市場頁空態仍 8:4；不是「資料空就換版面」。"""
    cols = _run(monkeypatch, no_data=True)
    assert empty_state_violations(cols) == [], cols


def test_mutation_M1_chart_condition_forced_to_no_chart_turns_the_with_chart_guard_red(monkeypatch):
    assert with_chart_violations(_run(monkeypatch, no_data=False)) == []       # 基線綠
    mutated = _run(monkeypatch, no_data=False, patch=lambda mp: mp.setattr(mkt, "primary_chart_html", lambda model: None))
    bad = with_chart_violations(mutated)
    assert bad and any("主圖" in str(v) or "空態" in str(v) for v in bad), (bad, mutated)
    monkeypatch.undo()
    assert with_chart_violations(_run(monkeypatch, no_data=False)) == []       # 還原＝綠


def test_mutation_M2_chart_condition_forced_to_has_chart_turns_the_empty_state_guard_red(monkeypatch):
    assert empty_state_violations(_run(monkeypatch, no_data=True)) == []       # 基線綠
    mutated = _run(monkeypatch, no_data=True, patch=lambda mp: mp.setattr(mkt, "primary_chart_html", lambda model: _FAKE_SVG))
    bad = empty_state_violations(mutated)
    assert bad and any("svg" in str(v) or "空態" in str(v) for v in bad), (bad, mutated)
    monkeypatch.undo()
    assert empty_state_violations(_run(monkeypatch, no_data=True)) == []


def test_judge_negative_controls():
    ok = [(2 / 3, (), True, False), (1 / 3, _EVIDENCE, False, False)]
    assert with_chart_violations(ok) == []
    assert with_chart_violations([(0.5, (), True, False), (0.5, _EVIDENCE, False, False)])                 # 不是 8:4
    assert with_chart_violations([(2 / 3, (), False, True), (1 / 3, _EVIDENCE, False, False)])             # 有資料卻沒主圖
    assert with_chart_violations([(2 / 3, _EVIDENCE, True, False), (1 / 3, (), False, False)])             # 依據卡仍在左
    assert with_chart_violations([(1.0, (), True, False)])                                                 # 單欄
    empty = [(2 / 3, (), False, True), (1 / 3, _EVIDENCE, False, False)]
    assert empty_state_violations(empty) == []
    assert empty_state_violations([(2 / 3, (), True, False), (1 / 3, _EVIDENCE, False, False)])            # 空態卻有圖
    assert empty_state_violations([(2 / 3, (), False, False), (1 / 3, _EVIDENCE, False, False)])           # 沒有空態列
    assert empty_state_violations([(2 / 3, (), False, True), (1 / 3, (), False, False)])                   # 依據卡消失
    assert empty_state_violations([(2 / 3, (), False, True), (1 / 3, ("MKT-3", "MKT-2", "MKT-1"), False, False)])   # 順序被改
    assert empty_state_violations([(1.0, (), False, True)])                                                # 空態被改成單欄＝新增規則，守衛必報
