# -*- coding: utf-8 -*-
"""⚙️ 篩選／紀錄兩區骨架（AI2 採 (B)）：只有標題＋空態句，全為 pending Copy（待核、不合併）；不掛四軸卡、不接資料、無數字。"""
from __future__ import annotations

import re

import pytest

from ui_v3.pages import settings_health as page
from ui_v3.viewmodels import preview_wording as W

KEYS = ("zone_filter_title", "zone_filter_empty", "zone_log_title", "zone_log_empty")


def test_copy_is_pending_and_centralised():
    for k in KEYS:
        assert k in W.PREVIEW_PENDING_WORDING
    src = open(page.__file__, encoding="utf-8").read()
    assert not re.search(r"逐項篩選|取數與分析紀錄|尚無紀錄|篩選條件尚未開放", src)       # 字樣只在 preview_wording.py 一處


@pytest.mark.parametrize("zone,t,e", [("filter", "zone_filter_title", "zone_filter_empty"), ("log", "zone_log_title", "zone_log_empty")])
def test_zone_html_has_title_and_empty_only_no_numbers(zone, t, e):
    html = page.zone_html(zone, t, e)
    assert f'data-zone="{zone}"' in html and html.count("data-pending-wording") == 2
    text = re.sub(r"<[^>]+>", "", html)
    assert not re.search(r"\d", text)                                             # 沒有筆數／比例；缺值不寫 0
    assert "<input" not in html and "<select" not in html


def test_zones_render_in_settings_page_between_rows_and_appearance(monkeypatch):
    from test_ui_v3_settings_health_page import Env
    env = Env(monkeypatch)
    at = env.session()
    env.visit(at, "set")
    assert not at.exception
    html = "".join(m.value for m in at.markdown)
    i_f, i_l, i_a = html.index('data-zone="filter"'), html.index('data-zone="log"'), html.index('data-appearance="title"')
    assert i_f < i_l < i_a
    assert html.count('data-zone="filter"') == 1 and html.count('data-zone="log"') == 1
    for k in KEYS:
        assert f'data-pending-wording="{k}"' in html


def test_render_order_in_source():
    src = open(page.__file__, encoding="utf-8").read()
    body = src[src.index("def render(model"):]
    assert body.index("render_zones()") < body.index("render_appearance()")


def test_zone_candidate_wording_is_exact():
    """G1 Low：鎖精確候選字樣（Copy 待核；本人裁定改字時此斷言隨之更新）。"""
    expected = {"zone_filter_title": "逐項篩選", "zone_filter_empty": "篩選條件尚未開放",
                "zone_log_title": "取數與分析紀錄", "zone_log_empty": "紀錄功能尚未開放"}
    for k, v in expected.items():
        assert W.text(k) == v, k
