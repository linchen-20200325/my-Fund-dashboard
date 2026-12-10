"""headless 週報 cron 編排(scripts/weekly_switch_notify,v19.432)。

守:row 組裝欄位對映(σ/類別/型態/nav_series)+ 類別 fallback、表現差 dict str 鍵、
main 退出碼(缺 secret→2 / 無持倉→2 / 全抓失敗→1 / 無建議→0 不推 / 有建議→推)。
重依賴全 monkeypatch,不觸網。
"""
from __future__ import annotations

import pytest
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fund_fetcher  # noqa: F401,E402  (prime 既有 latent 互 import)
from scripts import weekly_switch_notify as M  # noqa: E402


class _PE:
    def __init__(self, code, category="", type_override=""):
        self.code = code
        self.category = category
        self.type_override = type_override


# ── _assemble_rows ────────────────────────────────
def test_assemble_rows_maps_fields(monkeypatch):
    import services.fx_regime_service as FXR
    import services.health.dividend as D
    import services.health.report as R
    import services.fund_grp_health.unified as U   # 2026-10-13 起週報直接用 L2(不再經 UI)
    monkeypatch.setattr(U, "build_merged_extra_columns",
                        lambda funds, phase, score: ([], {"AAA": {"σ rank": "-1.50σ",
                                                                   "距 HWM %": "-18%", "操盤評分": 72}}))
    # 2026-08-14 Layer 3-C:health row 多了 `fx_cv_by_ccy` kwarg(健康度第 5 維)。
    # stub 必須吃 **kw,否則 TypeError 會被 production 的 except 吞成 `_h = {}`,
    # 測試會紅在「基金類別對不上」而不是真正的原因。
    monkeypatch.setattr(R, "build_health_analysis_row",
                        lambda fd, code, **kw: {"基金類別": "股票", "4D Grade": "B"})
    monkeypatch.setattr(D, "check_eating_principal_1y_mk", lambda fd: {"status": "🟢 健康"})
    monkeypatch.setattr(FXR, "fx_regime_by_ccy", lambda *a, **kw: {})   # 不觸網

    funds = [{"code": "AAA", "name": "基金A", "series": pd.Series([1.0, 2.0]), "moneydj_raw": {}}]
    r = M._assemble_rows(funds, {"AAA": _PE("AAA", type_override="震盪")})[0]
    assert r["σ rank"] == "-1.50σ" and r["操盤評分"] == 72
    assert r["基金類別"] == "股票" and r["4D Grade"] == "B" and r["吃本金燈號"] == "🟢 健康"
    assert r["type_override"] == "震盪" and r["nav_series"] is not None


def test_assemble_rows_category_falls_back_to_pool(monkeypatch):
    import services.fx_regime_service as FXR
    import services.health.dividend as D
    import services.health.report as R
    import services.fund_grp_health.unified as U   # 2026-10-13 起週報直接用 L2(不再經 UI)
    monkeypatch.setattr(U, "build_merged_extra_columns", lambda funds, phase, score: ([], {}))
    monkeypatch.setattr(R, "build_health_analysis_row", lambda fd, code, **kw: {})  # 無類別
    monkeypatch.setattr(D, "check_eating_principal_1y_mk", lambda fd: {})
    monkeypatch.setattr(FXR, "fx_regime_by_ccy", lambda *a, **kw: {})   # 不觸網

    funds = [{"code": "BBB", "name": "b", "series": None, "moneydj_raw": {}}]
    r = M._assemble_rows(funds, {"BBB": _PE("BBB", category="平衡型")})[0]
    assert r["基金類別"] == "平衡型"                       # health 無 → 退 pool 類別


# ── _underperf_by_code ────────────────────────────────
def test_underperf_by_code_keys_str_and_flags(monkeypatch):
    import services.fund_total_return as T
    import services.health.dividend as D
    import services.fund_grp_health.capture as C   # 2026-10-13 起週報直接用 L2(不再經 UI)
    monkeypatch.setattr(C, "capture_by_code",
                        lambda funds: {"AAA": {"vs 大盤%": -8.0, "vs 大盤期間": "近1年"}})
    monkeypatch.setattr(T, "compute_1y_total_return", lambda f: (5.0, ""))   # 不虧(紅燈另判)
    monkeypatch.setattr(D, "check_eating_principal_1y_mk", lambda f: {"status": "🟢 健康"})

    funds = [{"code": "AAA", "currency": "USD", "metrics": {"sharpe": 1.0}, "risk_metrics": {}}]
    out = M._underperf_by_code(funds)
    assert "AAA" in out and out["AAA"]["is_underperforming"] is True   # 跑輸 -8 < -5
    assert out["AAA"]["benchmark_used"] == "SPX"


