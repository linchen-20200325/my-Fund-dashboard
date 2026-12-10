# -*- coding: utf-8 -*-
"""#1617 事後驗證 FAIL 的修補鎖：兩條序列整條 ≤ 0 時 L2 回 `nonpositive_excluded`＋`mode=none`，
卡片不變量必須接受（舊式「mode=none ⇔ both_missing」會 ValueError 崩 🌍 頁）。

鏈路：L2 `normalize_pair` → `build_comparison_card` → `build_market_page` → 真 AppTest 市場頁。
負控：在記憶體內還原舊不變量（`both_missing` 才可 mode=none）→ 本檔必須轉紅。
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import mkt
from ui_v3.viewmodels import chart_disclosure as cd

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")


def _tw(values):
    d = ms.long_tw_dates()
    return ms.taiex(d, values(len(d))), None


def _us(values):
    d = ms.long_us_dates()
    return ms.sp500(d, values(len(d))), None


ZERO = lambda n: [0.0] * n                      # noqa: E731
NEG = lambda n: [-1.0 - i * 0.01 for i in range(n)]   # noqa: E731
INF = lambda n: [math.inf if i % 2 else -math.inf for i in range(n)]   # noqa: E731
POS_TW = lambda n: ms.wave(n, 15000, 3.0, 400)  # noqa: E731

CASES = {
    "both_zero": (ZERO, ZERO),
    "both_negative": (NEG, NEG),
    "both_inf": (INF, INF),
    "zero_and_negative": (ZERO, NEG),
    "tw_all_zero_us_ok": (ZERO, lambda n: ms.wave(n, 4000, 1.5, 150)),
    "us_all_negative_tw_ok": (POS_TW, NEG),
}


def _view(case):
    t, u = CASES[case]
    return ms.view(tw=_tw(t), us=_us(u))


@pytest.mark.parametrize("case", sorted(CASES))
@pytest.mark.parametrize("period", ["3M", "6M", "1Y", "3Y"])
def test_page_builds_without_exception(case, period):
    page = adapter.build_market_page(_view(case), ms.table(), period=period)
    card = page.primary.card if hasattr(page, "primary") and hasattr(page.primary, "card") else None
    assert page is not None
    if card is not None:
        assert card.disclosure.mode in ("none", "pair", "fallback", "single")


@pytest.mark.parametrize("case", ["both_zero", "both_negative", "zero_and_negative"])
def test_all_nonpositive_keeps_specific_reason_code(case):
    view = _view(case)
    by_key = adapter._by_key(view)
    comparison, card = adapter._comparison(by_key, "3M")
    assert comparison.mode == "none"
    assert comparison.status == "nonpositive_excluded"
    assert card.disclosure.mode == "none"
    assert card.disclosure.status == "nonpositive_excluded"   # 不改寫成 both_missing
    assert not card.disclosure.comparable


@pytest.mark.parametrize("case", sorted(CASES))
def test_app_market_page_renders_no_exception(monkeypatch, case):
    view, table = _view(case), ms.table()
    monkeypatch.setattr(adapter, "load", lambda sources: (view, table))
    at = streamlit_testing.AppTest.from_file(APP, default_timeout=60)
    at.session_state[mkt.KEY_VIEW] = "compare"
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_negative_control_old_invariant_would_crash(monkeypatch):
    """還原舊不變量（只有 both_missing 可 mode=none）→ 全非正案例必須崩（證明本檔鎖得住）。"""
    orig = cd.NormalizationDisclosure.__post_init__

    def old(self):
        if self.mode == cd.MODE_NONE and self.status != cd.COMPARISON_STATUS_BOTH_MISSING:
            raise ValueError("legacy invariant")
        return orig(self)

    monkeypatch.setattr(cd.NormalizationDisclosure, "__post_init__", old)
    with pytest.raises(ValueError):
        adapter.build_market_page(_view("both_zero"), ms.table(), period="3M")
