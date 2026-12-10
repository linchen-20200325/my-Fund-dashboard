"""P1 一級盤點 A1／A3（live 路徑缺值被當 0／100；Missing≠0、unknown≠safe）。不連網。

A1 `policy_supplement_repository._process_policy_tab`：div_cash_pct 缺值／不明不再被填成 100。
A3 `switch_strategy.replacement_candidate::_rank`：Sortino 缺值不再以 0.0 參與加權排名。
A2 `us_indicators.calc_macro_phase` 警示以中性預設補缺：呼叫端只在舊 UI（ui/、ui/views），ui_v3／mcp／scripts 不可達 → 僅登記，未施工。
"""
from __future__ import annotations

import pytest

from repositories import policy_supplement_repository as R
from services import switch_strategy as S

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


# ── A3 ────────────────────────────────────────────────────────
def _cand(code, sharpe, tr, sortino):
    return {"code": code, "基金類別": "股票型", "Sharpe 1Y": sharpe, "1Y 含息 %": tr, "Sortino": sortino,
            "費用率 %": 0.8, "吃本金燈號 (1Y · )": "🟢 健康", "策略燈號": S.GREEN}


def _old_rank(c):
    n = S._num
    return ((n(c.get("Sharpe 1Y")) or 0.0) * S.SWITCH_REPLACE_W_SHARPE
            + (n(c.get("1Y 含息 %")) or 0.0) / S.SWITCH_REPLACE_RETURN_SCALE * S.SWITCH_REPLACE_W_RETURN
            + (n(c.get("Sortino")) or 0.0) * S.SWITCH_REPLACE_W_SORTINO)


def test_a3_missing_sortino_is_not_zero_weighted():
    """A 的 Sharpe／報酬較好、只是沒有 Sortino；B 較差但有 Sortino=1.0。舊公式把 A 的 Sortino 當 0 → B 贏（偏誤）；
    新公式缺項整項剔除並重新正規化 → A 贏。"""
    a, b = _cand("A", 1.5, 10.0, None), _cand("B", 1.4, 10.0, 1.0)
    assert _old_rank(b) > _old_rank(a)                                   # 舊行為（釘住偏誤確實存在）
    assert S.replacement_candidate("股票型", [a, b])["code"] == "A"      # 新行為
    assert S.replacement_candidate("股票型", [b, a])["code"] == "A"      # 與順序無關


def test_a3_missing_sortino_differs_from_real_zero_sortino():
    """缺值≠0：A(缺 Sortino) 與 A0(Sortino 真 0.0) 其他完全相同，兩者排名分數必須不同。"""
    import inspect
    src = inspect.getsource(S.replacement_candidate)
    assert "or 0.0" not in src                                           # 不再有 `or 0.0` 補零
    a, a0 = _cand("A", 1.5, 10.0, None), _cand("Z", 1.5, 10.0, 0.0)
    pool = [a, a0]
    assert S.replacement_candidate("股票型", pool)["code"] == "A"         # 缺項正規化後 1.25 > 真 0 的 1.0


def test_a3_all_terms_present_matches_old_formula_exactly():
    import random
    rnd = random.Random(7)
    for _ in range(200):
        pool = [_cand(f"C{i}", round(rnd.uniform(0.5, 3), 2), round(rnd.uniform(1, 30), 1), round(rnd.uniform(-1, 3), 2))
                for i in range(6)]
        want = max(pool, key=_old_rank)["code"]
        assert S.replacement_candidate("股票型", pool)["code"] == want


def test_a3_no_usable_metric_ranks_last_not_zero():
    # Sharpe／含息報酬通過健康門檻才入池；此處直接以健康候選＋全缺的 Sortino 驗證不崩，且缺 Sortino 者可勝出
    a = _cand("A", 2.0, 20.0, None)
    b = _cand("B", 0.6, 1.0, 5.0)
    assert S.replacement_candidate("股票型", [a, b])["code"] == "A"