def test_underperf_by_code_severe_eat_triggers_redlight(monkeypatch):
    """嚴重吃本金(含息報酬<0)→ 紅燈,即使 Sharpe≥0、沒跑輸大盤(舊碼 eat='' 會漏)。"""
    import services.fund_total_return as T
    import services.health.dividend as D
    import services.fund_grp_health.capture as C   # 2026-10-13 起週報直接用 L2(不再經 UI)
    monkeypatch.setattr(C, "capture_by_code",
                        lambda funds: {"AAA": {"vs 大盤%": 3.0, "vs 大盤期間": "近1年"}})  # 沒跑輸
    monkeypatch.setattr(T, "compute_1y_total_return", lambda f: (-3.0, ""))   # 含息為負(嚴重前提)
    monkeypatch.setattr(D, "check_eating_principal_1y_mk",
                        lambda f: {"status": "🔴 嚴重吃本金(報酬為負)"})
    funds = [{"code": "AAA", "currency": "USD", "metrics": {"sharpe": 0.5}, "risk_metrics": {}}]  # Sharpe≥0
    out = M._underperf_by_code(funds)
    assert out["AAA"]["is_underperforming"] is True and out["AAA"]["redlight"] is True
    assert "🔴 嚴重吃本金" in out["AAA"]["reasons"]


def test_underperf_by_code_plain_eating_positive_return_triggers(monkeypatch):
    """高配息掩蓋的吃本金:含息報酬>0 但<配息率(plain 🔴 吃本金,無「嚴重」)→ 仍須紅燈(稽核 HIGH)。

    這正是「高配息掩蓋本金侵蝕」最陰險的一種 —— switch_signal 不認,靠 eat_is_red 補上。
    """
    import services.fund_total_return as T
    import services.health.dividend as D
    import services.fund_grp_health.capture as C   # 2026-10-13 起週報直接用 L2(不再經 UI)
    monkeypatch.setattr(C, "capture_by_code",
                        lambda funds: {"AAA": {"vs 大盤%": 3.0, "vs 大盤期間": "近1年"}})  # 沒跑輸
    monkeypatch.setattr(T, "compute_1y_total_return", lambda f: (5.0, ""))    # 含息為正(+5%)
    monkeypatch.setattr(D, "check_eating_principal_1y_mk",
                        lambda f: {"status": "🔴 吃本金"})                      # 無「嚴重」,配息>報酬
    funds = [{"code": "AAA", "currency": "USD", "metrics": {"sharpe": 1.0}, "risk_metrics": {}}]
    out = M._underperf_by_code(funds)
    assert out["AAA"]["is_underperforming"] is True and out["AAA"]["redlight"] is True
    assert "🔴 吃本金(配息侵蝕本金)" in out["AAA"]["reasons"]


# ── _read_watchlist(觀察標的)────────────────────────────────
def test_read_watchlist_env_unset_returns_empty(monkeypatch):
    monkeypatch.delenv("WATCH_CSV_URL", raising=False)
    assert M._read_watchlist() == []


def test_read_watchlist_parses_csv(monkeypatch):
    monkeypatch.setenv("WATCH_CSV_URL", "http://example/csv")
    import scripts.watchlist_push as WP
    monkeypatch.setattr(WP, "fetch_csv", lambda url, **k: "代號\nACCP138\nTLZF9\n")
    assert M._read_watchlist() == ["ACCP138", "TLZF9"]


def test_read_watchlist_fetch_fail_is_non_fatal(monkeypatch):
    monkeypatch.setenv("WATCH_CSV_URL", "http://example/csv")
    import scripts.watchlist_push as WP
    def _boom(url, **k):
        raise RuntimeError("network")
    monkeypatch.setattr(WP, "fetch_csv", _boom)
    assert M._read_watchlist() == []                       # 失敗 → [](不擋主流程)


# ── main() 退出碼 + 推播 ────────────────────────────────
def _rich(code):
    return {"code": code, "name": code, "series": pd.Series([1.0, 2.0]),
            "currency": "USD", "metrics": {}, "risk_metrics": {}, "moneydj_raw": {}}


def _patch_main_common(monkeypatch, *, held, rich):
    import repositories.pool_repository as P
    monkeypatch.setattr(M, "_load_client_and_sheet", lambda: ("client", "sid"))
    monkeypatch.setattr(P, "list_pool", lambda: [])
    monkeypatch.setattr(M, "_read_holdings", lambda c, s: held)
    monkeypatch.setattr(M, "_read_watchlist", lambda: [])          # hermetic:預設無追蹤清單
    monkeypatch.setattr(M, "_fetch_rich", lambda codes, **kw: rich)
    monkeypatch.setattr(M, "_assemble_rows", lambda funds, pbc: [{"code": f["code"]} for f in funds])
    monkeypatch.setattr(M, "_underperf_by_code", lambda funds: {})
    monkeypatch.setattr(M, "_fx_label", lambda: None)


