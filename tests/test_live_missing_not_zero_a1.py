"""P1 一級盤點 A1（live 路徑缺值被當 100；Missing≠0、unknown≠safe）。不連網。
A3 已撤回：replacement_candidate 僅舊 UI 可達（舊 UI 停用），不施工。

A1 `policy_supplement_repository._process_policy_tab`：div_cash_pct 缺值／不明不再被填成 100。
A2 `us_indicators.calc_macro_phase` 警示以中性預設補缺：**MCP 可達**（mcp_server/tools_macro.py:84），屬 BL-0546；其 alerts 缺值揭露已另以 alerts_unevaluated 處理（見 test_live_missing_not_zero_macro_alerts.py），ui_v3／scripts 不可達。
"""
from __future__ import annotations

import pytest

from repositories import policy_supplement_repository as R

_BASE = {"policy_id": "P1", "fund_code": "AAA", "fund_name": "甲", "currency": "USD", "tier": "core",
         "invest_twd": "100000", "units": "10", "avg_nav": "10", "avg_fx": "30"}


def _rows(dcp_cell):
    rec = dict(_BASE)
    rec["div_cash_pct"] = dcp_cell
    rows, _errs = R._process_policy_tab("P1", [rec])
    assert len(rows) == 1
    return rows[0]


def test_a1_header_assumption_value_cell_is_read():
    r = _rows(50)
    assert r["div_cash_pct"] == 50.0 and r["div_cash_pct_state"] == "value"


@pytest.mark.parametrize("cell,state", [
    ("", "missing"),                # 缺值：舊路填 100（捏造「全部現金給付」）
    (None, "missing"),
    ("   ", "missing"),
    ("abc", "unknown"),             # 無法解析：舊路填 100
    (-5, "unknown"),                # 超界：舊路 clip 成 0
    (150, "unknown"),               # 超界：舊路 clip 成 100
    (100, "unknown"),               # 恰為 100：寫入側會把空白存成 100，無確證不當真
    (0, "unknown"),                 # 恰為 0：同理
])
def test_a1_missing_or_unknown_is_not_filled_with_100(cell, state):
    r = _rows(cell)
    assert r["div_cash_pct"] is None                       # 不再是 100.0／0.0
    assert r["div_cash_pct_state"] == state
    assert "div_cash_pct_raw" in r                         # 原值保留，供上游揭露


def test_a1_normal_middle_values_unchanged():
    for cell, want in ((20, 20.0), ("35%", 35.0), ("99.5", 99.5), (1, 1.0)):
        r = _rows(cell)
        assert r["div_cash_pct"] == want and r["div_cash_pct_state"] == "value", cell


def test_a1_write_side_normalizer_untouched():
    """寫入側（舊 UI 使用）不動：`_normalize_div_cash_pct` 仍維持原行為（本 PR 只改 live 讀取層）。"""
    from repositories.policy import v2 as V
    assert V._normalize_div_cash_pct("") == 100.0 and V._normalize_div_cash_pct(150) == 100.0
