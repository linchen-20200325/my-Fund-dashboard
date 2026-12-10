"""週報（weekly_switch_notify → build_merged_extra_columns → quality._assemble_factor_pcts）對 σ 缺值（None）的行為。

D1（#1548）起 `calc_metrics` 在 NAV 報酬 <20 筆且無 wb07 時 std_1y＝None（原為 0）；#1564 起 3Y／5Y 窗口不足也是 None。
本檔鎖住：缺 σ 的基金退出「下檔」因子分母（percentile None），不是被當 0 而排成最佳；不影響其他檔的排名；不連網。
"""
from __future__ import annotations

import pytest

from services.fund_grp_health.quality import _assemble_factor_pcts, _mval


def _f(code, **metrics):
    return {"code": code, "metrics": metrics, "series": None, "dividends": [], "moneydj_raw": {}}


def test_mval_none_is_skipped_and_all_none_gives_none():
    assert _mval(_f("A", std_1y=None, std_2y=12.0), "std_1y", "std_2y") == 12.0     # None 不是值，續取下一個窗口
    assert _mval(_f("A", std_1y=None, std_3y=None), "std_1y", "std_2y", "std_3y", "std_5y") is None
    assert _mval(_f("A", std_1y=0.0), "std_1y") == 0.0                                # 真 0 仍是 0（由呼叫端 sig>0 排除）


def test_fund_with_missing_sigma_is_excluded_from_downside_not_ranked_best():
    funds = [_f("A", std_1y=10.0), _f("B", std_1y=20.0), _f("C", std_1y=30.0), _f("N", std_1y=None, std_2y=None)]
    pcts, n = _assemble_factor_pcts(funds, {})
    assert n == 4
    assert pcts["N"]["下檔"] is None                       # 缺 σ → 退出分母；若被當 0／極小值會排成「最佳」
    assert pcts["A"]["下檔"] is not None and pcts["C"]["下檔"] is not None
    assert pcts["A"]["下檔"] < pcts["B"]["下檔"] < pcts["C"]["下檔"]   # 低波動＝越佳（百分位越小）


def test_ranking_of_other_funds_is_unaffected_by_a_missing_sigma_fund():
    base = [_f("A", std_1y=10.0), _f("B", std_1y=20.0), _f("C", std_1y=30.0)]
    without, _ = _assemble_factor_pcts(base, {})
    with_n, _ = _assemble_factor_pcts(base + [_f("N", std_1y=None)], {})
    for c in "ABC":
        assert with_n[c]["下檔"] == without[c]["下檔"]


def test_sigma_falls_back_to_longer_window_only_when_shorter_is_missing():
    """std_1y 缺、std_3y 有 → 以 std_3y 入排（既有 _mval 優先序，非假造）；兩者皆缺 → 退出。"""
    funds = [_f("A", std_1y=10.0), _f("B", std_1y=None, std_3y=20.0), _f("C", std_1y=30.0)]
    pcts, _ = _assemble_factor_pcts(funds, {})
    assert pcts["B"]["下檔"] is not None
