# -*- coding: utf-8 -*-
"""69 C12（配息率窗口）、C13（配息頻率）、C15（CNH／CNY）特徵化測試（規格：P1 #1435 c7574391683）。

描述現況，不代表核准現況語意。

- 只鎖「現在程式實際做的事」，**不是**規格、**不是**客戶核准語意；分歧照實並列，不判定哪個口徑正確。
- 命名：`test_char_agreement_c1x_*`／`test_char_divergence_c1x_*`；期望不變量用 `test_desired_*` ＋ `xfail(strict=True)`。
- 凡「缺值當零、或以不完整資料冒充完整結果」的現況**不鎖成預期值**，改用 `xfail(strict=True)` 並寫明原因。
- 硬約束：只新增 tests/、不改產品碼、不連網（FX 一律 monkeypatch 記錄 pair 並回固定值）、不依賴今日（D2 重算分支一律傳 `series`）。
"""
from __future__ import annotations

import ast
import datetime as dt
import pathlib

import numpy as np
import pandas as pd
import pytest

import services.fund_service as _FS0

_REAL_GET_FX_RATE_BY_DATE = _FS0.get_fx_rate_by_date       # fund_row 測試會替換 FS 上的同名屬性；此處留原函式
_ROOT = pathlib.Path(__file__).resolve().parents[1]
MARKER = "描述現況，不代表核准現況語意"


@pytest.fixture(autouse=True)
def _clean_caches():
    from infra.cache import clear_all_caches
    clear_all_caches()
    yield
    clear_all_caches()


# ── Fixture F-DIV-W：600 個營業日、NAV 平 100；配息 2023-12-11（恰在 D1 窗口邊界）與 2024-06-11 各 1.0 ──
_ANCHOR = dt.date(2024, 12, 10)
_DIV_BOUNDARY = "2023-12-11"
_DIV_INSIDE = "2024-06-11"


def _flat_nav() -> pd.Series:
    return pd.Series(100.0, index=pd.bdate_range(end="2024-12-10", periods=600))


def _divs():
    return [{"date": _DIV_INSIDE, "amount": 1.0}, {"date": _DIV_BOUNDARY, "amount": 1.0}]


def _d3_rows(*pairs):
    return [{"ex_date": d, "div_per_unit_orig_ccy": a, "ccy": "USD"} for d, a in pairs]


def _d3(rows):
    from ui_v2.exp.live import dividend_ratio
    return dividend_ratio(100.0, "USD", _ANCHOR, rows, settled=True,
                          coverage_start=dt.date(2020, 1, 1), accum_confirmed=False)


def _d2_recalc(divs, series=None):
    from services.health.dividend import resolve_dividend_rate_12m
    return resolve_dividend_rate_12m({"dividends": divs, "series": _flat_nav() if series is None else series,
                                      "metrics": {"nav": 100.0}})


# ═════════════════════════ C12｜配息率窗口（#8）═════════════════════════

def test_char_divergence_c12a_boundary_day_d1_d2_exclude_d3_include():
    """描述現況，不代表核准現況語意。窗口邊界日 2023-12-11：D1／D2 窗口 (anchor−365d, anchor]（不含）、D3 窗口 (2023-12-10, anchor]（含）。"""
    from services.fund_service import calc_metrics
    from services.health.dividend import resolve_dividend_rate_12m
    m = calc_metrics(_flat_nav(), _divs())
    assert m["annual_div_rate"] == pytest.approx(1.0)                     # D1：僅 2024-06-11 入窗
    d2_metrics = resolve_dividend_rate_12m({"metrics": m, "dividends": _divs()})
    assert (d2_metrics["status"], d2_metrics["value_pct"], d2_metrics["window_end"], d2_metrics["label"]) == (
        "ok", pytest.approx(1.0), "2024-12-10", "divs_12m_sum")
    d2_recalc = _d2_recalc(_divs())
    assert d2_recalc["value_pct"] == pytest.approx(1.0) and d2_recalc["div_count"] == 1
    kind, ratio, _ = _d3(_d3_rows((_DIV_INSIDE, 1.0), (_DIV_BOUNDARY, 1.0)))
    assert kind == "ok" and ratio == pytest.approx(2.0)                   # D3：兩筆都入窗
    assert m["annual_div_rate"] != ratio


