# -*- coding: utf-8 -*-
"""本人 12/11 裁示 Q3＝A：SITCA／Morningstar 逐主機隔離的「功能層」離線負控。
隔離開啟時，直連這兩家的取數函式必須回缺值（空 Series／空 dict），且**一個封包都不得送出**（缺≠0，不退成假值）。"""
from __future__ import annotations

import pandas as pd
import pytest
import requests

import infra.proxy  # noqa: F401  載入即安裝守衛
from repositories.fund import sources as S

pytestmark = pytest.mark.isolation_default


@pytest.fixture(autouse=True)
def _clear_pool_cache_after():
    """取數函式會經 resolve_secid 等走 `_cached_pool_map`（@st.cache_data，跨測試持久）；
    本檔不得把成功的 `{}` 殘留給後續測試（否則 test_readonly_query_paths 的失敗登記冷卻斷言被快取命中略過）。"""
    from repositories import pool_repository as _pool
    _pool._clear_pool_cache()
    yield
    _pool._clear_pool_cache()


@pytest.fixture()
def no_network(monkeypatch):
    reached: list = []
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send",
                        lambda *a, **k: reached.append(1) or (_ for _ in ()).throw(AssertionError("reached network")))
    return reached


def test_sitca_nav_isolated_returns_empty_and_sends_nothing(no_network):
    out = S._src_sitca_nav("ZZ9999")
    assert isinstance(out, pd.Series) and out.empty and not no_network


def test_sitca_meta_isolated_returns_empty_and_sends_nothing(no_network):
    assert S._src_sitca_meta("ZZ9999") == {} and not no_network


def test_morningstar_nav_isolated_returns_empty_and_sends_nothing(no_network):
    out = S._src_morningstar_nav("ZZ9999", "測試基金", currency_hint="USD")
    assert isinstance(out, pd.Series) and out.empty and not no_network


def test_morningstar_tw_ui_link_host_not_isolated():
    """UI 文字連結（morningstar.com.tw）不是取數路徑，不得被 `morningstar.com` 後綴誤擋。"""
    from shared import restricted_sources as RS
    assert RS.blocked_host_status("https://www.morningstar.com.tw/") is None


def test_bank_platform_nav_isolated_returns_empty_and_sends_nothing(no_network):
    """方案B：MoneyDJ 引擎白標網域隔離後，保單代碼 NAV 直連回缺值、零封包。"""
    for base in ("TLZF9", "ANZ89", "CTZP0", "JFZN3"):
        out = S._src_bank_platform_nav(base)
        assert isinstance(out, pd.Series) and out.empty, base
    assert not no_network


def test_taiwanlife_guessed_endpoints_isolated_returns_empty_and_sends_nothing(no_network):
    out = S._src_taiwanlife_nav("TLZF9")
    assert isinstance(out, pd.Series) and out.empty and not no_network


def test_franklin_jpmorgan_direct_isolated_returns_empty_and_sends_nothing(no_network):
    """A4：發行商官網直連隔離後，FL／JF 前綴 NAV 直連回缺值、零封包。"""
    for fn, code in ((S._src_franklin_nav, "FLFM1"), (S._src_jpmorgan_nav, "JFZN3")):
        out = fn(code)
        assert isinstance(out, pd.Series) and out.empty, code
    assert not no_network
