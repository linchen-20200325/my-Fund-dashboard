"""tests/test_mcp_server_smoke.py — MCP server PoC 冒煙測試。

覆蓋 §6「3 個最容易出錯的輸入」+ fail-loud 邊界 + JSON 可序列化:
1. 缺 FRED_API_KEY          → build_macro_snapshot raise(不回半空假分數,§1)
2. 全來源失敗(指標回 {})  → build_macro_snapshot raise(§1)
3. NaN / inf / Timestamp / numpy 型別 → to_json_safe 轉成 JSON-safe(不炸、NaN→None)

外加:error_envelope 把 raise 攔成 {"ok": False, ...}(fail-loud → 結構化);
happy path monkeypatch L2 → 回傳鍵齊全且 json.dumps 過關。

不打網路:全部 monkeypatch L2 函式。fastmcp 未安裝也能跑(只測 _serialize + tools_macro)。
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest

from mcp_server import tools_macro
from mcp_server._serialize import error_envelope, to_json_safe
from mcp_server.tools_macro import MacroSnapshotError, build_macro_snapshot


# ───────────────────────── to_json_safe ─────────────────────────
def test_to_json_safe_nan_inf_become_none():
    """§1:NaN / ±inf 一律 None,不可偽造成 0。"""
    assert to_json_safe(float("nan")) is None
    assert to_json_safe(float("inf")) is None
    assert to_json_safe(float("-inf")) is None
    assert to_json_safe(np.nan) is None


def test_to_json_safe_numpy_and_time_types():
    assert to_json_safe(np.int64(7)) == 7 and isinstance(to_json_safe(np.int64(7)), int)
    assert to_json_safe(np.float64(1.5)) == 1.5
    assert to_json_safe(np.bool_(True)) is True
    ts = pd.Timestamp("2026-07-25")
    assert to_json_safe(ts) == ts.isoformat()
    assert to_json_safe(dt.date(2026, 7, 25)) == "2026-07-25"


def test_to_json_safe_containers_and_nesting():
    out = to_json_safe({"a": {1, 2}, "b": [np.int64(3), float("nan")], "c": ("x", None)})
    assert sorted(out["a"]) == [1, 2]          # set → list
    assert out["b"] == [3, None]               # NaN → None,numpy → int
    assert out["c"] == ["x", None]             # tuple → list
    # 整體必須 json 可序列化
    json.dumps(out)


def test_to_json_safe_series_and_dataframe():
    s = pd.Series({"x": np.float64(1.0), "y": float("nan")})
    assert to_json_safe(s) == {"x": 1.0, "y": None}
    df = pd.DataFrame({"v": [1, 2]}, index=["a", "b"])
    recs = to_json_safe(df)
    assert recs == [{"_index": "a", "v": 1}, {"_index": "b", "v": 2}]
    json.dumps(recs)


# ───────────────────────── error_envelope ───────────────────────
def test_error_envelope_success():
    env = error_envelope(lambda: {"n": np.int64(5), "bad": float("nan")})
    assert env["ok"] is True
    assert env["data"] == {"n": 5, "bad": None}
    json.dumps(env)


def test_error_envelope_catches_raise_as_structured():
    """fail-loud raise → {"ok": False, ...},不吞成假成功。"""
    def _boom():
        raise MacroSnapshotError("來源全掛")

    env = error_envelope(_boom)
    assert env["ok"] is False
    assert env["error_type"] == "MacroSnapshotError"
    assert "來源全掛" in env["error"]
    json.dumps(env)


def test_error_envelope_redirects_fn_stdout_to_stderr(capsys):
    """stdio 安全:fn 內的 print() 不可落到 stdout(會毀 MCP JSON-RPC protocol),須改走 stderr。"""
    def _noisy():
        print("[macro_core/PMI] 模擬 fetcher 診斷")  # L1 fetcher 常見的 stdout print
        return {"score": 1}

    env = error_envelope(_noisy)
    captured = capsys.readouterr()
    assert "模擬 fetcher 診斷" not in captured.out   # stdout 乾淨 → protocol 安全
    assert "模擬 fetcher 診斷" in captured.err        # 診斷落到 stderr
    assert env == {"ok": True, "data": {"score": 1}}


# ─────────────────── build_macro_snapshot fail-loud ─────────────
def test_missing_fred_key_raises(monkeypatch):
    """輸入#1:缺 key → raise(§1 不回半空假分數)。"""
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    with pytest.raises(MacroSnapshotError, match="FRED_API_KEY"):
        build_macro_snapshot(fred_api_key="")


