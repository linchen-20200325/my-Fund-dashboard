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
    # Q3＝A：SITCA（tos_restricted）與 Morningstar（NV，預防性）
    "https://www.sitca.org.tw/ROC/Industry/IN2106.aspx", "https://sitca.org.tw/x",
    "https://lt.morningstar.com/j2uwuwirjh/util/SecuritySearch.ashx", "https://www.morningstar.com/x",
    "https://tools.morningstar.co.uk/api/rest.svc/x",
    # Q3＝A 方案B：MoneyDJ 引擎白標銀行／保險網域（精準到主機）與猜測端點之官網
    "https://fund.hncb.com.tw/w/wb/wb02.djhtm?a=TLZF9-1180", "https://fundchannelnew2.sinotrade.com.tw/w/wb/wb01.djhtm",
    "https://fundrwd.entiebank.com.tw/w/wb/wb01.djhtm", "https://fund.megabank.com.tw/w/wb/wb02.djhtm",
    "https://fund.taipeifubon.com.tw/w/wb/wb01.djhtm", "https://invest.fubonlife.com.tw/w/wb/wb02.djhtm",
    "https://178.taiwanlife.com/mobile/b1.aspx", "https://www.taiwanlife.com/api/fund/navhistory?code=X",
    "https://www.fubon-ins.com.tw/api/fund/GetFundPrice?code=X",
    # Q3＝A A4：發行商官網直連（推測端點）
    "https://www.franklintempleton.com.tw/api/fund/search?q=FLFM1", "https://www.franklinresources.com/content/dam/data/navHistory.json",
    "https://am.jpmorgan.com/tw/zh/asset-management/gim/adv/api/fund-finder?q=JFZN3", "https://www.nanshanlife.com.tw/x",
]
ALLOWED = ["https://openapi.twse.com.tw/v1/x", "https://api.fiscaldata.treasury.gov/x",
           "https://www.federalreserve.gov/x", "https://data-api.ecb.europa.eu/x",
           "https://sheets.googleapis.com/x", "https://notmoneydj.com.evil.example/x",
           # Q3＝A 負控：官方開放資料與近名網域不得被誤擋
           "https://data.gov.tw/dataset/11755", "https://www.morningstar.com.tw/", "https://notsitca.org.tw.evil.example/x", "https://www.sitca.org.tw.evil.example/x",
           # Q3＝A 方案B 負控：精準到主機，不得誤擋同行其他網域／近名網域
           "https://www.hncb.com.tw/", "https://www.megabank.com.tw/", "https://www.taipeifubon.com.tw/", "https://tw.allianzgi.com/zh-tw/", "https://fund.hncb.com.tw.evil.example/x", "https://notwww.taiwanlife.com.evil.example/x",
           # Q3＝A A4 負控：同公司其他網域／近名網域不得被誤擋
           "https://www.franklintempleton.com/", "https://www.jpmorgan.com/", "https://www.nanshanlife.com/", "https://am.jpmorgan.com.evil.example/x", "https://notwww.nanshanlife.com.tw.evil.example/x"]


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


# ── O 殘留修：FQDN 尾點／urllib3 直用／登記簿快取與 fail-closed ─────────────────────
@pytest.mark.parametrize("u", ["https://moneydj.com./x", "https://MoneyDJ.COM/x", "https://www.MONEYDJ.com../x",
                               "https://API.StLouisFed.org./x", "https://openapi.tdcc.com.tw./v1"])
def test_fqdn_trailing_dot_and_case_cannot_bypass(u):
    assert RS.blocked_host_status(u) in ("tos_restricted", "NV")


def test_urllib3_pool_path_blocked_before_network(monkeypatch):
    import urllib3
    called = []
    monkeypatch.setattr(urllib3.connectionpool.HTTPConnectionPool, "_make_request",
                        lambda *a, **k: called.append(1))
    pool = urllib3.HTTPSConnectionPool("openapi.tdcc.com.tw", retries=False)
    with pytest.raises(RS.RestrictedSourceIsolated):
        pool.urlopen("GET", "/v1/x")
    pool2 = urllib3.HTTPSConnectionPool("openapi.tdcc.com.tw.", retries=False)
    with pytest.raises(RS.RestrictedSourceIsolated):
        pool2.urlopen("GET", "/v1/x")
    assert called == []


def test_registry_cached_by_mtime_not_reread_per_request(monkeypatch):
    RS.blocked_hosts()                                    # 暖機
    calls = []
    real = RS.load_registry
    monkeypatch.setattr(RS, "load_registry", lambda *a, **k: calls.append(1) or real(*a, **k))
    for _ in range(50):
        RS.blocked_host_status("https://www.moneydj.com/x")
    assert calls == []                                    # mtime 未變 → 不重讀


def test_registry_unreadable_fails_closed_blocks_all(monkeypatch, tmp_path):
    from shared import source_license as SL
    monkeypatch.setattr(SL, "_REGISTRY_PATH", tmp_path / "missing.json")
    assert RS.blocked_host_status("https://sheets.googleapis.com/x") == "registry_unreadable"
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(SL, "_REGISTRY_PATH", bad)
    assert RS.blocked_host_status("https://example.org/") == "registry_unreadable"
    with pytest.raises(RS.RestrictedSourceIsolated):
        RS.check_url("https://example.org/")
