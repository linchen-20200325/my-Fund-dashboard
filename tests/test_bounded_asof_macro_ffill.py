"""總經／加密 ffill 加時間界（附錄 A §1／L1989；AI2 裁定 2026-12-10：日≤5、週≤10、月≤45、季≤120 天）。"""
import numpy as np
import pandas as pd

from shared.ffill_bounds import bounded_asof, infer_freq, tolerance_days


def _s(dates, vals):
    return pd.Series(vals, index=pd.to_datetime(dates), dtype=float)


def test_daily_series_fills_up_to_5_days_only(capsys):
    s = _s(["2025-01-01", "2025-01-02"], [1.0, 2.0])
    tgt = pd.date_range("2025-01-01", "2025-01-12")
    out = bounded_asof(s, tgt, "daily", label="t")
    assert out.loc["2025-01-07"] == 2.0                  # 距 01-02 五天
    assert np.isnan(out.loc["2025-01-08"])               # 第六天起超界
    err = capsys.readouterr().err
    assert "承接 5 筆" in err and "超界缺值 5 筆" in err


def test_monthly_tolerance_45_and_quarterly_by_observed_cadence():
    m = _s(["2025-01-31", "2025-02-28", "2025-03-31", "2025-04-30"], [1, 2, 3, 4])
    assert infer_freq(m) == "monthly" and tolerance_days(None, m) == 45
    q = _s(["2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31"], [1, 2, 3, 4])
    assert infer_freq(q) == "quarterly" and tolerance_days("monthly", q) == 120   # spec 標月頻但實際季頻→取 120
    tgt = pd.date_range("2024-03-31", "2025-06-30", freq="ME")
    out = bounded_asof(q, tgt, "monthly")
    assert out.loc["2024-04-30"] == 1 and out.loc["2024-05-31"] == 1               # 季頻中間月承接
    assert np.isnan(out.loc["2025-06-30"])                                         # 距 2024-12-31 逾 120 天（181 天）
    assert out.loc["2025-03-31"] == 4                                              # 90 天內仍承接


def test_undefined_freq_few_points_uses_strictest_daily():
    s = _s(["2025-01-01", "2025-02-01"], [1.0, 2.0])            # <3 筆無法推定→日頻 5 天
    out = bounded_asof(s, pd.date_range("2025-02-01", "2025-02-20"), None)
    assert out.loc["2025-02-06"] == 2.0 and np.isnan(out.loc["2025-02-07"])


def test_empty_and_leading_nan_not_counted_as_over(capsys):
    assert bounded_asof(pd.Series(dtype=float), pd.date_range("2025-01-01", periods=3)).isna().all()
    s = _s(["2025-01-05"], [1.0])
    out = bounded_asof(s, pd.date_range("2025-01-01", "2025-01-06"), "daily")
    assert np.isnan(out.loc["2025-01-04"]) and out.loc["2025-01-06"] == 1.0
    assert "超界缺值 0 筆" in capsys.readouterr().err               # 首筆觀測之前的 NaN 不算超界


def test_mutant_unbounded_ffill_differs():
    s = _s(["2025-01-01", "2025-01-02"], [1.0, 2.0])
    tgt = pd.date_range("2025-01-01", "2025-03-01")
    assert s.reindex(tgt, method="ffill").loc["2025-03-01"] == 2.0       # 舊：承接 58 天
    assert np.isnan(bounded_asof(s, tgt, "daily").loc["2025-03-01"])     # 新：超界缺值


# ── 各處接線 ─────────────────────────────────────────────────────────
def test_spread_series_long_gap_month_is_missing_not_carried():
    from repositories.macro.math_utils import spread_series
    d1 = pd.date_range("2024-01-31", "2024-12-31", freq="ME")
    long_ = pd.DataFrame({"date": d1, "value": np.linspace(4, 5, len(d1))})
    short = long_.copy()
    short["value"] = 3.0
    short = short[~short["date"].isin(pd.to_datetime(["2024-05-31", "2024-06-30", "2024-07-31"]))]   # short 缺連續 3 個月
    out = spread_series(long_, short, 24)
    assert pd.Timestamp("2024-06-30") not in out.index and pd.Timestamp("2024-07-31") not in out.index   # 超界月不承接
    assert pd.Timestamp("2024-05-31") in out.index                                                        # 缺 1 月（≤45 天）仍承接