def test_all_sources_down_raises(monkeypatch):
    """輸入#2:全來源失敗(指標回 {})→ raise(§1)。"""
    monkeypatch.setattr(tools_macro, "fetch_all_indicators", lambda key: {})
    with pytest.raises(MacroSnapshotError, match="所有總經來源失敗"):
        build_macro_snapshot(fred_api_key="testkey")


# ─────────────────── build_macro_snapshot happy path ────────────
def _patch_l2(monkeypatch):
    """monkeypatch 全部 L2 依賴,回傳含 NaN / Timestamp / numpy 的結構(輸入#3)。"""
    def _fetch(key):
        # PR-4d：覆蓋門檻起作用，快樂路徑需足量有效 score（全 28 key）才不被判「⬜ 無法判定」
        from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as _W
        d = {k: {"value": 1.0, "score": 1, "weight": 1} for k in _W}
        d["VIX"] = {"value": np.float64(15.0), "score": 1, "weight": 1,
                    "source": "yahoo", "fetched_at": "2026-07-25T00:00:00"}
        return d

    def _score(ind, *, provenance_out=None):
        if provenance_out is not None:
            provenance_out.update(sources=["yahoo", "fred"],
                                  fetched_at_latest="2026-07-25T00:00:00",
                                  n_indicators=1)
        return 6.3

    monkeypatch.setattr(tools_macro, "fetch_all_indicators", _fetch)
    monkeypatch.setattr(tools_macro, "calculate_composite_score", _score)
    monkeypatch.setattr(tools_macro, "composite_verdict",
                        lambda t: ("🟢", "樂觀", "#00c853", "核心持有不動"))
    monkeypatch.setattr(tools_macro, "calc_macro_phase",
                        lambda ind: {"score": 6.5, "phase": "擴張", "phase_en": "Expansion",
                                     "rec_prob": np.float64(12.0), "alerts": ["⚠️ 測試警報"]})
    monkeypatch.setattr(tools_macro, "macro_action_light",
                        lambda ind, ps: {"light": "🟡", "action": "持有", "reasons": [], "override": False})
    # 故意塞 NaN + Timestamp 進 regime,驗證邊界序列化(輸入#3)
    monkeypatch.setattr(tools_macro, "identify_regime",
                        lambda ind: {"regime": "risk_on", "conf": float("nan"),
                                     "as_of": pd.Timestamp("2026-07-25")})
    monkeypatch.setattr(tools_macro, "reconcile_composite_score",
                        lambda ind: {"status": "agree", "vote_net_ratio": 0.5})


def test_snapshot_happy_path_keys(monkeypatch):
    _patch_l2(monkeypatch)
    snap = build_macro_snapshot(fred_api_key="testkey")
    assert snap["composite_score"] == 6.3
    assert snap["verdict"]["level"] == "樂觀"
    assert snap["phase"]["score_10"] == 6.5
    assert snap["phase"]["name"] == "擴張"
    assert snap["action_light"]["light"] == "🟡"
    assert snap["provenance"]["n_indicators"] == 1


def test_snapshot_through_envelope_is_json_safe(monkeypatch):
    """輸入#3:regime 內的 NaN/Timestamp 經 error_envelope→to_json_safe 後 json.dumps 過關。"""
    _patch_l2(monkeypatch)
    env = error_envelope(build_macro_snapshot, "testkey")
    assert env["ok"] is True
    data = env["data"]
    assert data["regime"]["conf"] is None                    # NaN → None
    assert data["regime"]["as_of"] == pd.Timestamp("2026-07-25").isoformat()
    json.dumps(env)                                           # 不可炸


# ─────────────── P1 PR-4d：零／稀疏資料不外洩假中性、假 5.0 ───────────────
def _real_l2(monkeypatch, ind):
    monkeypatch.setattr(tools_macro, "fetch_all_indicators", lambda key: ind)
    monkeypatch.setattr(tools_macro, "reconcile_composite_score", lambda i: {"status": "n/a"})


def test_snapshot_no_scored_indicator_is_undetermined_not_neutral(monkeypatch):
    _real_l2(monkeypatch, {"_meta": {"x": 1}})
    snap = build_macro_snapshot(fred_api_key="k")
    assert snap["verdict"]["level"] == "無法判定" and snap["verdict"]["icon"] == "⬜"
    assert snap["verdict"]["coverage"]["n"] == 0 and snap["verdict"]["coverage"]["undetermined"] is True
    assert snap["phase"]["score_10"] is None and snap["phase"]["name"] is None


