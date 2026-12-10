"""D1/D2/D9/D10：缺值不當 0／來源標籤正確／配息涵蓋揭露（附錄 A §1 missing≠0）。"""
from __future__ import annotations

import numpy as np
import pandas as pd

from services.fund_service import calc_metrics
from services.health.dividend import adr_coverage_note


def _series(n: int, seed: int = 1) -> pd.Series:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2025-01-02", periods=n)
    return pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.005, n)), index=idx)


def test_d1_short_nav_no_wb07_std_is_none():
    m = calc_metrics(_series(10), [])
    assert m["std_1y"] is None and m["std_2y"] is None
    assert "<20" in (m["std_reason"] or "")


def test_d1_enough_nav_std_unchanged():
    m = calc_metrics(_series(120), [])
    assert isinstance(m["std_1y"], float) and m["std_1y"] > 0
    assert m["std_reason"] is None and m["std_source"] == "nav"


def test_d2_risk_table_without_1y_std_is_nav_source():
    rt = {"risk_table": {"三年": {"標準差": "12.3"}}}
    m = calc_metrics(_series(120), [], risk_override=rt)
    assert m["std_source"] == "nav"


def test_d2_complete_wb07_is_wb07_source():
    rt = {"risk_table": {"一年": {"標準差": "9.9"}}}
    m = calc_metrics(_series(10), [], risk_override=rt)
    assert m["std_source"] == "wb07"
    assert m["std_1y"] == 9.9


def _divs(dates, amt=0.1):
    return [{"date": d, "amount": amt} for d in dates]


def test_d10_full_year_not_partial():
    s = _series(300)
    anchor = s.index[-1]
    ds = [(anchor - pd.Timedelta(days=31 * i)).strftime("%Y-%m-%d") for i in range(12)]
    m = calc_metrics(s, _divs(ds))
    assert m["annual_div_rate_partial"] is False
    assert adr_coverage_note(m) == ""


def test_d10_recent_only_is_partial():
    s = _series(300)
    anchor = s.index[-1]
    ds = [(anchor - pd.Timedelta(days=30 * i)).strftime("%Y-%m-%d") for i in range(3)]
    m = calc_metrics(s, _divs(ds))
    assert m["annual_div_rate_partial"] is True
    assert m["annual_div_rate_coverage_days"] < 335
    assert "未滿 12 個月" in adr_coverage_note(m)


def test_d10_no_divs_none_and_empty_note():
    m = calc_metrics(_series(60), [])
    assert m["annual_div_rate_partial"] is None
    assert adr_coverage_note(m) == ""
    assert adr_coverage_note({}) == ""


def test_d9_safe_float_semantics():
    from shared.converters import safe_float
    assert safe_float("") is None and safe_float("--") is None
    assert safe_float("0") == 0.0 and safe_float("5.2") == 5.2


def test_d9_no_zero_fabrication_in_yield_sites():
    """yield_pct 缺值不得再以 `or 0`／default 0 捏造 0.0%（原始碼釘選）。"""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for rel in ("repositories/fund/sources.py", "repositories/fund/fund_orchestration.py"):
        src = (root / rel).read_text(encoding="utf-8")
        assert not re.search(r"_yld\s*=\s*safe_float\([^\n]*\)\s*or\s*0", src), rel
        assert not re.search(r"yield_pct\"?\]?[^\n]*safe_float\([^\n]*,\s*0\)", src), rel
        assert 'get("yield_pct", 0)' not in src, rel


def test_d10_unparseable_dividend_logged_not_silent(capsys):
    from services.fund_service import _total_return_nav
    s = _series(300)
    good = (s.index[-1] - pd.Timedelta(days=20)).strftime("%Y-%m-%d")
    _total_return_nav(s, [{"date": good, "amount": 0.1}, {"date": "not-a-date", "amount": 0.1}])
    assert "筆配息金額／日期無法解析" in capsys.readouterr().err


# ── #1548 退修補測 ───────────────────────────────────────────
def test_d2_wb07_one_distinct_value_overwritten_by_nav_labels_nav():
    """wb07 只有單一值（各期相同、資料品質差）→ 1Y 被 NAV 自算覆蓋 → 來源標 nav、值≠wb07。"""
    rt = {"risk_table": {"一年": {"標準差": "9.9"}}}
    m = calc_metrics(_series(300), [], risk_override=rt)
    assert m["std_source"] == "nav" and m["std_1y"] != 9.9


def test_d2_wb07_distinct_values_not_overwritten_labels_wb07():
    rt = {"risk_table": {"一年": {"標準差": "9.9"}, "三年": {"標準差": "11.1"}}}
    m = calc_metrics(_series(300), [], risk_override=rt)
    assert m["std_source"] == "wb07" and m["std_1y"] == 9.9


def _quiet(fn, *a, **k):
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*a, **k)


class _R:
    def __init__(self, payload=None, text="", status_code=200):
        self._p, self.text, self.status_code = payload, text, status_code

    def json(self):
        return self._p


