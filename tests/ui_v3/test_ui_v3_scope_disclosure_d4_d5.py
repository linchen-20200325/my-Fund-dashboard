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
    assert "（5 條主要序列；B 線利率與其他未備資料不在計數內）" in t and "B 線利率" in t
    assert "side-status-scope" not in side                      # 原位接字：不新增 data-shell 列
    assert side.count('class="uv3-row"') == 2                    # 資料狀態列＋更新時間列，與改動前相同（不新增 row）
    row = side.split('class="uv3-row"')[1]
    assert "已取得" in row and "B 線利率" in row                 # 範圍字與計數在同一列
    assert chrome.status_phrase_html(status()) == ""          # Status Bar 不因此多出句子


def test_sidebar_scope_total_follows_status_total_not_hardcoded():
    assert "（3 條主要序列" in text(chrome.sidebar_status_html(status(ok=2, total=3, level="partial")))


def test_sidebar_scope_dropped_is_caught_negative_control(monkeypatch):
    mutated = dict(W.PREVIEW_PENDING_WORDING)
    mutated["side_status_scope"] = dataclasses.replace(mutated["side_status_scope"], text="{total} 條")
    monkeypatch.setattr(W, "PREVIEW_PENDING_WORDING", mutated)
    assert "B 線利率" not in text(chrome.sidebar_status_html(status()))


def test_health_scope_wording_names_b_line_rates_outside_count():
    s = W.text("health_scope", n=5)
    assert "B 線利率" in s and "期限利差" in s and "信用利差" in s and "政策利率" in s and "不在計數內" in s
    assert "不是全站資料健康度" in s
