"""L2 保單持倉總表 CSV 解析 + 分析(services/portfolio_csv,v19.445)。

守:CSV 解析(表頭關鍵字/別名、#N/A、千分位、缺 policy·code 跳過)、依保單彙總(核心/衛星)、
真實報酬(現值=單位×現價×現匯、含息、台幣 fx=1)、保單排名(最差在前)、缺現價誠實不硬算。
全用**假資料**(假保單號 PA01/PA02、假金額)——絕不含任何真實保單資料。
"""
from __future__ import annotations

from services.portfolio_csv import (
    enrich_returns,
    parse_holdings,
    policy_benchmark_1y,
    policy_returns,
    summarize_by_policy,
    to_v2_rows,
)

_CSV = (
    "保單號碼,基金代碼,基金名稱,幣別,級別,持有單位數,平均成本淨值,平均含息成本,"
    "平均匯率,投資金額(TWD),現金給付%,,累積已領配息(TWD)\n"
    "PA01,FUNDX,測試基金X,美元,核心,100,10,9,30,30000,100,0.05,500\n"
    "PA01,FUNDY,測試基金Y,台幣,衛星,50,200,200,1,10000,100,#N/A,\n"
    "PA02,FUNDX,測試基金X,美元,核心,200,10,9,30,60000,80,0.05,1000\n"
)


# ── parse ──────────────────────────────────────────────────
def test_parse_basic_and_types():
    hs = parse_holdings(_CSV)
    assert len(hs) == 3
    h = hs[0]
    assert h["policy"] == "PA01" and h["code"] == "FUNDX" and h["currency"] == "美元"
    assert h["tier"] == "核心" and h["units"] == 100.0 and h["invest_twd"] == 30000.0
    assert h["cum_div_twd"] == 500.0


def test_parse_na_and_thousands():
    hs = parse_holdings("保單號碼,基金代碼,投資金額(TWD),累積已領配息(TWD)\n"
                        "PA01,FUNDY,\"1,234,567\",#N/A\n")
    assert hs[0]["invest_twd"] == 1234567.0 and hs[0]["cum_div_twd"] is None   # #N/A → None


def test_parse_skips_missing_policy_or_code():
    hs = parse_holdings("保單號碼,基金代碼,投資金額(TWD)\nPA01,,100\n,FUNDX,100\nPA01,FUNDX,100\n")
    assert len(hs) == 1 and hs[0]["policy"] == "PA01"


def test_parse_unknown_header_returns_empty():
    assert parse_holdings("a,b,c\n1,2,3\n") == []          # 認不出 policy/code → 空(§1)


# ── summarize ──────────────────────────────────────────────
def test_summarize_by_policy_core_satellite():
    s = {d["policy"]: d for d in summarize_by_policy(parse_holdings(_CSV))}
    assert s["PA01"]["invest_twd"] == 40000.0 and s["PA01"]["n_funds"] == 2
    assert s["PA01"]["core_twd"] == 30000.0 and s["PA01"]["satellite_twd"] == 10000.0
    assert abs(s["PA01"]["core_pct"] - 75.0) < 1e-9
    assert s["PA02"]["cum_div_twd"] == 1000.0


# ── enrich_returns ─────────────────────────────────────────
def test_enrich_returns_math():
    hs = parse_holdings(_CSV)
    en = enrich_returns(hs, nav_by_code={"FUNDX": 11.0, "FUNDY": 210.0}, usdtwd=31.0)
    fx = {h["code"] + h["policy"]: h for h in en}
    # PA01 FUNDX:100×11×31=34100;+500-30000 → +4600 → 15.33%
    a = fx["FUNDXPA01"]
    assert abs(a["current_value_twd"] - 34100.0) < 1e-6
    assert abs(a["total_return_twd"] - 4600.0) < 1e-6
    # 台幣 fx=1:PA01 FUNDY 50×210×1=10500
    b = fx["FUNDYPA01"]
    assert abs(b["current_value_twd"] - 10500.0) < 1e-6


def test_enrich_missing_nav_is_none():
    hs = parse_holdings(_CSV)
    en = enrich_returns(hs, nav_by_code={"FUNDY": 210.0}, usdtwd=31.0)   # 缺 FUNDX 現價
    miss = [h for h in en if h["code"] == "FUNDX"]
    assert all(h["current_value_twd"] is None and h["total_return_pct"] is None for h in miss)


# ── policy_returns 排名 ────────────────────────────────────
def test_policy_returns_ranks_worst_first():
    en = enrich_returns(parse_holdings(_CSV),
                        nav_by_code={"FUNDX": 11.0, "FUNDY": 210.0}, usdtwd=31.0)
    pr = policy_returns(en)
    # PA01 ≈ (44600+500-40000)/40000 = 12.75%;PA02 ≈ (68200+1000-60000)/60000 = 15.33%
    by = {p["policy"]: p for p in pr}
    assert abs(by["PA01"]["total_return_pct"] - 12.75) < 0.01
    assert abs(by["PA02"]["total_return_pct"] - 15.333) < 0.01
    assert by["PA01"]["rank"] == 1 and by["PA02"]["rank"] == 2   # 最差(PA01)排第 1
    assert pr[0]["policy"] == "PA01"                              # 排序:最差在前