def test_snapshot_zero_scored_returns_none_not_0_0(monkeypatch):
    monkeypatch.setattr(tools_macro, "fetch_all_indicators", lambda key: {"_meta": {"x": 1}})
    snap = build_macro_snapshot(fred_api_key="k")                          # reconcile 走真實實作
    assert snap["composite_score"] is None
    assert snap["reconciliation"]["weighted_total"] is None
    assert snap["reconciliation"]["status"] == "no_data"


def test_snapshot_rec_prob_is_independent_of_phase_score(monkeypatch):
    # 只有 YIELD_10Y3M 有值（無 score）→ phase None，但衰退機率由利差獨立算出，保留
    _real_l2(monkeypatch, {"YIELD_10Y3M": {"value": -1.0}})
    snap = build_macro_snapshot(fred_api_key="k")
    assert snap["phase"]["score_10"] is None
    assert snap["phase"]["rec_prob_pct"] is not None


def test_snapshot_full_coverage_keeps_numeric_composite_and_weighted_total(monkeypatch):
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as W
    _real_l2(monkeypatch, {k: {"score": 1, "weight": 1.0, "value": 1.0} for k in W})
    monkeypatch.undo()
    monkeypatch.setattr(tools_macro, "fetch_all_indicators",
                        lambda key: {k: {"score": 1, "weight": 1.0, "value": 1.0} for k in W})
    snap = build_macro_snapshot(fred_api_key="k")
    assert isinstance(snap["composite_score"], float)
    assert snap["reconciliation"]["weighted_total"] == snap["composite_score"]


def test_snapshot_keys_without_score_are_not_scored_as_zero(monkeypatch):
    _real_l2(monkeypatch, {"VIX": {"value": 15.0, "weight": 1.0}})            # 有值無 score
    snap = build_macro_snapshot(fred_api_key="k")
    assert snap["verdict"]["level"] == "無法判定" and snap["phase"]["score_10"] is None


def test_snapshot_real_scores_keep_normal_verdict_and_phase(monkeypatch):
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as W
    _real_l2(monkeypatch, {k: {"score": 1, "weight": 1.0, "value": 1.0} for k in W})
    snap = build_macro_snapshot(fred_api_key="k")
    assert snap["verdict"]["coverage"]["undetermined"] is False
    assert snap["verdict"]["level"] != "無法判定" and snap["phase"]["score_10"] is not None


# ───────────── G1 三點（#1552 值域變更 null 化的配套）：contract_version、envelope 遮罩、僅本機 stdio ─────────────
_SID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789SECRET"


def test_snapshot_carries_contract_version(monkeypatch):
    """值域變更（composite_score／weighted_total／phase.* 可為 null、verdict 新增「無法判定」）→ 契約版本號隨輸出公告；只增不減。"""
    _patch_l2(monkeypatch)
    snap = build_macro_snapshot(fred_api_key="testkey")
    assert snap["contract_version"] == tools_macro.MACRO_SNAPSHOT_CONTRACT_VERSION == 2
    assert type(snap["contract_version"]) is int


def test_error_envelope_masks_sheet_ids_in_error_text_and_stderr(capsys):
    """envelope 的 error 與 stderr log 沿用 BL-0600 同一遮罩（mask_key 同雜湊）：例外夾帶的試算表 ID／URL 不外洩給 MCP 消費端。"""
    from infra import source_backoff as sb

    def boom():
        raise RuntimeError(f"APIError: https://sheets.googleapis.com/v4/spreadsheets/{_SID}/values/a")
    env = error_envelope(boom)
    assert env["ok"] is False and env["error_type"] == "RuntimeError"
    assert _SID not in env["error"] and sb._sheet_digest(_SID) in env["error"]
    assert _SID not in capsys.readouterr().err


def test_error_envelope_plain_error_text_unchanged():
    def boom():
        raise ValueError("FRED_API_KEY 未設定")
    assert error_envelope(boom) == {"ok": False, "error": "FRED_API_KEY 未設定", "error_type": "ValueError"}


def test_mcp_package_documents_local_stdio_only():
    import mcp_server
    assert "只提供本機 stdio" in (mcp_server.__doc__ or "")