def test_to_monthly_quarterly_filled_but_long_gap_not():
    from services.macro.causal_sankey import _to_monthly
    q = _s(["2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31", "2025-06-30"], [1, 2, 3, 4, 5])
    out = _to_monthly(q)
    assert pd.Timestamp("2023-11-30") in out.index                       # 季頻中間月承接
    assert pd.Timestamp("2024-06-30") not in out.index                   # 距 2023-12-31 逾界→缺值被 dropna


def test_wiring_source_pins():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    for rel in ("repositories/macro/math_utils.py", "services/macro/causal_sankey.py", "services/liquidity_engine.py",
                "services/macro/us_indicators.py", "services/macro/validation.py", "scripts/calibrate_macro_score.py"):
        t = (root / rel).read_text(encoding="utf-8")
        assert "bounded_asof(" in t, rel
        code = "\n".join(ln for ln in t.splitlines() if not ln.lstrip().startswith("#"))
        assert ".ffill()" not in code and 'method="ffill"' not in code, rel


# ── #1543 退修 F-1：日頻終於月中，當月仍含、值＝最新觀測（不退成上月底舊值）──────────────
def test_spread_series_daily_ending_midmonth_keeps_current_month():
    from repositories.macro.math_utils import spread_series
    d = pd.bdate_range("2024-09-02", "2024-12-09")          # 終於 12 月中（距月底 22 天 > 5）
    long_ = pd.DataFrame({"date": d, "value": np.linspace(4.0, 4.5, len(d))})
    short = pd.DataFrame({"date": d, "value": np.linspace(3.9, 3.0, len(d))})
    out = spread_series(long_, short, 24)
    assert out.index[-1] == pd.Timestamp("2024-12-09")      # 最後一點＝最新觀測日，不偽造月底
    assert out.iloc[-1] == round(4.5 - 3.0, 10) or abs(out.iloc[-1] - 1.5) < 1e-9
    assert pd.Timestamp("2024-11-30") in out.index          # 完整月份仍是月底點


def test_to_monthly_daily_ending_midmonth_keeps_latest_obs():
    from services.macro.causal_sankey import _to_monthly
    d = pd.bdate_range("2024-09-02", "2024-12-09")
    s = pd.Series(np.arange(len(d), dtype=float), index=d)
    out = _to_monthly(s)
    assert out.index[-1] == pd.Timestamp("2024-12-09") and out.iloc[-1] == s.iloc[-1]


def test_month_end_targets_helper_cases():
    from shared.ffill_bounds import month_end_targets
    s = _s(["2024-11-29", "2024-12-09"], [1, 2])
    assert list(month_end_targets(s)) == [pd.Timestamp("2024-11-30"), pd.Timestamp("2024-12-09")]
    s2 = _s(["2024-11-30", "2024-12-31"], [1, 2])             # 終於月底 → 不動
    assert list(month_end_targets(s2)) == [pd.Timestamp("2024-11-30"), pd.Timestamp("2024-12-31")]
    assert len(month_end_targets(pd.Series(dtype=float))) == 0


# ── F-2：兩年前舊值不承接到今天；spec 頻率貢獻被釘住 ─────────────────────────────────
def test_two_year_old_value_not_carried_to_today():
    s = _s(["2022-12-01", "2022-12-02", "2022-12-05"], [1.0, 2.0, 3.0])
    out = bounded_asof(s, pd.DatetimeIndex(["2024-12-09"]), "daily")
    assert np.isnan(out.iloc[0])


def test_spec_freq_contributes_to_tolerance():
    few = _s(["2025-01-01", "2025-02-01"], [1.0, 2.0])        # <3 筆無法推定
    assert tolerance_days("weekly", few) == 10 and tolerance_days("monthly", few) == 45
    assert tolerance_days("quarterly", few) == 120 and tolerance_days(None, few) == 5
    out = bounded_asof(few, pd.DatetimeIndex(["2025-02-20"]), "monthly")   # 19 天，spec 月頻 → 承接
    assert out.iloc[0] == 2.0
