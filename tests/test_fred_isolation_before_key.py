# -*- coding: utf-8 -*-
"""O1 實測：無 FRED 金鑰時美 10Y／2Y 顯示紅色 not_configured（金鑰檢查先於隔離檢查），有金鑰時為灰色隔離＝
同一隔離事實兩種狀態。修為「隔離檢查優先於金鑰檢查」（L2 兩處）；不改畫面文案。離線（隔離序列不打網路）。"""
from __future__ import annotations

import pytest

from shared import restricted_sources as RS


def _no_net(*a, **k):                          # 任何真取數＝測試失敗
    raise AssertionError("隔離序列不得打網路")


# ── 隔離預設 on ──
@pytest.mark.isolation_default
@pytest.mark.parametrize("key", [None, "", "   ", "REAL_KEY_12345678"])
def test_view_isolated_yield_is_grey_missing_isolated_regardless_of_key(monkeypatch, key):
    from services.v2_tables import market_view as MV
    from ui_v3.adapters.market_page import domain_state
    from ui_v3.viewmodels.common import STATUS_MISSING
    monkeypatch.setattr("infra.proxy.fetch_url", _no_net)
    view = MV.build_market_view(fetch_vix=lambda *a, **k: (None, "x"), fred_api_key=key)
    by = {d["domain"]: d for d in view["domains"]}
    for dom in ("us10y", "us2y"):
        assert domain_state(by[dom]) == (STATUS_MISSING, RS.REASON), (key, dom, by[dom])


@pytest.mark.isolation_default
@pytest.mark.parametrize("key", [None, "", "REAL_KEY_12345678"])
def test_indicator_table_isolated_fred_keys_same_state_regardless_of_key(monkeypatch, key):
    from services.v2_tables import market_indicator as MI
    monkeypatch.setattr("infra.proxy.fetch_url", _no_net)
    monkeypatch.setattr(MI, "fetch_yf_close_with_error", lambda *a, **k: (None, "x"))
    table = MI.build_market_indicator_table(fred_api_key=key)
    errs = table["errors"]
    for k in ("term_spread_pct", "policy_rate_pct"):
        assert errs.get(k) and RS.REASON in errs[k], (k, errs.get(k))
        assert MI.MISSING_FRED_API_KEY not in errs[k], (k, errs[k])


def test_mutant_key_check_first_would_show_not_configured(monkeypatch):
    """突變：還原「金鑰檢查先於隔離檢查」→ 無金鑰時被隔離序列顯示 MISSING_FRED_API_KEY（紅 not_configured）。"""
    from services.v2_tables import market_view as MV
    monkeypatch.delenv("RESTRICTED_SOURCES_ISOLATION", raising=False)
    monkeypatch.setattr(MV, "is_isolated_fred", lambda _s: False)       # 等同拿掉隔離優先分支
    monkeypatch.setattr("infra.proxy.fetch_url", _no_net)
    view = MV.build_market_view(fetch_vix=lambda *a, **k: (None, "x"), fred_api_key=None)
    d = {x["domain"]: x for x in view["domains"]}["us10y"]
    assert MV.MISSING_FRED_API_KEY in str(d.get("reason", "")) + str(d)


# ── 隔離關閉（回滾開關）：缺金鑰仍是 not_configured（行為不變）──
def test_isolation_off_missing_key_still_not_configured(monkeypatch):
    from services.v2_tables import market_view as MV
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    view = MV.build_market_view(fetch_vix=lambda *a, **k: (None, "x"), fred_api_key=None)
    d = {x["domain"]: x for x in view["domains"]}["us10y"]
    assert MV.MISSING_FRED_API_KEY in str(d)