def test_main_no_secrets_exit2(monkeypatch):
    monkeypatch.setattr(M, "_load_client_and_sheet", lambda: (None, None))
    assert M.main([]) == 2


def test_main_no_holdings_exit2(monkeypatch):
    _patch_main_common(monkeypatch, held=[], rich={})
    assert M.main([]) == 2


def test_main_all_fetch_fail_exit1(monkeypatch):
    _patch_main_common(monkeypatch, held=["AAA"], rich={})
    assert M.main([]) == 1


def test_main_no_actionable_returns0_and_no_push(monkeypatch):
    _patch_main_common(monkeypatch, held=["AAA"], rich={"AAA": _rich("AAA")})
    import services.switch_advisor as SA
    import services.switch_notify as SN
    import infra.line_push as LP
    monkeypatch.setattr(SA, "advise_switches", lambda *a, **k: {"advices": [], "summary": {}, "caveat": ""})
    monkeypatch.setattr(SN, "build_notification",
                        lambda res, **k: {"should_notify": False, "message": "無", "n_actionable": 0})
    _sent = []
    monkeypatch.setattr(LP, "push_text", lambda *a, **k: _sent.append(1) or {"sent": True, "reason": "ok"})
    assert M.main([]) == 0
    assert _sent == []                                    # 無建議 → 不推


def test_main_watchlist_union_and_source_labels(monkeypatch):
    """觀察集合 = 持倉 ∪ 追蹤清單(去重);source 標籤(持倉優先)傳進 build_notification。"""
    _patch_main_common(monkeypatch, held=["H1"], rich={"H1": _rich("H1"), "W1": _rich("W1")})
    monkeypatch.setattr(M, "_read_watchlist", lambda: ["W1", "H1"])   # W1 新、H1 與持倉重複
    import infra.line_push as LP
    import services.switch_advisor as SA
    import services.switch_notify as SN
    _captured = {}
    monkeypatch.setattr(SA, "advise_switches", lambda *a, **k: {"advices": [], "summary": {}, "caveat": ""})

    def _bn(res, **k):
        _captured.update(k)
        return {"should_notify": False, "message": "x", "n_actionable": 0}
    monkeypatch.setattr(SN, "build_notification", _bn)
    monkeypatch.setattr(LP, "push_text", lambda *a, **k: {"sent": True, "reason": "ok"})
    assert M.main([]) == 0
    assert _captured.get("source_by_code") == {"H1": "持倉", "W1": "觀察"}   # 去重 + 持倉優先


def test_main_watchlist_only_no_holdings(monkeypatch):
    """帳本空但追蹤清單有 → 仍跑(不再因無持倉就 exit 2)。"""
    _patch_main_common(monkeypatch, held=[], rich={"W1": _rich("W1")})
    monkeypatch.setattr(M, "_read_watchlist", lambda: ["W1"])
    import infra.line_push as LP
    import services.switch_advisor as SA
    import services.switch_notify as SN
    monkeypatch.setattr(SA, "advise_switches", lambda *a, **k: {"advices": [], "summary": {}, "caveat": ""})
    monkeypatch.setattr(SN, "build_notification",
                        lambda res, **k: {"should_notify": False, "message": "x", "n_actionable": 0})
    monkeypatch.setattr(LP, "push_text", lambda *a, **k: {"sent": True, "reason": "ok"})
    assert M.main([]) == 0                                  # 只有觀察標的也能跑


def test_main_exit1_when_should_notify_but_not_sent(monkeypatch):
    """稽核 FINDING 1:正式跑(非 dry-run)有建議卻沒送出(缺憑證)→ exit 1(不得誤判成功)。"""
    _patch_main_common(monkeypatch, held=["AAA"], rich={"AAA": _rich("AAA")})
    import infra.line_push as LP
    import services.switch_advisor as SA
    import services.switch_notify as SN
    monkeypatch.setattr(SA, "advise_switches", lambda *a, **k: {"advices": [], "summary": {}, "caveat": ""})
    monkeypatch.setattr(SN, "build_notification",
                        lambda res, **k: {"should_notify": True, "message": "有", "n_actionable": 1})
    monkeypatch.setattr(LP, "push_text",
                        lambda msg, **k: {"sent": False, "reason": "缺 LINE_CHANNEL_TOKEN"})
    assert M.main([]) == 1                                  # 非 dry-run + 有建議 + 未送 → 失敗


