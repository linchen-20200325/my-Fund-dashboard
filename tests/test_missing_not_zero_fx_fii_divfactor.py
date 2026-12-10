"""缺值不得當零／偽造（附錄 A §1；PROJECT_RULES L1989／L2131）：FX ffill 加界、外資 buy/sell 缺側不當 0、配息因子 NAV 無效計數。"""
import types

import numpy as np
import pandas as pd


# ── 1. FX 歷史匯率 ffill 加界 ─────────────────────────────────────────
def _fx_table(monkeypatch, series: pd.Series, capsys=None):
    import repositories.macro.yf as yf
    from services import fund_service
    monkeypatch.setattr(yf, "fetch_yf_close", lambda *a, **k: series)
    return fund_service.get_fx_rate_by_date("USD")


def test_fx_ffill_is_bounded_and_long_gap_not_fabricated(monkeypatch, capsys):
    idx = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-20", "2025-01-21"])   # 2~20 日缺口 17 天
    s = pd.Series([30.0, 30.5, 31.0, 31.2], index=idx)
    tbl = _fx_table(monkeypatch, s)
    assert tbl["2025-01-07"] == 30.5                    # 缺口前 5 天（01-03…01-07）承接前值
    assert "2025-01-08" not in tbl                      # 第 6 天起不填（舊版會一路補到 01-19）
    assert "2025-01-19" not in tbl
    assert tbl["2025-01-20"] == 31.0
    err = capsys.readouterr().err
    assert "ffill 補 5 日" in err and "超界未補 12 日" in err


def test_fx_weekend_gap_still_filled(monkeypatch):
    idx = pd.to_datetime(["2025-01-03", "2025-01-06"])     # 週五→週一
    tbl = _fx_table(monkeypatch, pd.Series([30.0, 30.2], index=idx))
    assert tbl["2025-01-04"] == 30.0 and tbl["2025-01-05"] == 30.0


def test_mutant_unbounded_ffill_would_be_caught(monkeypatch):
    """負控：無界 ffill 時 01-19 會被填（本測的斷言以 limit 為界）。"""
    idx = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-20"])
    raw = pd.Series([30.0, 30.5, 31.0], index=idx).reindex(pd.date_range("2025-01-01", "2025-01-20"))
    assert raw.ffill().loc["2025-01-19"] == 30.5
    assert np.isnan(raw.ffill(limit=5).loc["2025-01-19"])


# ── 2. 外資 buy/sell 缺側不當 0 ──────────────────────────────────────
def _fii(monkeypatch, rows):
    from repositories import macro_tw_local_repository as m
    resp = types.SimpleNamespace(json=lambda: {"status": 200, "data": rows})
    monkeypatch.setattr(m, "fetch_url", lambda *a, **k: resp)
    return m.fetch_foreign_consecutive_days()


def _r(date, buy, sell):
    return {"name": "Foreign_Investor", "date": date, "buy": buy, "sell": sell}


def test_fii_one_sided_missing_is_not_zero(monkeypatch, capsys):
    rows = [_r("2025-01-01", 100, 50), _r("2025-01-02", None, 40), _r("2025-01-03", 200, 10)]
    r = _fii(monkeypatch, rows)
    assert r["n_net_incomplete"] == 1
    assert r["today_net"] == 190 and r["consec_days"] == 1       # 缺值日中斷連買（舊版 net=-40 當真）
    assert "net 視為缺值" in capsys.readouterr().out


def test_fii_latest_row_missing_is_explicit_error(monkeypatch):
    r = _fii(monkeypatch, [_r("2025-01-01", 100, 50), _r("2025-01-02", 80, None)])
    assert r["error"] == "最新一筆外資買賣欄缺值" and r["today_net"] is None
    assert r["n_net_incomplete"] == 1


def test_fii_complete_rows_unchanged(monkeypatch):
    r = _fii(monkeypatch, [_r("2025-01-01", 100, 50), _r("2025-01-02", 80, 20), _r("2025-01-03", 60, 10)])
    assert r["n_net_incomplete"] == 0 and r["consec_days"] == 3 and r["today_net"] == 50


def test_fii_missing_columns_all_missing_not_zero(monkeypatch):
    r = _fii(monkeypatch, [{"name": "Foreign_Investor", "date": "2025-01-01"},
                           {"name": "Foreign_Investor", "date": "2025-01-02"}])
    assert r["n_net_incomplete"] == 2 and r["error"]


# ── 3. 配息因子：NAV 無效日的配息計數（數字不變）──────────────────
def test_div_factor_counts_dividends_dropped_on_invalid_nav(capsys):
    from services.fund_service import calculate_fund_total_return
    nav = pd.DataFrame({"Date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03"]),
                        "NAV": [10.0, np.nan, 10.0]})
    div = pd.DataFrame({"Date": pd.to_datetime(["2025-01-02"]), "Dividend": [0.5]})
    out = calculate_fund_total_return(nav, div)
    assert out.attrs["n_div_skipped"] == 1
    assert (out["Factor"] == 1.0).all()                 # 數字不變：該筆配息仍未計入
    assert "1 筆有配息但 NAV 無效" in capsys.readouterr().err


def test_div_factor_clean_data_zero_skipped():
    from services.fund_service import calculate_fund_total_return
    nav = pd.DataFrame({"Date": pd.to_datetime(["2025-01-01", "2025-01-02"]), "NAV": [10.0, 10.0]})
    div = pd.DataFrame({"Date": pd.to_datetime(["2025-01-02"]), "Dividend": [0.5]})
    out = calculate_fund_total_return(nav, div)
    assert out.attrs["n_div_skipped"] == 0 and abs(out["Factor"].iloc[1] - 1.05) < 1e-12


def test_div_factor_zero_dividend_on_invalid_nav_not_counted():
    """Dividend=0（含該日無配息 → fillna(0)）且 NAV 無效：不是「配息被丟棄」，不得計入 n_div_skipped。
    拿掉計數條件的 Dividend>0 會把 NAV 無效日全部算成漏配息 → 此測試轉紅。"""
    from services.fund_service import calculate_fund_total_return
    nav = pd.DataFrame({"Date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"]),
                        "NAV": [10.0, np.nan, 0.0, 10.0]})
    div0 = pd.DataFrame({"Date": pd.to_datetime(["2025-01-02"]), "Dividend": [0.0]})
    assert calculate_fund_total_return(nav, div0).attrs["n_div_skipped"] == 0
    assert calculate_fund_total_return(nav, None).attrs["n_div_skipped"] == 0   # 無配息表：NAV 無效日仍不計


def test_div_factor_positive_dividend_on_invalid_nav_counted_zero_dividend_not():
    from services.fund_service import calculate_fund_total_return
    nav = pd.DataFrame({"Date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"]),
                        "NAV": [10.0, np.nan, 0.0, 10.0]})
    div = pd.DataFrame({"Date": pd.to_datetime(["2025-01-02", "2025-01-03"]), "Dividend": [0.5, 0.0]})
    out = calculate_fund_total_return(nav, div)
    assert out.attrs["n_div_skipped"] == 1             # 只有 Dividend>0 且 NAV 無效那一筆
