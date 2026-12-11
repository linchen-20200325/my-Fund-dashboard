"""D1 動態測試第一級（AI2 裁定 2026-12-10）：指標值域硬剔除＝定義上不可能（value≤0 的必為正指標）與非有限值 → Missing＋原因。

- 單一來源：shared/signal_thresholds.py（`INDICATOR_MUST_BE_POSITIVE_KEYS` 等），L2 兩條轉換共用，不另寫第二份。
- 不補 0、不前值填補、不改其餘列；HY OAS≤0 原因寫「不可信」（非「不可能」）；殖利率／利差／政策利率（可為負或 0）**不硬剔**。
- 離群／合理範圍只做疑義旗標，屬待 GPT 內容核之候選，本檔不測也不實作（見 BACKLOG 登記）。不連網。
"""
from __future__ import annotations

import math

import pandas as pd
import pytest

from services.v2_tables import market_indicator as mi
from shared.signal_thresholds import nonpositive_value_reason
from tests.test_v2_tables_market_indicator import _series
from tests.test_v2_tables_market_indicator_fred import _frame


@pytest.mark.parametrize("key", ["vol_index", "leading_index", "coincident_index", "fx_twd_per_usd", "fx_twd_per_eur"])
@pytest.mark.parametrize("bad", [0.0, -0.0, -1.0, -1e-9])
def test_must_be_positive_keys_reject_nonpositive(key, bad):
    assert nonpositive_value_reason(key, bad) is not None and "必為正" in nonpositive_value_reason(key, bad)


@pytest.mark.parametrize("key", ["taiex", "sp500"])
@pytest.mark.parametrize("bad", [0.0, -1.0])
def test_taiex_sp500_not_hard_rejected_at_fetch_layer_l2_owns_the_reason(key, bad):
    """taiex／sp500 的 ≤0 由 L2 normalize_pair 以 `nonpositive_excluded` 揭露；取數層先剔會讓具體原因降級（#1617／#1622 鎖）。"""
    assert nonpositive_value_reason(key, bad) is None


@pytest.mark.parametrize("ok", [1e-9, 0.01, 12.5, 1e6])
def test_tiny_positive_is_in_domain(ok):
    assert nonpositive_value_reason("vol_index", ok) is None


def test_hy_oas_nonpositive_is_distrusted_not_impossible():
    why = nonpositive_value_reason("credit_spread_pct", 0.0)
    assert why and "不可信" in why and "不可能" not in why


@pytest.mark.parametrize("key", ["term_spread_pct", "policy_rate_pct", "us10y", "us2y"])
@pytest.mark.parametrize("v", [-3.0, 0.0])
def test_rates_and_spreads_are_not_hard_rejected(key, v):
    assert nonpositive_value_reason(key, v) is None          # 負值與 0.0 可採用


def test_nan_is_not_handled_here():
    assert nonpositive_value_reason("vol_index", math.nan) is None


def _rows(values, key="vol_index"):
    dates = pd.date_range("2026-09-01", periods=len(values), freq="B")
    s = _series(values, dates)
    return mi.rows_from_daily_close(key, s, None, value_unit="index", obs_date_rule=mi.OBS_DATE_SAME_DAY)


def test_daily_close_drops_nonpositive_and_discloses_count_without_touching_others():
    rows, err, skipped = _rows([18.0, 0.0, 19.5, -2.0, 20.0, 21.0])
    assert err is None
    vals = [r["value_num"] for r in rows]
    assert 0.0 not in vals and -2.0 not in vals                      # 不補 0
    assert any("值域" in m and "2 筆" in m for m in skipped), skipped
    assert set(vals) <= {18.0, 19.5, 20.0, 21.0}                      # 其餘列逐位元等於輸入（不改值）


def test_daily_close_fx_key_nonpositive_rejected():
    rows, _err, skipped = _rows([32.0, 0.0, 31.5], key="fx_twd_per_eur")
    assert all(r["value_num"] > 0 for r in rows)
    assert any("值域" in m for m in skipped)


