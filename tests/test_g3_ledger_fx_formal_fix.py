# -*- coding: utf-8 -*-
"""G3 帳本 FX 正式修正候選（預設行為改變）。離線、合成資料（不讀任何私值）、未經第二組驗證。
①有效 FX 輸出對舊版（main 0d93432a）逐位元不變（tests/fixtures/g3_fx_old_valid_outputs.json 為舊版輸出凍結）；
②缺／0／NaN／inf／bool／≤0／非數值 → None＋原因；③同幣別才可用 1；④真 0 與缺值、公式截零與真 0 分列。"""
import json, math, pathlib, struct
import pandas as pd
import pytest
import repositories.policy.v2 as V
from repositories.policy._helpers import _normalize_fx
from services.fund_service import calc_dividend_estimate

NAN, INF = float("nan"), float("inf")
BAD_FX = [None, "", 0, 0.0, -31.0, NAN, INF, -INF, True, False, "x"]
OLD = json.loads((pathlib.Path(__file__).parent / "fixtures" / "g3_fx_old_valid_outputs.json").read_text(encoding="utf-8"))


def enc(v):
    if isinstance(v, float):
        return "nan" if v != v else ("inf" if v == INF else ("-inf" if v == -INF else struct.pack(">d", v).hex()))
    if isinstance(v, dict):
        return {k: enc(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [enc(x) for x in v]
    return v


def _same_old_keys(old, new):
    if isinstance(old, dict):
        return all(enc(new[k]) == old[k] for k in old)
    return enc(new) == old


# ── ① 有效輸入逐位元不變 ──
def test_valid_inputs_bitwise_equal_old_outputs():
    assert _same_old_keys(OLD["compute_units|fx=有效31.5"], V.compute_units(3000000, 10.0, 31.5))
    assert _same_old_keys(OLD["avg_nav_with_div|fx=有效31.5"], V.avg_nav_with_div_from_cumul_div_twd(10.0, 31.5, 100.0, 5000.0))
    assert _same_old_keys(OLD["avg_nav_with_div|截零"], V.avg_nav_with_div_from_cumul_div_twd(10.0, 30.0, 100.0, 10_000_000.0))
    assert _same_old_keys(OLD["avg_nav_with_div|cumul_div=0"], V.avg_nav_with_div_from_cumul_div_twd(10.0, 30.0, 100.0, 0.0))
    assert _same_old_keys(OLD["avg_nav_with_div|真0(nav=div/unit)"], V.avg_nav_with_div_from_cumul_div_twd(10.0, 1.0, 1.0, 10.0))
    assert _same_old_keys(OLD["split|avg=cur=31(valid)"], V.estimate_dividend_split(1000000, 6.0, 80, 10.0, 31.0, 31.0))
    assert _same_old_keys(OLD["split|cur_nav=11"], V.estimate_dividend_split(1000000, 6.0, 50, 10.0, 31.0, 32.0, 11.0))
    assert _same_old_keys(OLD["calc_div_est|USD|usd_twd=有效31.5"], calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "USD", 31.5))
    assert _same_old_keys(OLD["calc_div_est|TWD|usd_twd=31.0"], calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "TWD", 31.0))
    assert _normalize_fx(31.5) == 31.5 and _normalize_fx("31.5") == 31.5


# ── ② 缺值／無效 → None＋原因 ──
@pytest.mark.parametrize("bad", BAD_FX)
def test_compute_units_and_avg_nav_none_on_bad_fx(bad):
    assert V.compute_units(3000000, 10.0, bad) is None
    assert V.compute_units_or_reason(3000000, 10.0, bad)[1].startswith("fx_")
    assert V.avg_nav_with_div_from_cumul_div_twd(10.0, bad, 100.0, 5000.0) is None
    assert _normalize_fx(bad) is None


@pytest.mark.parametrize("bad", BAD_FX)
def test_split_none_on_bad_avg_or_current_fx(bad):
    r = V.estimate_dividend_split(1000000, 6.0, 80, 10.0, bad, 32.0)
    assert r["fx_ratio"] is None and r["annual_div_twd"] is None and r["new_units"] is None and r["fx_reason"].startswith("avg_fx_")
    r = V.estimate_dividend_split(1000000, 6.0, 80, 10.0, 31.0, bad)
    assert r["fx_ratio"] is None and r["cash_twd"] is None and r["reinvest_twd"] is None and r["fx_reason"].startswith("current_fx_")


