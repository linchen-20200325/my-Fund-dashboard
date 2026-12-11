"""受限來源隔離 × 市場頁（AI2 QA 彙整 #1516）：

① 隔離序列＝「未取得」→ 灰 missing＋原因碼 `restricted_source_isolated`（不與真故障的紅 failed 混同；文案沿用既有 reason 對應）。
② 守衛：T10Y2Y／FEDFUNDS 兩條登記逐項斷言（刪任一條轉紅）；枚舉：市場頁實際用到的每個 FRED series／Yahoo 符號皆被隔離。
tos_restricted 僅表示登記為受限，不是法律違約認定，亦非已取得權利。
"""
from __future__ import annotations

import pytest

from shared import restricted_sources as RS

pytestmark = pytest.mark.isolation_default


# ── ① 狀態：隔離＝灰 missing＋原因碼；真故障仍紅 ─────────────────────────────
def test_adapter_reason_constant_locked_to_source_of_truth():
    from ui_v3.adapters import market_page as MP
    assert MP.REASON_RESTRICTED_ISOLATED == RS.REASON


def _iso_domain(key="us10y"):
    from services.v2_tables import market_view as MV
    return MV.fred_yield_domain_from_l1(key, None, RS.isolation_message("FRED:DGS10"), source_label="FRED")


def test_isolated_domain_is_missing_with_reason_code_not_failed():
    from ui_v3.adapters.market_page import domain_state
    from ui_v3.viewmodels.common import STATUS_MISSING
    assert domain_state(_iso_domain()) == (STATUS_MISSING, RS.REASON)


def test_real_failure_domain_stays_failed_red():
    from services.v2_tables import market_view as MV
    from ui_v3.adapters.market_page import domain_state
    from ui_v3.viewmodels.common import STATUS_FAILED
    d = MV.fred_yield_domain_from_l1("us10y", None, "HTTP 500", source_label="FRED")
    status, reason = domain_state(d)
    assert status == STATUS_FAILED and reason != RS.REASON


def test_isolated_indicator_error_is_missing_and_real_error_stays_failed():
    from ui_v3.adapters.market_page import _indicator_series
    from ui_v3.viewmodels.common import STATUS_FAILED, STATUS_MISSING
    iso = _indicator_series({"rows": [], "errors": {"term_spread_pct": RS.isolation_message("FRED:T10Y2Y")}}, "term_spread_pct")
    assert iso["status"] == STATUS_MISSING and iso["reason"] == RS.REASON and iso["points"] == []
    bad = _indicator_series({"rows": [], "errors": {"term_spread_pct": "HTTP 500"}}, "term_spread_pct")
    assert bad["status"] == STATUS_FAILED


def test_isolated_reason_uses_dedicated_isolation_wording_not_missing_nor_unknown():
    """BL-0614 來源隔離標示（O1 實測、客戶 2026-12-11 核准方向）：隔離不再借用 missing 字樣，改用專屬候選字樣 `reason_source_isolated`
    （Copy 待核）；仍不得落入 unknown。舊鎖「隔離＝missing 字樣」釘的是被取代的設計，已改。"""
    from ui_v3.pages import mkt
    from ui_v3.pages.mkt import reason_span
    iso = reason_span(RS.REASON)
    assert mkt._REASON_WORDING[RS.REASON] == "reason_source_isolated"
    assert "來源已隔離，暫停取數" in iso and "data-pending-wording" not in iso     # GPT 已核准字樣（純文字）
    assert iso != reason_span("missing") and iso != reason_span("not-a-code") and iso != reason_span("fetch_failed")


def test_isolation_wording_negative_controls():
    """負控：真缺料／取數失敗／未知碼都不得冒充隔離字樣。"""
    from ui_v3.pages.mkt import reason_span
    iso = reason_span(RS.REASON)
    for code in ("missing", "fetch_failed", "not_configured", "no_observation", "not-a-code"):
        assert reason_span(code) != iso, code


# ── ② 守衛：逐項登記斷言＋枚舉 ──────────────────────────────────────────────
@pytest.mark.parametrize("sid", ["T10Y2Y", "FEDFUNDS"])
def test_each_market_fred_series_is_individually_registered_tos_restricted(sid):
    """刪任一條登記即轉紅（不被主機層隔離遮蔽）：登記簿須有該條，且計入逐序列隔離集合與匯出單位判定。"""
    entries = {e["unit"]: e for e in RS.load_registry()["entries"]}
    assert entries[f"fred_macro:{sid}"]["class"] == "tos_restricted"
    assert sid in RS.restricted_fred_series()
    assert RS.is_isolated_unit(f"fred_macro:{sid}")


def _count_calls(monkeypatch):
    import repositories.macro.fred as F
    import repositories.macro.fred_vintage as FV
    import repositories.macro.yf as Y
    calls: list = []
    for mod in (F, FV, Y):
        monkeypatch.setattr(mod, "fetch_url", lambda *a, **k: calls.append(a) or None)
        for fn in ("fetch_fred", "fetch_fred_vintages", "fetch_yf_close"):
            getattr(mod, fn, None) and hasattr(getattr(mod, fn), "cache_clear") and getattr(mod, fn).cache_clear()
    return calls


def _run_market_builders():
    from services.v2_tables import market_indicator, market_view
    market_indicator.build_market_indicator_table(fred_api_key="K")
    market_view.build_market_view(fred_api_key="K")


def test_enumeration_market_page_fetches_nothing_from_fred_or_yahoo(monkeypatch):
    """市場頁實際用到的每個 FRED series 與 Yahoo 符號皆被隔離（逐項登記或主機層）：新增未隔離者 → 出門 → 轉紅。"""
    calls = _count_calls(monkeypatch)
    _run_market_builders()
    assert calls == [], f"市場頁有未隔離的取數：{calls[:3]}"


def test_enumeration_mutant_switch_off_does_fetch(monkeypatch):
    """變異體：隔離關閉即出門——證明上一測確實能偵測到未隔離的取數（非空轉）。"""
    monkeypatch.setenv(RS.ENV_SWITCH, "off")
    calls = _count_calls(monkeypatch)
    _run_market_builders()
    assert calls
