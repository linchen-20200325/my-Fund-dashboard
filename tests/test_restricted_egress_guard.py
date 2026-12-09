"""主機層出口守衛：受限／NV 主機的 raw requests／urllib／fetch_url 路徑一律 fail-closed；off 可逆；豁免來源不受影響。"""
from __future__ import annotations

import urllib.request

import pytest
import requests

import infra.proxy  # noqa: F401  載入即安裝守衛
from shared import restricted_sources as RS

pytestmark = pytest.mark.isolation_default

BLOCKED = [
    "https://www.moneydj.com/funddj/x", "https://tcbbankfund.moneydj.com/a",
    "https://query1.finance.yahoo.com/v8/chart/%5EGSPC", "https://finance.yahoo.com/q",
    "https://api.stlouisfed.org/fred/series", "https://fred.stlouisfed.org/x",
    "https://api.cnyes.com/x", "https://fund.cnyes.com/y",
    "https://www.fundclear.com.tw/z", "https://openapi.tdcc.com.tw/v1/x",
]
ALLOWED = ["https://openapi.twse.com.tw/v1/x", "https://api.fiscaldata.treasury.gov/x",
           "https://www.federalreserve.gov/x", "https://data-api.ecb.europa.eu/x",
           "https://sheets.googleapis.com/x", "https://notmoneydj.com.evil.example/x"]


@pytest.mark.parametrize("u", BLOCKED)
def test_blocked_hosts_status(u):
    assert RS.blocked_host_status(u) in ("tos_restricted", "NV")


@pytest.mark.parametrize("u", ALLOWED)
def test_exempt_hosts_not_blocked(u):
    assert RS.blocked_host_status(u) is None


@pytest.mark.parametrize("u", BLOCKED)
def test_requests_path_blocked_before_network(u, monkeypatch):
    # 若守衛漏掉，adapter.send 會被呼叫 → 此處把它換成必炸，證明守衛先於網路
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("reached network")))
    with pytest.raises(RS.RestrictedSourceIsolated):
        requests.get(u, timeout=1)


@pytest.mark.parametrize("u", BLOCKED[:4])
def test_urllib_path_blocked(u):
    with pytest.raises(RS.RestrictedSourceIsolated):
        urllib.request.urlopen(u, timeout=1)
    with pytest.raises(RS.RestrictedSourceIsolated):
        urllib.request.urlopen(urllib.request.Request(u), timeout=1)


def test_fetch_url_returns_none_not_zero(monkeypatch):
    from infra.proxy import fetch_url
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("reached network")))
    assert fetch_url("https://www.moneydj.com/x") is None


def test_off_switch_restores_and_mutant(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    assert RS.blocked_host_status(BLOCKED[0]) is None
    RS.check_url(BLOCKED[0])          # off → 不擲


def test_guard_idempotent():
    RS.install_egress_guard(); RS.install_egress_guard()
    assert getattr(requests.Session.send, "_restricted_egress_guard", False)
    # 未疊包：原 send 不再是守衛
    assert not getattr(requests.Session.send.__wrapped__, "_restricted_egress_guard", False) \
        if hasattr(requests.Session.send, "__wrapped__") else True


def test_registry_hosts_have_status_and_basis():
    from shared.source_license import load_registry
    for i in load_registry()["isolation"]["blocked_hosts"]:
        assert i["status"] in ("tos_restricted", "NV") and i["basis"].strip() and i["host_suffix"]


def test_financial_repository_yfinance_isolated(monkeypatch):
    import sys
    import types
    import repositories.financial_repository as F
    called = []
    fake = types.ModuleType("yfinance")
    fake.Ticker = lambda *a, **k: called.append(1) or types.SimpleNamespace(
        quarterly_income_stmt=None, quarterly_financials=None)
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    monkeypatch.setattr(F, "resolve_ticker", lambda n: "AAPL")
    assert F.fetch_stock_three_ratios("x") is None and called == []      # 隔離：不碰 yfinance
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    F.fetch_stock_three_ratios("x")
    assert called == [1]                                                  # mutant：off 即恢復呼叫
