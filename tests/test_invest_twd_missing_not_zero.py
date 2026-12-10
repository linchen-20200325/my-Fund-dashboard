"""invest_twd 缺值不當 0（附錄 A §1）：空白／無法解析 → None；services 排除缺金額並揭露檔數。"""
from __future__ import annotations

import pandas as pd

from repositories.policy._helpers import (
    _normalize_invest_twd, _normalize_invest_twd_or_none, normalize_invest_twd_column, parse_invest_twd,
    reset_invest_twd_parse_errors,
)
from services.policy_advisor_service import recommend_policy


def setup_function(_):
    reset_invest_twd_parse_errors()


def test_parse_table():
    assert parse_invest_twd(None) == (None, None)
    assert parse_invest_twd("") == (None, None)
    assert parse_invest_twd("  ") == (None, None)
    assert parse_invest_twd(float("nan")) == (None, None)
    assert parse_invest_twd("0") == (0, None)
    assert parse_invest_twd("1,000") == (1000, None)
    assert parse_invest_twd(1000.9) == (1000, None)
    assert parse_invest_twd("NT$1,000")[0] is None and parse_invest_twd("NT$1,000")[1]
    assert parse_invest_twd(float("inf"))[0] is None


def test_or_none_normalizer_and_write_path_unchanged():
    assert _normalize_invest_twd_or_none("") is None
    assert _normalize_invest_twd_or_none("1000元") is None
    assert _normalize_invest_twd_or_none("0") == 0
    assert _normalize_invest_twd_or_none("2,000") == 2000
    # 寫入 Sheet 的路徑（待 GPT）維持回 0
    assert _normalize_invest_twd("") == 0 and _normalize_invest_twd("1000元") == 0


def test_column_none_object_dtype_not_nan():
    df = pd.DataFrame({"invest_twd": [1000, "", "NT$5"]})
    normalize_invest_twd_column(df)
    assert list(df["invest_twd"]) == [1000, None, None]
    assert df["invest_twd"].dtype == object                  # NaN 會讓 int(x or 0) 丟 ValueError
    assert [int(v or 0) for v in df["invest_twd"]] == [1000, 0, 0]   # Old UI 的寫法不炸（但仍當 0，已知殘留）


def test_v1_sync_aggregates_none_not_zero():
    from repositories.policy.v1 import sync_policies_to_portfolio_funds
    df = pd.DataFrame([
        {"policy_id": "P1", "policy_name": "n", "fund_url": "http://x/a.djhtm?a=AAA", "invest_twd": None,
         "invest_date": "", "currency": "USD", "fx_at_buy": "31", "notes": "", "policy_tier": ""},
        {"policy_id": "P1", "policy_name": "n", "fund_url": "http://x/a.djhtm?a=BBB", "invest_twd": 500,
         "invest_date": "", "currency": "USD", "fx_at_buy": "31", "notes": "", "policy_tier": ""},
    ])
    funds, _ = sync_policies_to_portfolio_funds(df, [])
    by = {f["code"]: f for f in funds}
    assert by["AAA"]["invest_twd"] is None and by["AAA"]["invest_twd_missing"] is True
    assert by["BBB"]["invest_twd"] == 500 and by["BBB"]["invest_twd_missing"] is False


def test_v1_sync_both_rows_missing_stays_none():
    """N-2：同 policy＋code 兩列皆缺 → 聚合仍為 None（不變 0），且 invest_twd_missing=True。"""
    from repositories.policy.v1 import sync_policies_to_portfolio_funds
    row = {"policy_id": "P1", "policy_name": "n", "fund_url": "http://x/a.djhtm?a=AAA", "invest_twd": None,
           "invest_date": "", "currency": "USD", "fx_at_buy": "31", "notes": "", "policy_tier": ""}
    funds, _ = sync_policies_to_portfolio_funds(pd.DataFrame([dict(row), dict(row)]), [])
    assert len(funds) == 1
    assert funds[0]["invest_twd"] is None and funds[0]["invest_twd_missing"] is True


def test_policy_advisor_excludes_missing_and_discloses():
    funds = [{"invest_twd": 100, "is_core": True}, {"invest_twd": None, "is_core": False},
             {"invest_twd": float("nan"), "is_core": True}]
    r = recommend_policy(funds, target_core_pct=75.0)
    assert "另 2 檔未填投入金額（缺值，未計入比例）" in r["text"]


def test_policy_advisor_all_missing_is_empty_not_crash():
    r = recommend_policy([{"invest_twd": None}, {}], target_core_pct=75.0)
    assert r["code"] == "POLICY_EMPTY"
    # N-1：全缺時寫出缺幾檔，且提示補「投入金額」而非「單位數」
    assert "共 2 檔，其中 2 檔未填投入金額" in r["text"]
    assert "投入金額" in r["text"] and "填入單位數" not in r["text"]
    assert "✏️ 編輯持倉" in r["text"] and "📝 編輯初始持倉" not in r["text"]    # N-4：指向實際按鈕


