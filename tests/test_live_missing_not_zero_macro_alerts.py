"""BL-0546 同根因（GPT #1296 c7587043604 第二節；資料欄位層）：calc_macro_phase 的警示缺輸入不得＝「未觸發」。不連網。

舊式 `.get("value", 中性預設)` 讓缺值與「檢查過、無警示」逐字不可分，value=None 時還直接 TypeError。
現：缺／非有限數 → 該項不評並記入 `alerts_unevaluated`；有值者的門檻判斷不變；MCP 輸出同步揭露。
"""
from __future__ import annotations

import pytest

from services.macro.us_indicators import calc_macro_phase

# 輸入鍵 → 其缺值時記入 alerts_unevaluated 的名稱（逐鍵斷言用；10Y3M 缺 → 衰退機率 REC_PROB 未評）
_MISSING_NAME = {"YIELD_10Y2Y": "YIELD_10Y2Y", "YIELD_10Y3M": "REC_PROB", "HY_SPREAD": "HY_SPREAD",
                 "PMI": "PMI", "VIX": "VIX", "CPI": "CPI", "M2": "M2"}
_KEYS = ["YIELD_10Y2Y", "HY_SPREAD", "PMI", "VIX", "CPI", "M2", "ADL", "REC_PROB"]


def _benign() -> dict:
    return {"YIELD_10Y2Y": {"value": 0.5}, "HY_SPREAD": {"value": 3.0}, "PMI": {"value": 52.0},
            "VIX": {"value": 15.0}, "CPI": {"value": 2.0}, "M2": {"value": 3.0}, "ADL": {"prev": 0.0},
            "YIELD_10Y3M": {"value": 0.5}}


def test_all_inputs_present_and_benign_has_no_alert_and_nothing_unevaluated():
    out = calc_macro_phase(_benign())
    assert out["alerts"] == [] and out["alerts_unevaluated"] == []


def test_empty_indicators_are_unevaluated_not_silently_clear():
    out = calc_macro_phase({})
    assert out["alerts"] == []
    assert sorted(out["alerts_unevaluated"]) == sorted(_KEYS)           # 8 項（含衰退機率）全標「未評」


@pytest.mark.parametrize("key,bad", [("VIX", None), ("PMI", float("nan")), ("CPI", None), ("M2", True),
                                     ("YIELD_10Y2Y", float("inf")), ("HY_SPREAD", None)])
def test_unusable_value_is_unevaluated_and_does_not_raise(key, bad):
    ind = _benign()
    ind[key] = {"value": bad}
    out = calc_macro_phase(ind)                                         # 舊碼 value=None 會 TypeError
    assert key in out["alerts_unevaluated"] and len(out["alerts_unevaluated"]) == 1


def test_adl_missing_prev_is_unevaluated():
    ind = _benign()
    ind["ADL"] = {"value": 1.0}                                         # 無 prev
    assert calc_macro_phase(ind)["alerts_unevaluated"] == ["ADL"]


def test_thresholds_unchanged_when_values_present():
    ind = _benign()
    ind.update({"YIELD_10Y2Y": {"value": -0.1}, "VIX": {"value": 60.0}, "CPI": {"value": 4.5},
                "M2": {"value": -0.5}, "ADL": {"prev": -2.0}})
    out = calc_macro_phase(ind)
    assert out["alerts_unevaluated"] == []
    txt = "\n".join(out["alerts"])
    for frag in ("倒掛", "VIX", "通膨偏高", "M2 負成長", "市場廣度惡化"):
        assert frag in txt, frag


def test_true_zero_and_boundary_values_are_evaluated_not_missing():
    ind = _benign()
    ind["YIELD_10Y2Y"] = {"value": 0.0}                                  # 真 0：已評、未倒掛
    ind["M2"] = {"value": 0.0}
    out = calc_macro_phase(ind)
    assert out["alerts_unevaluated"] == [] and not any("倒掛" in a or "M2" in a for a in out["alerts"])


def test_mcp_snapshot_exposes_alerts_unevaluated(monkeypatch):
    from mcp_server import tools_macro
    monkeypatch.setattr(tools_macro, "fetch_all_indicators", lambda key: {"PMI": {"value": 50.0, "score": 1, "weight": 1}})
    snap = tools_macro.build_macro_snapshot(fred_api_key="k")
    assert "VIX" in snap["alerts_unevaluated"] and "PMI" not in snap["alerts_unevaluated"]
    assert snap["alerts"] == []


