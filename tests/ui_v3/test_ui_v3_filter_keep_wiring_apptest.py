# -*- coding: utf-8 -*-
"""D-F3 接線（DEC-2026-12-07-09；D-F1 範圍；G c7481818314 掛載條件；O F-2）：🔍 與 🌍 的「換頁返回保留篩選、重新整理回預設」應用層行為（AppTest）。

「換頁」＝本檔腳本讓頁面這一輪**不渲染** widget（`_away`），Streamlit 因此清掉離開頁面的 widget key 狀態——與 `st.page_link` 換頁同一機制（B 實測 #1296 c7479502849）；
再渲染一次＝返回。「重新整理」＝全新 AppTest（session 重建）。真瀏覽器的換頁／重整見 `test_ui_v3_filter_keep_wiring_browser.py`（slow）。
"""
from __future__ import annotations

from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import exp_lookup as exp
from ui_v3.pages import mkt
from ui_v3.shell import filter_keep as fk

_ROOT = str(Path(__file__).resolve().parents[2])
_EXP = f"""
import sys
sys.path.insert(0, {_ROOT!r})
import streamlit as st
from ui_v3.app_preview import _render_exp
from ui_v3.pages import exp_lookup
if st.session_state.pop("_identity_switch", False):      # 身份切換在「widget 渲染之前」的腳本內呼叫（真實掛載點同此時機）
    st.session_state["_forgot"] = list(exp_lookup.forget_all_filters(st.session_state))
if st.session_state.get("_away"):
    st.write("away")
else:
    _render_exp()
"""


@pytest.fixture(autouse=True)
def _restore_adapter_load():
    """🌍 腳本會在行程內改寫 `adapter.load`（AppTest 腳本與測試同一行程）：每個測試後還原，不污染其他測試檔。"""
    saved = adapter.load
    yield
    adapter.load = saved


def _exp():
    return streamlit_testing.AppTest.from_string(_EXP, default_timeout=60).run()


def _leave_and_return(at):
    at.session_state["_away"] = True
    at.run()
    assert not at.exception
    at.session_state["_away"] = False
    return at.run()


def _fill_two_rows(at):
    at.button(key="fl_bc_add").click().run()
    at.button(key="fl_bc_add").click().run()
    ids = list(at.session_state[exp.KEY_BROWSE_IDS])
    assert len(ids) == 2
    a, b = ids
    at.selectbox(key=f"fl_bc_field_{a}").select("nav_value").run()
    at.selectbox(key=f"fl_bc_op_{a}").select("gt").run()
    at.text_input(key=f"fl_bc_val_{a}").set_value("12").run()
    at.selectbox(key=f"fl_bc_field_{b}").select("ccy").run()
    at.selectbox(key=f"fl_bc_op_{b}").select("eq").run()
    at.text_input(key=f"fl_bc_val_{b}").set_value("USD").run()
    at.multiselect(key=exp.KEY_BROWSE_COLS).set_value(["fund_name", "nav_value"]).run()
    at.selectbox(key=exp.KEY_BROWSE_SORT).select("nav_value").run()
    at.selectbox(key=exp.KEY_BROWSE_DIR).select("desc").run()
    return a, b


def _snapshot(at, a, b):
    return {"ids": list(at.session_state[exp.KEY_BROWSE_IDS]), "cols": list(at.multiselect(key=exp.KEY_BROWSE_COLS).value),
            "sort": at.selectbox(key=exp.KEY_BROWSE_SORT).value, "dir": at.selectbox(key=exp.KEY_BROWSE_DIR).value,
            "fa": at.selectbox(key=f"fl_bc_field_{a}").value, "oa": at.selectbox(key=f"fl_bc_op_{a}").value, "va": at.text_input(key=f"fl_bc_val_{a}").value,
            "fb": at.selectbox(key=f"fl_bc_field_{b}").value, "ob": at.selectbox(key=f"fl_bc_op_{b}").value, "vb": at.text_input(key=f"fl_bc_val_{b}").value}


def test_without_keep_the_widget_state_really_is_cleared_when_leaving_baseline():
    """基準：離開再回來，widget key 確實被 Streamlit 清掉（沒有它，本檔其餘斷言不代表任何事）。"""
    at = _exp()
    a, b = _fill_two_rows(at)
    away = streamlit_testing.AppTest.from_string(_EXP, default_timeout=60).run()
    away.session_state["_away"] = True
    away.run()
    assert f"fl_bc_val_{a}" not in away.session_state and exp.KEY_BROWSE_COLS not in away.session_state