def test_main_pool_code_case_normalized(monkeypatch):
    """稽核 FINDING 5:選股池小寫代碼與帳本大寫代碼須合一(不重複抓、對得到 type_override)。"""
    import repositories.pool_repository as P
    monkeypatch.setattr(M, "_load_client_and_sheet", lambda: ("c", "s"))
    monkeypatch.setattr(P, "list_pool", lambda: [_PE("b1234", type_override="震盪")])   # 小寫
    monkeypatch.setattr(M, "_read_holdings", lambda c, s: ["B1234"])                    # 大寫
    _got: dict = {}

    def _fr(codes, **kw):
        _got["codes"] = codes
        _got["name_by_code"] = kw.get("name_by_code")
        return {}
    monkeypatch.setattr(M, "_fetch_rich", _fr)
    M.main([])
    assert _got["codes"] == ["B1234"]                      # 合一,不出現 ['B1234','b1234']


def test_main_actionable_dry_run_pushes(monkeypatch):
    _patch_main_common(monkeypatch, held=["AAA"], rich={"AAA": _rich("AAA")})
    import services.switch_advisor as SA
    import services.switch_notify as SN
    import infra.line_push as LP
    monkeypatch.setattr(SA, "advise_switches", lambda *a, **k: {"advices": [], "summary": {}, "caveat": ""})
    monkeypatch.setattr(SN, "build_notification",
                        lambda res, **k: {"should_notify": True, "message": "有建議", "n_actionable": 1})
    _calls = []
    monkeypatch.setattr(LP, "push_text",
                        lambda msg, **k: _calls.append((msg, k)) or {"sent": False, "reason": "dry-run"})
    assert M.main(["--dry-run"]) == 0
    assert _calls and _calls[0][0] == "有建議" and _calls[0][1].get("dry_run") is True


# ── --with-macro：零有效指標不得傳 0.0（缺≠0）──────────────
def _patch_macro(monkeypatch, ind):
    import infra.config as C
    import services.macro.us_indicators as UI
    monkeypatch.setattr(C, "get_secret", lambda k, *a, **kw: "k")
    monkeypatch.setattr(UI, "fetch_all_indicators", lambda key: ind)


def test_macro_composite_zero_scored_is_none_not_0_0(monkeypatch):
    _patch_macro(monkeypatch, {"VIX": {"value": 15.0, "weight": 1.0}, "_meta": {}})   # 有值無 score
    assert M._macro_composite() is None


def test_macro_composite_zero_scored_flows_to_advisor_as_not_obtained(monkeypatch):
    from services.switch_advisor import advise_holding
    _patch_macro(monkeypatch, {})
    m = M._macro_composite()
    import numpy as np
    held = {"code": "G", "type_override": "成長", "σ rank": "-0.20σ",
            "nav_series": pd.Series(np.linspace(200, 100, 150),
                                    index=pd.date_range("2022-01-03", periods=150, freq="B"))}
    r = advise_holding(held, [], macro_composite=m)
    assert m is None and "總經分數未取得" in r["reason"] and "未看衰" not in r["reason"]


def test_macro_composite_real_scores_still_numeric(monkeypatch):
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as W
    _patch_macro(monkeypatch, {k: {"score": 1, "weight": 1.0} for k in W})
    assert isinstance(M._macro_composite(), float)


def _one_scored(extra: dict) -> dict:
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as W
    d = {k: {"score": 1, "weight": 1.0} for k in W}
    d.update(extra)
    return d


def test_macro_composite_inf_weight_with_zero_score_returns_none(monkeypatch):
    """score=0 × weight=inf → 0*inf=NaN；覆蓋判定仍算有效，總分卻非有限 → 必須 None（否則 advisor 走「總經未看衰」）。"""
    _patch_macro(monkeypatch, _one_scored({"VIX": {"score": 0, "weight": float("inf")}}))
    assert M._macro_composite() is None


@pytest.mark.parametrize("bad", [True, False, "1.5", None, float("nan"), float("inf")])
def test_macro_composite_non_numeric_score_returns_none(monkeypatch, bad):
    """總分型別防呆：bool（True 會被 float() 變 1.0＝偽造分數）／字串／None／非有限值 → 一律 None。
    拿掉 `not isinstance(_v, bool)` 時 True 會回 1.0 → 此測試轉紅。"""
    import services.macro.composite_score as CS
    _patch_macro(monkeypatch, _one_scored({}))
    monkeypatch.setattr(CS, "calculate_composite_score", lambda ind: {"score": bad})
    assert M._macro_composite() is None


def test_macro_composite_overflow_returns_none(monkeypatch):
    _patch_macro(monkeypatch, _one_scored({"VIX": {"score": 1e308, "weight": 1e308}}))   # 乘積溢位 → inf
    assert M._macro_composite() is None
