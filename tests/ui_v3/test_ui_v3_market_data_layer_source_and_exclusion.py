# -*- coding: utf-8 -*-
"""BL-0614 (2 部分)(11) 資料層（無畫面消費者）：`SeriesNote` 的剔除日期／觀測日前移、`SecondaryCard.source` 傳遞（`EvidenceFact.source` 與既有 F5-VIX-IDENTITY-MAP-1 鎖「MKT-1 不帶來源」衝突，已回報總管裁示，本批不做）。

畫面：本檔原證「零改動」；BL-0614 (11)B 核准後，有／無新欄位的 DOM 差異＝恰好「最新觀測前移」一列（見 `test_dom_does_not_change_when_new_fields_are_stripped`）。
缺值規則：沒有 source → None（不補字、不補「—」）；compare 路徑已評估且無剔除 → ()／False；單序列路徑未評估 → None（缺值≠中性）。
"""
from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.viewmodels import market_page as vm

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")


def _vals(n, *, zero_last=False, zero_first=False):
    v = [15000.0 + i for i in range(n)]
    if zero_last:
        v[-1] = 0.0
    if zero_first:
        v[0] = 0.0
    return v


def _page(**kw):
    d = ms.long_tw_dates()
    view = ms.view(tw=(ms.taiex(d, _vals(len(d), **kw)), None))
    return adapter.build_market_page(view, ms.table(), period="3M")


def test_last_value_zero_shifts_last_observation_and_lists_dates():
    notes = {n.key: n for n in _page(zero_last=True).primary_notes}
    assert notes["taiex"].excluded_nonpositive_dates == ("2026-11-02",) and notes["taiex"].last_obs_shifted is True
    assert notes["taiex"].as_of == "2026-10-30"                       # 觀測日前移＝揭露的事實
    assert notes["sp500"].excluded_nonpositive_dates == () and notes["sp500"].last_obs_shifted is False


def test_no_nonpositive_is_empty_tuple_not_none():
    for n in _page().primary_notes:
        assert n.excluded_nonpositive_dates == () and n.last_obs_shifted is False