def test_return_after_leaving_restores_all_conditions_columns_sort_and_direction():
    at = _exp()
    a, b = _fill_two_rows(at)
    before = _snapshot(at, a, b)
    assert before["fa"] == "nav_value" and before["vb"] == "USD" and before["sort"] == "nav_value" and before["dir"] == "desc"
    back = _leave_and_return(at)
    assert not back.exception, back.exception
    assert _snapshot(back, a, b) == before


def test_new_row_after_return_does_not_reuse_an_old_id():
    at = _exp()
    a, b = _fill_two_rows(at)
    back = _leave_and_return(at)
    back.button(key="fl_bc_add").click().run()
    ids = list(back.session_state[exp.KEY_BROWSE_IDS])
    assert len(ids) == 3 and len(set(ids)) == 3 and ids[-1] > max(a, b)
    assert back.session_state[exp.KEY_BROWSE_NEXT] > max(ids)


def test_refresh_starts_from_defaults_new_session_has_no_shadow():
    at = _exp()
    _fill_two_rows(at)
    fresh = _exp()
    assert not fresh.exception
    assert list(fresh.session_state[exp.KEY_BROWSE_IDS]) == [] and fresh.selectbox(key=exp.KEY_BROWSE_SORT).value == exp.SORT_NONE
    assert not [k for k in fresh.session_state.filtered_state if k.startswith(fk.SHADOW_PREFIX) and ("val_" in k or "field_" in k or "op_" in k)]   # 新 session 沒有任何條件列影子
    assert list(fresh.multiselect(key=exp.KEY_BROWSE_COLS).value) == list(__import__("ui_v3.viewmodels.exp_browse", fromlist=["x"]).FIELD_KEYS)


def test_removed_row_does_not_come_back_after_return():
    at = _exp()
    a, b = _fill_two_rows(at)
    at.button(key=f"fl_bc_rm_{a}").click().run()
    back = _leave_and_return(at)
    assert list(back.session_state[exp.KEY_BROWSE_IDS]) == [b]
    assert f"fl_bc_val_{a}" not in back.session_state and back.text_input(key=f"fl_bc_val_{b}").value == "USD"
    assert fk.shadow_key(f"fl_bc_val_{a}") not in back.session_state


def test_reset_clears_conditions_and_they_do_not_come_back():
    at = _exp()
    a, b = _fill_two_rows(at)
    at.button(key="fl_bc_reset").click().run()
    back = _leave_and_return(at)
    assert list(back.session_state[exp.KEY_BROWSE_IDS]) == [] and back.selectbox(key=exp.KEY_BROWSE_SORT).value == exp.SORT_NONE
    assert fk.shadow_key(f"fl_bc_val_{a}") not in back.session_state and fk.shadow_key(f"fl_bc_val_{b}") not in back.session_state


def test_query_input_is_kept_in_session_only_and_never_in_url():
    at = _exp()
    at.text_input(key=exp.KEY_INPUT).set_value("ZQXJ-MARK")
    at.button[0].click().run()
    back = _leave_and_return(at)
    assert back.text_input(key=exp.KEY_INPUT).value == "ZQXJ-MARK"
    assert dict(back.query_params) == {}                                     # 不入網址


@pytest.mark.parametrize("bad", [["no_such_col"], "not-a-list", ["fund_name", "fund_name"], 7, None])
def test_tampered_shadow_is_dropped_back_to_default_without_error_or_echo(bad):
    at = _exp()
    _fill_two_rows(at)
    at.session_state["_away"] = True
    at.run()
    at.session_state[fk.shadow_key(exp.KEY_BROWSE_COLS)] = bad
    at.session_state["_away"] = False
    back = at.run()
    assert not back.exception
    assert list(back.multiselect(key=exp.KEY_BROWSE_COLS).value) == list(__import__("ui_v3.viewmodels.exp_browse", fromlist=["x"]).FIELD_KEYS)
    assert "no_such_col" not in "".join(str(m.value) for m in back.markdown)  # 值不回顯
    assert fk.shadow_key(exp.KEY_BROWSE_COLS) in back.session_state           # remember 在同一輪以合法預設重寫；壞值已不在
    assert back.session_state[fk.shadow_key(exp.KEY_BROWSE_COLS)] != bad


