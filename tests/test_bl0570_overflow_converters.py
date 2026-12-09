# -*- coding: utf-8 -*-
"""BL-0570：超大整數／極值使數值轉換拋 OverflowError → 必須回缺值（None，缺≠0），正常值行為不變。"""
from __future__ import annotations

import pathlib
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from shared import converters as C  # noqa: E402
from ui_v2.alo import live as L  # noqa: E402
from ui_v3.adapters import market_page as M  # noqa: E402

_BAD = [10**400, -10**400, float("inf"), float("-inf"), float("nan"), "nan", "inf", "1e999", Decimal("1E+999"), Decimal("-1E+999")]
_FUNCS = [C.safe_float, C.safe_num, M.to_float, L._finite_number]
_IDS = ["safe_float", "safe_num", "to_float", "_finite_number"]


@pytest.mark.parametrize("fn", _FUNCS, ids=_IDS)
@pytest.mark.parametrize("bad", _BAD, ids=lambda v: repr(v)[:24])
def test_extreme_values_return_missing_not_raise_not_zero(fn, bad):
    got = fn(bad)
    assert got is None, (fn.__name__, bad, got)          # 缺值＝None；不是 0、不是例外


@pytest.mark.parametrize("fn", _FUNCS, ids=_IDS)
def test_normal_values_unchanged(fn):
    assert fn(1.5) == 1.5 and fn(0) == 0.0 and fn(-3) == -3.0 and fn(10**20) == 1e20
    assert fn(None) is None and fn(True) is None or fn is C.safe_float   # bool 規則各函式原樣；safe_float 原本把 True 當 1.0


def test_safe_float_default_is_returned_on_overflow():
    assert C.safe_float(10**400, default=-1.0) == -1.0


@pytest.mark.parametrize("bad", _BAD, ids=lambda v: repr(v)[:24])
def test_fmt_pct_extreme_values_return_missing_dash(bad):
    assert C.fmt_pct(bad) == "—" and C.fmt_pct(bad, ratio=False) == "—"


def test_fmt_pct_ratio_overflow_to_inf_is_missing_not_inf_text():
    assert C.fmt_pct(1e308) == "—"          # 1e308*100 → inf，不得顯示 "inf%"


def test_fmt_pct_normal_values_unchanged():
    assert C.fmt_pct(0.05) == "+5.0%" and C.fmt_pct(0) == "+0.0%" and C.fmt_pct(-0.1, plus=False) == "-10.0%" and C.fmt_pct(None) == "—"