def test_excluded_but_last_obs_not_shifted():
    d = ms.long_tw_dates()
    vals = _vals(len(d)); vals[len(d) // 2] = -3.0                    # 中段非正值：最後有效日不變
    page = adapter.build_market_page(ms.view(tw=(ms.taiex(d, vals), None)), ms.table(), period="3Y")
    n = {x.key: x for x in page.primary_notes}["taiex"]
    assert n.excluded_nonpositive_dates == (d[len(d) // 2],) and n.last_obs_shifted is False


def test_multi_date_exclusions_are_ascending_and_fixed_order():
    d = ms.long_tw_dates()
    vals = _vals(len(d))
    for i in (-3, -2, -1):
        vals[i] = 0.0
    page = adapter.build_market_page(ms.view(tw=(ms.taiex(d, vals), None)), ms.table(), period="3M")
    n = {x.key: x for x in page.primary_notes}["taiex"]
    assert n.excluded_nonpositive_dates == (d[-3], d[-2], d[-1])          # 升冪、順序固定（反序即紅）
    assert list(n.excluded_nonpositive_dates) == sorted(n.excluded_nonpositive_dates)
    assert n.last_obs_shifted is True and n.as_of == d[-4]


@pytest.mark.parametrize("view_key", ["vix", "us10y", "us2y"])
def test_single_series_path_is_evaluated_when_points_exist(view_key):
    """有意識更新（AI2 裁示；本人已核 BL-0614 (11)B「原因＋有效觀測前移揭露」）：單序列路徑改為「已評估」——
    有點可評估時兩欄必為 ()／False（已評估且無剔除），不再是 None。無點可評估（缺／失敗）仍為 None（缺值≠中性），見下一測。"""
    page = adapter.build_market_page(ms.view(), ms.table(), period="3M", primary_view=view_key)
    assert page.primary_notes, view_key
    for n in page.primary_notes:
        assert n.excluded_nonpositive_dates == () and n.last_obs_shifted is False


@pytest.mark.parametrize("view_key", ["vix"])
def test_single_series_without_points_stays_unevaluated_none(view_key):
    page = adapter.build_market_page(ms.view(vx="error"), ms.table(), period="3M", primary_view=view_key)
    for n in page.primary_notes:
        assert n.excluded_nonpositive_dates is None and n.last_obs_shifted is None


def test_seriesnote_validation():
    base = dict(key="k", status="missing", reason_code="r", as_of=None, elapsed_days=None, source=None, fetched_at=None)
    n0 = vm.SeriesNote(**base)
    assert n0.excluded_nonpositive_dates is None and n0.last_obs_shifted is None           # 預設＝未評估
    assert vm.SeriesNote(**base, excluded_nonpositive_dates=(), last_obs_shifted=False).excluded_nonpositive_dates == ()
    with pytest.raises(TypeError):
        vm.SeriesNote(**base, excluded_nonpositive_dates=["2026-01-01"], last_obs_shifted=False)   # list 不收
    with pytest.raises(TypeError):
        vm.SeriesNote(**base, excluded_nonpositive_dates=("",), last_obs_shifted=False)
    with pytest.raises(TypeError):
        vm.SeriesNote(**base, excluded_nonpositive_dates=(), last_obs_shifted=1)
    with pytest.raises(ValueError):
        vm.SeriesNote(**base, excluded_nonpositive_dates=(), last_obs_shifted=True)            # 前移必有被剔除日期
    with pytest.raises(ValueError):
        vm.SeriesNote(**base, excluded_nonpositive_dates=())                                   # 兩欄必須同為 None 或同為已評估
    with pytest.raises(ValueError):
        vm.SeriesNote(**base, last_obs_shifted=False)
    ok = vm.SeriesNote(**base, excluded_nonpositive_dates=("2026-01-01",), last_obs_shifted=True)
    assert ok.last_obs_shifted


def test_secondary_source_is_passed_through_or_none():
    page = _page()
    sec = {c.key: c for c in page.secondary}
    assert sec["vix"].source == "Yahoo:^VIX" and sec["term_spread_pct"].source == "FRED (T10Y2Y)"
    gone = adapter.build_market_page(ms.view(), ms.table(drop=("term_spread_pct",)), period="3M")
    c = {c.key: c for c in gone.secondary}["term_spread_pct"]
    assert c.status != "ok" and c.source is None


def test_dom_does_not_change_when_new_fields_are_stripped(monkeypatch):
    """同一頁、同一資料：把新欄位清成預設值前後，渲染出的 markdown 完全相同（畫面零改動）。"""
    st = pytest.importorskip("streamlit.testing.v1")
    d = ms.long_tw_dates()
    view, table = ms.view(tw=(ms.taiex(d, _vals(len(d), zero_last=True)), None)), ms.table()

    def run(strip):
        orig = adapter.build_market_page

        def build(*a, **k):
            page = orig(*a, **k)
            if not strip:
                return page
            notes = tuple(dataclasses.replace(n, excluded_nonpositive_dates=None, last_obs_shifted=None) for n in page.primary_notes)
            return dataclasses.replace(page, primary_notes=notes)
        monkeypatch.setattr(adapter, "build_market_page", build)
        monkeypatch.setattr(adapter, "load", lambda sources: (view, table))
        at = st.AppTest.from_file(APP, default_timeout=60).run()
        assert not at.exception
        return "".join(m.value for m in at.markdown)

    # 本檔原為「資料層 PR 畫面零改動」證明；BL-0614 (11)B（客戶 2026-12-11 核准）之後，新欄位唯一的畫面消費者＝摘要的「最新觀測前移」一列
    # （`data-note="last-obs-shifted"`）。因此：有欄位 DOM ＝ 無欄位 DOM ＋ 恰好這一列；其餘位元組完全相同（不得有第二處因新欄位而變）。
    import re
    with_fields, stripped = run(False), run(True)
    row = re.compile(r'<div class="uv3-row" data-note="last-obs-shifted">.*?</div>')
    assert len(row.findall(with_fields)) == 1 and not row.findall(stripped)
    assert row.sub("", with_fields) == stripped