def test_identity_switch_forgets_everything_and_negative_control_without_it_values_survive():
    at = _exp()
    a, b = _fill_two_rows(at)
    at.text_input(key=exp.KEY_INPUT).set_value("ZQXJ-MARK")
    at.button[0].click().run()
    # 負控：不呼叫身份切換 → 值仍在（證明下面的清空是 forget_all_filters 的效果，不是別的機制）
    assert at.text_input(key=exp.KEY_INPUT).value == "ZQXJ-MARK"
    assert _leave_and_return(at).text_input(key=exp.KEY_INPUT).value == "ZQXJ-MARK"
    at.session_state["_identity_switch"] = True
    at.run()
    assert set(at.session_state["_forgot"]) >= {exp.KEY_INPUT, exp.KEY_BROWSE_COLS, f"fl_bc_val_{a}", f"fl_bc_val_{b}"}
    back = _leave_and_return(at)
    assert back.text_input(key=exp.KEY_INPUT).value == "" and list(back.session_state[exp.KEY_BROWSE_IDS]) == []
    leftovers = [k for k in back.session_state.filtered_state if k.startswith(fk.SHADOW_PREFIX) and back.session_state[k] not in ([], "none", "asc", "", None)
                 and k not in (fk.shadow_key(exp.KEY_BROWSE_COLS),)]
    assert not [k for k in leftovers if "val_" in k or "field_" in k or "op_" in k or "query_input" in k], leftovers


# ── 🌍 市場頁 ──
_MKT = f"""
import sys
sys.path.insert(0, {_ROOT!r}); sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})
import streamlit as st
import market_stubs as ms
from ui_v3.adapters import market_page as adapter
adapter.load = lambda sources: (ms.view(key=ms.KEY), ms.table())
from ui_v3.app_preview import _render_mkt
from ui_v3.pages import mkt as mkt_page
if st.session_state.pop("_identity_switch", False):
    st.session_state["_forgot"] = list(mkt_page.forget_all_filters(st.session_state))
if st.session_state.get("_away"):
    st.write("away")
else:
    _render_mkt()
"""


def _mkt():
    return streamlit_testing.AppTest.from_string(_MKT, default_timeout=90).run()


def test_market_view_period_rates_are_kept_after_leaving_and_defaults_after_refresh():
    at = _mkt()
    assert not at.exception, at.exception
    at.radio(key=mkt.KEY_PERIOD).set_value("3M").run()
    at.radio(key=mkt.KEY_VIEW).set_value("us10y").run()
    chosen = (at.radio(key=mkt.KEY_VIEW).value, at.radio(key=mkt.KEY_PERIOD).value)
    assert chosen == ("us10y", "3M")
    back = _leave_and_return(at)
    assert not back.exception
    assert (back.radio(key=mkt.KEY_VIEW).value, back.radio(key=mkt.KEY_PERIOD).value) == chosen
    fresh = _mkt()
    assert (fresh.radio(key=mkt.KEY_VIEW).value, fresh.radio(key=mkt.KEY_PERIOD).value) == (mkt.DEFAULT_PRIMARY_VIEW, mkt.DEFAULT_PERIOD)


def test_market_tampered_shadow_falls_back_to_default_and_identity_forget_clears():
    at = _mkt()
    at.radio(key=mkt.KEY_PERIOD).set_value("6M").run()
    at.session_state["_away"] = True
    at.run()
    at.session_state[fk.shadow_key(mkt.KEY_PERIOD)] = "99Y"
    at.session_state["_away"] = False
    back = at.run()
    assert not back.exception and back.radio(key=mkt.KEY_PERIOD).value == mkt.DEFAULT_PERIOD
    back.radio(key=mkt.KEY_PERIOD).set_value("6M").run()
    back.session_state["_identity_switch"] = True
    back.run()
    assert set(back.session_state["_forgot"]) >= {mkt.KEY_PERIOD, mkt.KEY_VIEW}
    again = _leave_and_return(back)
    assert again.radio(key=mkt.KEY_PERIOD).value == mkt.DEFAULT_PERIOD
