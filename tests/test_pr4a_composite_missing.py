# -*- coding: utf-8 -*-
"""P1 PR-4a（2026-12-10）：綜合健康度「缺 score 不當 0」與覆蓋揭露。

守的事實：
1. `valid_score`：None／NaN／inf／bool／非數字 → None；真的 0 與數字字串照常。
2. `calculate_composite_score`：score 缺的指標不參與、不計入 n_indicators，記入 provenance `skipped`；`total` 與「該 key 不存在」相同；
   真的 score==0 照常計入 n_indicators（缺≠0 兩者可區分）。
3. `reconcile_composite_score`：缺 score 不進 n_zero／n_valid（不稀釋 net_ratio 分母）；真 0 仍算 n_zero。
4. 覆蓋 `(n, m)`、門檻 ⌈m/2⌉ 邊界（13／27 不足、14／27 足夠）、M2 主備併一格、不在權重表的 key 不計。
5. `composite_covered_verdict`：n==0 → ⬜；樂觀／中性＋覆蓋不足 → ⬜；悲觀警報不灰掉；覆蓋足夠 → 原結論。
"""
from __future__ import annotations

import pytest

from services.macro import composite_score as cs
from services.macro import evidence as ev

W = ev.MACRO_INDICATOR_SCORING_WEIGHTS


def mk(keys, score, weight=1.0):
    return {k: {"score": score, "weight": weight} for k in keys}


@pytest.mark.parametrize("raw", [None, float("nan"), float("inf"), float("-inf"), True, False, "", "abc", [], {}])
def test_valid_score_rejects_missing_like_values(raw):
    assert cs.valid_score(raw) is None


@pytest.mark.parametrize("raw,want", [(0, 0.0), (0.0, 0.0), (-1.5, -1.5), ("2", 2.0), (3, 3.0)])
def test_valid_score_keeps_real_numbers_including_zero(raw, want):
    assert cs.valid_score(raw) == want


def test_calculate_skips_missing_score_and_discloses_in_provenance():
    ind = {"PMI": {"score": 2.0, "weight": 2.0}, "LEI": {"weight": 1.0}, "VIX": {"score": None, "weight": 1.0},
           "DXY": {"score": float("nan"), "weight": 1.0}}
    prov: dict = {}
    total = cs.calculate_composite_score(ind, provenance_out=prov)
    assert total == cs.calculate_composite_score({"PMI": ind["PMI"]}) == 4.0
    assert prov["n_indicators"] == 1 and set(prov["contributions"]) == {"PMI"}
    assert sorted(prov["skipped"]) == ["DXY:score_missing", "LEI:score_missing", "VIX:score_missing"]


def test_real_zero_score_still_counts_unlike_missing():
    prov: dict = {}
    cs.calculate_composite_score({"PMI": {"score": 0, "weight": 2.0}}, provenance_out=prov)
    assert prov["n_indicators"] == 1 and prov["skipped"] == []


def test_reconcile_missing_score_does_not_dilute_vote_denominator():
    base = mk(["a", "b", "c"], 1.0)
    diluted_before = dict(base, x={"weight": 1.0}, y={"score": None, "weight": 1.0}, z={"weight": 1.0})
    r0 = cs.reconcile_composite_score(base)
    r1 = cs.reconcile_composite_score(diluted_before)
    assert r1["n_pos"] == r0["n_pos"] == 3 and r1["n_zero"] == 0 and r1["vote_net_ratio"] == r0["vote_net_ratio"] == 1.0
    assert sorted(s for s in r1["skipped"] if s.endswith("score_missing")) == ["x:score_missing", "y:score_missing", "z:score_missing"]


def test_reconcile_real_zero_is_still_counted():
    r = cs.reconcile_composite_score(dict(mk(["a", "b"], 1.0), c={"score": 0, "weight": 1.0}))
    assert r["n_zero"] == 1 and r["vote_net_ratio"] == pytest.approx(2 / 3, abs=1e-3)


# ── 覆蓋 ─────────────────────────────────────────────
def test_coverage_counts_valued_slots_with_m2_family_as_one():
    assert ev.composite_coverage({}) == (0, 27)
    assert ev.composite_coverage(None) == (0, 27)
    assert ev.composite_coverage({"M2": {"score": 1}, "M2_WEEKLY": {"score": 1}}) == (1, 27)   # 同因子不重複計
    assert ev.composite_coverage({"M2_WEEKLY": {"score": 1}}) == (1, 27)                       # 月頻缺、週頻遞補＝仍一格
    assert ev.composite_coverage({"PMI": {"score": None}, "VIX": {"weight": 1}}) == (0, 27)    # 缺 score 不算有值
    assert ev.composite_coverage({"NOT_IN_TABLE": {"score": 1}, "_fred_sources": {}}) == (0, 27)


def test_coverage_threshold_is_ceil_half_and_boundaries():
    assert ev.MIN_COVERAGE_RATIO == 0.5
    assert [ev.coverage_sufficient(n, 27) for n in (0, 1, 13, 14, 27)] == [False, False, False, True, True]
    assert [ev.coverage_sufficient(n, 28) for n in (13, 14)] == [False, True]
    assert ev.coverage_sufficient(5, 0) is False