def test_char_agreement_c12a_d1_d2_same_value_two_branches():
    """描述現況，不代表核准現況語意。D2 的 metrics 分支與重算分支對同一序列與 D1 同值（同一公式兩個住址）。"""
    from services.fund_service import calc_metrics
    m = calc_metrics(_flat_nav(), _divs())
    assert _d2_recalc(_divs())["value_pct"] == pytest.approx(m["annual_div_rate"])


def test_char_divergence_c12b_date_vs_ex_date_field():
    """描述現況，不代表核准現況語意。同一筆 {date 2023-12-11, ex_date 2023-12-13}：D1 讀 `date`（窗外 → None）、D3 讀 `ex_date`（窗內 → ok 1.0）。"""
    from services.fund_service import calc_metrics
    row = {"date": _DIV_BOUNDARY, "ex_date": "2023-12-13", "amount": 1.0}
    assert calc_metrics(_flat_nav(), [row])["annual_div_rate"] is None
    kind, ratio, _ = _d3(_d3_rows(("2023-12-13", 1.0)))
    assert kind == "ok" and ratio == pytest.approx(1.0)


def test_char_divergence_c12c_same_day_duplicate_three_dispositions():
    """描述現況，不代表核准現況語意。同日重複兩筆：D1 直接 SchemaError、D2 重算分支兩筆加總 2.0。"""
    from services.fund_service import calc_metrics
    dup = [{"date": _DIV_INSIDE, "amount": 1.0}, {"date": _DIV_INSIDE, "amount": 1.0}]
    with pytest.raises(Exception) as ei:
        calc_metrics(_flat_nav(), dup)
    assert type(ei.value).__name__ == "SchemaError" and "date 不可重複" in str(ei.value)
    d2 = _d2_recalc(dup)
    assert d2["value_pct"] == pytest.approx(2.0) and d2["div_count"] == 2


def test_char_divergence_c12c_d3_sums_rows_it_is_given_dedup_is_data_layer():
    """描述現況，不代表核准現況語意。D3 `dividend_ratio` 本身不去重：給它兩列同日同額就加總 2.0；
    「資料層只留一筆」屬資料層（P1 規格註記），本檔不連資料層，故只鎖本函式對輸入列的處置。"""
    kind, ratio, _ = _d3(_d3_rows((_DIV_INSIDE, 1.0), (_DIV_INSIDE, 1.0)))
    assert kind == "ok" and ratio == pytest.approx(2.0)


def test_char_divergence_c12d_amount_field_contract():
    """描述現況，不代表核准現況語意。欄位契約不一致：D1 缺 `amount` → ValueError（Fail Loud）；D2 重算分支接受 `div_per_unit` → 1.0。"""
    from services.fund_service import calc_metrics
    with pytest.raises(ValueError, match="amount"):
        calc_metrics(_flat_nav(), [{"date": _DIV_INSIDE}])
    d2 = _d2_recalc([{"date": _DIV_INSIDE, "div_per_unit": 1.0}])
    assert d2["value_pct"] == pytest.approx(1.0)


def test_char_c12_d2_without_series_anchors_on_now_so_not_pinned_to_today():
    """描述現況，不代表核准現況語意。D2 重算分支「無 series → 錨點退回 datetime.now」是時間相依設計；
    本測只鎖『錨點隨今日、window_end 不是 2024-12-10』，不鎖今日值（避免依賴今日）。"""
    from services.health.dividend import resolve_dividend_rate_12m
    r = resolve_dividend_rate_12m({"dividends": _divs(), "metrics": {"nav": 100.0}})
    assert r["window_end"] is not None and r["window_end"] != "2024-12-10" and r["window_end"] >= "2025-01-01"


