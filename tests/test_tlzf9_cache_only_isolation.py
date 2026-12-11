# -*- coding: utf-8 -*-
"""Q3＝A／TLZF9 R-1：隔離開啟時 cache/nav（MoneyDJ 衍生持久化）讀取端回缺值＋原因碼；檔不動、可逆。
並以 CI 守衛禁止新增 MoneyDJ 衍生快取檔（方案 A）。全程離線。"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pandas as pd
import pytest
import requests

import infra.proxy  # noqa: F401  載入即安裝守衛
from repositories.fund import nav_metrics as NM
from repositories.fund import sources as S
from shared.restricted_sources import REASON

_ROOT = Path(__file__).resolve().parents[1]
# 現存唯一受版控的 cache/nav 檔；新增任何 MoneyDJ 衍生快取檔須先經本人 Gate（不得自行擴充此白名單）。
_ALLOWED_TRACKED_CACHE = {"cache/nav/TLZF9.json"}


@pytest.fixture()
def no_network(monkeypatch):
    reached: list = []
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send",
                        lambda *a, **k: reached.append(1) or (_ for _ in ()).throw(AssertionError("reached network")))
    return reached


@pytest.mark.isolation_default
def test_src_cache_files_isolated_returns_empty_with_reason(no_network, capsys):
    out = S._src_cache_files("TLZF9")
    assert isinstance(out, pd.Series) and out.empty and not no_network
    assert REASON in capsys.readouterr().out


@pytest.mark.isolation_default
def test_fetch_nav_isolated_cache_fallback_carries_reason_code(no_network):
    out = NM.fetch_nav("TLZF9")
    assert isinstance(out, pd.Series) and out.empty and not no_network
    err = out.attrs.get(NM._FETCH_ERROR_ATTR, "")
    assert REASON in err and "cache/nav/TLZF9.json" in err


def test_src_cache_files_not_isolated_reads_existing_file(monkeypatch):
    """負控（可逆）：隔離關閉時回到原讀檔行為，證明隔離僅是讀取端停用、檔案未被動。"""
    monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    assert (_ROOT / "cache" / "nav" / "TLZF9.json").exists()
    out = S._src_cache_files("TLZF9")
    assert isinstance(out, pd.Series)


def test_no_new_tracked_cache_nav_files():
    r = subprocess.run(["git", "ls-files", "cache"], cwd=_ROOT, capture_output=True, text=True, check=True)
    tracked = {l.strip() for l in r.stdout.splitlines() if l.strip()}
    extra = tracked - _ALLOWED_TRACKED_CACHE
    assert not extra, f"禁止新增 MoneyDJ 衍生快取檔（需本人 Gate）：{sorted(extra)}"