def _first(n):
    return [k for k in W if k not in ("M2", "M2_WEEKLY")][:n]


def test_covered_verdict_all_missing_is_undetermined_not_neutral():
    v = ev.composite_covered_verdict({}, 0.0)
    assert v["undetermined"] and v["level"] == "無法判定" and v["icon"] == "⬜" and v["would_be"] == "中性"
    assert v["coverage_text"] == "僅含 0／27 項"


def test_covered_verdict_sparse_optimistic_is_undetermined_but_alarm_is_kept():
    opt = ev.composite_covered_verdict(mk(_first(3), 5.0), 15.0)
    assert opt["undetermined"] and opt["would_be"] == "極度樂觀"
    alarm = ev.composite_covered_verdict(mk(_first(2), -8.0), -16.0)
    assert not alarm["undetermined"] and alarm["level"] == "極度悲觀" and alarm["coverage_text"] == "僅含 2／27 項"
    mild = ev.composite_covered_verdict(mk(_first(2), -3.0), -6.0)     # 悲觀（-10 < t < -5）
    assert not mild["undetermined"] and mild["level"] == "悲觀"


def test_covered_verdict_threshold_boundary_13_vs_14_of_27():
    low = ev.composite_covered_verdict(mk(_first(13), 0.0), 0.0)
    high = ev.composite_covered_verdict(mk(_first(14), 0.0), 0.0)
    assert low["undetermined"] and not high["undetermined"] and high["level"] == "中性"


# ── D c7573896366 ②：證據支撐以「有效 score」判定，不以 key 存在 ───────────────
def test_support_is_not_sufficient_when_all_28_keys_exist_but_none_has_a_score():
    from shared.evidence_support import is_sufficient
    ind = {k: {"weight": W[k]} for k in W}                       # 28 key 全在、全無 score
    prov: dict = {}
    total = cs.calculate_composite_score(ind, provenance_out=prov)
    assert total == 0.0 and prov["n_indicators"] == 0 and len(prov["skipped"]) == 28
    assert not is_sufficient(prov["support"]) and prov["support"].obtained == ()


def test_support_obtained_counts_only_keys_with_valid_scores():
    ind = {k: {"weight": W[k]} for k in W}
    for k in list(W)[:2]:
        ind[k]["score"] = 1.0                                     # 28 key、26 缺 score
    prov: dict = {}
    cs.calculate_composite_score(ind, provenance_out=prov)
    assert sorted(prov["support"].obtained) == sorted(list(W)[:2]) and len(prov["support"].missing) == 26
    assert ev.indicator_keys(ind) == tuple(list(W)[:2])


def test_indicator_keys_single_judgement_matches_valid_score_and_composite_coverage():
    ind = {"PMI": {"score": 0.0}, "VIX": {"score": None}, "DXY": {"score": float("nan")}, "LEI": {}, "_meta": {"score": 1}, "X": 3}
    assert ev.indicator_keys(ind) == ("PMI",)                       # 真 0 算有值；缺／NaN／meta／非 dict 不算


# ── GPT 4A 對照（AI2 派工 (3)）：0.5 只是候選；悲觀警報由已證負面觸發證據作證，缺值不得讓警報消失 ──
def test_min_coverage_ratio_is_candidate_with_no_formal_basis_on_record():
    from services.macro import evidence as ev
    assert ev.MIN_COVERAGE_RATIO == 0.5 and "候選" in ev.MIN_COVERAGE_RATIO_BASIS and "無既有正式依據" in ev.MIN_COVERAGE_RATIO_BASIS


def _full(score):
    from services.macro.evidence import MACRO_INDICATOR_SCORING_WEIGHTS as W
    return {k: {"score": score, "weight": W[k]} for k in W}


def test_alarm_is_witnessed_by_proven_negative_observations_only():
    """悲觀警報成立時，必有至少一個「有效 score 為負」的已證觀測；沒有任何有效觀測（n==0）不出警報（⬜）。"""
    from services.macro.composite_score import calculate_composite_score, valid_score
    from services.macro.evidence import COMPOSITE_ALARM_LEVELS, composite_covered_verdict
    ind = {"VIX": {"score": -2, "weight": 5.0}, "PMI": {"score": 0, "weight": 1.0}}
    total = calculate_composite_score(ind)
    cov = composite_covered_verdict(ind, total)
    assert cov["level"] in COMPOSITE_ALARM_LEVELS
    assert any((valid_score(v["score"]) or 0) < 0 for v in ind.values())
    none = composite_covered_verdict({"VIX": {"weight": 5.0}}, 0.0)          # 沒有有效 score
    assert none["undetermined"] is True and none["level"] == "無法判定"


