# -*- coding: utf-8 -*-
"""BL-0238（#976 (a)）：`ui_v2/alo/page._error_line` 的遮蔽守衛。

契約：遮蔽函式（`mask_error`）**回傳非字串或本身拋例外 → 只印例外型別**，不往外拋、不帶任何訊息內容（含 `str(exc)` 原文與遮蔽函式的非字串回傳值）。
沒有這組測試時，把 `if not isinstance(masked, str): raise TypeError(...)` 整段拿掉，全 repo 測試仍全綠
（非字串會被 f-string 直接印出，等於讓「未遮蔽的東西」流進畫面／log）。
"""
from __future__ import annotations

import pytest

pytest.importorskip("streamlit")

from ui_v2.alo import logic, page  # noqa: E402

SECRET = "token=SECRET-1234567890 sheet=1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"


class _Boom(Exception):
    pass


def _only_type(exc) -> str:
    return logic.fetch_failed_text(type(exc).__name__)


@pytest.mark.parametrize("bad", [None, 0, 1.5, b"bytes", ["a"], {"k": "v"}, ("t",), object(), True])
def test_mask_returns_non_string_prints_type_only(bad):
    exc = _Boom(SECRET)
    line = page._error_line(exc, lambda _s: bad)
    assert line == _only_type(exc)
    assert SECRET not in line and "SECRET" not in line
    assert str(bad) not in line or str(bad) == ""            # 非字串回傳值不得被印出


def test_mask_returns_exception_instance_not_printed():
    """遮蔽函式誤把例外物件原樣回傳（最常見的非字串）：不得被 f-string 印出。"""
    exc = _Boom(SECRET)
    line = page._error_line(exc, lambda _s: exc)
    assert line == _only_type(exc) and SECRET not in line


@pytest.mark.parametrize("err", [RuntimeError("m"), ValueError("v"), TypeError("t"), KeyError("k")])
def test_mask_raises_prints_type_only_and_does_not_propagate(err):
    exc = _Boom(SECRET)

    def _raiser(_s):
        raise err

    line = page._error_line(exc, _raiser)                    # 不往外拋
    assert line == _only_type(exc) and SECRET not in line


def test_mask_none_prints_type_only_no_raw_text():
    exc = _Boom(SECRET)
    assert page._error_line(exc, None) == _only_type(exc)


def test_mask_ok_string_is_used_and_prefixed_with_type():
    exc = _Boom(SECRET)
    line = page._error_line(exc, lambda s: s.replace("SECRET-1234567890", "***"))
    assert line == logic.fetch_failed_text("_Boom：" + SECRET.replace("SECRET-1234567890", "***"))
    assert "SECRET-1234567890" not in line


def test_mask_returns_empty_string_is_a_string_not_a_failure():
    """空字串仍是字串（遮蔽後什麼都不剩）：照常「型別：」格式，不誤判成失敗。"""
    exc = _Boom(SECRET)
    assert page._error_line(exc, lambda _s: "") == logic.fetch_failed_text("_Boom：")