@pytest.mark.xfail(strict=True, reason="incomplete≠complete 待修：D2 重算分支在無 series（錨點不明）時以『今天』冒充最新 NAV 日當窗口錨點，"
                   "輸出看似完整的 window_end；desired：錨點不明 → 不給窗口結果（status unavailable／window_end None）。")
def test_desired_c12_d2_without_series_does_not_invent_anchor():
    from services.health.dividend import resolve_dividend_rate_12m
    r = resolve_dividend_rate_12m({"dividends": _divs(), "metrics": {"nav": 100.0}})
    assert r["window_end"] is None


# ═════════════════════════ C13｜配息頻率（#9）═════════════════════════
# `div_freq_n` 是 calc_metrics 區域變數、不在輸出 dict；現況只能經 `div_stability.cv`（取前 div_freq_n 筆）間接觀測。
# 金額 1..7（新→舊）：cv(n=4)=51.6、cv(n=7 全取)=54.0。

def _gap_divs(gaps):
    d = dt.date(2024, 12, 1)
    out = [{"date": d.isoformat(), "amount": 1.0}]
    for i, g in enumerate(gaps, start=2):
        d = d - dt.timedelta(days=g)
        out.append({"date": d.isoformat(), "amount": float(i)})
    return out


def _d15_cv(gaps) -> float:
    from services.fund_service import calc_metrics
    return calc_metrics(_flat_nav(), _gap_divs(gaps))["div_stability"]["cv"]


def _d16(gaps) -> dict:
    from services.dividend_calendar import infer_schedule
    return infer_schedule(_gap_divs(gaps))


_C13_CASES = [
    ("mixed_30x5_150", [30] * 5 + [150], 51.6, "irregular", 30.0),
    ("all_60", [60] * 6, 51.6, "irregular", 60.0),
    ("all_30", [30] * 6, 54.0, "monthly", 30.0),
    ("all_91", [91] * 6, 51.6, "quarterly", 91.0),
]


@pytest.mark.parametrize("name,gaps,cv,cadence,med", _C13_CASES, ids=[c[0] for c in _C13_CASES])
def test_char_c13_d15_window_via_cv_and_d16_cadence_current_values(name, gaps, cv, cadence, med):
    """描述現況，不代表核准現況語意。D15（calc_metrics，前 ≤6 間距『平均』）以 cv 間接觀測窗口 n；D16（infer_schedule，『中位數』＋帶寬）。"""
    assert _d15_cv(gaps) == pytest.approx(cv)
    s = _d16(gaps)
    assert s["cadence"] == cadence and s["med_gap"] == pytest.approx(med)


@pytest.mark.parametrize("gaps", [[30] * 5 + [150], [60] * 6], ids=["mixed", "all_60"])
def test_char_divergence_c13a_d15_says_quarterly_d16_says_irregular(gaps):
    """描述現況，不代表核准現況語意。同一配息史：D15 判季配（n=4 → cv 51.6）而 D16 判 irregular。"""
    assert _d15_cv(gaps) == pytest.approx(51.6)        # n=4 的特徵值（n=7 則為 54.0）
    assert _d16(gaps)["cadence"] == "irregular"


def test_char_c13_d15_dictionary_vs_d16_bands():
    """描述現況，不代表核准現況語意。字典對照：D15 `≤45→12、≤100→4、≤200→2、else 1`（以前 ≤6 間距平均）；
    D16 帶寬 月 20–40／季 75–105／半年 160–200／年 320–400（以中位數），帶寬外（如 45–75、105–160）→ irregular。"""
    from services import dividend_calendar as dc
    assert dc._CADENCE_BANDS == [("monthly", 20, 40), ("quarterly", 75, 105),
                                 ("semiannual", 160, 200), ("annual", 320, 400)]
    # D15 以 avg_gap 判頻率：30→月(n=7 全取→cv 54.0)、91→季(n=4→cv 51.6)、150→半年(n=2)、300→年(n=1 → 不足 2 筆無 cv)
    assert _d15_cv([30] * 6) == pytest.approx(54.0)
    assert _d15_cv([91] * 6) == pytest.approx(51.6)
    for gap in (60, 130):        # D16 帶寬縫隙：45–75、105–160
        assert _d16([gap] * 6)["cadence"] == "irregular"