@pytest.mark.parametrize("bad", [None, "", 0, True, NAN, INF, -1.0, "x"])
def test_split_current_fx_never_replaced_by_avg_fx_or_one(bad):
    r = V.estimate_dividend_split(1000000, 6.0, 80, 10.0, 31.0, bad)
    assert r["fx_ratio"] is None                         # 不是 1.0，也不是 avg/avg
    assert r["annual_div_cost_basis_twd"] == pytest.approx(60000.0)   # 不依賴 FX 的 TWD 量獨立保留
    assert r["cash_cost_basis_twd"] == pytest.approx(48000.0) and r["reinvest_cost_basis_twd"] == pytest.approx(12000.0)


@pytest.mark.parametrize("bad", [None, True, NAN, INF, "x"])
def test_split_missing_invest_or_rate_is_none_not_zero(bad):
    r = V.estimate_dividend_split(bad, 6.0, 80, 10.0, 31.0, 32.0)
    assert r["annual_div_twd"] is None and r["input_reason"].startswith("invest_") and r["fx_ratio"] is None
    r = V.estimate_dividend_split(1000000, bad, 80, 10.0, 31.0, 32.0)
    assert r["annual_div_twd"] is None and r["input_reason"].startswith("rate_")


@pytest.mark.parametrize("bad", [None, True, NAN, INF, "x", ""])
def test_compute_units_bad_invest_or_nav(bad):
    assert V.compute_units(bad, 10.0, 31.0) is None and V.compute_units(3000000, bad, 31.0) is None


def test_missing_as_none_branch_also_no_fx_substitution():
    r = V.estimate_dividend_split(1000000, 6.0, None, 10.0, 31.0, None, missing_as_none=True)
    assert r["annual_div_twd"] is None and r["fx_ratio"] is None and r["fx_reason"] == "current_fx_missing"
    assert r["annual_div_cost_basis_twd"] == pytest.approx(60000.0)


# ── ③ 同幣別確證才可用 1 ──
def test_same_currency_confirmed_may_use_one_but_unconfirmed_may_not():
    r = V.estimate_dividend_split(1000000, 6.0, 100, 10.0, 1.0, None, same_currency=True)
    assert r["fx_ratio"] == 1.0 and r["annual_div_twd"] == pytest.approx(60000.0) and r["fx_reason"] is None
    r = V.estimate_dividend_split(1000000, 6.0, 100, 10.0, 1.0, 0.0)             # 舊 TWD 慣例 current_fx=0：未確證 → None
    assert r["fx_ratio"] is None and r["fx_reason"] == "current_fx_nonpositive"
    assert calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "TWD")["monthly_twd"] == 10.0
    assert calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "twd ", None)["fx_reason"] is None


def test_calc_dividend_estimate_no_hardcoded_rate_and_no_cross_currency_substitution():
    for bad in BAD_FX:
        r = calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "USD", bad)
        assert r["monthly_twd"] is None and r["annual_twd"] is None and r["fx_reason"].startswith("fx_")
        assert r["monthly"] == pytest.approx(10.0) and r["annual"] == pytest.approx(120.0)   # 原幣欄不受影響
    assert calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "USD")["monthly_twd"] is None   # 無 32.0 預設
    for ccy, why in (("EUR", "fx_unsupported_currency"), ("AUD", "fx_unsupported_currency"), ("JPY", "fx_unsupported_currency"), ("", "currency_missing")):
        r = calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", ccy, 31.0)
        assert r["annual_twd"] is None and r["fx_reason"] == why


# ── ④ 真 0 與缺值分列；公式截零與真 0 分列 ──
def test_true_zero_holdings_vs_missing_fx_and_clamp_vs_true_zero():
    assert V.compute_units_or_reason(0, 10.0, 31.0) == (0.0, None)               # 真持倉 0
    assert V.compute_units_or_reason(0, 10.0, 0) == (None, "fx_nonpositive")     # 匯率缺值
    assert V.avg_nav_with_div_or_reason(10.0, 30.0, 100.0, 10_000_000.0) == (0.0, "clamped_to_zero")   # 公式截零
    assert V.avg_nav_with_div_or_reason(10.0, 1.0, 1.0, 10.0) == (0.0, None)                         # 真 0
    assert V.avg_nav_with_div_or_reason(10.0, 30.0, 100.0, 0) == (10.0, None)                        # 累積配息 0 合法
    r = V.estimate_dividend_split(0, 6.0, 80, 10.0, 31.0, 32.0)                  # 投資額真 0 → 0.0 而非 None
    assert r["annual_div_twd"] == 0.0 and r["fx_reason"] is None


