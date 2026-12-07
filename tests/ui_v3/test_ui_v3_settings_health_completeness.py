# -*- coding: utf-8 -*-
"""S7 ①「取得完整度」資料層 view model（`ui_v3/viewmodels/settings_health_completeness.py`）的離線契約與負控。

依據：F5 amendment（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md`）§2 ①。
範圍（刻意窄）：只測純 view model；**沒有 renderer、沒有 registry／app_preview 變更、沒有取數、沒有真實資料**。
輸入全是測試端人造的 `DomainStatus`（FAKE）與**測試注入**的應有項清單——本檔不主張任何類別的清單內容（F5 ①：待裁）。

固定的事實：
1. 六個互斥數字（obtained／missing／failed／not_configured／undetermined／no_row）相加＝分母；
2. 沒有應有項清單 → 分母與計數皆 None（不是 0、不是 0／0）；空清單被拒絕；
3. 類別未被評估（非 covered）→ 有清單只帶分母，計數 None（無從計數≠已取得 0 項）；
4. 清單內沒有狀態列的項目是 `no_row`，不併入 missing；清單外的資料列只列入 unexpected_keys，不計入任何數字；
5. ok 但缺證據欄位者算 obtained、另列 ok_with_gaps；
6. 沒有比例／百分比／整體健康欄位，模組內沒有除法（AST 鎖）；同輸入同輸出；fail-closed。

本機執行（本檔只需標準函式庫與 repo 內 `shared`）：
    pytest tests/ui_v3/test_ui_v3_settings_health_completeness.py -q --noconftest -p no:cacheprovider
"""
from __future__ import annotations

import ast
import dataclasses
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ui_v3.viewmodels import settings_health as sh
from ui_v3.viewmodels import settings_health_completeness as sc
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_MISSING, STATUS_OK, STATUS_UNDETERMINED
from ui_v3.viewmodels.market_page import DomainStatus

STAMP = "2026-11-03T06:00:00+00:00"
OK_A = DomainStatus("taiex", "series_taiex", STATUS_OK, None, "Yahoo FAKE", "2026-11-02", STAMP)
OK_GAP = DomainStatus("sp500", "series_sp500", STATUS_OK, None, "Yahoo FAKE", None, STAMP)   # ok 但缺 as_of
MISSING = DomainStatus("vix", "series_vix", STATUS_MISSING, "missing", None, None, None)
FAILED = DomainStatus("us10y", "series_us10y", STATUS_FAILED, "fetch_failed", None, None, None)
NOT_CONF = DomainStatus("us2y", "series_us2y", STATUS_FAILED, "not_configured", None, None, None)
UNDET = DomainStatus("extra_row", "series_x", STATUS_UNDETERMINED, "too_few_points", None, None, None)

CATEGORY = {"taiex": "market", "sp500": "market", "vix": "market", "extra_row": "market",
            "us10y": "rates", "us2y": "rates"}
NO_LISTS = {k: None for k in sh.HEALTH_CATEGORY_KEYS}


def health(rows, coverage=None):
    """只有實際出現資料列的類別為 covered（`settings_health` 規定 covered 至少一列）；其餘為 not_evaluated。"""
    if coverage is None:
        used = {CATEGORY[r.key] for r in rows}
        coverage = {k: (sh.COVERAGE_COVERED if k in used else sh.COVERAGE_NOT_EVALUATED) for k in sh.HEALTH_CATEGORY_KEYS}
    return sh.build_settings_health(rows, row_category=CATEGORY, coverage=coverage)


def lists(**over):
    out = dict(NO_LISTS)
    out.update(over)
    return out


def cat(model, key):
    return next(c for c in model.categories if c.category_key == key)


# ───────── 正向：計數 ─────────

def test_counts_are_mutually_exclusive_and_sum_to_the_denominator():
    m = sc.build_completeness(health([OK_A, OK_GAP, MISSING, FAILED, NOT_CONF]),
                              expected_items=lists(market=["taiex", "sp500", "vix", "nasdaq"], rates=["us10y", "us2y"]))
    market, rates = cat(m, "market"), cat(m, "rates")
    assert market.basis == sc.BASIS_COUNTED and market.denominator == 4
    c = market.counts
    assert (c.obtained, c.missing, c.failed, c.not_configured, c.undetermined, c.no_row) == (2, 1, 0, 0, 0, 1)
    assert c.total == market.denominator
    r = rates.counts
    assert (r.obtained, r.failed, r.not_configured) == (0, 1, 1) and r.total == rates.denominator == 2