# ── 週報 --with-macro：零指標 composite 不得當真分數 ──────────────────────
def _patch_weekly(monkeypatch, ind):
    import infra.config as cfg
    import services.macro.us_indicators as ui
    monkeypatch.setattr(cfg, "get_secret", lambda k, *a, **kw: "k")
    monkeypatch.setattr(ui, "fetch_all_indicators", lambda key: ind)


def test_weekly_with_macro_zero_scored_indicators_is_none_not_zero(monkeypatch):
    from scripts import weekly_switch_notify as W
    _patch_weekly(monkeypatch, {})                                       # 來源全失敗
    assert W._macro_composite() is None
    _patch_weekly(monkeypatch, {"PMI": {"value": 50.0}, "VIX": {"score": float("nan"), "weight": 1}})   # score 全缺
    assert W._macro_composite() is None


def test_weekly_with_macro_real_composite_is_kept_including_true_zero(monkeypatch):
    from scripts import weekly_switch_notify as W
    _patch_weekly(monkeypatch, {"A": {"score": 1.0, "weight": 1.0}, "B": {"score": -1.0, "weight": 1.0}})
    v = W._macro_composite()
    assert v == 0.0 and v is not None                                    # 有量測且恰為 0 → 保留 0.0
    _patch_weekly(monkeypatch, {"A": {"score": 2.0, "weight": 1.5}})
    assert W._macro_composite() == 3.0


@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), True])
def test_recession_probability_missing_is_unevaluated_not_silent(bad):
    """③ rec_prob：缺／非有限／bool／字串的 10Y-3M 利差 → rec_prob=None 並記 REC_PROB；不得 NaN 靜默通過 `> 60`。"""
    ind = _benign()
    ind["YIELD_10Y3M"] = {"value": bad}
    out = calc_macro_phase(ind)
    assert out["rec_prob"] is None and out["alerts_unevaluated"] == ["REC_PROB"]


def test_recession_probability_present_is_evaluated_and_threshold_unchanged():
    ind = _benign()
    ind["YIELD_10Y3M"] = {"value": -3.0}                                # 深倒掛 → 高機率
    out = calc_macro_phase(ind)
    assert out["rec_prob"] is not None and out["alerts_unevaluated"] == []
    assert out["rec_prob"] > 60 and any("衰退機率" in a for a in out["alerts"])


@pytest.mark.parametrize("key", ["YIELD_10Y2Y", "YIELD_10Y3M", "HY_SPREAD", "PMI", "VIX", "CPI", "M2"])
@pytest.mark.parametrize("bad", ["abc", "", "1.5", [1], {"x": 1}, object()])
def test_non_numeric_input_is_missing_not_crash(key, bad):
    """輸入型別防呆：字串／容器等非數值 → Missing（該項未評），不得 TypeError 崩潰；不被當成有效值比較。"""
    ind = _benign()
    ind[key] = {"value": bad, "prev": bad}
    out = calc_macro_phase(ind)                                          # 舊碼：字串進 `<` 比較 → TypeError
    assert isinstance(out, dict)
    assert _MISSING_NAME[key] in out["alerts_unevaluated"]                # 逐鍵明確斷言：該項記入未評（Missing），不被當有效值
    if key == "YIELD_10Y3M":
        assert out["rec_prob"] is None                                    # 10Y-3M 非數值 → 衰退機率不給值（非 0）


def test_numpy_scalars_are_valid_numbers_not_missing():
    """np.float32／np.int64 是有效數值（numbers.Real），不得被 isinstance(int,float) 誤判為缺值。"""
    import numpy as np
    ind = _benign()
    ind.update({"VIX": {"value": np.float32(60.0)}, "CPI": {"value": np.int64(5)}, "YIELD_10Y3M": {"value": np.float32(0.5)}})
    out = calc_macro_phase(ind)
    assert out["alerts_unevaluated"] == [] and out["rec_prob"] is not None
    txt = "\n".join(out["alerts"])
    assert "VIX" in txt and "通膨偏高" in txt                              # 門檻照常觸發


@pytest.mark.parametrize("spread,expect_alert", [(-0.75, False), (-0.80, False), (-0.81, True), (-0.90, True)])
def test_recession_probability_threshold_60_is_pinned(spread, expect_alert):
    """N7：rec_prob 門檻 60 的邊界釘（logit=-1.5·s-0.8）：s=-0.80→59.9（不警示）、s=-0.81→60.2（警示）；
    改門檻（50／70 等）必轉紅：-0.75≈58% 不得警示、-0.90≈63% 必須警示。"""
    ind = _benign()
    ind["YIELD_10Y3M"] = {"value": spread}
    out = calc_macro_phase(ind)
    assert any("衰退機率" in a for a in out["alerts"]) is expect_alert, (spread, out["rec_prob"])
