"""P1 一級盤點 D1–D5（低風險）：缺值不得被當 0 的負向控制。不連網。

D1 序列覆蓋 `(max_gap or 0) > MAX_GAP`：gap 未知只會出現在 <2 點（早就 sparse／不可用），且大缺口單獨即可判 sparse。
D2 搜尋結果 nav／cnyes amount 缺值 → None（不是 0.0）。
D3 組合報酬 `.add(fill_value=0.0)`：缺日（某檔該日 NaN）不得被 0 補成「部分加總」。
D4 `principal_twd or 0` → `invest_twd=0`：確認 live 排名／推播路徑不讀 invest_twd 當權重（只有舊 UI 讀）。
D5 hot money groupby net `.sum()`：同日任一筆 buy／sell 缺值 → 整日剔除並揭露，不成為部分加總。
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


# ── D1 ────────────────────────────────────────────────────────
def _daily(n=300, gap_at=None, gap_days=0):
    idx = list(pd.bdate_range("2024-01-01", periods=n))
    if gap_at is not None:
        idx = idx[:gap_at] + [d + pd.Timedelta(days=gap_days) for d in idx[gap_at:]]
    return pd.Series(np.linspace(10, 12, n), index=pd.DatetimeIndex(idx))


def test_d1_big_gap_alone_makes_series_sparse_even_with_high_coverage():
    from services.fund_service import assess_series_coverage
    from shared.data_quality import assess_nav_cache_quality
    s = _daily(300, gap_at=150, gap_days=30)               # 約 300 點、單一 30 天缺口；覆蓋率夠高
    a = assess_series_coverage(s)
    assert a["coverage"] >= 0.6 and a["max_gap_days"] is not None and a["max_gap_days"] > 14 and a["sparse"] is True
    q = assess_nav_cache_quality(s)
    assert q["sparse"] is True and q["supports_annualized"] is False


def test_d1_unknown_gap_only_when_less_than_two_points_and_those_are_not_fail_open():
    from services.fund_service import assess_series_coverage
    from shared.data_quality import assess_nav_cache_quality
    one = pd.Series([10.0], index=pd.DatetimeIndex(["2025-01-02"]))
    assert assess_series_coverage(one)["max_gap_days"] is None and assess_series_coverage(one)["sparse"] is True
    assert assess_series_coverage(None)["sparse"] is True
    two = pd.Series([10.0, 10.1], index=pd.DatetimeIndex(["2025-01-02", "2025-01-03"]))
    assert assess_series_coverage(two)["max_gap_days"] == 1               # 2 點起 gap 必有值，不會走 `or 0`
    q = assess_nav_cache_quality(one)
    assert q["usable"] is False and q["supports_annualized"] is False


# ── D2 ────────────────────────────────────────────────────────
def test_d2_search_fundclear_missing_nav_is_none_not_zero(monkeypatch):
    from repositories.fund import fund_orchestration as FO

    class _R:
        status_code = 200

        def json(self):
            return {"data": {"list": [
                {"fundCode": "A1", "fundName": "甲", "nav": "10.5"},
                {"fundCode": "B2", "fundName": "乙"},                       # 無 nav
                {"fundCode": "C3", "fundName": "丙", "nav": "", "latestNav": "7.7"},   # nav 空字串 → 退 latestNav
                {"fundCode": "D4", "fundName": "丁", "nav": "N/A"},
            ]}}
    monkeypatch.setattr(FO.requests, "post", lambda *a, **k: _R())
    out = {r["full_key"]: r["nav"] for r in FO.search_fundclear("測試")}
    assert out == {"A1": 10.5, "B2": None, "C3": 7.7, "D4": None}


def test_d2_search_moneydj_by_name_menu_and_fundsearch_nav_is_none(monkeypatch):
    """同函式另兩條來源（選單／fundsearch 備援）原寫死 nav 0.0 → 一律 None（Missing，不是 0）。"""
    from repositories.fund import fund_orchestration as FO

    class _R:
        status_code = 200

        def __init__(self, text):
            self.text = text
    menu = '<select><option value="ABCD-XYZ123">ABCD-XYZ123 - 測試基金</option></select>'
    monkeypatch.setattr(FO, "search_fundclear", lambda kw: [])
    monkeypatch.setattr(FO._guarded_http, "guarded_get", lambda url, **k: _R(menu))
    out = FO.search_moneydj_by_name("測試")
    assert out and all(r["nav"] is None for r in out) and {r["source"] for r in out} == {"moneydj_menu"}
    page = '<table><tr><td>h</td></tr><tr><td><a href="x?a=ZZ9999">測試基金乙</a></td></tr></table>'
    monkeypatch.setattr(FO._guarded_http, "guarded_get", lambda url, **k: _R("" if "fund-page" in url else page))
    out2 = FO.search_moneydj_by_name("測試")
    assert out2 and all(r["nav"] is None for r in out2) and {r["source"] for r in out2} == {"mj_search"}


def test_d2_cnyes_sector_missing_amount_is_none_not_zero():
    from repositories.fund import sources as SRC
    import inspect
    src = inspect.getsource(SRC)
    assert 'amount = safe_float(_cnyes_pick(item, _CNYES_AMOUNT_KEYS))' in src
    assert 'safe_float(_cnyes_pick(item, _CNYES_AMOUNT_KEYS)) or 0.0' not in src


# ── D3 ────────────────────────────────────────────────────────
def test_d3_nan_day_in_one_fund_is_not_zero_filled_into_a_partial_sum():
    from services.portfolio_performance import portfolio_returns
    idx = pd.bdate_range("2025-01-01", periods=8)
    a = pd.Series([100, 101, 102, 103, 104, 105, 106, 107.0], index=idx)
    b_vals = [50, 50.5, np.nan, 51.5, 52, 52.5, 53, 53.5]                   # 第 3 天缺值
    b = pd.Series(b_vals, index=idx)
    out = portfolio_returns({"A": a, "B": b}, {"A": 0.5, "B": 0.5})
    assert out is not None
    port, codes, w, _ex = out
    bd = b.dropna()
    common = a.index.intersection(bd.index)
    assert idx[2] not in port.index                                          # 缺值日不在結果內（沒被當 0 補）
    exp = (a.loc[common].pct_change() * 0.5 + bd.loc[common].pct_change() * 0.5).dropna()
    pd.testing.assert_series_equal(port, exp, check_names=False, check_freq=False)


# ── D4 ────────────────────────────────────────────────────────
def test_d4_live_ranking_and_push_paths_never_read_invest_twd_as_weight():
    """`principal_twd or 0` → invest_twd=0：只有舊 UI（ui/）讀；live 的換標顧問／推播路徑不讀。若日後有人讀，本測試轉紅提醒先處理缺本金。"""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for rel in ("services/switch_advisor.py", "services/switch_notify.py", "scripts/weekly_switch_notify.py",
                "services/switch_strategy.py"):
        assert "invest_twd" not in (root / rel).read_text(encoding="utf-8"), rel


# ── D5 ────────────────────────────────────────────────────────
def _finmind(monkeypatch, rows):
    import fund_fetcher
    from infra import source_backoff as sb

    class _R:
        status_code = 200
        text = ""

        def json(self):
            return {"status": 200, "data": rows}
    monkeypatch.setattr(fund_fetcher, "fetch_url_with_retry", lambda *a, **k: _R())
    sb.reset_all()


def test_d5_day_with_any_missing_leg_is_dropped_not_partially_summed(monkeypatch):
    from repositories import hot_money_repository as HM
    rows = [
        {"date": "2025-02-03", "name": "Foreign_Investor", "buy": 3e8, "sell": 1e8},
        {"date": "2025-02-03", "name": "Foreign_Dealer_Self", "buy": None, "sell": 1e8},     # 缺 buy
        {"date": "2025-02-04", "name": "Foreign_Investor", "buy": 5e8, "sell": 2e8},
        {"date": "2025-02-04", "name": "Foreign_Dealer_Self", "buy": 1e8, "sell": 1e8},
    ]
    _finmind(monkeypatch, rows)
    df, err = HM._fetch_foreign_flow_series_uncached(30)
    assert not err, err
    assert list(df["date"].dt.strftime("%Y-%m-%d")) == ["2025-02-04"]       # 02-03 整日剔除，不是 +2 億的部分加總
    assert df["foreign_net_yi"].iloc[0] == pytest.approx(3.0)
    assert df.attrs["n_incomplete_days_dropped"] == 1


def test_d5_complete_data_unchanged_and_reports_zero_dropped(monkeypatch):
    from repositories import hot_money_repository as HM
    rows = [{"date": "2025-02-03", "name": "Foreign_Investor", "buy": 3e8, "sell": 1e8},
            {"date": "2025-02-04", "name": "Foreign_Investor", "buy": 5e8, "sell": 2e8}]
    _finmind(monkeypatch, rows)
    df, err = HM._fetch_foreign_flow_series_uncached(30)
    assert not err and list(df["foreign_net_yi"].round(6)) == [2.0, 3.0] and df.attrs["n_incomplete_days_dropped"] == 0
