# -*- coding: utf-8 -*-
"""D3④（客戶核准 c7471411671；契約 docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md 第 4 列）：
🌍 市場頁既有 OneBrain 靜態槽位於**頁底**（舊位置：比較圖卡之後、Secondary 卡之前）。只移位，不改內容、不接證據。

舊值→新值：槽在頁面頂層區塊序列中的位置＝「Primary 圖卡之後、Secondary 之前」→「頁面本體最後一個區塊（其後只剩 Shell 共用頁尾 uv3-footer）」。
負控：把槽移回舊位置（合成序列）判定函式必須報出；頁上恰好 1 個槽、仍恆靜態 disabled。
"""
from __future__ import annotations

from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.pages import onebrain_slot

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")
_MARK = f'data-block="{onebrain_slot.SLOT_BLOCK}"'


def slot_position_violations(markdown_values: list) -> list:
    """`markdown_values`＝頁面**頂層**區塊的 HTML 序列（巢狀在 expander／欄內的不算）。槽必須恰好 1 個，且其後只能有 Shell 共用頁尾。"""
    idx = [i for i, v in enumerate(markdown_values) if _MARK in v]
    if len(idx) != 1:
        return [("槽數不是 1", len(idx))]
    after = [v for v in markdown_values[idx[0] + 1:] if "uv3-footer" not in v]
    return [("槽之後還有頁面內容", len(after))] if after else []


def _top_level(at) -> list:
    return [str(c.value) for c in at.main.children.values() if getattr(c, "type", None) == "markdown"]


def _run(monkeypatch):
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(key=ms.KEY), ms.table()))
    return streamlit_testing.AppTest.from_file(APP, default_timeout=60).run()


def test_market_page_onebrain_slot_is_exactly_one_and_last_block(monkeypatch):
    at = _run(monkeypatch)
    assert not at.exception
    values = _top_level(at)
    assert slot_position_violations(values) == []
    slot = next(v for v in values if _MARK in v)
    assert 'data-state="disabled"' in slot and 'role="note"' in slot   # 仍恆靜態「未啟用」


def test_negative_control_slot_in_old_position_is_flagged(monkeypatch):
    at = _run(monkeypatch)
    values = _top_level(at)
    slot = next(v for v in values if _MARK in v)
    values.remove(slot)
    moved = values[:2] + [slot] + values[2:]          # 舊位置（比較圖卡後、Secondary 前的合成版）
    assert slot_position_violations(moved)


def test_negative_control_duplicate_or_missing_slot_is_flagged():
    assert slot_position_violations(["a", "b"])                                  # 沒有槽
    assert slot_position_violations([f"<div {_MARK}>", f"<div {_MARK}>"])        # 兩個槽
