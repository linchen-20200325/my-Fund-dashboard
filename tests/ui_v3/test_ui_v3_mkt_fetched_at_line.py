# -*- coding: utf-8 -*-
"""D3：市場頁「來源與限制」取得時間行與全站同一實作（`chrome.format_taipei`）；不帶時區／壞字串不原樣輸出、不 raise。"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ui_v3.pages import chrome, mkt  # noqa: E402


def text(html):
    return re.sub(r"<[^>]+>", "", html)


def line(stamp):
    return mkt._fetched_at_line_html("加權指數", stamp)


def test_aware_z_converted_to_taipei():
    assert "2026-12-10 01:00（台北時間）" in line("2026-12-09T17:00:00Z")


def test_aware_offset_converted_to_taipei():
    assert "2026-12-09 20:30（台北時間）" in line("2026-12-09T12:30:00+00:00")


def test_same_result_as_chrome_format_taipei():
    for stamp in ("2026-12-09T17:00:00Z", "2026-06-01T00:00:00+08:00", "2026-12-31T23:59:00-05:00"):
        assert chrome.format_taipei(stamp, full=True) in line(stamp)


def test_naive_not_echoed_and_marked_undetermined():
    out = line("2026-12-09T17:00:00")
    assert "2026-12-09T17:00:00" not in out
    assert 'data-status-key="undetermined"' in out


def test_undetermined_never_carries_taipei_suffix_but_aware_always_does():
    """AI2 退修：無法判定的值不得被標成「台北時間」（誤標）；tz-aware 時逐字不變、仍帶後綴。"""
    for bad in ("2026-12-09T17:00:00", "garbage", ""):
        assert "台北時間" not in text(line(bad)), bad
    for ok in ("2026-12-09T17:00:00Z", "2026-12-09T12:30:00+00:00"):
        assert text(line(ok)).rstrip().endswith("（台北時間）"), ok


def test_garbage_does_not_raise_and_not_echoed():
    out = line("garbage<script>")
    assert "garbage" not in out and "<script>" not in out
    assert 'data-status-key="undetermined"' in out


def test_no_private_taipei_implementation_left():
    assert not hasattr(mkt, "_taipei")