def test_policy_returns_all_unpriced_no_rank():
    en = enrich_returns(parse_holdings(_CSV), nav_by_code={}, usdtwd=31.0)   # 全無現價
    pr = policy_returns(en)
    assert all(p["total_return_pct"] is None and p["rank"] is None for p in pr)


# ── 稽核修:F1 配息不分攤 / F2 NAV 單位守衛 / F3 覆蓋率門檻 ──────────────
def _h(code, units, cost_nav, ccy, invest, div):
    return {"policy": "P", "code": code, "name": code, "currency": ccy, "tier": "核心",
            "units": units, "cost_nav": cost_nav, "cost_incl_div": cost_nav, "fx": 1,
            "invest_twd": invest, "cash_pct": 100, "cum_div_twd": div}


def test_dividend_not_prorated_uses_actual_priced_div():
    """F1:部分已估時,配息用『已估檔實際值』加總,不按占比分攤(分攤會把未估檔配息灌進分子)。"""
    hs = [_h("F1", 1000, 10, "台幣", 10000, 0),      # 已估、無配息
          _h("F2", 1000, 10, "台幣", 10000, 0),      # 已估、無配息
          _h("F3", 1000, 10, "台幣", 10000, 9000)]   # 未估、配息 9000(不該被灌進來)
    en = enrich_returns(hs, nav_by_code={"F1": 10.0, "F2": 10.0}, usdtwd=1.0)  # F3 無現價
    p = policy_returns(en)[0]
    # 已估 2 檔:現值 20000、配息 0、成本 20000 → 0%(舊分攤法會誤成 +30%)
    assert abs(p["total_return_pct"] - 0.0) < 1e-9
    assert abs(p["coverage"] - (20000 / 30000)) < 1e-9   # 覆蓋 66.7% ≥ 60% → 有排名


def test_nav_unit_suspect_excluded():
    """F2:現價/成本淨值比異常(~31×,疑台幣計價 class 對美元成本)→ 不信任、現值 None。"""
    hs = [_h("X", 100, 10, "美元", 30000, 0)]
    en = enrich_returns(hs, nav_by_code={"X": 310.0}, usdtwd=31.0)   # 310/10 = 31× → 異常
    assert en[0]["nav_suspect"] is True and en[0]["current_value_twd"] is None
    # 正常比(11/10=1.1)→ 不 suspect、有現值
    en2 = enrich_returns(hs, nav_by_code={"X": 11.0}, usdtwd=31.0)
    assert en2[0]["nav_suspect"] is False and en2[0]["current_value_twd"] is not None


def test_policy_benchmark_1y_weighted_by_currency():
    """vs 大盤:各檔依幣別(台幣→TWII、美元→SPX)按 invest_twd 加權。"""
    b = policy_benchmark_1y(parse_holdings(_CSV), spx_1y_pct=10.0, twii_1y_pct=20.0)
    # PA01:(30000×10 + 10000×20)/40000 = 12.5;PA02:全美元 → 10.0
    assert abs(b["PA01"] - 12.5) < 1e-9 and abs(b["PA02"] - 10.0) < 1e-9


def test_policy_benchmark_missing_bench_excluded():
    b = policy_benchmark_1y(parse_holdings(_CSV), spx_1y_pct=None, twii_1y_pct=20.0)
    assert abs(b["PA01"] - 20.0) < 1e-9 and b["PA02"] is None   # 美元無大盤 → 不計/None(§1)


def test_to_v2_rows_keys_match_real_v2_schema():
    """稽核 CRITICAL 回歸:emitted 鍵必須 ⊆ 真正的 ALL_COLS_V2(不是 v1 的 _helpers.ALL_COLS)。

    v1 名(fund_url/policy_tier/fx_avg)會被 write_policy_v2 reindex 丟掉 → fund_code 空 →
    整列跳過 → ws.clear() 清空分頁 = 毀資料。此測試守住欄名正確。
    """
    from repositories.policy.v2 import ALL_COLS_V2
    rows = to_v2_rows(parse_holdings(_CSV))
    for _pr in rows.values():
        for r in _pr:
            assert set(r) <= set(ALL_COLS_V2), f"非 v2 欄位: {set(r) - set(ALL_COLS_V2)}"


