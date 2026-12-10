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
    """全取得（5／5）時 Status Bar 仍無缺口句（行為不變），但側欄計數旁必須標範圍（不含 B 線利率與其他未備項）。"""
    side = chrome.sidebar_status_html(status())
    t = text(side)
    assert "5／5 項已取得" in t
    assert "（5 條主要資料序列；未包含期限利差、信用利差、政策利率及其他未備資料）" in t and "未包含期限利差" in t
    assert "side-status-scope" not in side                      # 原位接字：不新增 data-shell 列
    assert side.count('class="uv3-row"') == 2                    # 資料狀態列＋更新時間列，與改動前相同（不新增 row）
    row = side.split('class="uv3-row"')[1]
    assert "已取得" in row and "未包含期限利差" in row                 # 範圍字與計數在同一列
    assert chrome.status_phrase_html(status()) == ""          # Status Bar 不因此多出句子


def test_sidebar_scope_total_follows_status_total_not_hardcoded():
    assert "（3 條主要資料序列" in text(chrome.sidebar_status_html(status(ok=2, total=3, level="partial")))


def test_sidebar_scope_dropped_is_caught_negative_control(monkeypatch):
    mutated = dict(W.PREVIEW_PENDING_WORDING)
    mutated["side_status_scope"] = dataclasses.replace(mutated["side_status_scope"], text="{total} 條")
    monkeypatch.setattr(W, "PREVIEW_PENDING_WORDING", mutated)
    assert "未包含期限利差" not in text(chrome.sidebar_status_html(status()))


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


def test_sidebar_total_reconciles_with_actual_series_list():
    import types
    from ui_v3.adapters import shell_status
    rows = _domain_rows(("taiex", "sp500", "vix"))
    st = shell_status.from_market_model(types.SimpleNamespace(statuses=rows))
    assert st.total == len(rows) == 3
    assert "（3 條主要資料序列；" in text(chrome.sidebar_status_html(st))


def test_health_scope_n_reconciles_with_actual_rows():
    from ui_v3.pages import settings_health as page
    from ui_v3.viewmodels import settings_health as vm
    keys = tuple(vm.DEFAULT_ROW_CATEGORY)[:4]
    rows = _domain_rows(keys)
    model = vm.build_settings_health(rows, row_category=vm.DEFAULT_ROW_CATEGORY, coverage=vm.PHASE_1A_COVERAGE)
    assert len(model.rows) == len(rows) == 4
    assert "本次 4 條主要資料序列" in text(page.scope_html(model))