def test_missing_data_never_dissolves_an_alarm_and_never_creates_one():
    """缺值（key 缺席／有 key 無 score）不得把警報變中性／⬜（不當風險解除），也不得憑空造出警報（不當 0 以外的值）。"""
    from services.macro.composite_score import calculate_composite_score
    from services.macro.evidence import composite_covered_verdict
    alarm = {"VIX": {"score": -2, "weight": 5.0}}                              # 稀疏但為負、達悲觀
    base = composite_covered_verdict(alarm, calculate_composite_score(alarm))
    padded = {**alarm, **{k: {"weight": 1.0} for k in ("PMI", "CPI", "DXY", "ADL")}}   # 一堆有 key 無 score
    after = composite_covered_verdict(padded, calculate_composite_score(padded))
    assert base["level"] == after["level"] and base["undetermined"] is False and after["undetermined"] is False
    neutral = {"VIX": {"score": 0, "weight": 5.0}}
    nv = composite_covered_verdict({**neutral, **{k: {"weight": 1.0} for k in ("PMI", "CPI")}}, 0.0)
    assert nv["level"] != "悲觀" and nv["icon"] == "⬜" and nv["undetermined"] is True    # 缺值不造警報；覆蓋不足的中性 → ⬜


def test_coverage_at_or_above_threshold_still_discloses_n_over_m_not_a_formal_conclusion():
    from services.macro.evidence import composite_covered_verdict
    cov = composite_covered_verdict(_full(1), 10.0)
    assert cov["n"] == cov["m"] and cov["undetermined"] is False
    assert cov["coverage_text"].startswith("僅含") and f"{cov['n']}／{cov['m']}" in cov["coverage_text"]   # 達門檻也帶 N／M，不是無條件正式結論


# ── D1 覆驗缺口（2026-12-10）：n==0 ＋ 極端負 total、警報必須有已證負分觀測 ──────────────
def test_n_zero_with_extreme_negative_total_is_undetermined_not_alarm():
    """沒有任何有效 score（n==0）時，即使外部給了極端負 total 也不出警報：total 不是證據（拿掉 `n == 0` 判斷必紅）。"""
    for total in (-16.0, -35.0, -1e9):
        v = ev.composite_covered_verdict({}, total)
        assert v["undetermined"] is True and v["level"] == "無法判定" and v["icon"] == "⬜", total
        assert v["would_be"] in ev.COMPOSITE_ALARM_LEVELS, total          # 前提：未遮蔽時原結論確為警報（否則此測不成立）
    v2 = ev.composite_covered_verdict({"VIX": {"weight": 5.0}, "PMI": {"score": float("nan"), "weight": 1.0}}, -20.0)
    assert v2["undetermined"] is True and v2["n"] == 0


def test_alarm_requires_explicit_proven_negative_observation_even_with_coverage():
    """有覆蓋（n>0）但全是非負 score，而 total 被外部給成負：沒有已證負分觀測 → 不得出警報（明確檢查，不靠 total 建構方式）。"""
    ind = mk(_first(20), 1.0)                                                # 20／27 皆 +1，無任何負分
    assert not ev.has_proven_negative_observation(ind)
    v = ev.composite_covered_verdict(ind, -20.0)
    assert v["would_be"] in ev.COMPOSITE_ALARM_LEVELS and v["undetermined"] is True and v["level"] == "無法判定"
    witnessed = {**ind, "VIX": {"score": -2, "weight": 5.0}}
    assert ev.has_proven_negative_observation(witnessed)
    assert ev.composite_covered_verdict(witnessed, -20.0)["undetermined"] is False


def test_proven_negative_observation_rejects_missing_like_and_zero():
    for bad in (None, float("nan"), float("-inf"), True, "abc", 0, 0.0):
        assert not ev.has_proven_negative_observation({"VIX": {"score": bad, "weight": 1.0}}), bad
    assert not ev.has_proven_negative_observation(None) and not ev.has_proven_negative_observation({"VIX": 3})
    assert ev.has_proven_negative_observation({"VIX": {"score": "-1", "weight": 1.0}})


def test_n_zero_guard_is_independent_of_witness_check_off_table_negative_key():
    """不在權重表的 key 有負分（witness 為真）但覆蓋 n==0：仍不得出警報（`n == 0` 判斷自成一道，拿掉必紅）。"""
    ind = {"ZZ_NOT_IN_TABLE": {"score": -9, "weight": 1.0}}
    assert ev.has_proven_negative_observation(ind) and ev.composite_coverage(ind)[0] == 0
    v = ev.composite_covered_verdict(ind, -16.0)
    assert v["undetermined"] is True and v["level"] == "無法判定" and v["would_be"] in ev.COMPOSITE_ALARM_LEVELS


def test_meta_key_negative_score_is_not_a_witness():
    """`_meta` 等 meta key 不是指標：其負分不算已證負分觀測，total 被外部給成極端負也不得出警報（拿掉 is_meta_key 略過必紅）。"""
    ind = {"PMI": {"score": 1, "weight": 1.0}, "_meta": {"score": -9, "weight": 1.0}}
    assert ev.is_meta_key("_meta")
    assert not ev.has_proven_negative_observation(ind)
    v = ev.composite_covered_verdict(ind, -20.0)
    assert v["would_be"] in ev.COMPOSITE_ALARM_LEVELS and v["undetermined"] is True and v["level"] == "無法判定"
    assert ev.has_proven_negative_observation({**ind, "VIX": {"score": -1, "weight": 1.0}})
