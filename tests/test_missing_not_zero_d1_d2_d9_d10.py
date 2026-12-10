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
