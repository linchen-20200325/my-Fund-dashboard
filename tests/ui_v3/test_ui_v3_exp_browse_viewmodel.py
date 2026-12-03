# -*- coding: utf-8 -*-
"""🔍「依條件篩選」正式 UI 骨架 view model（F3；客戶 2026-12-03 裁示：嚴禁 FAKE、保留空態與本機匯入介面）的契約測試。

只用**空封包與無資料狀態**：本檔**沒有**任何基金、淨值、示範列（測試也不造金融值）。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from ui_v3.viewmodels import exp_browse as B
from ui_v3.viewmodels.exp_counts import ExpCountsConclusion

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "ui_v3" / "viewmodels" / "exp_browse.py"


def _view(snapshot=None, controls=None):
    return B.build_browse_view(snapshot, controls or B.default_controls())


# ───────── 五種狀態互斥且不混用 ─────────

def test_no_snapshot_is_not_loaded_and_has_no_counts_at_all():
    view = _view(None)
    assert view.state is B.BrowseState.NOT_LOADED and view.reason_code is None
    assert view.counts is None                      # 沒有 N／M、沒有 0 檔、沒有「沒有符合的基金」


@pytest.mark.parametrize("status,state", [(B.SNAPSHOT_FAILED, B.BrowseState.LOAD_FAILED), (B.SNAPSHOT_REFUSED, B.BrowseState.REFUSED),
                                          (B.SNAPSHOT_UNDETERMINED, B.BrowseState.UNDETERMINED)])
def test_failed_refused_undetermined_are_distinct_states_with_a_reason_and_no_counts(status, state):
    view = _view(B.BrowseSnapshot(status, "fixed_reason_code"))
    assert view.state is state and view.reason_code == "fixed_reason_code" and view.counts is None


def test_the_five_states_are_a_closed_set_and_each_snapshot_status_maps_to_a_different_state():
    assert [s.name for s in B.BrowseState] == ["NOT_LOADED", "LOADED_EMPTY", "LOAD_FAILED", "REFUSED", "UNDETERMINED"]
    mapped = {_view(B.BrowseSnapshot(B.SNAPSHOT_LOADED)).state, _view(B.BrowseSnapshot(B.SNAPSHOT_FAILED, "r")).state,
              _view(B.BrowseSnapshot(B.SNAPSHOT_REFUSED, "r")).state, _view(B.BrowseSnapshot(B.SNAPSHOT_UNDETERMINED, "r")).state, _view(None).state}
    assert len(mapped) == 5                          # 未載入≠載入成功但為空≠失敗≠拒收≠無法判定


def test_loaded_empty_dataset_is_a_legit_zero_but_only_after_load_and_follows_the_exp0_contract():
    empty = _view(B.BrowseSnapshot(B.SNAPSHOT_LOADED))
    assert empty.state is B.BrowseState.LOADED_EMPTY and empty.counts.text == "尚未設定條件" and empty.counts.matched is None
    controls = B.BrowseControls(conditions=(B.ConditionRow("nav_value", "gt", "10"),))
    with_condition = _view(B.BrowseSnapshot(B.SNAPSHOT_LOADED), controls)
    assert with_condition.counts.text == "目前條件下沒有符合的基金" and with_condition.counts.matched == 0 and with_condition.counts.undetermined == 0


def test_snapshot_contract_is_fail_closed_no_rows_no_reason_mismatch():
    for bad in (lambda: B.BrowseSnapshot("ok"), lambda: B.BrowseSnapshot(B.SNAPSHOT_LOADED, "r"), lambda: B.BrowseSnapshot(B.SNAPSHOT_FAILED),
                lambda: B.BrowseSnapshot(B.SNAPSHOT_FAILED, "  "), lambda: B.BrowseSnapshot(B.SNAPSHOT_LOADED, rows=[]),
                lambda: B.BrowseSnapshot(B.SNAPSHOT_LOADED, rows=({"code": "X"},))):      # 本批結構上不接受任何列
        with pytest.raises(B.BrowseContractError):
            bad()


def test_view_refuses_counts_outside_a_loaded_dataset_and_reason_outside_failure_states():
    ctl, slot = B.default_controls(), B.LocalImportSlot()
    fake_counts = ExpCountsConclusion(text="目前條件下有 3 檔符合", matched=3, undetermined=0)
    for state in (B.BrowseState.NOT_LOADED, B.BrowseState.LOAD_FAILED, B.BrowseState.REFUSED, B.BrowseState.UNDETERMINED):
        with pytest.raises(B.BrowseContractError):
            B.ExpBrowseView(state, "r" if state is not B.BrowseState.NOT_LOADED else None, ctl, fake_counts, slot)
    with pytest.raises(B.BrowseContractError):
        B.ExpBrowseView(B.BrowseState.NOT_LOADED, "r", ctl, None, slot)
    with pytest.raises(B.BrowseContractError):
        B.ExpBrowseView(B.BrowseState.LOAD_FAILED, None, ctl, None, slot)
    with pytest.raises(B.BrowseContractError):
        B.ExpBrowseView(B.BrowseState.LOADED_EMPTY, None, ctl, None, slot)               # 載入成功必須有 EXP-0 文案


# ───────── 條件列（EXP-1）：欄位＋方向＋數值；無預設；不生效的列逐列說明 ─────────

def test_initial_controls_have_no_condition_no_preselected_sort_and_all_rule_columns():
    ctl = B.default_controls()
    assert ctl.conditions == () and ctl.sort_field is None and ctl.visible_columns == B.FIELD_KEYS and ctl.effective_count == 0
    assert B.FIELD_KEYS == ("fund_name", "ccy", "nav_date", "nav_value", "div_yield_12m")


@pytest.mark.parametrize("row,expected", [
    (B.ConditionRow(), B.ROW_FIELD_UNSET),
    (B.ConditionRow("nav_value"), B.ROW_OPERATOR_UNSET),
    (B.ConditionRow("nav_value", "gt"), B.ROW_VALUE_MISSING),
    (B.ConditionRow("nav_value", "gt", "   "), B.ROW_VALUE_MISSING),
    (B.ConditionRow("nav_value", "gt", "abc"), B.ROW_VALUE_INVALID),
    (B.ConditionRow("nav_value", "gt", "nan"), B.ROW_VALUE_INVALID),
    (B.ConditionRow("nav_value", "lt", "inf"), B.ROW_VALUE_INVALID),
    (B.ConditionRow("nav_value", "gt", "12.5"), B.ROW_EFFECTIVE),
    (B.ConditionRow("div_yield_12m", "eq", " 3 "), B.ROW_EFFECTIVE),
    (B.ConditionRow("nav_date", "gt", "2026/11/01"), B.ROW_VALUE_INVALID),
    (B.ConditionRow("nav_date", "lt", "2026-13-40"), B.ROW_VALUE_INVALID),
    (B.ConditionRow("nav_date", "lt", "2026-11-01"), B.ROW_EFFECTIVE),
    (B.ConditionRow("fund_name", "gt", "x"), B.ROW_OPERATOR_NOT_ALLOWED),       # 大於／小於只能比數值或日期
    (B.ConditionRow("ccy", "lt", "x"), B.ROW_OPERATOR_NOT_ALLOWED),
    (B.ConditionRow("ccy", "eq", "x"), B.ROW_EFFECTIVE),
])
def test_condition_row_states_never_auto_correct_and_only_effective_rows_count(row, expected):
    assert B.condition_state(row) == expected
    assert B.BrowseControls(conditions=(row,)).effective_count == (1 if expected == B.ROW_EFFECTIVE else 0)


def test_unfilled_value_does_not_change_the_effective_count_and_the_row_is_kept():
    ctl = B.BrowseControls(conditions=(B.ConditionRow("nav_value", "gt", ""), B.ConditionRow("nav_value", "gt", "1")))
    assert len(ctl.conditions) == 2 and ctl.effective_count == 1             # 不丟棄不生效的列


def test_condition_row_and_controls_reject_unknown_values():
    for bad in (lambda: B.ConditionRow("not_a_field"), lambda: B.ConditionRow("nav_value", "ge"), lambda: B.ConditionRow("nav_value", "gt", 5),
                lambda: B.BrowseControls(visible_columns=("fund_name", "fund_name")), lambda: B.BrowseControls(visible_columns=("code",)),
                lambda: B.BrowseControls(sort_field="nav_value", visible_columns=("fund_name",)), lambda: B.BrowseControls(sort_direction="up"),
                lambda: B.BrowseControls(conditions=[B.ConditionRow()])):
        with pytest.raises(B.BrowseContractError):
            bad()


# ───────── 欄位與排序（EXP-4）：排序欄被取消顯示 → 回到不排序；缺值排最後、不當 0 ─────────

def test_sort_field_that_is_hidden_resets_to_no_sort_and_says_so():
    ctl, was_reset = B.controls_from_inputs([], ("fund_name",), "nav_value", "desc")
    assert was_reset is True and ctl.sort_field is None and ctl.sort_direction == "desc"
    ctl2, reset2 = B.controls_from_inputs([], B.FIELD_KEYS, "nav_value", "asc")
    assert reset2 is False and ctl2.sort_field == "nav_value"
    ctl3, reset3 = B.controls_from_inputs([], (), None, "asc")
    assert reset3 is False and ctl3.visible_columns == ()                      # 全取消：EXP-2 只剩基金名稱（呈現層說明）


def test_missing_values_sort_last_never_as_zero_is_a_locked_contract_constant():
    assert B.SORT_MISSING_LAST is True and set(B.SORT_DIRECTIONS) == {"asc", "desc"}
    assert B.FIELD_OPERATORS["fund_name"] == ("eq",) and set(B.FIELD_OPERATORS) == set(B.FIELD_KEYS)


# ───────── 本機合法快取／檔案匯入：介面預留，本批只能停用 ─────────

def test_local_import_slot_is_disabled_and_can_not_be_enabled_in_this_batch():
    slot = B.LocalImportSlot()
    assert slot.enabled is False and slot.reason_code == B.IMPORT_REASON_NOT_ADMITTED
    for bad in (lambda: B.LocalImportSlot(enabled=True), lambda: B.LocalImportSlot(reason_code="admitted"), lambda: B.LocalImportSlot(enabled=1)):
        with pytest.raises(B.BrowseContractError):
            bad()
    assert _view(None).import_slot == slot and _view(B.BrowseSnapshot(B.SNAPSHOT_LOADED)).import_slot == slot


# ───────── 零假資料／零 I/O：原始碼層鎖定 ─────────

def test_view_model_source_has_no_io_network_secret_or_fund_data():
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0] if node.level == 0 else "<relative>")
    assert imported <= {"__future__", "datetime", "dataclasses", "enum", "math", "typing", "ui_v3"}, imported
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert not ({"open", "environ", "getenv", "read_text", "read_bytes", "urlopen", "requests", "now", "today", "random"} & names), names
    text = SRC.read_text(encoding="utf-8")
    assert "FAKE-" not in text and "fixtures" not in text


def test_no_module_level_sample_rows_or_fund_codes_exist_in_the_view_model():
    import ui_v3.viewmodels.exp_browse as mod
    for name in dir(mod):
        value = getattr(mod, name)
        assert not (isinstance(value, (list, tuple)) and any(isinstance(x, dict) for x in value)), name
