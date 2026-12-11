# -*- coding: utf-8 -*-
"""B1（AI2 稽核項 2／8）：年化標準差短窗揭露＝只加 `risk_metric_meta["std_windows"]`／`std_2y_basis`，**值不變**。離線。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from services.fund_service import calc_metrics


def _nav(n, seed=7):
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0003, 0.008, n)
    idx = pd.bdate_range("2023-01-02", periods=n)
    return pd.Series(10.0 * np.exp(np.cumsum(r)), index=idx)


def test_short_series_discloses_degraded_1y_2y_windows_without_changing_values():
    m = calc_metrics(_nav(120), [])
    w = m["risk_metric_meta"]["std_windows"]
    for k in ("1Y", "2Y"):
        assert w[k]["degraded"] is True and w[k]["n_obs"] < w[k]["window_obs"], w
        assert str(w[k]["n_obs"]) in w[k]["reason"]
    assert "3Y" not in w and "5Y" not in w                      # 3Y／5Y 窗不足本來就不給值
    assert m["std_1y"] is not None and m["std_2y"] is not None   # 值照舊（不收緊）


def test_full_window_is_not_degraded():
    m = calc_metrics(_nav(800), [])
    w = m["risk_metric_meta"]["std_windows"]
    assert w["1Y"]["degraded"] is False and w["1Y"]["reason"] is None
    assert w["2Y"]["degraded"] is False


def test_under_20_returns_has_no_window_and_no_std():
    m = calc_metrics(_nav(15), [])
    assert m["risk_metric_meta"]["std_windows"] == {}
    assert m["std_1y"] is None and m["std_2y"] is None


def test_std_2y_basis_is_traceable_nav_only():
    assert calc_metrics(_nav(800), [])["risk_metric_meta"]["std_2y_basis"] == "2年"
    assert calc_metrics(_nav(120), [])["risk_metric_meta"]["std_2y_basis"] == "2年"       # 短窗以全序列計仍落在 2年 鍵（已由 std_windows 揭露退化）
    assert calc_metrics(_nav(15), [])["risk_metric_meta"]["std_2y_basis"] is None


def test_values_identical_to_unfactored_formula():
    """揭露不得改值：std_1y 等於 tail(252) 對數報酬年化標準差（完整窗）。"""
    s = _nav(800)
    lr = np.log(s / s.shift(1)).dropna()
    expect = round(lr.tail(252).std() * np.sqrt(252) * 100, 2)
    assert calc_metrics(s, [])["std_1y"] == pytest.approx(expect, abs=0.01)
