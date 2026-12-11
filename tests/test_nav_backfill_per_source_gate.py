# -*- coding: utf-8 -*-
"""逐來源保存閘（取代 backfill_to_gs 的「MoneyDJ 隔離→整批 return」總閘）。
合成資料、全離線；不改登記簿、不關總隔離；目前無已核可保存來源 → 仍 HOLD（不得稱已恢復）。"""
from __future__ import annotations

import pandas as pd
import pytest

import services.moneydj_fetcher as MF
import services.nav_history_gs as GS
import services.nav_history_store as NS
from shared import restricted_sources as RS


@pytest.fixture(autouse=True)
def _clear_pool_cache():
    from repositories import pool_repository as _pool
    _pool._clear_pool_cache()
    yield
    _pool._clear_pool_cache()


FORBIDDEN_CALLS: list = []


@pytest.fixture(autouse=True)
def _reset_calls():
    FORBIDDEN_CALLS.clear()
    yield


def _boom(*a, **k):
    """不可保存的來源路徑不得被呼叫（不抓了再丟）；記錄而非 raise（呼叫端多有 broad except，raise 會被吞）。"""
    FORBIDDEN_CALLS.append(a)
    return {}


def _series(n=30, ccy="TWD"):
    idx = pd.date_range("2024-01-02", periods=n, freq="B")
    s = pd.Series([10.0 + i * 0.01 for i in range(n)], index=idx, dtype=float)
    s.attrs["currency"] = ccy
    return s


def _mocks(monkeypatch):
    written, cached = [], []
    monkeypatch.setattr(GS, "is_enabled", lambda: True)
    monkeypatch.setattr(GS, "load_points", lambda *a, **k: [])
    monkeypatch.setattr(GS, "append_points",
                        lambda pts, **kw: written.extend(pts) or {"written": len(pts), "skipped": 0})
    monkeypatch.setattr(NS, "_save_cache_series", lambda c, x: cached.append(c))
    monkeypatch.setattr(NS, "_load_cache_series", lambda c: pd.Series(dtype=float))
    return written, cached


def _only(allowed: str, why=RS.REASON):
    def fake(src):
        name = str(src or "").split("(", 1)[0].strip().lower()
        return (True, "") if name == allowed else (False, why)
    return fake


@pytest.mark.isolation_default
def test_default_registry_holds_whole_chain_without_any_fetch(monkeypatch):
    """現況：鏈上無任何已核可保存來源 → 全 HOLD、逐檔原因碼＋逐來源判定，且任何取數路徑都不被呼叫。"""
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    import repositories.fund.sources as SRC
    for n in ("_src_yahoo_finance_nav", "_src_morningstar_nav", "_src_cnyes_nav"):
        monkeypatch.setattr(SRC, n, _boom)
    written, cached = _mocks(monkeypatch)
    out = NS.backfill_to_gs(["AAA11", "BBB22"])
    assert not FORBIDDEN_CALLS
    assert out["n_ok"] == 0 and out["n_fail"] == 2 and out["gs_written"] == 0 and not written and not cached
    for r in out["results"]:
        assert r["reason_code"] in (RS.REASON, RS.SOURCE_RIGHTS_UNVERIFIED)
        assert set(r["source_verdicts"]) == {"moneydj", "yahoo", "morningstar", "cnyes"}
        assert r["fetched"] == 0 and r["error"]


def test_reason_prefers_isolation_over_unverified(monkeypatch):
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    _mocks(monkeypatch)
    monkeypatch.setattr(RS, "persist_gate",
                        lambda s: (False, RS.REASON) if str(s).startswith("moneydj") else (False, RS.SOURCE_RIGHTS_UNVERIFIED))
    assert NS.backfill_to_gs(["AAA11"])["results"][0]["reason_code"] == RS.REASON
    monkeypatch.setattr(RS, "persist_gate", lambda s: (False, RS.SOURCE_RIGHTS_UNVERIFIED))
    r = NS.backfill_to_gs(["AAA11"])["results"][0]
    assert r["reason_code"] == RS.SOURCE_RIGHTS_UNVERIFIED and r["error"].startswith(RS.SOURCE_RIGHTS_UNVERIFIED)


def test_independent_allowed_source_is_not_blocked_by_moneydj_isolation(monkeypatch):
    """核心：MoneyDJ 引擎被隔離，但另一個來源經登記簿判可保存 → 不被總閘連坐；只走該來源、不呼叫其餘路徑。"""
    import repositories.fund.sources as SRC
    import repositories.pool_repository as PR
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    monkeypatch.setattr(SRC, "_src_yahoo_finance_nav", _boom)
    monkeypatch.setattr(SRC, "_src_morningstar_nav", _boom)
    monkeypatch.setattr(SRC, "_src_cnyes_nav", lambda code: _series())
    monkeypatch.setattr(PR, "resolve_isin", lambda code: "XX0000000000")
    monkeypatch.setattr(NS, "_expected_currency", lambda code, fd: "TWD")
    monkeypatch.setattr(RS, "persist_gate", _only("cnyes"))
    written, cached = _mocks(monkeypatch)
    out = NS.backfill_to_gs(["AAA11"])
    r = out["results"][0]
    assert not FORBIDDEN_CALLS
    assert r["error"] is None and r["source"] == "cnyes(ISIN)" and r["fetched"] == 30
    assert out["n_ok"] == 1 and out["gs_written"] == 30 and len(written) == 30 and cached == ["AAA11"]