# ── 私帳寫回路徑（合成資料＋假 client）──
class _WS:
    updated = None
    def clear(self): pass
    def update(self, *a, **k): _WS.updated = a[-1]
    def get_all_values(self): return []

class _SH:
    def worksheet(self, t): return _WS()

class _CL:
    def open_by_key(self, k): return _SH()


def _write(avg_fx, units):
    df = pd.DataFrame([{"policy_id": "P", "fund_code": "AAA", "fund_name": "x", "currency": "USD", "tier": "",
                        "invest_twd": 3000000, "div_cash_pct": 100, "units": units, "avg_nav": 10.0, "avg_fx": avg_fx}])
    V.write_policy_v2(_CL(), "sid", "P", df)
    return _WS.updated[1]


@pytest.fixture(autouse=True)
def _patch_sheet(monkeypatch):
    monkeypatch.setattr(V, "_apply_v2_header_format", lambda ws: None)
    monkeypatch.setattr(V, "_with_quota_retry", lambda f, *a, **k: f(*a, **k))


def test_write_policy_v2_valid_unchanged():
    for units in ("", 100):
        key = "write_policy_v2|avg_fx=有效31.5|units" + ("空" if units == "" else "=100")
        assert enc(_write(31.5, units)) == OLD[key]


# 私帳寫回（AI2 退修）：ws.clear 全覆寫不可逆 → 不得因解析失敗銷毀使用者原始輸入。
# 讀端（解析）→ None＋原因；寫端 → 原始 FX 儲存格原文逐字保留；只有衍生欄位 units 留空。
_RAW_CASES = [
    # (原始儲存格, 解析是否有效, 有效時的值, 無效時的原因)
    ("31.5 ", True, 31.5, None), (" 31.5", True, 31.5, None), ("\t31.5\n", True, 31.5, None),
    ("1,234.5", True, 1234.5, None), (" 1,234.5 ", True, 1234.5, None),                     # 嚴格千分位：可接受（舊 `_normalize_float` 亦接受）
    ("abc", False, None, "fx_non_numeric"), ("1,2,3", False, None, "fx_non_numeric"), ("1,23,4.5", False, None, "fx_non_numeric"),
    ("31,5", False, None, "fx_non_numeric"),            # 非嚴格千分位（歐式小數）：拒收但保留原文
    ("0", False, None, "fx_nonpositive"), (0, False, None, "fx_nonpositive"), (0.0, False, None, "fx_nonpositive"),
    ("-31.5", False, None, "fx_nonpositive"), (-1.0, False, None, "fx_nonpositive"),
    ("", False, None, "fx_missing"), ("   ", False, None, "fx_missing"), (None, False, None, "fx_missing"),
    (NAN, False, None, "fx_nonfinite"), (INF, False, None, "fx_nonfinite"),
    (True, False, None, "fx_bool"), (False, False, None, "fx_bool"),
]


@pytest.mark.parametrize("raw,valid,val,why", _RAW_CASES, ids=[repr(c[0]) for c in _RAW_CASES])
def test_fx_cell_read_end_none_with_reason_and_write_end_preserves_original(raw, valid, val, why):
    parsed, reason = V._parse_fx_cell(raw)
    if valid:
        assert parsed == val and reason is None
    else:
        assert parsed is None and reason == why
    issues = []
    df = pd.DataFrame([{"policy_id": "P", "fund_code": "AAA", "fund_name": "x", "currency": "USD", "tier": "",
                        "invest_twd": 3000000, "div_cash_pct": 100, "units": "", "avg_nav": 10.0, "avg_fx": raw}], dtype=object)
    V.write_policy_v2(_CL(), "sid", "P", df, fx_issues=issues)
    row = _WS.updated[1]
    if valid:
        assert row[9] == val and row[7] == pytest.approx(3000000 / (10.0 * val))     # 有效：float 寫回、units 算出
        assert issues == []
    else:
        assert row[7] == ""                                                            # 衍生欄位 units 留空（不寫 0）
        assert issues == [{"fund_code": "AAA", "reason": why}]
        if isinstance(raw, float) and (raw != raw or raw in (INF, -INF)) or raw is None:
            assert row[9] == ""                                                        # 無原文可保留（缺值／NaN／inf 不可序列化）
        else:
            assert row[9] == raw and type(row[9]) is type(raw)                         # 原文逐字（含型別）保留，不改寫成空白或 0