# ═════════════════════════ C15｜CNH／CNY（#6）═════════════════════════

_NORMALIZE_TABLE = {                # 輸入 → (mode="iso", mode="yf")
    "CNH": ("CNY", "CNH"),
    "CNY": ("CNY", "CNH"),
    "人民幣": ("CNY", "CNH"),
    "RMB": ("RMB", "RMB"),
    "人民幣(離岸)": ("人民幣(離岸)", "人民幣(離岸)"),
}


@pytest.mark.parametrize("raw", list(_NORMALIZE_TABLE))
def test_char_c15b_normalize_ccy_table(raw):
    """描述現況，不代表核准現況語意。`normalize_ccy` 5×2 逐格。"""
    from services.currency import normalize_ccy
    iso, yf = _NORMALIZE_TABLE[raw]
    assert normalize_ccy(raw, mode="iso") == iso
    assert normalize_ccy(raw, mode="yf") == yf


@pytest.fixture
def fx_pairs(monkeypatch):
    """所有入口的 FX 查詢一律記錄 pair 並回固定值；不連網。"""
    import services.fund_service as FS
    seen: list = []

    def _fx(pair, *a, **k):
        seen.append(pair)
        return 4.5
    monkeypatch.setattr(FS, "get_latest_fx", _fx)
    return seen


def _fx_rate_to_twd_pair(ccy, seen):
    from services.fund_invest_calc import fx_rate_to_twd
    seen.clear()
    fx_rate_to_twd(ccy)
    return list(seen)


def _row_pair(ccy, monkeypatch, seen):
    """`fund_row.process_one_fund`：fd 預先給定（不連網）；只取它查詢的 FX pair。"""
    import services.fund_service as FS
    from services.fund_row import process_one_fund
    monkeypatch.setattr(FS, "get_fx_rate_by_date", lambda c: {})
    seen.clear()
    fd = {"series": _flat_nav(), "dividends": [], "currency": ccy, "fund_name": "X"}
    res = process_one_fund("ZZ001", 1_000_000, fd=fd)
    assert isinstance(res, dict) and res.get("ok") is True, res      # 確認走到 FX 查詢之後，非早退
    return list(seen)


def _by_date_pair(ccy, monkeypatch):
    import repositories.macro.yf as YF
    seen: list = []

    def _yf(pair, range_="5y", **k):
        seen.append(pair)
        return pd.Series([4.4, 4.5], index=pd.to_datetime(["2024-12-09", "2024-12-10"]))
    monkeypatch.setattr(YF, "fetch_yf_close", _yf)
    _REAL_GET_FX_RATE_BY_DATE(ccy)
    return seen


def test_char_divergence_c15a_same_cny_fund_queries_different_pairs(fx_pairs, monkeypatch):
    """描述現況，不代表核准現況語意。同一人民幣基金，因入口不同而查 CNHTWD=X 或 CNYTWD=X。"""
    from services.v2_tables.market_indicator import fx_yahoo_ticker
    recorded = {
        "fund_invest_calc.fx_rate_to_twd": _fx_rate_to_twd_pair("CNY", fx_pairs),
        "fund_row.process_one_fund": _row_pair("CNY", monkeypatch, fx_pairs),
        "fund_service.get_fx_rate_by_date": _by_date_pair("CNY", monkeypatch),
        "v2_tables.fx_yahoo_ticker": [fx_yahoo_ticker("CNY")],
    }
    assert recorded["fund_invest_calc.fx_rate_to_twd"] == ["CNHTWD=X"]      # mode="yf" 把 CNY 轉成 CNH
    assert recorded["fund_row.process_one_fund"] == ["CNYTWD=X"]            # iso 正規化後原樣
    assert recorded["fund_service.get_fx_rate_by_date"] == ["CNYTWD=X"]
    assert recorded["v2_tables.fx_yahoo_ticker"] == ["CNYTWD=X"]
    assert {"CNHTWD=X", "CNYTWD=X"} <= {p for ps in recorded.values() for p in ps}


