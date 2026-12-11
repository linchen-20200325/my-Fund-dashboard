# -*- coding: utf-8 -*-
"""D1 補三十五：基金面來源被受限來源隔離擋下時，原因碼沿 A 鏈→L2 上傳，走既有灰態（⬜ 資料未備），不再被各來源函式
吞成「回傳 0 筆」而顯示紅色 ⛔ 取數失敗。離線：A 鏈以替身注入，替身內走真的 `check_url`（登記簿隔離）並吞例外（重現病灶）。"""
from __future__ import annotations

import pandas as pd
import pytest

from services.v2_tables import nav_dividend as ND
from shared import restricted_sources as RS
from ui_v2.hld import source as HS

_URL = "https://www.moneydj.com/funddj/ya/yp010001.djhtm?a=ZZ9999"


def _fake_chain(*, swallow_isolation: bool, series=None):
    def fake(chain_code, return_page_type=False):
        try:
            RS.check_url(_URL)              # 真的隔離守衛（預設隔離開啟；moneydj.com 在登記簿隔離清單）
        except OSError:
            if not swallow_isolation:
                raise                       # pragma: no cover
        res = {"series": series if series is not None else pd.Series(dtype=float), "full_key": "ZZ9999",
               "dividends": [], ND.NAV_ATTEMPTS_KEY: []}
        return (res, "yp010001") if return_page_type else res
    return fake


@pytest.fixture()
def isolation_on(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "on")
    assert RS.host_status("www.moneydj.com"), "前提：登記簿須把 moneydj.com 列入隔離"


def _fund():
    return {"fund_code": "ZZ9999", "full_key": "ZZ9999", "chain_code": "ZZ9999", "holding_ccy": "USD"}


def test_withheld_code_equals_registry_reason():
    assert ND.WITHHELD_RESTRICTED_ISOLATED == RS.REASON


def test_collector_records_and_is_noop_outside_scope(isolation_on):
    with pytest.raises(RS.RestrictedSourceIsolated):
        RS.check_url(_URL)                  # 範圍外：不記、照樣擋
    with RS.collect_isolation_events() as ev:
        with pytest.raises(RS.RestrictedSourceIsolated):
            RS.check_url(_URL)
    assert len(ev) == 1 and RS.REASON in ev[0]


def test_nav_isolated_chain_is_withheld_grey_not_error(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_table([_fund()])
    assert out["errors"] == {}                                           # 不是取數失敗
    assert out["withheld"] == {"ZZ9999": ND.WITHHELD_RESTRICTED_ISOLATED}
    assert RS.REASON in out["skipped"]["ZZ9999"][0]                      # 原因碼可稽核
    assert ND.WITHHELD_RESTRICTED_ISOLATED in HS._NAV_UNAVAILABLE_WITHHELD   # hld 灰態白名單


def test_dividend_isolated_chain_is_not_ready_not_error(monkeypatch, isolation_on):
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_dividend_tables([_fund()])
    div = out["dividend"]
    assert div["errors"] == {} and div["settled"]["ZZ9999"] is False     # 非 settled 且非 error → hld「資料未備」灰態
    assert div["withheld"].get("ZZ9999") == ND.WITHHELD_RESTRICTED_ISOLATED


def test_genuine_failure_without_isolation_stays_red_error(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True))
    out = ND.build_nav_table([_fund()])
    assert "ZZ9999" in out["errors"] and out["withheld"] == {}           # 真失敗不得被洗成灰態


def test_isolation_does_not_hide_usable_series(monkeypatch, isolation_on):
    s = pd.Series([10.0, 10.1], index=pd.to_datetime(["2026-09-01", "2026-09-02"]))
    s.attrs = {"source": "MoneyDJ:x", "fetched_at": "2026-09-25T06:00:00+00:00", "currency": "USD"}
    monkeypatch.setattr(ND, "auto_fetch_moneydj", _fake_chain(swallow_isolation=True, series=s))
    out = ND.build_nav_table([_fund()])
    assert ND.WITHHELD_RESTRICTED_ISOLATED not in out["withheld"].values()   # 有可用序列＝不扣下
