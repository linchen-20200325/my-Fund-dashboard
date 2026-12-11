# -*- coding: utf-8 -*-
"""B1：fetch_nav 快取誠實（退回預存檔者不入日快取）＋快取代碼格式閘（Fail Loud）。離線。"""
from __future__ import annotations

import pandas as pd
import pytest

from repositories.fund import nav_metrics as nm
from shared.cache_code import safe_cache_code


def _series(n=3, fallback=False):
    s = pd.Series([10.0 + i for i in range(n)], index=pd.date_range("2026-12-01", periods=n, freq="B"))
    if fallback:
        s.attrs[nm.LIVE_FETCH_ERROR_ATTR] = "live 全敗"
    return s


# ── cache_if ──
def test_live_success_is_cached():
    assert nm._fetch_nav_cache_if(_series()) is True


def test_cache_fallback_series_is_not_cached():
    assert nm._fetch_nav_cache_if(_series(fallback=True)) is False


@pytest.mark.parametrize("bad", [None, pd.Series(dtype=float)])
def test_none_and_empty_not_cached(bad):
    assert nm._fetch_nav_cache_if(bad) is False


def test_fetch_nav_fallback_then_live_recovery_same_day(monkeypatch):
    """同日第一次 live 全敗退回預存檔（不入快取）→ 第二次 live 恢復必須拿到新序列，而不是整日舊序列。"""
    nm.fetch_nav.cache_clear()
    calls = {"n": 0}

    def _fake_impl(*a, **k):                     # 以裝飾器外層行為測：包一層同樣 cache_if 的日快取
        calls["n"] += 1
        return _series(fallback=True) if calls["n"] == 1 else _series(n=5)

    from infra.cache import _daily_cache
    wrapped = _daily_cache(cache_if=nm._fetch_nav_cache_if)(_fake_impl)
    first = wrapped("ABC123")
    second = wrapped("ABC123")
    assert len(first) == 3 and len(second) == 5 and calls["n"] == 2
    third = wrapped("ABC123")                    # live 成功者入快取
    assert len(third) == 5 and calls["n"] == 2


def test_default_predicate_would_have_cached_fallback_mutant():
    """突變：回到只用預設 cache_if（不看 LIVE_FETCH_ERROR_ATTR）→ 退回序列被整日快取（舊行為），第二次拿不到恢復後的新序列。"""
    from infra.cache import _daily_cache
    calls = {"n": 0}

    def _impl(*a, **k):
        calls["n"] += 1
        return _series(fallback=True) if calls["n"] == 1 else _series(n=5)

    wrapped = _daily_cache(_impl)
    assert len(wrapped("ABC123")) == 3 and len(wrapped("ABC123")) == 3 and calls["n"] == 1


def test_fetch_nav_is_decorated_with_the_nav_predicate():
    """守衛：fetch_nav 真的掛了 _fetch_nav_cache_if（拿掉 cache_if 參數此測轉紅）。"""
    import inspect
    src = inspect.getsource(nm)
    assert "@_daily_cache(cache_if=_fetch_nav_cache_if)" in src


# ── 代碼格式閘 ──
@pytest.mark.parametrize("ok,expect", [("abc123", "ABC123"), (" F0GBR04AO6 ", "F0GBR04AO6"), ("ABC123-XY", "ABC123-XY")])
def test_safe_cache_code_accepts(ok, expect):
    assert safe_cache_code(ok) == expect


@pytest.mark.parametrize("bad", ["", "  ", "..", "../etc/passwd", "AB", "A/B/C123", "ABC 123", "ABC_123", "ABC\n123", None, 123, "A" * 31])
def test_safe_cache_code_rejects_loud(bad):
    with pytest.raises(ValueError):
        safe_cache_code(bad)


def test_nav_history_store_path_rejects_traversal():
    from services import nav_history_store as ns
    with pytest.raises(ValueError):
        ns._path("../../secrets")
    assert ns._path("abc123").name == "ABC123.json"


def test_src_cache_files_rejects_traversal():
    from repositories.fund.sources import _src_cache_files
    with pytest.raises(ValueError):
        _src_cache_files("../../x")
