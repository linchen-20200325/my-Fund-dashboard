# -*- coding: utf-8 -*-
"""P1 PR-4b（2026-12-10）：景氣位階／景氣循環象限的「缺值不當 0／不當中性」。

1. `calc_macro_phase`：key 在但 score 缺／NaN → 權重不進分母（舊式把它當 0 分稀釋 norm）；真 0 照常。
2. `identify_regime`：CPI／Fed 缺 → 「未知」不判象限；**真實的 0（零利率、CPI 0%）不被 `or` 吃掉**。
"""
from __future__ import annotations

import pytest

from services.macro.us_indicators import calc_macro_phase, identify_regime


def ind(score, weight=1.0, **kw):
    return dict({"score": score, "weight": weight}, **kw)


# ── 1. calc_macro_phase ─────────────────────────────
def test_phase_missing_score_does_not_dilute_the_normalised_score():
    base = {"PMI": ind(2.0, 2.0), "VIX": ind(1.0, 1.0)}                      # earned 3 / total_w 3 → norm 10
    with_missing = dict(base, DXY={"weight": 5.0}, COPPER={"score": None, "weight": 5.0},
                        ADL={"score": float("nan"), "weight": 5.0})
    assert calc_macro_phase(with_missing)["score"] == calc_macro_phase(base)["score"] == 10.0


def test_phase_real_zero_score_still_counts_in_the_denominator():
    a = calc_macro_phase({"PMI": ind(2.0, 2.0), "VIX": ind(0, 2.0)})          # 真 0 分：total_w 4、earned 2 → 7.5
    assert a["score"] == 7.5


# ── 2. identify_regime ──────────────────────────────
def regime(**kw):
    d = {}
    for k, v in kw.items():
        d[k] = dict(v)
    return identify_regime(d)["regime"]


def test_regime_cpi_missing_with_strong_pmi_is_unknown_not_growth():
    assert regime(PMI={"value": 55}) == "未知"
    assert regime(PMI={"value": 55}, CPI={"value": None}) == "未知"
    assert regime(PMI={"value": 55}, CPI={"value": 2.0}) == "🟢 成長期"
    assert regime(PMI={"value": 55}, CPI={"value": 0.0}) == "🟢 成長期"       # 真 0% 通膨照判


def test_regime_fed_missing_with_weak_pmi_is_unknown_not_recovery():
    assert regime(PMI={"value": 45}) == "未知"
    assert regime(PMI={"value": 45}, FED_RATE={"value": 4.0}) == "未知"       # 缺 prev
    assert regime(PMI={"value": 45}, FED_RATE={"value": 4.0, "prev": 4.5}) == "🔵 復甦期"
    assert regime(PMI={"value": 45}, FED_RATE={"value": 5.0, "prev": 4.5}) == "🔴 衰退期"


def test_regime_real_zero_fed_rate_is_not_eaten_by_or():
    # 舊式 `(fed_v or 5) <= (fed_p or 5)`：0 被當 5
    assert regime(PMI={"value": 45}, FED_RATE={"value": 0.0, "prev": 0.25}) == "🔵 復甦期"   # 降息至 0
    assert regime(PMI={"value": 45}, FED_RATE={"value": 0.25, "prev": 0.0}) == "🔴 衰退期"   # 由 0 升息


# ── 3. 景氣位階 support 與計分同一有效 score 判定（D c7573896366 ②）──
def test_phase_support_28_keys_all_present_but_no_score_is_insufficient():
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS
    keys = {k: {"weight": 1.0} for k in MACRO_INDICATOR_SCORING_WEIGHTS}      # key 全在、全無 score
    ph = calc_macro_phase(keys)
    assert ph["support"].sufficient is False
    assert tuple(ph["support"].obtained) == ()


def test_phase_support_counts_only_valid_score_keys():
    ph = calc_macro_phase({"PMI": ind(2.0, 2.0), "VIX": {"weight": 1.0},
                           "DXY": {"score": float("nan"), "weight": 1.0}})
    assert tuple(ph["support"].obtained) == ("PMI",)
