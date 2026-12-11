# -*- coding: utf-8 -*-
"""D4／D5：健康度與側欄資料狀態的涵蓋範圍原位揭露（不新增元件；字樣待 GPT 最終驗收，可原位改字）。"""
from __future__ import annotations

import dataclasses
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ui_v3.pages import chrome  # noqa: E402
from ui_v3.viewmodels import preview_wording as W  # noqa: E402
from ui_v3.viewmodels.shell import LEVEL_OK, ShellStatus  # noqa: E402


def status(ok=5, total=5, level=LEVEL_OK):
    return ShellStatus(level, ok, total, 0, "2026-12-09T17:00:00+00:00", False, "refresh_not_wired")


def text(html):
    return re.sub(r"<[^>]+>", " ", html)


def test_sidebar_all_ok_still_states_scope_next_to_counts():
    """核准設計更動（GPT 12/11 07:41Z／線框 c7613011379）：側欄不再重複計數；只留標明來源範圍的更新時間，計數只在 Status Bar 局部字樣。"""
    side = chrome.sidebar_status_html(status())
    t = text(side)
    assert "5／5" not in t and "項已取得" not in t           # 側欄不重複計數
    assert "市場與利率（局部）" in t and re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", t)     # 更新時間標明來源範圍
    assert side.count('class="uv3-row"') == 1
    assert chrome.status_phrase_html(status()) == ""          # Status Bar 不因此多出句子


def test_sidebar_has_no_unprefixed_counts_for_any_total():
    for ok, total, level in ((2, 3, "partial"), (5, 5, "ok")):
        assert not re.search(r"\d\s*／\s*\d", text(chrome.sidebar_status_html(status(ok=ok, total=total, level=level))))


def test_status_bar_partial_count_carries_scope_prefix_and_local_note():
    html = text(chrome.status_bar_html(status(ok=2, total=3, level="partial")))
    assert "市場與利率（局部）" in html and "本次局部狀態" in html and "2／3" in html


def test_sidebar_total_reconciles_with_actual_series_list():
    import types
    from ui_v3.adapters import shell_status
    rows = _domain_rows(("taiex", "sp500", "vix"))
    st = shell_status.from_market_model(types.SimpleNamespace(statuses=rows))
    assert st.total == len(rows) == 3
    assert "3" in text(chrome.status_bar_html(st)) or st.level == "ok"     # 分母由實際序列清單決定（Status Bar 於缺口時才寫計數）


def test_health_scope_wording_names_b_line_rates_outside_count():
    s = W.text("health_scope", n=5)
    assert s == ("涵蓋範圍：市場與利率（本次 5 條主要資料序列；未包含期限利差、信用利差、政策利率及其他未備資料）。"
                 "不是全站資料健康度。")


# ── n／total 與「實際序列清單」對帳（GPT #1296 c7574517829）──────────────────────────
def _domain_rows(keys):
    from ui_v3.viewmodels.market_page import DomainStatus
    from ui_v3.viewmodels.common import STATUS_OK
    return tuple(DomainStatus(k, f"{k}_label", STATUS_OK, None, "src", "2026-12-09", "2026-12-09T17:00:00+00:00")
                 for k in keys)


def test_health_scope_n_reconciles_with_actual_rows():
    from ui_v3.pages import settings_health as page
    from ui_v3.viewmodels import settings_health as vm
    keys = tuple(vm.DEFAULT_ROW_CATEGORY)[:4]
    rows = _domain_rows(keys)
    model = vm.build_settings_health(rows, row_category=vm.DEFAULT_ROW_CATEGORY, coverage=vm.PHASE_1A_COVERAGE)
    assert len(model.rows) == len(rows) == 4
    assert "本次 4 條主要資料序列" in text(page.scope_html(model))
