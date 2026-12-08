# -*- coding: utf-8 -*-
"""F5 VIX 兩條獨立取數路徑（L1 `vix` 5y 圖／Secondary 卡；B 線 `vol_index` 2y → MKT-1 `fact_vix`）的局部失敗與跨路徑負控。

只動測試、離線、不取數；取數替身見 `market_stubs.py`（數值為人造）。守住：一路失敗另一路仍照實顯示、失敗不變 0、
兩路各帶自己的狀態／原因碼／觀測日、單位同源。依據：#1435 F5-VIX-IDENTITY-MAP-1。
"""
from __future__ import annotations

import market_stubs as ms
from services.v2_tables import market_indicator as mi
from ui_v3.adapters import market_page as a
from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_OK


def build(v=None, t=None, **kw):
    kw.setdefault("period", "1Y")
    return a.build_market_page(v or ms.view(), t or ms.table(), **kw)


def _fact_vix(model):
    return next(f for c in model.evidence_cards for f in c.facts if f.label_key == "fact_vix")


def _secondary_vix(model):
    return next(c for c in model.secondary if c.key == "vix")


def test_b_line_vix_failure_is_fetch_failed_value_none_and_chart_path_unaffected():
    table = ms.table(errors={"vol_index": "HTTP 500 secret-token-abc123"}, drop=("vol_index",))
    model = build(t=table)
    fact = _fact_vix(model)
    assert (fact.status, fact.reason_code, fact.value, fact.as_of) == (STATUS_FAILED, "fetch_failed", None, None)
    sec = _secondary_vix(model)                       # 5y 路徑照常，且不被 2y 失敗改寫
    assert sec.status == STATUS_OK and sec.value is not None and sec.value > 0
    assert "secret-token" not in repr(model)           # 原文不進 view model


def test_cross_l1_vix_error_while_table_has_value_each_path_reports_its_own_state():
    model = build(v=ms.view(vx="error"), t=ms.table())
    sec = _secondary_vix(model)
    assert (sec.status, sec.reason_code, sec.value) == (STATUS_FAILED, "fetch_failed", None)   # 非 0、非空白假線
    fact = _fact_vix(model)
    assert fact.status == STATUS_OK and fact.value is not None and fact.value > 0 and fact.as_of
    primary = build(v=ms.view(vx="error"), t=ms.table(), primary_view="vix")
    assert primary.primary_card.series[0].meta.status == STATUS_FAILED and primary.primary_card.series[0].points == ()
    assert _fact_vix(primary).status == STATUS_OK


def test_cross_reverse_table_vix_failed_while_l1_vix_ok_keeps_chart_value_and_marks_fact_failed():
    table = ms.table(errors={"vol_index": "HTTP 500"}, drop=("vol_index",))
    primary = build(t=table, primary_view="vix")
    series = primary.primary_card.series[0]
    assert series.meta.status == STATUS_OK and len(series.points) > 0 and all(p.value > 0 for p in series.points)
    fact = _fact_vix(primary)
    assert (fact.status, fact.reason_code, fact.value) == (STATUS_FAILED, "fetch_failed", None)


def test_two_paths_with_different_last_observation_dates_show_their_own_dates():
    dates = ms.weekdays("2025-06-02", "2026-10-30")    # 2y 路徑停在較早一天（L1 的 vix 末日為 ms.LAST_US）
    table = ms.table()
    table["rows"] = [r for r in table["rows"] if r["indicator_key"] != "vol_index"] + \
        ms._rows("vol_index", dates, ms.wave(len(dates), 18.0, 0.001, 0.2), "index")
    model = build(t=table)
    fact, sec = _fact_vix(model), _secondary_vix(model)
    assert fact.as_of == "2026-10-30"
    assert sec.as_of == ms.LAST_US and sec.as_of != fact.as_of   # 各用自己的觀測日，不互相覆蓋或對齊


def test_value_unit_of_both_vix_paths_comes_from_the_same_indicator_spec():
    spec_unit = mi.INDICATOR_SPECS["vol_index"]["value_unit"]
    view = ms.view()
    domain = next(d for d in view["domains"] if d["domain"] == "vix")
    assert domain["value_unit"] == spec_unit
    model = build(v=view)
    assert _secondary_vix(model).unit == spec_unit


def test_each_path_carries_its_own_source_evidence_and_mkt1_shows_none_by_design():
    import dataclasses
    model = build()
    sec = _secondary_vix(model)
    spec_source = ":".join(mi.INDICATOR_SPECS["vol_index"]["source"])      # ("Yahoo", "^VIX") → "Yahoo:^VIX"
    assert sec.source == spec_source                                         # 5y 路徑：來源證據在自己身上
    assert "source" not in {f.name for f in dataclasses.fields(_fact_vix(model))}   # MKT-1 依產品設計不帶來源，不借用 5y 路徑的
    failed = _secondary_vix(build(v=ms.view(vx="error")))
    assert failed.source is None                                             # 失敗時不留來源（不冒充成功）


def test_fact_vix_unit_matches_the_indicator_spec_and_the_chart_path():
    spec_unit = mi.INDICATOR_SPECS["vol_index"]["value_unit"]
    model = build()
    assert _fact_vix(model).unit == spec_unit == _secondary_vix(model).unit