def test_listed_item_without_any_status_row_is_no_row_not_missing():
    m = sc.build_completeness(health([OK_A]), expected_items=lists(market=["taiex", "nasdaq"], rates=None))
    c = cat(m, "market").counts
    assert (c.obtained, c.missing, c.no_row) == (1, 0, 1)


def test_ok_without_evidence_counts_as_obtained_and_is_listed_separately():
    m = sc.build_completeness(health([OK_A, OK_GAP]), expected_items=lists(market=["taiex", "sp500"], rates=None))
    c = cat(m, "market").counts
    assert c.obtained == 2 and c.ok_with_gaps == ("sp500",)


def test_rows_outside_the_list_are_reported_and_never_counted():
    m = sc.build_completeness(health([OK_A, UNDET]), expected_items=lists(market=["taiex"], rates=None))
    market = cat(m, "market")
    assert market.unexpected_keys == ("extra_row",)
    assert market.counts.total == 1 and market.counts.undetermined == 0


# ───────── 缺值語意：不是 0、不是 0／0 ─────────

def test_category_without_a_list_has_no_denominator_and_no_counts():
    m = sc.build_completeness(health([OK_A]), expected_items=NO_LISTS)
    for c in m.categories:
        assert c.basis == sc.BASIS_NO_EXPECTED_LIST
        assert c.denominator is None and c.counts is None and c.expected_keys is None


def test_covered_category_with_rows_but_no_list_still_has_no_denominator():
    m = sc.build_completeness(health([OK_A, OK_GAP]), expected_items=NO_LISTS)
    market = cat(m, "market")
    assert market.coverage == sh.COVERAGE_COVERED and market.denominator is None and market.counts is None


def test_not_evaluated_category_with_a_list_has_a_denominator_but_no_counts():
    m = sc.build_completeness(health([OK_A]), expected_items=lists(fund=["fund_a", "fund_b"]))
    fund = cat(m, "fund")
    assert fund.basis == sc.BASIS_NOT_COUNTABLE and fund.denominator == 2 and fund.counts is None


def test_empty_list_is_not_a_denominator():
    with pytest.raises(ValueError, match="空清單"):
        sc.build_completeness(health([OK_A]), expected_items=lists(market=[]))


# ───────── fail-closed ─────────

@pytest.mark.parametrize("bad", [
    {k: None for k in list(sh.HEALTH_CATEGORY_KEYS)[:-1]},
    dict(NO_LISTS, extra=None),
    None,
])
def test_expected_items_must_cover_exactly_the_eight_categories(bad):
    with pytest.raises(ValueError):
        sc.build_completeness(health([OK_A]), expected_items=bad)


@pytest.mark.parametrize("value", ["taiex", b"taiex", 5, {"taiex"}, ["taiex", "taiex"], ["Taiex"], [""], [1], [None]])
def test_malformed_lists_are_rejected(value):
    with pytest.raises(ValueError):
        sc.build_completeness(health([OK_A]), expected_items=lists(market=value))


def test_model_must_be_a_settings_health_model():
    with pytest.raises(TypeError):
        sc.build_completeness({"categories": []}, expected_items=NO_LISTS)


# ───────── 不變式直接建構（變異負控）─────────

def _counts(**over):
    base = dict(obtained=1, missing=0, failed=0, not_configured=0, undetermined=0, no_row=0)
    base.update(over)
    return sc.CompletenessCounts(**base)


