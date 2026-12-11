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


# ── 追加（P1／O1／G1 退修）──
def test_cache_code_pattern_is_verbatim_fund_keys_pattern():
    """shared 不反向 import services，故以等號守衛鎖住「與 fund_keys.PURE_CODE_PATTERN 逐字相同」。"""
    from services.v2_tables import fund_keys as fk
    from shared import cache_code as cc
    assert cc.CACHE_CODE_PATTERN == fk.PURE_CODE_PATTERN


@pytest.mark.parametrize("alias", ["ſABC12", "ıAB123", "ﬁ1234", "ＡＢＣ123", "ABC１２３"])
def test_safe_cache_code_rejects_unicode_case_aliases(alias):
    """`ſ`.upper()=="S"、`ı`.upper()=="I"、`ﬁ`.upper()=="FI"、全形英數：未先驗 ASCII 會經 upper／相容映射繞過格式閘。"""
    with pytest.raises(ValueError):
        safe_cache_code(alias)


def test_nav_history_cache_load_save_reject_bad_code(tmp_path, monkeypatch):
    monkeypatch.setattr(nm, "_NAV_HISTORY_CACHE_DIR", tmp_path)
    with pytest.raises(ValueError):
        nm._nav_history_cache_load("../x")
    with pytest.raises(ValueError):
        nm._nav_history_cache_save("A/B", _series())          # 在 try 之外：不被 except 吞掉
    assert list(tmp_path.iterdir()) == []
    nm._nav_history_cache_save("abc123", _series())
    assert (tmp_path / "ABC123.json").exists()


def test_fetch_nav_cache_save_cache_bad_code_loud_skip(tmp_path, monkeypatch, capsys):
    from scripts import fetch_nav_cache as fnc
    monkeypatch.setattr(fnc, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(fnc, "_sources_ok", lambda _s: (True, ""))
    assert fnc.save_cache("../evil", [{"date": "2026-12-01", "nav": 1.0}], "src") is False
    assert "代碼格式不合格" in capsys.readouterr().out and list(tmp_path.iterdir()) == []


_CSV_MIXED = ("代號,日期,淨值\n"
              "AAA111,2026-12-01,10.5\nAAA111,2026-12-02,10.6\n"
              "BAD.CODE,2026-12-01,9.9\n"
              "ZZZ999,2026-12-01,20.0\n").encode("utf-8")


def test_import_nav_csv_multi_prechecks_all_codes_no_partial_write_no_exception(tmp_path, monkeypatch):
    """O1 S-1：壞代號不得造成「先寫 AAA111、遇 BAD.CODE 拋例外中止」；壞組進 errors、points 剔除，合格組照寫。"""
    from services import nav_history_store as ns
    monkeypatch.setattr(ns, "_CACHE_DIR", tmp_path)
    out = ns.import_nav_csv_multi(_CSV_MIXED)                   # 不得 raise
    # GPT 12/11 ③：錯誤訊息不回顯代號內容，只報組數與長度
    assert any("共 1 組" in e for e in out["errors"]) and not any(f in e for e in out["errors"] for f in ("BAD", "AD.", "D.C", ".CO", "CODE")), out["errors"]   # O1 T-2：任何 ≥3 字元片段皆不回顯
    assert out["codes"] == ["AAA111", "ZZZ999"]
    assert all(p["code"] != "BAD.CODE" for p in out["points"])
    assert sorted(p.name for p in tmp_path.iterdir()) == ["AAA111.json", "ZZZ999.json"]


def test_import_nav_csv_multi_all_bad_writes_nothing(tmp_path, monkeypatch):
    from services import nav_history_store as ns
    monkeypatch.setattr(ns, "_CACHE_DIR", tmp_path)
    out = ns.import_nav_csv_multi("代號,日期,淨值\nBAD.CODE,2026-12-01,9.9\n".encode("utf-8"))
    assert out["codes"] == [] and out["errors"] and list(tmp_path.iterdir()) == []