def test_to_v2_rows_maps_and_groups():
    """扁平總表 → v2 分頁 row:分組、幣別/級別正規化、正確欄名(fund_code/fund_name/tier/avg_fx)。"""
    rows = to_v2_rows(parse_holdings(_CSV))
    assert set(rows) == {"PA01", "PA02"}
    _pa1 = {r["fund_code"]: r for r in rows["PA01"]}
    x = _pa1["FUNDX"]                                     # 美元/核心
    assert x["policy_id"] == "PA01" and x["currency"] == "USD" and x["tier"] == "core"
    assert x["fund_name"] == "測試基金X"
    assert x["units"] == 100.0 and x["avg_nav"] == 10.0 and x["invest_twd"] == 30000.0
    assert x["avg_fx"] == 30.0 and x["div_cash_pct"] == 100.0
    y = _pa1["FUNDY"]                                     # 台幣/衛星
    assert y["currency"] == "TWD" and y["tier"] == "satellite" and y["avg_fx"] == 1.0


def test_to_v2_rows_dedupes_two_lots_same_fund():
    """§4.6:同保單同檔多筆(多買入 lot)→ 合併一列:invest+units 加總、nav/fx 投資額加權。"""
    csv = ("保單號碼,基金代碼,幣別,級別,持有單位數,平均成本淨值,平均匯率,投資金額(TWD)\n"
           "PX,F1,美元,核心,100,10,30,30000\n"
           "PX,F1,美元,核心,200,12,32,72000\n")
    rows = to_v2_rows(parse_holdings(csv))["PX"]
    assert len(rows) == 1                                # 合併成一列(非兩列 dup)
    r = rows[0]
    assert r["invest_twd"] == 102000.0 and r["units"] == 300.0
    assert abs(r["avg_nav"] - (30000 * 10 + 72000 * 12) / 102000) < 1e-6
    assert abs(r["avg_fx"] - (30000 * 30 + 72000 * 32) / 102000) < 1e-6


def test_coverage_gate_below_threshold_not_ranked():
    """F3:已估金額覆蓋率 < 60% → 不排名(不用少數檔為整組下結論)。"""
    hs = [_h("A", 1000, 10, "台幣", 10000, 0),       # 已估(covered 10000)
          _h("B", 1000, 10, "台幣", 10000, 0),       # 未估
          _h("C", 1000, 10, "台幣", 10000, 0)]       # 未估 → 覆蓋 33%
    en = enrich_returns(hs, nav_by_code={"A": 11.0}, usdtwd=1.0)
    p = policy_returns(en)[0]
    assert p["total_return_pct"] is None and p["rank"] is None
    assert p["coverage"] < 0.6 and p["n_priced"] == 1


# ── BL-0325：級別正規化單一來源（shared.policy_tier.normalize_tier），不再子字串比對 ──────────
import pytest as _pytest_bl0325


@_pytest_bl0325.mark.parametrize("raw,want", [
    ("核心", "core"), ("衛星", "satellite"), ("core", "core"), ("CORE", "core"), (" Satellite ", "satellite"),
    ("非核心", ""), ("非衛星", ""), ("non-core", ""), ("core-ish", ""), ("核心型", ""), ("衛星核心", ""),   # 含關鍵字但不是該級別 → 未設定
    ("", ""), (None, ""), ("  ", ""), ("unknown", ""), ("其他", ""), (0, ""), (float("nan"), ""),
])
def test_bl0325_norm_tier_exact_match_unknown_is_blank_never_core(raw, want):
    from services.portfolio_csv import _norm_tier
    assert _norm_tier(raw) == want


def test_bl0325_norm_tier_is_the_single_source_same_as_normalize_tier():
    from services.portfolio_csv import _norm_tier
    from shared.policy_tier import normalize_tier
    for raw in ("核心", "衛星", "core", "非核心", "", None, "x", "Core ", "衛星 "):
        assert _norm_tier(raw) == (normalize_tier(raw) or "")


def test_bl0325_summarize_by_policy_does_not_count_non_core_as_core():
    from services.portfolio_csv import summarize_by_policy
    hs = [{"policy": "P", "code": "A", "tier": "核心", "invest_twd": 100.0},
          {"policy": "P", "code": "B", "tier": "非核心", "invest_twd": 300.0},    # 舊版子字串：被算進核心
          {"policy": "P", "code": "C", "tier": "衛星", "invest_twd": 100.0},
          {"policy": "P", "code": "D", "tier": "", "invest_twd": 100.0}]          # 未設定：不入核心也不入衛星
    (row,) = summarize_by_policy(hs)
    assert row["invest_twd"] == 600.0                  # 總投資額不變
    assert row["core_twd"] == 100.0 and row["satellite_twd"] == 100.0
    assert abs(row["core_pct"] - 100.0 / 600.0 * 100) < 1e-9


def test_bl0325_to_v2_rows_unknown_tier_written_blank_not_core():
    from services.portfolio_csv import to_v2_rows
    rows = to_v2_rows([{"policy": "P", "code": "A", "name": "A", "currency": "USD", "tier": "非核心", "invest_twd": 1.0}])
    assert rows["P"][0]["tier"] == ""
