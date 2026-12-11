# -*- coding: utf-8 -*-
"""G3：消費端匯率 bool／NaN／inf／≤0 → 拒絕＋原因碼；缺值不轉 0（Fail-Loud 防禦修正，不改任何正式公式）。全離線。"""
import datetime as dt

import numpy as np
import pandas as pd
import pytest

from shared.converters import fx_rate_or_reason
from services import ledger_service as L, allocation_backtest as AB
from services.health import dividend_calc as dc

BAD = [None, "", "  ", True, False, np.True_, np.False_, "abc", float("nan"), float("inf"), float("-inf"), 0, 0.0, -1.5]
NAV = {"2025-01-02": 10.0, "2025-12-31": 10.5}
EV = [{"date": "2025-06-30", "amount": 0.1}]


@pytest.mark.parametrize("v", BAD)
def test_guard_rejects_with_reason(v):
    r, why = fx_rate_or_reason(v)
    assert r is None and why


@pytest.mark.parametrize("v,why", [(None, "fx_missing"), ("", "fx_missing"), (True, "fx_bool"), (np.True_, "fx_bool"),
                                    ("abc", "fx_non_numeric"), (float("nan"), "fx_nonfinite"),
                                    (float("inf"), "fx_nonfinite"), (0, "fx_nonpositive"), (-1.5, "fx_nonpositive")])
def test_guard_reason_codes(v, why):
    assert fx_rate_or_reason(v) == (None, why)


@pytest.mark.parametrize("v,exp", [(32, 32.0), (31.5, 31.5), ("31.5", 31.5), (np.float64(30.2), 30.2)])
def test_guard_accepts_finite_positive(v, exp):
    assert fx_rate_or_reason(v) == (exp, None)


@pytest.mark.parametrize("v", BAD)
def test_ledger_subscribe_and_dividend_reject(v):
    led = L.Ledger("X")
    with pytest.raises(ValueError, match="fx_rate invalid"):
        led.subscribe(amount_twd=300000, fx_rate=v, nav=10.0, txn_date=dt.date(2026, 1, 15))
    assert led.position.units == 0                                  # 失敗不改部位
    led = L.Ledger("X")
    led.subscribe(amount_twd=300000, fx_rate=32.0, nav=10.0, txn_date=dt.date(2026, 1, 15))
    with pytest.raises(ValueError, match="fx_rate invalid"):
        led.dividend_cash(div_per_unit=0.5, fx_rate=v, txn_date=dt.date(2026, 3, 15), nav_at_div=11.0)
    assert led.position.units == pytest.approx(937.5)


def test_ledger_valid_fx_unchanged():
    led = L.Ledger("X")
    u = led.subscribe(amount_twd=320000, fx_rate=32.0, nav=10.0, txn_date=dt.date(2026, 1, 15))
    assert u == pytest.approx(1000.0) and led.position.fx_avg == 32.0


@pytest.mark.parametrize("v", BAD)
def test_dividend_calc_default_fx_rejected_not_defaulted(v):
    r = dc.compute_dividend_twd_series(NAV, EV, v)
    assert r["ok"] is False and "fx_rate_default" in r["error"]


@pytest.mark.parametrize("v", [True, float("nan"), float("inf"), 0, -3])
def test_dividend_calc_bad_historical_fx_falls_back_to_spot_labelled_spot(v):
    r = dc.compute_dividend_twd_series(NAV, EV, 32.0, {"2025-01-02": v, "2025-06-30": v})
    assert r["buy_fx_source"] == "spot" and r["buy_fx"] == 32.0
    assert [e["fx_source"] for e in r["events"]] == ["spot"]


def test_dividend_calc_good_historical_fx_still_used():
    r = dc.compute_dividend_twd_series(NAV, EV, 32.0, {"2025-01-02": 30.0, "2025-06-30": "31.5"})
    assert r["buy_fx_source"] == "historical" and r["buy_fx"] == 30.0
    assert [e["fx_source"] for e in r["events"]] == ["historical"]


@pytest.mark.parametrize("bad", [float("inf"), True, 0.0, -2.0])
def test_backtest_clean_fx_drops_non_rates(bad):
    s = pd.Series([30, 31, bad, 32, 33, 34], index=pd.date_range("2025-01-01", periods=6))
    out = AB._clean_fx(s)
    assert out is not None and np.isfinite(out.to_numpy(float)).all() and (out.to_numpy(float) > 1.5).all()
    assert len(out) == 5