def test_write_policy_v2_user_units_kept_when_fx_unparseable():
    df = pd.DataFrame([{"policy_id": "P", "fund_code": "AAA", "fund_name": "x", "currency": "USD", "tier": "",
                        "invest_twd": 3000000, "div_cash_pct": 100, "units": 100, "avg_nav": 10.0, "avg_fx": "abc"}], dtype=object)
    V.write_policy_v2(_CL(), "sid", "P", df)
    assert _WS.updated[1][7] == 100 and _WS.updated[1][9] == "abc"


def test_write_policy_v2_numpy_scalar_cells_become_native_and_default_call_unchanged():
    import numpy as np
    assert V._preserve_raw_cell(np.float64(0.0)) == 0.0 and type(V._preserve_raw_cell(np.float64(0.0))) is float
    assert V._preserve_raw_cell(np.bool_(True)) is True
    assert V._preserve_raw_cell(np.float64("nan")) == ""
    df = pd.DataFrame([{"policy_id": "P", "fund_code": "AAA", "fund_name": "x", "currency": "USD", "tier": "",
                        "invest_twd": 3000000, "div_cash_pct": 100, "units": "", "avg_nav": 10.0, "avg_fx": "abc"}], dtype=object)
    V.write_policy_v2(_CL(), "sid", "P", df)           # 不傳 fx_issues：舊呼叫端簽名相容
    assert _WS.updated[1][9] == "abc"


# ═════════ 退修合併（AI2 12/11）：usd_twd 型別、缺值必揭露、UI 純函式與接線、NaN 崩頁 ═════════
import ast
import numbers

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("bad", ["31.5", " 31.5 ", "x", True, False, None, b"31.5", [31.5], NAN, INF, 0, -3.0])
def test_calc_dividend_estimate_usd_rate_must_be_real_number_not_string_or_bool(bad):
    r = calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "USD", bad)
    assert r["monthly_twd"] is None and r["annual_twd"] is None and r["fx_reason"].startswith("fx_")
    if isinstance(bad, (str, bytes, list, bool)) or bad is None:
        assert r["fx_reason"] in ("fx_non_numeric", "fx_missing") and (bad is None or r["fx_reason"] == "fx_non_numeric")


def test_calc_dividend_estimate_usd_rate_accepts_int_float_numpy():
    import numpy as np
    for ok in (31, 31.5, np.float64(31.5), np.int64(31), np.float32(31.5)):
        r = calc_dividend_estimate(10.0, 1000.0, 0.1, 1.2, "monthly", "USD", ok)
        assert r["fx_reason"] is None and r["monthly_twd"] is not None


def test_sheet_read_string_fx_parsing_unchanged_bitwise():
    for raw, val in (("31.5", 31.5), ("1,234.5", 1234.5), (" 31.5 ", 31.5)):
        assert V._parse_fx_cell(raw)[0] == val
    assert _normalize_fx("31.5") == 31.5 and _normalize_fx(" 31.5 ") == 31.5


# ── 純函式（UI 共用）──
def test_split_fx_args_guards_current_fx_and_same_currency_only_when_confirmed_twd():
    for bad in (None, 0, 0.0, -1.0, NAN, INF, True, "x", ""):
        assert V.split_fx_args("USD", bad) == {"current_fx": None, "same_currency": False}
    assert V.split_fx_args("USD", 31.5) == {"current_fx": 31.5, "same_currency": False}
    assert V.split_fx_args(" twd ", None)["same_currency"] is True
    assert V.split_fx_args("TWD", 0.0) == {"current_fx": None, "same_currency": True}
    for unknown in ("", None, "  ", "NTD"):
        assert V.split_fx_args(unknown, 31.5)["same_currency"] is False       # 空／未知幣別不當台幣
    ctl = V.estimate_dividend_split(1000000, 6.0, 100, 10.0, 1.0, **V.split_fx_args("TWD", 0.0))
    assert ctl["fx_ratio"] == 1.0 and ctl["fx_reason"] is None
    unk = V.estimate_dividend_split(1000000, 6.0, 100, 10.0, 1.0, **V.split_fx_args("", 0.0))
    assert unk["fx_ratio"] is None and unk["fx_reason"] == "current_fx_nonpositive" or unk["fx_reason"] == "current_fx_missing"


