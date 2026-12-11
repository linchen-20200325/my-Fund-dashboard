# -*- coding: utf-8 -*-
"""P1 單序列 ≤0 斷言：VIX／美10Y／美2Y 單序列卡與圖點，原值 ≤ 0 的點不得以數值出現；SeriesNote 兩欄已評估並揭露剔除日期／觀測日前移（BL-0614 (11)B）。"""
from __future__ import annotations

import math

import pytest

import market_stubs as ms
from ui_v3.adapters import market_page as adapter


def _vix_view(mutate):
    u = ms.long_us_dates()
    vals = ms.wave(len(u), 18, 0.0, 4)
    mutate(vals)
    return ms.view(vx=(ms.vix(u, vals), None))


def _values(page):
    return [p.value for s in page.primary_card.series for p in s.points]


@pytest.mark.parametrize("bad", [0.0, -3.0])
def test_vix_nonpositive_point_never_appears_as_value(bad):
    def m(v):
        v[-1] = bad
        v[-5] = bad
    page = adapter.build_market_page(_vix_view(m), ms.table(), period="3M", primary_view=adapter.VIEW_VIX)
    vals = _values(page)
    assert vals and all(math.isfinite(x) and x > 0 for x in vals)
    note = page.primary_notes[0]
    assert note.as_of is not None
    assert len(note.excluded_nonpositive_dates) == 2 and note.last_obs_shifted is True   # 最新一筆被剔除 → 觀測日前移，揭露
    assert note.as_of < note.excluded_nonpositive_dates[-1]
    # 最新一筆被剔除 → as_of 是剔除後最後有效日，不是被剔除的那天（絕不拿 ≤0 的點當最新值）


def test_vix_nonpositive_in_the_middle_is_dropped():
    page = adapter.build_market_page(_vix_view(lambda v: v.__setitem__(-10, -1.0)), ms.table(), period="3M",
                                     primary_view=adapter.VIEW_VIX)
    assert all(x > 0 for x in _values(page))
    note = page.primary_notes[0]
    assert len(note.excluded_nonpositive_dates) == 1 and note.last_obs_shifted is False   # 中段剔除：揭露但觀測日未前移


def test_clean_vix_is_evaluated_with_no_exclusion():
    page = adapter.build_market_page(_vix_view(lambda v: None), ms.table(), period="3M", primary_view=adapter.VIEW_VIX)
    assert page.primary_notes[0].excluded_nonpositive_dates == () and _values(page)


def test_rates_secondary_card_skips_nonpositive_latest():
    t = ms.table()
    last = max(r["obs_date"] for r in t["rows"] if r["indicator_key"] == "term_spread_pct")
    for r in t["rows"]:
        if r["indicator_key"] == "term_spread_pct" and r["obs_date"] == last:
            r["value_num"] = -0.5
    page = adapter.build_market_page(ms.view(), t, period="3M", primary_view=adapter.VIEW_VIX)
    card = next(c for c in page.secondary if c.key == "term_spread_pct")
    assert card.value is not None and card.value > 0 and card.as_of < last


@pytest.mark.parametrize("bad", [math.inf, -math.inf])
def test_vix_non_finite_point_never_appears_as_value(bad):
    """非有限值上游 L2 已先剔除（不進圖點）；本鎖只保證它們終究不會以數值出現。"""
    def m(v):
        v[-1] = bad
    page = adapter.build_market_page(_vix_view(m), ms.table(), period="3M", primary_view=adapter.VIEW_VIX)
    vals = _values(page)
    assert vals and all(math.isfinite(x) and x > 0 for x in vals)