def test_v1_sync_one_row_missing_sets_flag_both_orders():
    """N-3：同 key 一列有值、另一列缺（兩種順序）→ 金額取有值者，且 invest_twd_missing=True。"""
    from repositories.policy.v1 import sync_policies_to_portfolio_funds
    base = {"policy_id": "P1", "policy_name": "n", "fund_url": "http://x/a.djhtm?a=AAA",
            "invest_date": "", "currency": "USD", "fx_at_buy": "31", "notes": "", "policy_tier": ""}
    for first, second in ((500, None), (None, 500)):
        df = pd.DataFrame([{**base, "invest_twd": first}, {**base, "invest_twd": second}])
        funds, _ = sync_policies_to_portfolio_funds(df, [])
        assert len(funds) == 1 and funds[0]["invest_twd"] == 500 and funds[0]["invest_twd_missing"] is True


def test_ai_service_none_not_crash_and_disclosed(monkeypatch):
    import services.ai_service as A
    seen = {}
    monkeypatch.setattr(A, "call_llm", lambda prompt, **k: seen.setdefault("p", prompt) or "ok")
    funds = [{"loaded": True, "code": "AAA", "name": "a", "currency": "USD", "invest_twd": None, "metrics": {}},
             {"loaded": True, "code": "BBB", "name": "b", "currency": "USD", "invest_twd": 1000, "metrics": {}}]
    A.analyze_portfolio_mk_advisor("k", funds, {"phase": "x", "score": 1, "allocation": {}})
    p = seen["p"]
    assert "N/A(未填投入金額)" in p and "另有 1 檔未填" in p and "NT$1,000 (100.0%)" in p


# ═════════ #1543 後續（O1 N-1／N-2）：頻率釘樁與月頻對齊 ═════════

def test_sloos_is_published_quarterly_in_the_frequency_map():
    """N-1：SLOOS 為季頻（季中月承接前期值的有界 as-of 容忍 ≤120 天依此設計）；
    被改成 monthly／daily 會讓有界容忍與實際發布頻率脫鉤。"""
    from services.macro.explain import INDICATOR_FREQ_MAP
    assert INDICATOR_FREQ_MAP["SLOOS"] == "quarterly"


def test_build_macro_df_aligns_three_daily_series_on_month_start_labels():
    """N-2：`build_macro_df` 內 `_to_monthly` 對日／週頻改 resample('MS')；三條輸入皆日頻時標籤一致，
    concat 後不因標籤錯位而丟月（月底／月中標籤的月頻序列若混入才會錯位——目前三個輸入都是日頻，故不成立）。"""
    import pandas as pd
    from services.precision_service import PrecisionStrategyEngine
    idx = pd.date_range("2022-01-03", periods=900, freq="B")
    ind = {k: {"series": pd.Series(range(len(idx)), index=idx, dtype=float)}
           for k in ("VIX", "HY_SPREAD", "YIELD_10Y2Y")}
    out = PrecisionStrategyEngine().build_macro_df(ind)
    assert not out.empty and list(out.columns) == ["VIX", "HY_Spread", "Yield_Curve_10Y_2Y"]
    assert all(d.day == 1 for d in out.index)                 # 全是月初標籤
    months = pd.period_range(out.index[0], out.index[-1], freq="M")
    assert len(out) == len(months)                            # 沒有任何月份因錯位被丟


def test_build_macro_df_mid_month_labelled_monthly_series_would_be_dropped_documented():
    """N-2 反例（記錄現況，不是核准）：若混入月頻且標籤落在月中的序列，avg_days≥20 不做 resample，
    與其他 'MS' 序列做 concat→dropna 會整段對不上而回空表（Fail-Loud 的空表，不會造假）。
    目前 build_macro_df 的三個輸入都是日頻，故此情境尚未發生；日後新增月頻輸入須先對齊標籤。"""
    import pandas as pd
    from services.precision_service import PrecisionStrategyEngine
    d_idx = pd.date_range("2022-01-03", periods=900, freq="B")
    m_idx = pd.date_range("2022-01-15", periods=40, freq="MS") + pd.Timedelta(days=14)   # 每月 15 日
    ind = {"VIX": {"series": pd.Series(1.0, index=m_idx)},
           "HY_SPREAD": {"series": pd.Series(2.0, index=d_idx)},
           "YIELD_10Y2Y": {"series": pd.Series(3.0, index=d_idx)}}
    out = PrecisionStrategyEngine().build_macro_df(ind)
    assert out.empty
    # 對照：同一月頻序列改成月初標籤 → 對得上、不為空（證明上面的空表是標籤錯位造成，不是筆數不足）
    ind["VIX"] = {"series": pd.Series(1.0, index=pd.date_range("2022-02-01", periods=40, freq="MS"))}
    assert not PrecisionStrategyEngine().build_macro_df(ind).empty