def test_d9_cnyes_yield_missing_none_real_zero_kept(monkeypatch):
    import repositories.fund.sources as S
    monkeypatch.setattr(S.requests, "get", lambda *a, **k: _R({"data": [
        {"date": "2026-09-01", "dividend": 0.05},                          # 缺
        {"date": "2026-08-01", "dividend": 0.05, "yieldRate": ""},         # 空字串
        {"date": "2026-07-01", "dividend": 0.05, "yieldRate": 0},          # 真實 0
        {"date": "2026-06-01", "dividend": 0.05, "yieldRate": 5.2},
    ]}))
    ys = [d["yield_pct"] for d in _quiet(S._src_cnyes_div, "ZZ01")]
    assert ys == [None, None, 0.0, 5.2]


def test_d9_fundclear_yield_missing_none_real_zero_kept(monkeypatch):
    import repositories.fund.sources as S
    monkeypatch.setattr(S, "fetch_url_with_retry", lambda *a, **k: _R({"data": [
        {"DividendAmount": 0.05, "ExDividendDate": "2026-09-01"},
        {"DividendAmount": 0.05, "ExDividendDate": "2026-08-01", "DividendRate": 0},
        {"DividendAmount": 0.05, "ExDividendDate": "2026-07-01", "dividendRate": 4.4},
    ]}))
    ys = [d["yield_pct"] for d in _quiet(S._src_fundclear_div, "ZZ01")]
    assert ys == [None, 0.0, 4.4]


def test_d9_tcb_yield_missing_none_real_zero_kept(monkeypatch):
    import repositories.fund.sources as S
    hdr = ("<tr><th>配息基準日</th><th>除息日</th><th>發放日</th><th>類別</th>"
           "<th>每單位配息額</th><th>年化配息率</th><th>幣別</th></tr>")

    def row(y):
        return (f"<tr><td>2026/09/01</td><td>2026/09/03</td><td>2026/09/10</td><td>配息</td>"
                f"<td>0.05</td><td>{y}</td><td>美元</td></tr>")
    page = f"<table>{hdr}{row('')}{row('--')}{row('0')}{row('5.2')}</table>"
    monkeypatch.setattr(S, "fetch_url_with_retry", lambda *a, **k: _R(text=page))
    ys = [d["yield_pct"] for d in _quiet(S._src_tcb_div, "TLZF9")]
    assert ys == [None, None, 0.0, 5.2]


def test_d10_partial_leg_coverage_only():
    """筆數足（12 筆≥12）但涵蓋 <335 天 → partial（腿 1 單獨成立）。"""
    s = _series(300)
    a = s.index[-1]
    ds = [(a - pd.Timedelta(days=20 * i)).strftime("%Y-%m-%d") for i in range(12)]   # 涵蓋 220 天
    m = calc_metrics(s, _divs(ds))
    assert m["annual_div_rate_div_count"] >= 12 and m["annual_div_rate_coverage_days"] < 335
    assert m["annual_div_rate_partial"] is True


def test_d10_partial_leg_count_only():
    """涵蓋 ≥335 天但筆數 < 偵測頻率（月配 12）→ partial（腿 2 單獨成立）。"""
    s = _series(300)
    a = s.index[-1]
    ds = [(a - pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in (10, 40, 70, 100, 130, 160, 190, 220, 250, 280, 340)]
    m = calc_metrics(s, _divs(ds))
    assert m["annual_div_rate_coverage_days"] >= 335 and m["annual_div_rate_div_count"] < 12
    assert m["annual_div_rate_partial"] is True


def test_adr_coverage_thresholds_are_named_constants():
    """335／365 魔術常數具名化（P1 建議）：數值不變，且 calc_metrics 內不再有裸字面。"""
    import inspect
    from services import fund_service as FS
    assert FS.ADR_COVERAGE_FULL_DAYS == 335 and FS.ADR_COVERAGE_CAP_DAYS == 365
    src = inspect.getsource(FS.calc_metrics)
    assert "< 335" not in src and "<335" not in src.replace("<335 天", "")
    assert "ADR_COVERAGE_FULL_DAYS" in src and "ADR_COVERAGE_CAP_DAYS" in src


def test_adr_coverage_constants_single_ssot_and_relation_to_350_gate():
    """單一定義在 signal_thresholds；fund_service 只 import、不另設；關係 335 < 350 ≤ 365。"""
    import inspect
    from services import fund_service as FS
    from shared import signal_thresholds as ST
    assert FS.ADR_COVERAGE_FULL_DAYS is ST.ADR_COVERAGE_FULL_DAYS and FS.ADR_COVERAGE_CAP_DAYS is ST.ADR_COVERAGE_CAP_DAYS
    src = inspect.getsource(FS)
    assert "\nADR_COVERAGE_FULL_DAYS =" not in src and "\nADR_COVERAGE_CAP_DAYS =" not in src
    assert ST.ADR_COVERAGE_FULL_DAYS < ST.RET_1Y_RESTORED_MIN_WINDOW_DAYS <= ST.ADR_COVERAGE_CAP_DAYS
