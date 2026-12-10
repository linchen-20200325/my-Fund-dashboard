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
    # 缺值日不是中斷、也不補 0：連買只數已知日（01-01、01-03 → 2），並揭露不完整（舊版 net=-40 當真、後又當中斷截短）
    assert r["today_net"] == 190 and r["consec_days"] == 2
    assert r["streak_incomplete"] is True and r["streak_gap_days"] == 1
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


# ── 2b. 缺值日不是中斷（P1 c7578987548）：不截短、不補 0、揭露不完整 ─────────
def _legacy_streaks(nets):
    """改動前（無 NaN 時）的 consec／prev_streak 算法逐字參照，供無缺值資料的等價性驗證。"""
    last_sign = 1 if nets[-1] > 0 else (-1 if nets[-1] < 0 else 0)
    consec = 0
    for v in reversed(nets):
        sign = 1 if v > 0 else (-1 if v < 0 else 0)
        if sign == last_sign and sign != 0:
            consec += 1
        else:
            break
    prev_streak = 0
    if consec < len(nets):
        before = nets[:len(nets) - consec]
        if before:
            prev_sign = 1 if before[-1] > 0 else (-1 if before[-1] < 0 else 0)
            for v in reversed(before):
                sign = 1 if v > 0 else (-1 if v < 0 else 0)
                if sign == prev_sign and sign != 0:
                    prev_streak += 1
                else:
                    break
            prev_streak = prev_streak * prev_sign
    return consec * last_sign, prev_streak


def _rows_from_nets(nets):
    out = []
    for i, n in enumerate(nets):
        d = f"2025-02-{i + 1:02d}"
        out.append(_r(d, None, 0) if n is None else _r(d, max(n, 0) + 100, 100 - min(n, 0)))
    return out


def test_fii_no_missing_matches_legacy_algorithm_on_many_series(monkeypatch):
    import itertools
    import random
    rng = random.Random(7)
    series = [[rng.choice([-30, -1, 0, 1, 40]) for _ in range(rng.randint(2, 12))] for _ in range(300)]
    series += [list(p) for p in itertools.product([-1, 0, 1], repeat=4)]
    for nets in series:
        # buy-sell 還原成 net：_rows_from_nets 讓 net==n
        import types as _t
        from repositories import macro_tw_local_repository as m
        rows = _rows_from_nets(nets)
        resp = _t.SimpleNamespace(json=lambda rows=rows: {"status": 200, "data": rows})
        monkeypatch.setattr(m, "fetch_url", lambda *a, _resp=resp, **k: _resp)
        r = m.fetch_foreign_consecutive_days.__wrapped__() if hasattr(m.fetch_foreign_consecutive_days, "__wrapped__") else m.fetch_foreign_consecutive_days()
        assert r.get("error") is None
        assert (r["consec_days"], r["prev_streak"]) == _legacy_streaks(nets), nets
        assert r["streak_incomplete"] is False and r["streak_gap_days"] == 0


def test_fii_mid_gap_does_not_truncate_streak_and_is_flagged(monkeypatch):
    r = _fii(monkeypatch, _rows_from_nets([10, 10, 10, None, 10, 10]))
    assert r["consec_days"] == 5                                   # 缺值日略過，連買 5 個已知日（不被截成 2）
    assert r["streak_incomplete"] is True and r["streak_gap_days"] == 1
    assert "不完整" in r["inflection"]


def test_fii_gap_is_never_counted_as_zero_or_reverse(monkeypatch):
    r = _fii(monkeypatch, _rows_from_nets([-5, -5, None, None, -5]))
    assert r["consec_days"] == -3 and r["streak_gap_days"] == 2 and r["today_net"] == -5


def test_fii_prev_streak_skips_gap_between_runs(monkeypatch):
    # 前段連賣 3 日，中間有缺值日，再連買 2 日
    r = _fii(monkeypatch, _rows_from_nets([-7, -7, -7, None, 9, 9]))
    assert r["consec_days"] == 2 and r["prev_streak"] == -3
    assert r["streak_incomplete"] is True


