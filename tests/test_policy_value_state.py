"""4B 讀取側三態（value／missing／unknown）＋ raw 保留；寫入側不動。"""
import pandas as pd
import pytest

from repositories.policy.value_state import (
    classify_policy_frame, parse_avg_fx, parse_avg_nav, parse_cost_unit_with_div,
    parse_div_cash_pct, parse_invest_twd_state, parse_units,
)
from repositories.policy.v2 import estimate_dividend_split


def test_units_zero_is_unknown_never_none_and_raw_kept():
    p = parse_units(0)
    assert p.state == "unknown" and p.value == 0.0 and p.raw == 0 and not p.usable
    assert parse_units("").state == "missing" and parse_units("").value is None
    assert parse_units("1,234.5").state == "value"


def test_invest_twd_blank_missing_zero_unknown():
    assert parse_invest_twd_state("").state == "missing"
    assert parse_invest_twd_state("abc").state == "missing"
    z = parse_invest_twd_state(0)
    assert z.state == "unknown" and z.value == 0.0
    assert parse_invest_twd_state(100000).usable


def test_avg_nav_zero_needs_proof():
    assert parse_avg_nav(0, invest_twd=1000).state == "missing"
    assert parse_avg_nav(0, via_ledger=True).state == "missing"
    assert parse_avg_nav(0).state == "unknown"
    assert parse_avg_nav("").state == "missing"


def test_avg_fx_twd_identity_ignores_stored_zero():
    p = parse_avg_fx(0, "TWD")
    assert p.state == "value" and p.value == 1.0
    assert parse_avg_fx(0, "USD", invest_twd=10).state == "missing"
    assert parse_avg_fx(0, "USD").state == "unknown"


def test_cost_unit_with_div_only_holding_ledger():
    assert parse_cost_unit_with_div(0, units=5, via_ledger=True).state == "missing"
    assert parse_cost_unit_with_div(0, units=0, via_ledger=True).state == "unknown"
    assert parse_cost_unit_with_div(0, units=5, via_ledger=False).state == "unknown"


@pytest.mark.parametrize("raw,state", [("", "missing"), (None, "missing"), (float("nan"), "missing"),
                                       (0, "value"), (100, "value"), (35, "value"),
                                       (120, "unknown"), (-5, "unknown"), ("x", "unknown")])
def test_div_cash_pct_states(raw, state):
    assert parse_div_cash_pct(raw).state == state


def test_div_cash_pct_zero_stays_true_zero():
    p = parse_div_cash_pct(0)
    assert p.usable and p.value == 0.0


def test_classify_frame_uses_raw_before_normalisation():
    df = pd.DataFrame([{"invest_twd": "", "units": 0, "avg_nav": 0, "avg_fx": 0, "currency": "USD", "div_cash_pct": ""}])
    st = classify_policy_frame(df)[0]
    assert st["invest_twd"]["state"] == "missing"
    assert st["units"]["state"] == "unknown"
    assert st["avg_nav"]["state"] == "unknown"       # invest_twd 缺 → 無證明
    assert st["div_cash_pct"]["state"] == "missing"


def test_estimate_split_missing_pct_not_guessed():
    for bad in (None, float("nan"), ""):
        r = estimate_dividend_split(100000, 6, bad, 1, 30, 30, 1)
        assert r["div_cash_pct_state"] == "missing"
        assert r["cash_twd"] is None and r["reinvest_twd"] is None and r["cash_pct"] is None
        assert r["annual_div_twd"] == pytest.approx(6000.0)


def test_estimate_split_true_zero_and_hundred_unchanged():
    z = estimate_dividend_split(100000, 6, 0, 1, 30, 30, 1)
    assert z["cash_pct"] == 0.0 and z["cash_twd"] == 0.0 and z["reinvest_twd"] == pytest.approx(6000.0)
    h = estimate_dividend_split(100000, 6, 100, 1, 30, 30, 1)
    assert h["cash_twd"] == pytest.approx(6000.0)