@pytest.mark.parametrize("build", [
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, None, 0, None),                       # 無清單卻帶 0（把缺值變 0）
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, None, None, _counts()),               # 無清單卻帶計數
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, ("taiex",), 2, _counts()),            # 分母≠清單項數
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, ("taiex",), 1, _counts(no_row=1)),    # 相加≠分母
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, ("taiex",), 1, None),                 # 已評估卻無計數
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_NOT_WIRED, ("taiex",), 1, _counts()),          # 未評估卻有計數（無資料≠0）
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, (), 0, _counts(obtained=0)),          # 空清單當分母
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, ("taiex", "taiex"), 2, _counts(obtained=2)),
    lambda: sc.CategoryCompleteness("market", sh.COVERAGE_COVERED, ("taiex",), 1, _counts(ok_with_gaps=("vix",))),
    lambda: sc.CategoryCompleteness("nope", sh.COVERAGE_COVERED, None, None, None),
    lambda: sc.CompletenessCounts(1, 0, 0, 0, 0, 0, ok_with_gaps=("a", "b")),                            # 子集超過 obtained
    lambda: sc.CompletenessCounts(True, 0, 0, 0, 0, 0),                                                  # bool 不是計數
    lambda: sc.CompletenessCounts(-1, 0, 0, 0, 0, 0),
    lambda: sc.CompletenessModel(()),
])
def test_invariant_violations_are_rejected_at_construction(build):
    with pytest.raises((ValueError, TypeError)):
        build()


# ───────── 沒有比例／整體欄位；模組內沒有除法 ─────────

def test_no_ratio_percent_or_overall_field_anywhere():
    banned = ("ratio", "percent", "pct", "overall", "score", "rate", "health", "grade", "weight",
              "usable", "allowed", "authorized", "available_for", "permitted")   # G W1：完整度≠可用≠已授權
    for cls in (sc.CompletenessCounts, sc.CategoryCompleteness, sc.CompletenessModel):
        names = [f.name for f in dataclasses.fields(cls)] + [n for n in dir(cls) if not n.startswith("_")]
        assert not [n for n in names if any(b in n for b in banned)], (cls.__name__, names)


def test_module_has_no_division_so_no_zero_over_zero_or_hundred_percent_can_exist():
    tree = ast.parse((ROOT / "ui_v3" / "viewmodels" / "settings_health_completeness.py").read_text(encoding="utf-8"))
    divs = [n for n in ast.walk(tree) if (isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)))
            or (isinstance(n, ast.AugAssign) and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod)))]
    assert divs == []


def test_negative_control_division_detector_turns_red_on_a_division():
    tree = ast.parse("def f(a, b):\n    return a / b\n")
    assert any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) for n in ast.walk(tree))


# ───────── 確定性、不取數 ─────────

def test_same_input_same_output_and_category_order_is_fixed():
    rows = [OK_A, MISSING, FAILED]
    one = sc.build_completeness(health(rows), expected_items=lists(market=["taiex", "vix"], rates=["us10y"]))
    two = sc.build_completeness(health(rows), expected_items=lists(market=["taiex", "vix"], rates=["us10y"]))
    assert one == two
    assert tuple(c.category_key for c in one.categories) == sh.HEALTH_CATEGORY_KEYS


def test_module_imports_only_stdlib_and_ui_v3_viewmodels():
    tree = ast.parse((ROOT / "ui_v3" / "viewmodels" / "settings_health_completeness.py").read_text(encoding="utf-8"))
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            mods.add((n.module or "").split(".")[0])
    assert mods <= {"__future__", "dataclasses", "typing", "ui_v3"}, mods


def test_negative_control_banned_name_detector_turns_red_on_usable_authorized_names():
    banned = ("usable", "allowed", "authorized")
    for name in ("usable_count", "is_allowed", "authorized_items", "data_usable"):
        assert any(b in name for b in banned)


def test_docstrings_carry_the_pending_ruling_and_the_not_usable_not_authorized_sentence():
    src = (ROOT / "ui_v3" / "viewmodels" / "settings_health_completeness.py").read_text(encoding="utf-8")
    assert "no_row" in src and "F5 未定義、待裁" in src and "不得配任何畫面字樣" in src and "不得配畫面字樣" in src
    assert "取得完整度高≠可用≠已授權" in src


def _identifiers(source: str) -> set:
    names = set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.Name):
            names.add(n.id)
        elif isinstance(n, ast.Attribute):
            names.add(n.attr)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.keyword) and n.arg:
            names.add(n.arg)
    return names


def test_ast_locks_out_usable_allowed_authorized_identifiers_in_the_module():
    src = (ROOT / "ui_v3" / "viewmodels" / "settings_health_completeness.py").read_text(encoding="utf-8")
    bad = [i for i in _identifiers(src) if any(b in i.lower() for b in ("usable", "allowed", "authorized", "permitted"))]
    assert bad == []


def test_negative_control_identifier_scan_catches_a_usable_field():
    assert any("usable" in i for i in _identifiers("class X:\n    usable_count: int = 0\n"))