def test_allowed_source_still_refused_at_save_if_series_label_is_not_allowed(monkeypatch):
    """逐來源判定也在保存點再驗一次：候選採用後的來源標籤若不被允許 → 不寫（兩道閘互相獨立）。"""
    import repositories.fund.sources as SRC
    import repositories.pool_repository as PR
    monkeypatch.setattr(MF, "auto_fetch_moneydj", lambda code, **kw: {})
    monkeypatch.setattr(SRC, "_src_cnyes_nav", lambda code: _series())
    monkeypatch.setattr(SRC, "_src_morningstar_nav", lambda code: pd.Series(dtype=float))
    monkeypatch.setattr(SRC, "_src_yahoo_finance_nav", lambda code: pd.Series(dtype=float))
    monkeypatch.setattr(PR, "resolve_isin", lambda code: "XX0000000000")
    monkeypatch.setattr(NS, "_expected_currency", lambda code, fd: "TWD")
    calls = []

    def gate(src):
        calls.append(src)
        name = str(src or "").split("(", 1)[0].strip().lower()
        if name in ("moneydj", "cnyes") and len(calls) <= 4:   # 入口預檢放行，保存點（後續呼叫）拒絕
            return True, ""
        return False, RS.SOURCE_RIGHTS_UNVERIFIED
    monkeypatch.setattr(RS, "persist_gate", gate)
    written, cached = _mocks(monkeypatch)
    out = NS.backfill_to_gs(["AAA11"])
    r = out["results"][0]
    assert r["reason_code"] == RS.SOURCE_RIGHTS_UNVERIFIED and not written and not cached


def test_rollback_switch_runs_everything_like_before(monkeypatch):
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    called = []
    monkeypatch.setattr(MF, "auto_fetch_moneydj", lambda code, **kw: called.append(code) or {"series": _series(), "fund_name": "X"})
    _mocks(monkeypatch)
    out = NS.backfill_to_gs(["AAA11"])
    assert called == ["AAA11"] and out["n_ok"] == 1


# ── O1：部分放行時摘要逐來源列「略過＋原因碼」（無代號）──────────────────────────────────
def _partial_result(monkeypatch):
    import repositories.fund.sources as SRC
    import repositories.pool_repository as PR
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    monkeypatch.setattr(SRC, "_src_yahoo_finance_nav", _boom)
    monkeypatch.setattr(SRC, "_src_morningstar_nav", _boom)
    monkeypatch.setattr(SRC, "_src_cnyes_nav", lambda code: _series())
    monkeypatch.setattr(PR, "resolve_isin", lambda code: "XX0000000000")
    monkeypatch.setattr(NS, "_expected_currency", lambda code, fd: "TWD")
    monkeypatch.setattr(RS, "persist_gate", _only("cnyes"))
    _mocks(monkeypatch)
    return NS.backfill_to_gs(["AAA11"])


def test_partial_allow_lists_skipped_sources_with_codes(monkeypatch):
    out = _partial_result(monkeypatch)
    assert {(d["source"], d["reason_code"]) for d in out["sources_skipped"]} == {
        ("moneydj", RS.REASON), ("yahoo", RS.REASON), ("morningstar", RS.REASON)}


def test_summary_and_log_show_skipped_sources_without_codes(monkeypatch, tmp_path, capsys):
    import scripts.weekly_nav_backfill as W
    out = _partial_result(monkeypatch)
    summ = tmp_path / "s.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summ))
    W._step_summary(out, [], [])
    text = summ.read_text(encoding="utf-8")
    assert "略過的來源" in text and "| yahoo | restricted_source_isolated |" in text
    assert "AAA11" not in text


def test_skipped_sources_drops_unknown_labels_and_codes():
    import scripts.weekly_nav_backfill as W
    res = {"sources_skipped": [{"source": "yahoo", "reason_code": RS.REASON},
                               {"source": "機密名稱", "reason_code": RS.REASON},
                               {"source": "yahoo", "reason_code": "自由文字 AAA11"}, "x"]}
    assert W._skipped_sources(res) == [("yahoo", RS.REASON)]


# ── O1：整批 HOLD 早退路徑的 sources_skipped 須被鎖定（逐來源＋原因碼、無代號）──────────────
@pytest.mark.isolation_default
def test_full_hold_early_return_lists_all_sources_with_codes_and_no_codes_of_funds(monkeypatch):
    import scripts.weekly_nav_backfill as W
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    _mocks(monkeypatch)
    out = NS.backfill_to_gs(["AAA11", "BBB22"])
    sk = out["sources_skipped"]
    assert [d["source"] for d in sk] == ["moneydj", "yahoo", "morningstar", "cnyes"]
    assert all(d["reason_code"] in (RS.REASON, RS.SOURCE_RIGHTS_UNVERIFIED) for d in sk)
    blob = repr(sk)
    assert "AAA11" not in blob and "BBB22" not in blob          # 無代號
    assert len(W._skipped_sources(out)) == 4                    # 週回填端也全數接得到


def test_full_hold_sources_skipped_follows_per_source_verdicts(monkeypatch):
    monkeypatch.setattr(MF, "auto_fetch_moneydj", _boom)
    _mocks(monkeypatch)
    monkeypatch.setattr(RS, "persist_gate",
                        lambda s: (False, RS.REASON) if str(s).startswith("moneydj") else (False, RS.SOURCE_RIGHTS_UNVERIFIED))
    sk = {d["source"]: d["reason_code"] for d in NS.backfill_to_gs(["AAA11"])["sources_skipped"]}
    assert sk == {"moneydj": RS.REASON, "yahoo": RS.SOURCE_RIGHTS_UNVERIFIED,
                  "morningstar": RS.SOURCE_RIGHTS_UNVERIFIED, "cnyes": RS.SOURCE_RIGHTS_UNVERIFIED}
