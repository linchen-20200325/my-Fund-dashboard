# -*- coding: utf-8 -*-
"""#1626 std_2y 值來源標籤候選測試（P1；單人、未經第二組驗證）：只加 `std_2y_source`，`std_2y` 與 `std_2y_basis` 值不變。"""
import numpy as np
import pandas as pd
import pytest

from services.fund_service import calc_metrics


def _nav(n, seed=1):
    r = np.random.default_rng(seed).normal(0.0003, 0.01, n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.bdate_range("2018-01-01", periods=n))


def _rt(**kw):
    names = {"one": "一年", "three": "三年", "five": "五年", "six": "六個月"}
    return {"risk_table": {names[k]: {"標準差": v} for k, v in kw.items()}}


def _meta(n, ro=None):
    m = calc_metrics(_nav(n), [], risk_override=ro)
    return m["std_2y"], m["risk_metric_meta"]


@pytest.mark.parametrize("n,ro,basis,source", [
    (800, None, "2年", "self_calc"),
    (120, None, "2年", "self_calc"),
    (15, None, None, None),
    (800, _rt(one=10.0, three=12.0), "3Y", "wb07_provided"),     # wb07 提供三年值：std_windows 無對應窗（觀測窗未證 NV）
    (200, _rt(one=10.0, three=12.0), "3Y", "wb07_provided"),
    (800, _rt(one=10.0), "3Y", "self_calc"),                      # 同欄、同 basis 標籤，但值為本地 756 筆自算
    (200, _rt(one=10.0), "2Y", "self_calc"),
    (800, _rt(one=11.0, three=11.0, five=11.0), "3Y", "self_calc"),   # 全相同＝可疑 wb07 不採用
])
def test_std_2y_source_label(n, ro, basis, source):
    _, meta = _meta(n, ro)
    assert (meta["std_2y_basis"], meta["std_2y_source"]) == (basis, source)


def test_values_and_basis_unchanged_by_the_label():
    v, meta = _meta(800, _rt(one=10.0, three=12.0))
    assert v == 12.0 and meta["std_2y_basis"] == "3Y" and meta["std_windows"] == {}      # wb07 提供值：無本地窗長記錄


def test_official_3y_has_no_local_window_but_self_calc_3y_does():
    _, off = _meta(800, _rt(one=10.0, three=12.0))
    _, own = _meta(800, _rt(one=10.0))
    assert "3Y" not in off["std_windows"] and own["std_windows"]["3Y"]["n_obs"] == 756


def test_wb07_one_year_fallback_with_short_series_is_official():
    """O1 T-1：wb07 只給一年值、NAV 報酬 <20 筆（無法自算覆蓋）→ std_2y 取 wb07 提供之一年值，basis=wb07_1Y_fallback，source=wb07_provided。"""
    v, meta = _meta(15, _rt(one=10.0))
    assert v == 10.0 and meta["std_2y_basis"] == "wb07_1Y_fallback" and meta["std_2y_source"] == "wb07_provided"
    assert meta["std_windows"] == {}                      # 沒有任何本地窗被自算覆蓋


def test_official_key_is_discarded_when_self_calc_overwrites_it():
    """O1 T-1：`_official_keys.discard(lb)` 可達——wb07 只給一年值、NAV 足夠時 1Y 被自算覆蓋（std_1y 與 wb07 值不同），
    且 3Y 自算 → std_2y 的 source 是 self_calc，不是 wb07_provided。"""
    m = calc_metrics(_nav(800), [], risk_override=_rt(one=10.0))
    assert m["std_1y"] != 10.0                            # 1Y 已被自算值覆蓋（wb07 提供標籤須已移除）
    assert m["risk_metric_meta"]["std_2y_source"] == "self_calc"