def test_daily_close_rates_key_not_in_domain_set_keeps_zero():
    rows, _err, skipped = _rows([0.0, 1.0], key="unknown_key_like_rate")
    assert any(r["value_num"] == 0.0 for r in rows) and not any("值域" in m for m in skipped)


def test_fred_vintage_current_version_nonpositive_drops_whole_period():
    recs = [("2026-07-01", "2026-08-01", "9999-12-31", 0.0)]         # HY OAS 現行版次 0.0 → 不可信
    rows, err, skipped = mi.rows_from_fred_vintages("credit_spread_pct", _frame(recs), None, value_unit="pp")
    assert err is None and rows == []
    assert any("值域" in m for m in skipped), skipped


def test_fred_vintage_rate_keys_keep_negative_and_zero():
    recs = [("2026-07-01", "2026-08-01", "9999-12-31", -0.5), ("2026-08-01", "2026-09-02", "9999-12-31", 0.0)]
    rows, err, _sk = mi.rows_from_fred_vintages("term_spread_pct", _frame(recs), None, value_unit="pp")
    assert err is None and sorted(r["value_num"] for r in rows) == [-0.5, 0.0]


# ── O1 #1614 N-2：非有限值（NaN／inf）→ Missing 的直接鎖（經轉換層，非僅 `nonpositive_value_reason`）──

@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_daily_close_nonfinite_is_missing_not_written(bad):
    rows, err, skipped = _rows([18.0, bad, 19.5, 20.0])
    vals = [r["value_num"] for r in rows]
    assert err is None
    assert all(math.isfinite(v) for v in vals), vals                  # NaN／inf 不得進列（缺≠0、不補值）
    assert 0.0 not in vals and set(vals) <= {18.0, 19.5, 20.0}
    assert any("非有限值" in m and "1 筆" in m for m in skipped), skipped  # 原因與筆數必須揭露


def test_daily_close_nan_only_series_yields_no_rows_not_zero():
    rows, _err, skipped = _rows([math.nan, math.nan, math.nan])
    assert rows == [] or all(math.isfinite(r["value_num"]) and r["value_num"] != 0.0 for r in rows)
    assert any("非有限值" in m for m in skipped), skipped


def test_nonfinite_guard_removed_mutant_turns_red(monkeypatch):
    """突變：拿掉轉換層的有限性判斷（`math.isfinite` 恆真）→ 「非有限值 N 筆」揭露消失（資料雖被後段契約擋下，但原因不可見）；
    證明上列直接鎖（要求揭露）有咬合。"""
    monkeypatch.setattr(mi.math, "isfinite", lambda _x: True)
    _rows_out, _err, skipped = _rows([18.0, math.nan, 19.5, 20.0])
    assert not any("非有限值" in m for m in skipped)


# ── 跨層鎖（AI2／D1 補三十三 (b)）：值域閘只管 B 線指標；TAIEX／S&P 的 ≤0 剔除揭露（excluded 日期／shifted）必須原樣保留到 L2 ──
def test_last_nonpositive_taiex_point_keeps_excluded_date_and_shifted_flag_through_the_view():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent / "ui_v3"))
    import market_stubs as ms
    from services.v2_domain.normalization import normalize_pair
    from ui_v3.adapters import market_page as adapter

    td, ud = ms.long_tw_dates(), ms.long_us_dates()
    tw_vals = ms.wave(len(td), 15000, 3.0, 400)
    tw_vals[-1] = 0.0                                              # 最新一筆為 0
    us_vals = ms.wave(len(ud), 4000, 1.5, 150)
    view = ms.view(tw=(ms.taiex(td, tw_vals), None), us=(ms.sp500(ud, us_vals), None))
    by_key = adapter._by_key(view)
    comparison = normalize_pair({k: adapter._points(by_key[k]) for k in ("taiex", "sp500")}, "3M")
    tw = [r for r in comparison.series if r.key == "taiex"][0]
    assert len(tw.excluded_nonpositive_dates) == 1 and tw.last_obs_shifted is True   # 取數層未先吞掉揭露
