# -*- coding: utf-8 -*-
"""🎯 標的頁的 OneBrain 靜態槽在**頁底**（「依條件篩選」區塊之後），每個頁面狀態恆有唯一一個（r06 §2／S0 §2 第4列；
原 GPT 核准線框 #1296 c7579910103／c7580081764 的位置規則不變）。內容、字樣不變；不新增按鈕／資料／AI 呼叫。

位置規則：槽在頂層區塊序列的位置＝「頁面本體最後一個區塊」。共用槽 `onebrain_slot_html` 與 📊 市場頁同一個函式（SLOT_BLOCK 相同），順序判定邏輯同 mkt 頁測試。
負控：槽移回舊位置（合成序列）必須報出；槽恆靜態 disabled。
"""
from __future__ import annotations

import pathlib

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from ui_v3.pages import onebrain_slot

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_MARK = f'data-block="{onebrain_slot.SLOT_BLOCK}"'

_PRE = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})\n"
        "import ui_v3_fixtures.exp_lookup_fake as fake\nfrom ui_v3.adapters.exp_nav import load_exp_nav\n"
        "from ui_v3.adapters.fund_lookup import lookup_fund\nfrom ui_v3.pages import exp_lookup as R\n")
_RESULT = _PRE + "R.render_card(lookup_fund(fake.make_loader(), 'FAKE-ZZC3A'), nav=load_exp_nav(fake.make_nav_loader(), 'FAKE-ZZC3A'))\n"
_NO_NAV = _PRE + "R.render_card(lookup_fund(fake.make_loader(), 'FAKE-ZZC3A'))\n"
_NOT_RESULT = _PRE + "R.render_card(lookup_fund(fake.make_loader(), 'NOT-A-REAL-CODE'), nav=load_exp_nav(fake.make_nav_loader(), 'FAKE-ZZC3A'))\n"


def slot_position_violations(values: list) -> list:
    idx = [i for i, v in enumerate(values) if _MARK in v]
    if len(idx) != 1:
        return [("槽數不是 1", len(idx))]
    after = [v for v in values[idx[0] + 1:] if "uv3-footer" not in v]
    return [("槽之後還有頁面內容", len(after))] if after else []


def _top_level(at) -> list:
    return [str(c.value) if getattr(c, "type", None) == "markdown" else f"<type:{getattr(c, 'type', '?')}>"
            for c in at.main.children.values()]


def _run(script):
    return streamlit_testing.AppTest.from_string(script, default_timeout=60).run()


def test_result_state_slot_is_exactly_one_and_last_block():
    at = _run(_RESULT)
    assert not at.exception
    values = _top_level(at)
    assert slot_position_violations(values) == []
    slot = next(v for v in values if _MARK in v)
    assert 'data-state="disabled"' in slot and 'role="note"' in slot   # 仍恆靜態「未啟用」
    assert len(values) > 2 and any(v.startswith("<type:") or "data-block" in v for v in values[:-1])   # 槽之前確有其他區塊


@pytest.mark.parametrize("script", [_RESULT, _NO_NAV, _NOT_RESULT], ids=["result", "nav_none", "non_result"])
def test_slot_is_always_present_exactly_once_and_last_in_every_state(script):
    """r06 §2／S0 §2 第4列：每個投資頁頁底恆有唯一靜態槽——不依查詢狀態（RESULT／尚未查詢／查無）也不依 nav 有無。"""
    at = _run(script)
    assert not at.exception
    values = _top_level(at)
    assert sum(_MARK in v for v in values) == 1
    assert slot_position_violations(values) == []
    slot = next(v for v in values if _MARK in v)
    assert 'data-state="disabled"' in slot and 'role="note"' in slot
    assert values.index(slot) == len(values) - 1                      # 槽＝最後一個區塊（在「依條件篩選」之後）


def test_negative_control_slot_in_old_position_is_flagged():
    values = _top_level(_run(_RESULT))
    slot = next(v for v in values if _MARK in v)
    values.remove(slot)
    moved = values[:1] + [slot] + values[1:]          # 舊位置（查詢卡之後、依條件篩選之前）
    assert moved != values + [slot] and len(values) > 1
    assert slot_position_violations(moved)


def test_negative_control_duplicate_missing_and_trailing_nonmarkdown():
    assert slot_position_violations(["a", "b"])
    assert slot_position_violations([f"<div {_MARK}>", f"<div {_MARK}>"])
    assert slot_position_violations([f"<div {_MARK}>", "<type:expander>"])