def test_backtest_clean_fx_plain_series_unchanged():
    s = pd.Series([30.0, 31.0, 32.0], index=pd.date_range("2025-01-01", periods=3))
    assert list(AB._clean_fx(s)) == [30.0, 31.0, 32.0]


# ───────── GPT 差額：逐 caller 用途——歷史績效／回測不借 spot（None＋原因碼）；估值路徑仍標 spot 並附原因碼 ─────────

def test_backtest_path_all_invalid_fx_gives_none_with_reason_and_never_spot():
    bad = pd.Series([float("inf"), True, 0.0, -2.0], index=pd.date_range("2025-01-01", periods=4), dtype=object)
    out, why = AB._clean_fx_with_reason(bad)
    assert out is None and why == AB.FX_REASON_TOO_FEW_VALID
    assert AB._clean_fx_with_reason(None) == (None, AB.FX_REASON_SERIES_MISSING)
    nav = pd.Series([10.0, 10.1, 10.2], index=pd.date_range("2025-01-01", periods=3))
    assert AB.to_twd_total_return_series(nav, "USD", bad) is None          # 沒有拿現時匯率補洞


def test_backtest_excluded_reason_carries_fx_reason_code():
    nav = pd.Series(range(1, 40), index=pd.date_range("2025-01-01", periods=39), dtype=float) + 10
    bad = pd.Series([float("inf")] * 5, index=pd.date_range("2025-01-01", periods=5))
    _, _, _, excluded, _, _ = AB.build_aligned_matrices({"AAA": nav}, {"AAA": "USD"}, bad)
    assert excluded and excluded[0]["code"] == "AAA" and AB.FX_REASON_TOO_FEW_VALID in excluded[0]["reason"]


def test_clean_fx_non_numeric_string_fails_loud_valueerror():
    """O1：非數值字串不靜默吞（維持 ValueError）。"""
    s = pd.Series(["abc", "31.5", "32.0"], index=pd.date_range("2025-01-01", periods=3))
    with pytest.raises(ValueError):
        AB._clean_fx(s)


@pytest.mark.parametrize("v,why", [(True, "fx_bool"), (float("nan"), "fx_nonfinite"), (float("inf"), "fx_nonfinite"),
                                    (0, "fx_nonpositive")])
def test_valuation_path_still_spot_labelled_with_reason_code(v, why):
    r = dc.compute_dividend_twd_series(NAV, EV, 32.0, {"2025-01-02": v, "2025-06-30": v})
    assert r["buy_fx_source"] == "spot" and r["buy_fx_fallback_reason"] == why
    assert r["events"][0]["fx_source"] == "spot" and r["events"][0]["fx_fallback_reason"] == why


def test_valuation_path_missing_date_labelled_not_in_history_and_historical_has_no_reason():
    r = dc.compute_dividend_twd_series(NAV, EV, 32.0, {"2025-01-02": 30.0})        # 除息日不在歷史表
    assert r["buy_fx_source"] == "historical" and "buy_fx_fallback_reason" not in r
    assert r["events"][0]["fx_source"] == "spot" and r["events"][0]["fx_fallback_reason"] == dc.FX_FALLBACK_NOT_IN_HISTORY


@pytest.mark.parametrize("hist", [{"2025-01-02": float("inf"), "2025-06-30": 31.0},     # 買入日非法
                                  {"2025-01-02": 30.0, "2025-06-30": True},             # 除息日非法
                                  {"2025-01-02": 30.0}])                                # 除息日缺
def test_strict_historical_path_returns_not_ok_with_reason_instead_of_spot(hist):
    r = dc.compute_dividend_twd_series(NAV, EV, 32.0, hist, spot_fallback=False)
    assert r["ok"] is False and "不退 spot" in r["error"] and "fx_" in r["error"] and r["events"] == []


def test_strict_historical_path_all_valid_equals_default_result():
    hist = {"2025-01-02": 30.0, "2025-06-30": 31.0}
    a = dc.compute_dividend_twd_series(NAV, EV, 32.0, hist)
    b = dc.compute_dividend_twd_series(NAV, EV, 32.0, hist, spot_fallback=False)
    assert a == b and a["buy_fx_source"] == "historical"