def test_fii_real_zero_net_still_breaks_the_streak(monkeypatch):
    r = _fii(monkeypatch, _rows_from_nets([10, 10, 0, 10, 10]))
    assert r["consec_days"] == 2 and r["streak_incomplete"] is False       # 真實 0 淨額是中斷，不是缺值


def test_fii_boundary_gap_counted_once(monkeypatch):
    # [-1,-1,缺,2,3]：缺值夾在兩段交界，只算 1 次（D1 突變體：_run 不計 used → 重複計成 2）
    r = _fii(monkeypatch, _rows_from_nets([-1, -1, None, 2, 3]))
    assert r["consec_days"] == 2 and r["prev_streak"] == -2
    assert r["streak_gap_days"] == 1 and r["streak_incomplete"] is True


def test_fii_gap_inside_previous_segment_is_counted(monkeypatch):
    # [1,缺,1,-1,-1]：缺值在「前一段」內部，也要計入且不截短前段
    r = _fii(monkeypatch, _rows_from_nets([1, None, 1, -1, -1]))
    assert r["consec_days"] == -2 and r["prev_streak"] == 2
    assert r["streak_gap_days"] == 1 and r["streak_incomplete"] is True


def test_fii_gap_inside_streaks_equals_n_net_incomplete(monkeypatch):
    r = _fii(monkeypatch, _rows_from_nets([1, None, 1, -1, -1]))
    assert r["n_net_incomplete"] == 1 == r["streak_gap_days"]


def test_fii_gap_outside_streaks_only_in_n_net_incomplete(monkeypatch):
    # 缺值在更早、未被連續段觸及 → 只出現在 n_net_incomplete（取數窗內缺值，不一定在連續段內）
    r = _fii(monkeypatch, _rows_from_nets([None, 1, 0, 1, 1]))
    assert r["n_net_incomplete"] == 1 and r["streak_gap_days"] == 0 and r["streak_incomplete"] is False


def test_validate_foreign_consec_dict_consumes_gap_fields():
    import pytest
    from shared.schemas import validate_foreign_consec_dict as v
    base = {"consec_days": 2, "today_net": 5, "reversed": False, "source": "FinMind:x",
            "fetched_at": "2026-12-10T00:00:00+00:00"}
    assert v({**base}) == base                                               # 舊快取無欄位：放行
    ok = {**base, "streak_gap_days": 1, "streak_incomplete": True, "n_net_incomplete": 3}
    assert v(dict(ok)) == ok
    for bad in ({"streak_gap_days": 1, "streak_incomplete": False},          # 揭露旗標被弄丟
                {"streak_gap_days": 0, "streak_incomplete": True},           # 偽造不完整
                {"streak_gap_days": -1, "streak_incomplete": False},
                {"streak_gap_days": 2, "streak_incomplete": True, "n_net_incomplete": 1}):   # 窗內缺值數 < 連續段缺口
        with pytest.raises(ValueError):
            v({**base, **bad})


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


def test_validate_foreign_consec_dict_rejects_bool_and_orphan_fields():
    """P1 補強：bool 當 gap／n_net_incomplete、無 gap 時 n_net_incomplete 型別或負值、單獨出現 streak_incomplete → 全擋；合法形放行。"""
    import pytest
    from shared.schemas import validate_foreign_consec_dict as v
    base = {"consec_days": 2, "today_net": 5, "reversed": False, "source": "FinMind:x",
            "fetched_at": "2026-12-10T00:00:00+00:00"}
    for bad in ({"streak_gap_days": True, "streak_incomplete": True},        # bool 冒充 int（True==1）
                {"streak_gap_days": False, "streak_incomplete": False},
                {"n_net_incomplete": True},                                    # 無 gap：n_net_incomplete 型別
                {"n_net_incomplete": -1},                                      # 無 gap：負值
                {"n_net_incomplete": "2"},
                {"streak_incomplete": True},                                   # 單獨出現
                {"streak_incomplete": False}):
        with pytest.raises(ValueError):
            v({**base, **bad})
    assert v({**base, "n_net_incomplete": 0}) == {**base, "n_net_incomplete": 0}        # 無 gap 但合法
    ok = {**base, "streak_gap_days": 0, "streak_incomplete": False, "n_net_incomplete": 0}
    assert v(dict(ok)) == ok