def test_aggregate_and_skipped_note_never_swallow_all_missing():
    est_missing = V.estimate_dividend_split(1000000, 6.0, 80, 10.0, 31.0, None)
    agg = V.aggregate_split_estimates([("A", est_missing), ("B", est_missing)])
    assert agg["total_div"] == 0.0 and agg["skipped"] == ["A（current_fx_missing）", "B（current_fx_missing）"]
    note = V.skipped_note(agg["skipped"])
    assert note and "未納入" in note and "A（current_fx_missing）" in note           # 全部缺匯率：合計 0 也必顯示
    ok = V.estimate_dividend_split(1000000, 6.0, 80, 10.0, 31.0, 32.0)
    mixed = V.aggregate_split_estimates([("A", ok), ("B", est_missing)])
    assert mixed["total_div"] == ok["annual_div_twd"] and mixed["skipped"] == ["B（current_fx_missing）"]
    assert V.skipped_note([]) is None


@pytest.mark.parametrize("bad", [NAN, INF, None, "", True, "x"])
def test_invest_display_int_never_crashes_on_missing(bad):
    assert V.invest_display_int(bad) is None
    assert V.invest_display_int(3000000) == 3000000 and V.invest_display_int(0) == 0 and V.invest_display_int("3000000") == 3000000


def test_estimate_with_nan_invest_is_none_not_crash():
    r = V.estimate_dividend_split(NAN, 6.0, 80, 10.0, 31.0, 32.0)
    assert r["annual_div_twd"] is None and r["input_reason"].startswith("invest_")


# ── UI 接線靜態檢查（無 streamlit 環境亦可執行；抓 O1 存活的 UI 突變）──
def _src(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _funcs(tree, name):
    return [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]


@pytest.mark.parametrize("rel,fetch_name", [("ui/tab3_portfolio.py", "_get_current_fx_t3"), ("ui/helpers/v2_editor.py", "_get_current_fx")])
def test_ui_current_fx_fetch_wrapper_never_fills_zero(rel, fetch_name):
    tree = ast.parse(_src(rel))
    fns = _funcs(tree, fetch_name)
    assert fns, fetch_name
    for fn in fns:
        seg = ast.get_source_segment(_src(rel), fn)
        assert "or 0.0" not in seg and "else 0.0" not in seg and "= 0.0" not in seg and "return 0.0" not in seg      # 缺值不補 0.0


@pytest.mark.parametrize("rel", ["ui/tab3_portfolio.py", "ui/helpers/v2_editor.py"])
def test_ui_split_calls_use_central_fx_args_not_inline_same_currency(rel):
    src = _src(rel)
    assert "split_fx_args(" in src                                    # 單一組裝處
    assert "same_currency=" not in src and "current_fx=" not in src   # 不得在 UI 內聯（恆 False／恆 True／自填 0.0 都會被抓）
    tree = ast.parse(src)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "estimate_dividend_split"]
    assert calls and all(any(k.arg is None for k in c.keywords) for c in calls)    # **split_fx_args(...) 展開


def test_tab3_skipped_note_outside_total_div_guard():
    src = _src("ui/tab3_portfolio.py"); tree = ast.parse(src)
    guards = [n for n in ast.walk(tree) if isinstance(n, ast.If) and "_total_div" in ast.unparse(n.test) and ">" in ast.unparse(n.test)]
    assert guards
    for g in guards:
        assert "_skipped_note" not in "\n".join(ast.unparse(b) for b in g.body)    # 提示不得被「合計>0」守衛吞掉
    assert "_skipped_note(" in src and "_agg_split(" in src


def test_v2_editor_invest_column_uses_safe_display_not_int_of_raw():
    src = _src("ui/helpers/v2_editor.py")
    assert "invest_display_int(" in src
    assert 'int(r.get("invest_twd", 0) or 0)' not in src                 # 修 int(NaN) 崩頁
    assert "skipped_note(" in src and "aggregate_split_estimates(" in src
