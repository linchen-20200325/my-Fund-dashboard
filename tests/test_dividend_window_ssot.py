"""配息率窗口 SSOT：近 12 個月＝日曆月（DEC-2026-10-23-02 1B），半開區間 (起點, 截止日]。不連網。"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from shared.dividend_window import in_window, window_start


@pytest.mark.parametrize("anchor,start", [
    (dt.date(2024, 12, 10), dt.date(2023, 12, 10)),     # 窗內有 2/29：12 個月起點仍是同一天
    (dt.date(2025, 12, 10), dt.date(2024, 12, 10)),
    (dt.date(2024, 2, 29), dt.date(2023, 2, 28)),       # 錨為閏日 → 前一年 2/28
    (dt.date(2025, 2, 28), dt.date(2024, 2, 28)),
    (dt.date(2025, 3, 1), dt.date(2024, 3, 1)),
    (dt.date(2024, 12, 31), dt.date(2023, 12, 31)),
    (dt.date(2026, 1, 1), dt.date(2025, 1, 1)),
])
def test_window_start_calendar_month_rule(anchor, start):
    assert window_start(anchor) == start


def test_in_window_half_open_start_excluded_end_included():
    a = dt.date(2024, 12, 10)
    assert not in_window(dt.date(2023, 12, 10), a)       # 起點不含
    assert in_window(dt.date(2023, 12, 11), a)
    assert in_window(a, a)                                # 截止日含
    assert not in_window(dt.date(2024, 12, 11), a)


def test_accepts_datetime_and_timestamp_by_calendar_day():
    assert window_start(dt.datetime(2024, 12, 10, 23, 59)) == dt.date(2023, 12, 10)
    assert in_window(pd.Timestamp("2023-12-11"), pd.Timestamp("2024-12-10 05:00"))
    with pytest.raises(TypeError):
        window_start("2024-12-10")


def test_parity_with_ui_v2_window_for_every_day_over_five_years():
    """ui_v2 維持鏡像（不 import services／shared）：逐日對拍，不得分歧。"""
    from ui_v2.exp.live import in_ratio_window, window_start as v2_window_start
    d = dt.date(2021, 1, 1)
    n = 0
    while d <= dt.date(2026, 12, 31):
        assert window_start(d) == v2_window_start(d), d
        for probe in (window_start(d) - dt.timedelta(days=1), window_start(d), window_start(d) + dt.timedelta(days=1),
                      d, d + dt.timedelta(days=1)):
            assert in_window(probe, d) == in_ratio_window(probe, d), (probe, d)
        d += dt.timedelta(days=1)
        n += 1
    assert n > 2000


# ── D1／D2 與 D3 在閏年窗口邊界一致 ──────────────────────────────────────
def _nav():
    return pd.Series(100.0, index=pd.bdate_range(end="2024-12-10", periods=600))


def test_d1_d2_include_the_leap_year_boundary_day_like_d3():
    from services.fund_service import calc_metrics
    from services.health.dividend import resolve_dividend_rate_12m
    divs = [{"date": "2024-06-11", "amount": 1.0}, {"date": "2023-12-11", "amount": 1.0}]
    m = calc_metrics(_nav(), divs)
    assert m["annual_div_rate"] == pytest.approx(2.0) and m["annual_div_rate_div_count"] == 2
    d2 = resolve_dividend_rate_12m({"dividends": divs, "series": _nav(), "metrics": {"nav": 100.0}})
    assert d2["value_pct"] == pytest.approx(2.0) and d2["div_count"] == 2


def test_d1_d2_start_day_itself_is_excluded():
    from services.fund_service import calc_metrics
    from services.health.dividend import resolve_dividend_rate_12m
    divs = [{"date": "2023-12-10", "amount": 1.0}, {"date": "2024-06-11", "amount": 1.0}]
    assert calc_metrics(_nav(), divs)["annual_div_rate"] == pytest.approx(1.0)
    d2 = resolve_dividend_rate_12m({"dividends": divs, "series": _nav(), "metrics": {"nav": 100.0}})
    assert d2["value_pct"] == pytest.approx(1.0)


def test_d1_non_leap_window_unchanged_from_365_days():
    """窗口不含 2/29 時 12 個月與 365 天逐日相同 → 數值不變（只有跨閏日才變）。"""
    from services.fund_service import calc_metrics
    nav = pd.Series(100.0, index=pd.bdate_range(end="2025-12-10", periods=600))
    divs = [{"date": "2024-12-10", "amount": 1.0}, {"date": "2024-12-11", "amount": 1.0}]
    assert calc_metrics(nav, divs)["annual_div_rate"] == pytest.approx(1.0)      # 12-10 起點不含、12-11 含


def test_d1_leap_day_anchor_two_day_difference():
    from services.fund_service import calc_metrics
    nav = pd.Series(100.0, index=pd.bdate_range(end="2024-02-29", periods=600))
    divs = [{"date": "2023-02-28", "amount": 1.0}, {"date": "2023-03-01", "amount": 1.0}]
    # 錨 2/29：起點＝2023-02-28（不含）→ 只有 03-01 入窗（舊 365 天起點 2023-03-01 不含 → 0 筆）
    assert calc_metrics(nav, divs)["annual_div_rate"] == pytest.approx(1.0)


def test_與舊365天窗口的起點差異_恆為1天_逐日實測():
    """作者差額釘住：舊 (anchor−365d, anchor] 與新 (同日去年, anchor] 的起點，凡有差異恆差 1 天（不是 2 天）。"""
    import datetime as dt
    from shared.dividend_window import window_start
    diffs = set()
    for n in range(365 * 8):
        a = dt.date(2020, 1, 1) + dt.timedelta(n)
        d = (a - dt.timedelta(365) - window_start(a)).days
        diffs.add(d)
    assert diffs == {0, 1}


def test_月底型配息錨在閏年後2月28日_新窗口含13筆_已知副作用():
    """已知副作用（待 GPT 確認邊界）：月底配息、錨 2025-02-28 → 新窗口含 2024-02-29 與 2025-02-28 共 13 筆；舊窗口 12 筆。"""
    import calendar
    import datetime as dt
    from shared.dividend_window import in_window
    ends = [dt.date(y, m, calendar.monthrange(y, m)[1]) for y in (2024, 2025) for m in range(1, 13)]
    ends = [x for x in ends if dt.date(2024, 1, 1) <= x <= dt.date(2025, 2, 28)]
    anchor = dt.date(2025, 2, 28)
    assert sum(1 for x in ends if in_window(x, anchor)) == 13
    assert sum(1 for x in ends if anchor - dt.timedelta(365) < x <= anchor) == 12
