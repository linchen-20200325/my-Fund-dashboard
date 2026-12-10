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
                                       (0, "unknown"), (100, "unknown"), (0.0, "unknown"), ("100", "unknown"),
                                       (35, "value"), (0.5, "value"), (99.9, "value"),
                                       (120, "unknown"), (-5, "unknown"), ("x", "unknown")])
def test_div_cash_pct_states(raw, state):
    assert parse_div_cash_pct(raw).state == state


def test_div_cash_pct_zero_and_100_unknown_without_proof_value_with_proof():
    """寫入側會把空白存成 100：0／100 無確證＝unknown（不進公式）；有確證（confirmed=True）才是 value，0% 仍是 0。"""
    for raw in (0, 100):
        p = parse_div_cash_pct(raw)
        assert p.state == "unknown" and not p.usable and p.reason == "indistinguishable_from_fill"
        c = parse_div_cash_pct(raw, confirmed=True)
        assert c.state == "value" and c.usable and c.value == float(raw)
    # 中間值不受 confirmed 影響；超界／無法解析即使 confirmed 也仍 unknown
    assert parse_div_cash_pct(35).state == "value"
    assert parse_div_cash_pct(120, confirmed=True).state == "unknown"
    assert parse_div_cash_pct("x", confirmed=True).state == "unknown"


def test_classify_frame_uses_raw_before_normalisation():
    df = pd.DataFrame([{"invest_twd": "", "units": 0, "avg_nav": 0, "avg_fx": 0, "currency": "USD", "div_cash_pct": ""}])
    st = classify_policy_frame(df)[0]
    assert st["invest_twd"]["state"] == "missing"
    assert st["units"]["state"] == "unknown"
    assert st["avg_nav"]["state"] == "unknown"       # invest_twd 缺 → 無證明
    assert st["div_cash_pct"]["state"] == "missing"


def _main_reference(inv, rate, dcp, avg_nav, avg_fx, cur_fx, cur_nav):
    """main 上 estimate_dividend_split 的數值語意（逐行照搬，作回歸基準）。"""
    cash_pct = max(0.0, min(100.0, float(dcp or 0)))
    afx = float(avg_fx or 0); cfx = float(cur_fx or 0)
    eff_fx = cfx if cfx > 0 else afx
    ratio = (eff_fx / afx) if (afx > 0 and eff_fx > 0) else 1.0
    annual = inv * rate / 100.0 * ratio
    cash = annual * cash_pct / 100.0
    re = annual - cash
    eff_nav = float(cur_nav or 0) if float(cur_nav or 0) > 0 else float(avg_nav or 0)
    den = eff_nav * eff_fx
    return {"annual_div_twd": annual, "cash_twd": cash, "reinvest_twd": re,
            "new_units": re / den if den > 0 else 0.0, "cash_pct": cash_pct, "unit_pct": 100.0 - cash_pct}


@pytest.mark.parametrize("bad", [None, float("nan"), "", 0, 35, 100, 150])
def test_estimate_split_default_matches_main_for_old_callers(bad):
    r = estimate_dividend_split(100000, 6, bad, 1, 30, 30, 1)
    ref = _main_reference(100000, 6, bad, 1, 30, 30, 1)
    for k, v in ref.items():
        assert r[k] == pytest.approx(v), k
    # 舊 UI 呼叫端算術（v2_editor:207-218／tab3:2630-2635 的 int()／+=）不得崩
    assert int(r["cash_twd"]) is not None
    tot = 0.0
    tot += r["cash_twd"]
    assert isinstance(tot, float)


def test_estimate_split_state_is_attached_not_replaced():
    assert estimate_dividend_split(1e5, 6, None, 1, 30, 30, 1)["div_cash_pct_state"] == "missing"
    assert estimate_dividend_split(1e5, 6, float("nan"), 1, 30, 30, 1)["div_cash_pct_raw"] != 0
    assert estimate_dividend_split(1e5, 6, 0, 1, 30, 30, 1)["div_cash_pct_state"] == "unknown"      # 無確證的 0
    assert estimate_dividend_split(1e5, 6, 35, 1, 30, 30, 1)["div_cash_pct_state"] == "value"


def test_estimate_split_opt_in_missing_as_none():
    for bad in (None, float("nan"), ""):
        r = estimate_dividend_split(100000, 6, bad, 1, 30, 30, 1, missing_as_none=True)
        assert r["div_cash_pct_state"] == "missing"
        assert r["cash_twd"] is None and r["reinvest_twd"] is None and r["cash_pct"] is None
        assert r["annual_div_twd"] == pytest.approx(6000.0)
    # 無確證的 0／100（可能是舊填充）＝unknown：不得猜全再投（0）也不得猜全配（100）
    for amb in (0, 100, 120, "x"):
        u = estimate_dividend_split(100000, 6, amb, 1, 30, 30, 1, missing_as_none=True)
        assert u["div_cash_pct_state"] == "unknown"
        assert u["cash_twd"] is None and u["reinvest_twd"] is None and u["new_units"] is None
        assert u["cash_pct"] is None and u["unit_pct"] is None
        assert u["annual_div_twd"] == pytest.approx(6000.0)          # 不依賴拆分的總額照給
    # 正控：中間值仍正常拆分
    ok = estimate_dividend_split(100000, 6, 35, 1, 30, 30, 1, missing_as_none=True)
    assert ok["div_cash_pct_state"] == "value" and ok["cash_pct"] == 35.0
    assert ok["cash_twd"] == pytest.approx(2100.0) and ok["reinvest_twd"] == pytest.approx(3900.0)


def test_opt_in_uses_parsed_value_not_legacy_fallback_for_percent_string():
    """"50%" 狀態為 value 時，opt-in 路徑的數值必須與狀態一致（用 parse 出的 50.0），不是走舊 fallback 變 0。"""
    r = estimate_dividend_split(100000, 6, "50%", 1, 30, 30, 1, missing_as_none=True)
    assert r["div_cash_pct_state"] == "value" and r["cash_pct"] == 50.0
    assert r["cash_twd"] == pytest.approx(3000.0) and r["reinvest_twd"] == pytest.approx(3000.0)
    # 預設路徑仍與 main 相同（舊 fallback）：字串無法 float() → 零值 fallback，不受本修正影響
    d = estimate_dividend_split(100000, 6, "50%", 1, 30, 30, 1)
    assert d["cash_twd"] == 0.0 and d["cash_pct"] == 0.0
