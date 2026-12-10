"""3 年／5 年標準差窗口資料不足 → None，不拿全序列冒充（附錄 A §1：不以不完整資料冒充完整結果）。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from services.fund_service import calc_metrics

_TD = 252


def _s(n: int, seed: int = 3) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-02", periods=n)
    return pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.006, n)), index=idx)


def test_under_3y_history_gives_none_for_3y_and_5y():
    m = calc_metrics(_s(2 * _TD), [])           # 約 2 年
    cn = m["std_multi_cn"]
    assert cn["3年"] is None and cn["5年"] is None
    assert "3年" not in m["std_multi"] and "5年" not in m["std_multi"]
    # 1 年／2 年維持既有行為
    assert isinstance(cn["1年"], float) and m["std_1y"] is not None


def test_3y_present_5y_none_between_3_and_5y():
    m = calc_metrics(_s(int(3.5 * _TD)), [])
    cn = m["std_multi_cn"]
    assert isinstance(cn["3年"], float) and cn["5年"] is None


def test_3y_value_is_window_not_full_series():
    s = _s(int(3.5 * _TD))
    m = calc_metrics(s, [])
    lr = np.log(s / s.shift(1)).dropna()
    # 無配息時還原淨值＝原淨值；3 年窗口 σ 必須是最後 3*252 筆，而非全序列
    want = round(lr.tail(3 * _TD).std() * np.sqrt(_TD) * 100, 2)
    assert m["std_multi_cn"]["3年"] == want


def test_wb07_all_same_values_are_not_adopted_self_calc_only():
    """wb07 多期且全相同＝可疑值：不採用；std_2y／std_dict 只用自算，窗口不足（3Y／5Y）就缺，不得回流 wb07 值。"""
    rt = {"risk_table": {"一年": {"標準差": "9.9"}, "三年": {"標準差": "9.9"}, "五年": {"標準差": "9.9"}}}
    s = _s(_TD)
    m = calc_metrics(s, [], risk_override=rt)
    lr = np.log(s / s.shift(1)).dropna()
    self_calc = round(lr.std() * np.sqrt(_TD) * 100, 2)          # 252 筆 → 窗口＝全序列（1Y／2Y 維持既有行為）
    assert m["std_2y"] == self_calc and m["std_2y"] != 9.9
    assert m["std_1y"] == self_calc
    assert "3Y" not in m["std_multi"] and "5Y" not in m["std_multi"]
    assert m["std_multi_cn"]["3年"] is None and m["std_multi_cn"]["5年"] is None
    assert m["std_source"] == "nav"


def test_wb07_all_same_and_nav_too_short_is_none_with_reason():
    rt = {"risk_table": {"一年": {"標準差": "9.9"}, "三年": {"標準差": "9.9"}}}
    m = calc_metrics(_s(10), [], risk_override=rt)
    assert m["std_1y"] is None and m["std_2y"] is None
    assert m["std_source"] == "nav" and "可疑" in (m["std_reason"] or "")


def test_wb07_distinct_values_keep_official_3y_5y():
    rt = {"risk_table": {"一年": {"標準差": "9.9"}, "三年": {"標準差": "12.3"}, "五年": {"標準差": "14.1"}}}
    m = calc_metrics(_s(_TD), [], risk_override=rt)
    assert m["std_multi"]["3Y"] == 12.3 and m["std_multi"]["5Y"] == 14.1 and m["std_source"] == "wb07"


def test_3y_missing_does_not_fall_back_to_std_2y_in_wb07_path():
    rt = {"risk_table": {"一年": {"標準差": "9.9"}}}      # 無三年／五年 wb07
    m = calc_metrics(_s(_TD), [], risk_override=rt)
    assert m["std_multi_cn"]["3年"] is None and m["std_multi_cn"]["5年"] is None


def test_5y_value_read_from_computed_key_when_window_sufficient():
    """非 wb07 路徑：窗口足夠時 5 年值要讀得到（原讀錯鍵永遠 None）；且為最後 5*252 筆窗口值。"""
    s = _s(int(5.5 * _TD))
    m = calc_metrics(s, [])
    lr = np.log(s / s.shift(1)).dropna()
    want = round(lr.tail(5 * _TD).std() * np.sqrt(_TD) * 100, 2)
    assert m["std_multi_cn"]["5年"] == want
