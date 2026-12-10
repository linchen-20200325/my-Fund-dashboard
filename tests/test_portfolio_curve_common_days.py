"""組合淨值成長模擬曲線：共同交易日對齊（附錄 A §1；L1774／L1967 NAV 不可 ffill；不把缺值當 0）。"""
from pathlib import Path

import pandas as pd

from services.portfolio_curve import build_common_day_curve


def _s(dates, vals):
    return pd.Series(vals, index=pd.to_datetime(dates), dtype=float)


A = _s(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-06"], [10, 11, 12, 13])
B_LATE = _s(["2025-01-03", "2025-01-06", "2025-01-07"], [20, 22, 24])        # 較晚上市＋多一個 A 沒有的日子


def test_start_is_latest_listing_and_total_equals_principal_no_jump():
    r = build_common_day_curve({"A": A, "B": B_LATE}, {"A": 1000.0, "B": 500.0})
    assert r["start"] == pd.Timestamp("2025-01-03")
    t = r["total"]
    assert list(t.index) == [pd.Timestamp("2025-01-03"), pd.Timestamp("2025-01-06")]   # 只有共同日；07 日不補
    assert abs(t.iloc[0] - 1500.0) < 1e-9                    # 起點＝Σ投入本金，無上市日跳升
    assert abs(t.iloc[1] - (1000 * 13 / 12 + 500 * 22 / 20)) < 1e-9
    assert (r["n_funds"], r["n_days"]) == (2, 2)
    assert r["n_dropped_days"] == 3                           # 聯集 5 日（1,2,3,6,7）− 共同 2 日


def test_no_nav_is_fabricated_on_missing_days():
    r = build_common_day_curve({"A": A, "B": B_LATE}, {"A": 1.0, "B": 1.0})
    assert pd.Timestamp("2025-01-02") not in r["total"].index    # A 有、B 沒有的日子不畫（舊版 ffill 會補）
    assert pd.Timestamp("2025-01-07") not in r["total"].index
    assert not r["total"].isna().any()


def test_insufficient_data_returns_none_not_zero_curve():
    only_one_day = _s(["2025-01-03", "2025-01-10"], [1, 2])
    disjoint = _s(["2025-02-01", "2025-02-02"], [1, 2])
    assert build_common_day_curve({"A": only_one_day, "B": disjoint}, {"A": 1.0, "B": 1.0}) is None
    assert build_common_day_curve({}, {}) is None
    assert build_common_day_curve({"A": A}, {"A": 0.0}) is None          # 本金 0 不納入
    bad = _s(["2025-01-01", "2025-01-02"], [0, -1])                      # NAV ≤0 視為缺值→<2 點→不納入
    assert build_common_day_curve({"A": bad}, {"A": 100.0}) is None


def test_single_fund_keeps_all_its_days_and_starts_at_principal():
    r = build_common_day_curve({"A": A}, {"A": 800.0})
    assert len(r["total"]) == 4 and abs(r["total"].iloc[0] - 800.0) < 1e-9 and r["n_dropped_days"] == 0


def test_mutant_ffill_skipna_old_behaviour_differs():
    """負控：舊作法（outer＋ffill＋sum）在 B 上市日起點總額 ≠ Σ本金（出現跳升）；新作法不會。"""
    old = pd.DataFrame({"A": A / A.iloc[0] * 1000, "B": B_LATE / B_LATE.iloc[0] * 500}).sort_index().ffill().sum(axis=1)
    new = build_common_day_curve({"A": A, "B": B_LATE}, {"A": 1000.0, "B": 500.0})["total"]
    assert old.loc["2025-01-02"] != 1500.0 and abs(old.loc["2025-01-03"] - old.loc["2025-01-02"]) > 100   # 舊：上市日跳升
    assert abs(new.iloc[0] - 1500.0) < 1e-9


def test_ui_uses_builder_and_has_no_ffill_for_curve():
    s = (Path(__file__).resolve().parents[1] / "ui" / "tab3_portfolio.py").read_text(encoding="utf-8")
    assert "build_common_day_curve(_curve_series, _curve_amt)" in s
    assert "_curve_df.sort_index().ffill()" not in s
    assert "第一個共同交易日" in s                           # 揭露併入既有「這條線怎麼算的」說明文字


def test_nan_or_inf_principal_fund_is_excluded_not_counted_as_zero():
    r = build_common_day_curve({"A": A, "B": B_LATE}, {"A": 1000.0, "B": float("nan")})
    assert r["n_funds"] == 1 and r["start"] == pd.Timestamp("2025-01-01")      # B 被排除，不是以 0 貢獻
    assert not r["total"].isna().any() and abs(r["total"].iloc[0] - 1000.0) < 1e-9
    assert build_common_day_curve({"A": A}, {"A": float("inf")}) is None
    assert build_common_day_curve({"A": A}, {"A": float("nan")}) is None


def test_ui_shows_explicit_missing_text_when_curve_not_computable():
    s = (Path(__file__).resolve().parents[1] / "ui" / "tab3_portfolio.py").read_text(encoding="utf-8")
    assert "⬜ 無法計算：所選基金無共同交易日或投入金額缺" in s
    i = s.index("build_common_day_curve(_curve_series, _curve_amt)")
    j = s.index("⬜ 無法計算：所選基金無共同交易日或投入金額缺")
    assert j > i and "elif _curve_series:" in s[i:j]       # 只在「有納入基金卻算不出」時顯示


def test_none_result_for_disjoint_funds_is_what_ui_branch_handles():
    far = _s(["2026-01-01", "2026-01-02"], [1, 2])
    assert build_common_day_curve({"A": A, "F": far}, {"A": 1.0, "F": 1.0}) is None


def test_terminal_value_changes_because_principal_moves_to_common_start():
    """D 反例：終值會變。舊：各檔以自己首日為基準（A 1000×13/10＋B 500×22/20＝1850）；
    新：投入本金放在共同起點（A 以 01-03 的 12 為基準：1000×13/12＋500×22/20＝1633.33），起點前的漲跌不再計入。"""
    r = build_common_day_curve({"A": A, "B": B_LATE}, {"A": 1000.0, "B": 500.0})
    assert abs(r["total"].loc["2025-01-06"] - (1000 * 13 / 12 + 500 * 22 / 20)) < 1e-9
    assert abs(r["total"].loc["2025-01-06"] - 1633.3333333) < 1e-5
