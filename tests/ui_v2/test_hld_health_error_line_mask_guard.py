# -*- coding: utf-8 -*-
"""P1 nit（接 BL-0238／#1580）：`ui_v2/hld/page._live_error_line` 與 `ui_v2/health.load_failure_line` 的遮蔽守衛。

契約：遮蔽函式回傳**非字串**（型別名那次或訊息那次任一次）或拋例外 → 只印例外型別，不往外拋、不帶任何訊息內容。
既有 `test_p15_load_failure_logic.py` 只用 `lambda s: None` 一種非字串；拿掉 `isinstance` 守衛、或把守衛縮成只擋 None，
其餘非字串（例外物件、bytes、數字…）與「型別名那次是字串、訊息那次不是」的組合仍會全綠。本檔補齊（只加測試）。
"""
from __future__ import annotations

import pytest

pytest.importorskip("streamlit")

from ui_v2 import health  # noqa: E402
from ui_v2.hld import logic as hld_logic, page as hld_page  # noqa: E402

SECRET = "token=SECRET-1234567890 sheet=1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
NON_STR = [None, 0, 1.5, b"bytes", ["a"], {"k": "v"}, ("t",), object(), True]


class _Boom(Exception):
    pass


def _hld(exc, mask):
    return hld_page._live_error_line(exc, mask)


def _health(exc, mask):
    return health.load_failure_line(exc, mask, hld_logic.fetch_failed_text)


IMPLS = [pytest.param(_hld, id="hld_live_error_line"), pytest.param(_health, id="health_load_failure_line")]


@pytest.mark.parametrize("impl", IMPLS)
@pytest.mark.parametrize("bad", NON_STR)
def test_mask_non_string_on_either_call_prints_type_only(impl, bad):
    exc = _Boom(SECRET)
    only_type = hld_logic.fetch_failed_text("_Boom")
    # 第 1 次（型別名）就非字串
    assert impl(exc, lambda _s: bad) == only_type
    # 第 1 次（型別名）非字串、第 2 次（訊息）是字串
    first_bad_calls = []

    def first_bad(s):
        first_bad_calls.append(s)
        return bad if len(first_bad_calls) == 1 else s

    line1 = impl(exc, first_bad)
    assert line1 == only_type and "SECRET" not in line1
    # 第 1 次是字串、第 2 次（訊息）才非字串
    calls = []

    def second_bad(s):
        calls.append(s)
        return s if len(calls) == 1 else bad

    line = impl(exc, second_bad)
    assert line == only_type and "SECRET" not in line


@pytest.mark.parametrize("impl", IMPLS)
def test_mask_returns_exception_instance_not_printed(impl):
    exc = _Boom(SECRET)
    line = impl(exc, lambda _s: exc)
    assert line == hld_logic.fetch_failed_text("_Boom") and "SECRET" not in line


@pytest.mark.parametrize("impl", IMPLS)
@pytest.mark.parametrize("err", [RuntimeError("m"), ValueError("v"), TypeError("t"), KeyError("k")])
def test_mask_raises_prints_type_only_and_does_not_propagate(impl, err):
    def _raiser(_s):
        raise err

    line = impl(_Boom(SECRET), _raiser)
    assert line == hld_logic.fetch_failed_text("_Boom") and "SECRET" not in line


@pytest.mark.parametrize("impl", IMPLS)
def test_empty_string_is_a_string_not_a_failure(impl):
    assert impl(_Boom(SECRET), lambda _s: "") == hld_logic.fetch_failed_text("：")  # 型別名與訊息都被遮成空


@pytest.mark.parametrize("impl", IMPLS)
def test_ok_string_used_with_type_prefix(impl):
    exc = _Boom(SECRET)
    line = impl(exc, lambda s: s.replace("SECRET-1234567890", "***"))
    assert line == hld_logic.fetch_failed_text("_Boom：" + SECRET.replace("SECRET-1234567890", "***"))
