"""ffill_bounds 頻率 spec 與觀測節奏不符 → fail loud（P1 c7578987548 第 2 項）。純合成序列，不連網。"""
from __future__ import annotations

import warnings

import pandas as pd
import pytest

from services.macro.explain import INDICATOR_FREQ_MAP
from shared.ffill_bounds import (
    FREQ_TOLERANCE_DAYS, FreqSpecMismatch, FreqSpecMismatchWarning, bounded_asof, check_spec_vs_observed, tolerance_days,
)

_STEP = {"daily": "D", "weekly": "7D", "monthly": "30D", "quarterly": "91D"}


def _series(freq: str, n: int = 12) -> pd.Series:
    idx = pd.date_range("2025-01-01", periods=n, freq=_STEP[freq])
    return pd.Series(range(n), index=idx, dtype=float)


def test_every_spec_value_is_a_known_frequency():
    """INDICATOR_FREQ_MAP 的每個值都必須是已知頻率（拼錯不得悄悄被當日頻）。"""
    assert set(INDICATOR_FREQ_MAP.values()) <= set(FREQ_TOLERANCE_DAYS)


@pytest.mark.parametrize("key,spec", sorted(INDICATOR_FREQ_MAP.items()))
def test_each_key_consistent_series_is_clean_and_other_cadences_are_flagged(key, spec):
    ok = _series(spec)
    assert check_spec_vs_observed(spec, ok) is None
    with warnings.catch_warnings():
        warnings.simplefilter("error", FreqSpecMismatchWarning)
        bounded_asof(ok, ok.index, spec, label=key, strict=True)             # 一致 → 不丟、不警告
    for other in FREQ_TOLERANCE_DAYS:
        if other == spec:
            continue
        bad = _series(other)
        info = check_spec_vs_observed(spec, bad)
        assert info is not None and info["spec"] == spec and info["observed"] == other
        with pytest.raises(FreqSpecMismatch):
            bounded_asof(bad, bad.index, spec, label=key, strict=True)


def test_direction_is_reported():
    assert check_spec_vs_observed("daily", _series("monthly"))["kind"] == "spec_stricter_than_observed"
    assert check_spec_vs_observed("monthly", _series("daily"))["kind"] == "spec_looser_than_observed"


def test_unknown_spec_is_not_silently_treated_as_daily():
    s = _series("daily")
    assert check_spec_vs_observed("dailly", s)["kind"] == "unknown_spec"
    with pytest.raises(FreqSpecMismatch):
        bounded_asof(s, s.index, "dailly", strict=True)


def test_default_mode_does_not_break_pages_but_is_not_stderr_only(capsys):
    s = _series("monthly")
    with pytest.warns(FreqSpecMismatchWarning):
        out = bounded_asof(s, s.index, "daily", label="X")
    assert out.attrs["freq_mismatch"]["kind"] == "spec_stricter_than_observed"   # 明細可被呼叫端取用
    assert out.notna().all()                                                      # 仍回資料（容忍依舊取 max，不偽造也不砍光）


def test_no_spec_or_too_few_observations_are_not_flagged():
    assert check_spec_vs_observed(None, _series("monthly")) is None
    assert check_spec_vs_observed("daily", _series("monthly", n=2)) is None       # <3 筆無從推定


def test_tolerance_numbers_unchanged():
    """不改正式門檻數值：既有 max(spec, 觀測) 行為與常數保持。"""
    assert FREQ_TOLERANCE_DAYS == {"daily": 5, "weekly": 10, "monthly": 45, "quarterly": 120}
    assert tolerance_days("daily", _series("monthly")) == 45
    assert tolerance_days("monthly", _series("daily")) == 45


def test_validation_exposes_mismatch_in_result_attrs():
    """calc_macro_score_series 的結果 attrs 帶出不符的 key（不只寫 stderr）：VIX／HY_SPREAD 規格日頻、合成資料月頻 → 列出；PMI（月頻）不列。"""
    from services.macro.validation import calc_macro_score_series
    n = 25 * 12
    idx = pd.date_range(end=pd.Timestamp.today(), periods=n, freq="ME")
    inds = {k: {"value": 1.0, "weight": 1, "series": pd.Series([1.0] * n, index=idx)} for k in ("PMI", "VIX", "HY_SPREAD")}
    with pytest.warns(FreqSpecMismatchWarning):
        df = calc_macro_score_series(inds, years=5, prefer_parquet=False)
    mm = df.attrs["freq_mismatch"]
    assert set(mm) == {"VIX", "HY_SPREAD"}
    assert all(v["kind"] == "spec_stricter_than_observed" for v in mm.values())


def test_stricter_spec_is_not_tightened_and_still_reports():
    """負控（Level-2 ②）：spec 比觀測嚴 → 不收緊容忍（否則整條月頻序列超界變 NaN），但必須回報不一致。"""
    s = _series("monthly")
    idx = pd.DatetimeIndex([s.index[-1] + pd.Timedelta(days=30)])
    out = bounded_asof(s, idx, spec_freq="daily", label="t")
    assert out.notna().all()                                                  # 以觀測節奏 45 天承接，不是 5 天
    assert out.attrs["freq_mismatch"]["kind"] == "spec_stricter_than_observed"
