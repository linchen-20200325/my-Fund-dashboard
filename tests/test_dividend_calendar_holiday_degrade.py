# -*- coding: utf-8 -*-
"""dividend_calendar 缺 `holidays` 套件的降級：必須①留 warning 紀錄（不是 print）②下游讀得到旗標 `holiday_calendar="weekend_only"`
③畫面警語函式出聲④有套件時旗標為 "TW"、且降級路徑不改變既有欄位的型別／值（只多揭露）。

不改任何畫面；畫面揭露（頁尾警語）既有，於 `holiday_calendar_note`。
"""
from __future__ import annotations

import logging
import sys

import pytest

from services import dividend_calendar as dc


@pytest.fixture
def fresh_holiday_cache():
    """清掉 `_tw_holidays` 的單例快取，測完還原（避免污染其他測試）。"""
    had = hasattr(dc._tw_holidays, "_cache")
    old = getattr(dc._tw_holidays, "_cache", None)
    if had:
        del dc._tw_holidays._cache
    yield
    if had:
        dc._tw_holidays._cache = old
    elif hasattr(dc._tw_holidays, "_cache"):
        del dc._tw_holidays._cache


def _divs(day=14, start=(2025, 8), n=12):
    """每月配息 n 筆（基準日落非營業日則順延，同 test_dividend_calendar._monthly_divs）；至 2026-07 止。"""
    import datetime as _dt
    y, m = start
    out = []
    for _ in range(n):
        ex = dc.roll_to_business_day(_dt.date(y, m, day))
        out.append({"ex_date": ex.isoformat(), "pay_date": (ex + _dt.timedelta(days=30)).isoformat(),
                    "amount": 0.05, "yield_pct": 6.0})
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def _sched():
    return dc.infer_schedule(_divs())


def test_缺套件_warning有記錄_旗標weekend_only_警語出聲(monkeypatch, caplog, fresh_holiday_cache):
    monkeypatch.setitem(sys.modules, "holidays", None)          # `import holidays` → ImportError
    with caplog.at_level(logging.WARNING, logger=dc.__name__):
        assert dc.has_holiday_calendar() is False
    msgs = [r for r in caplog.records if r.name == dc.__name__ and r.levelno == logging.WARNING]
    assert msgs and "holidays" in msgs[0].getMessage() and "weekend_only" in msgs[0].getMessage()
    got = dc.predict_ex_for_month(_sched(), 2026, 8, ref_year=2026, ref_month=7)
    assert got is not None and got["holiday_calendar"] == "weekend_only"
    cal = dc.build_month_calendar([{"name": "X", "dividends": _divs()}], 2026, 8, ref_year=2026, ref_month=7)
    assert cal["holiday_calendar"] == "weekend_only"
    assert "未載入國定假日表" in dc.holiday_calendar_note(cal)


def test_缺套件_不用print(monkeypatch, capsys, fresh_holiday_cache):
    monkeypatch.setitem(sys.modules, "holidays", None)
    dc.has_holiday_calendar()
    assert "holidays" not in capsys.readouterr().out


def test_缺套件_既有欄位型別不變_只多旗標(monkeypatch, fresh_holiday_cache):
    monkeypatch.setitem(sys.modules, "holidays", None)
    got = dc.predict_ex_for_month(_sched(), 2026, 8, ref_year=2026, ref_month=7)
    import datetime as _dt
    assert isinstance(got["ex_date"], _dt.date) and isinstance(got["confidence"], str)


def test_有套件_旗標TW_且無降級warning(caplog, fresh_holiday_cache):
    pytest.importorskip("holidays")
    with caplog.at_level(logging.WARNING, logger=dc.__name__):
        got = dc.predict_ex_for_month(_sched(), 2026, 8, ref_year=2026, ref_month=7)
    assert got["holiday_calendar"] == "TW"
    assert not [r for r in caplog.records if r.name == dc.__name__ and r.levelno >= logging.WARNING]
    assert dc.holiday_calendar_note({"holiday_calendar": "TW"}) == ""
