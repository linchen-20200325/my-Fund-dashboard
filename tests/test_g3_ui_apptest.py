# -*- coding: utf-8 -*-
"""G3 帳本 FX 切換：UI 層 AppTest 守衛（O1 差額驗收兩個存活突變的補強）。離線、合成資料、不讀私值、不連網。
(a) tab3_portfolio：缺匯率提示必須在「合計 > 0」守衛之外——全部標的缺匯率（合計 0）時提示也必顯示；
    取數 wrapper 不得補 0.0（即時匯率缺 → 缺值＋提示，不得變成 0 匯率的合計）。
(b) v2_editor：缺值揭露的 st.caption 必須存在（拿掉即紅）；有效輸入不得出現該提示。"""
from __future__ import annotations

import pandas as pd
import pytest

pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402

NOTE = "缺匯率或輸入，未納入上列合計（非 0）"


def _t3_script():
    from ui.tab3_portfolio import _render_tab3_ai_summary
    _render_tab3_ai_summary("")


def _v2_script():
    import streamlit as st
    from ui.helpers.v2_editor import _render_div_split_estimate
    _render_div_split_estimate("P1", st.session_state["_df"])


@pytest.fixture
def stubs(monkeypatch):
    got: dict = {}
    import ui.helpers.ai_summary as AI
    monkeypatch.setattr(AI, "render_ai_summary_widget", lambda **kw: got.update(kw))
    import services.hot_money_service as HM
    monkeypatch.setattr(HM, "fetch_usdtwd_frame", lambda *a, **k: pd.DataFrame())   # 斷網：快照中的 USD/TWD 走勢取數
    return got


def _set_fx(monkeypatch, value):
    import services.fund_service as FS
    monkeypatch.setattr(FS, "get_latest_fx", lambda *a, **k: value)


def _t3(avg_fx_list, stubs):
    at = AppTest.from_function(_t3_script, default_timeout=90)
    codes = [f"AAA{i}" for i in range(len(avg_fx_list))]
    at.session_state["portfolio_funds"] = [
        {"code": c, "loaded": True, "currency": "USD", "metrics": {"annual_div_rate": 6.0}, "full_key": c, "name": "x"}
        for c in codes]
    at.session_state["_v2_buf"] = {"P1": {"fund": pd.DataFrame([
        {"fund_code": c, "invest_twd": 1000000, "div_cash_pct": 80, "avg_nav": 10.0, "avg_fx": fx}
        for c, fx in zip(codes, avg_fx_list)])}}
    at.run()
    assert not at.exception
    return stubs.get("snapshot", "")


def test_t3_valid_inputs_show_total_and_no_skip_note(monkeypatch, stubs):
    _set_fx(monkeypatch, 31.5)
    snap = _t3([31.0], stubs)
    assert "總計：年配息估" in snap and NOTE not in snap


@pytest.mark.parametrize("bad", [None, 0, float("nan")])
def test_t3_all_missing_fx_still_shows_note_outside_total_guard(monkeypatch, stubs, bad):
    """O1 存活突變 (a)：提示移回 `_total_div>0` 守衛內 → 全部缺匯率時提示消失；此測試須轉紅。"""
    _set_fx(monkeypatch, 31.5)
    snap = _t3([bad], stubs)
    assert NOTE in snap and "AAA0" in snap
    assert "總計：年配息估" not in snap          # 無任何可算者：不顯示 0 合計


def test_t3_mixed_rows_total_excludes_missing_and_note_lists_them(monkeypatch, stubs):
    _set_fx(monkeypatch, 31.5)
    snap = _t3([31.0, None], stubs)
    assert "總計：年配息估" in snap and NOTE in snap and "AAA1" in snap.split(NOTE, 1)[1]


def test_t3_current_fx_missing_is_not_zero_fx(monkeypatch, stubs):
    """O1 存活突變：`_get_current_fx_t3` 改回 `or 0.0`／same_currency 恆 False 等 → 即時匯率缺時須是缺值＋提示，不得有合計。"""
    _set_fx(monkeypatch, None)
    snap = _t3([31.0], stubs)
    assert NOTE in snap and "總計：年配息估" not in snap


def _v2(rows, monkeypatch, fx=31.5):
    _set_fx(monkeypatch, fx)
    at = AppTest.from_function(_v2_script, default_timeout=90)
    at.session_state["_df"] = pd.DataFrame(rows)
    at.run()
    assert not at.exception
    return at


def _row(code="AAA0", **kw):
    r = {"fund_code": code, "invest_twd": 1000000, "div_cash_pct": 80, "avg_nav": 10.0, "avg_fx": 31.0, "currency": "USD"}
    r.update(kw)
    return r


def test_v2_editor_valid_row_has_no_missing_caption(monkeypatch):
    at = _v2([_row()], monkeypatch)
    assert not [c for c in at.caption if NOTE in c.value]


@pytest.mark.parametrize("bad", [None, 0, float("nan")])
def test_v2_editor_missing_fx_row_must_emit_caption(monkeypatch, bad):
    """O1 存活突變 (b)：拿掉缺值 `st.caption` → 須轉紅。"""
    at = _v2([_row(avg_fx=bad)], monkeypatch)
    caps = [c.value for c in at.caption if NOTE in c.value]
    assert caps and "AAA0" in caps[0]


def test_v2_editor_nan_invest_does_not_crash_and_shows_dash(monkeypatch):
    at = _v2([_row(invest_twd=float("nan")), _row("AAA1")], monkeypatch)
    assert not at.exception          # 既有缺陷：int(NaN) 崩頁