def test_char_c15a_cnh_input_pairs(fx_pairs, monkeypatch):
    """描述現況，不代表核准現況語意。CNH 輸入：fx_rate_to_twd→CNHTWD=X；fund_row／get_fx_rate_by_date 先 iso 正規化→CNYTWD=X；
    fx_yahoo_ticker 原樣→CNHTWD=X。（P1 規格表列 fund_row 為『原樣 CNHTWD=X』，實跑為正規化後 CNYTWD=X——以實跑為準。）"""
    from services.v2_tables.market_indicator import fx_yahoo_ticker
    assert _fx_rate_to_twd_pair("CNH", fx_pairs) == ["CNHTWD=X"]
    assert _row_pair("CNH", monkeypatch, fx_pairs) == ["CNYTWD=X"]
    assert _by_date_pair("CNH", monkeypatch) == ["CNYTWD=X"]
    assert fx_yahoo_ticker("CNH") == "CNHTWD=X"


def test_char_c15a_rmb_and_chinese_inputs(fx_pairs):
    """描述現況，不代表核准現況語意。RMB 不被認得為人民幣（原樣 RMBTWD=X）；中文「人民幣」→ CNHTWD=X（mode=yf）。"""
    assert _fx_rate_to_twd_pair("RMB", fx_pairs) == ["RMBTWD=X"]
    assert _fx_rate_to_twd_pair("人民幣", fx_pairs) == ["CNHTWD=X"]


def test_char_c15c_tab3_t7_ledger_hardcoded_cny_fallback_exists():
    """描述現況，不代表核准現況語意。`ui/tab3_t7_ledger.py` 內嵌硬編碼離線備援匯率 `"CNY": 4.45`（以 AST 守衛鎖『存在』，不鎖周邊行號）。"""
    tree = ast.parse((_ROOT / "ui" / "tab3_t7_ledger.py").read_text(encoding="utf-8"))
    found = [(k.value, v.value) for n in ast.walk(tree) if isinstance(n, ast.Dict)
             for k, v in zip(n.keys, n.values)
             if isinstance(k, ast.Constant) and k.value == "CNY" and isinstance(v, ast.Constant)
             and v.value == 4.45]
    assert found, "內嵌 CNY 4.45 備援匯率不見了：更新 69 實測表，並確認是否已改為來源標示"


@pytest.mark.xfail(strict=True, reason="incomplete≠complete 待修：tab3_t7_ledger 內嵌 CNY=4.45 離線備援匯率無來源旗標／as_of，"
                   "以固定常數冒充匯率（desired：應為資料層 (值, as_of, source) 並標示備援）。現況為內嵌常數，故本期望不成立。")
def test_desired_c15c_fx_fallback_is_not_an_inline_constant():
    tree = ast.parse((_ROOT / "ui" / "tab3_t7_ledger.py").read_text(encoding="utf-8"))
    inline = [n for n in ast.walk(tree) if isinstance(n, ast.Dict)
              and any(isinstance(k, ast.Constant) and k.value == "CNY" for k in n.keys)]
    assert not inline


def test_marker_present_in_every_char_test():
    """守衛：每個 test_char_* 的 docstring 都帶「描述現況，不代表核准現況語意」。"""
    tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"))
    bad = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_char")
           and MARKER not in (ast.get_docstring(n) or "")]
    assert not bad, bad
