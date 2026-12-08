# -*- coding: utf-8 -*-
"""D3③（客戶核准 c7471411671；契約 docs/design/new_ui2_s0_visual_nav_amendment_2026_12_07.md 第 3 列）：
🌍 市場主圖 8 欄；既有 MKT-1～3 依據卡移右 4 欄，**只移位**（不新增內容／來源；docs/v2/81 不改）。

舊值→新值：依據卡在 Secondary 之後、整列三欄（全寬）→ 頂層兩欄 [8, 4]：左（圖卡、Secondary）／右（依據卡註記＋三張卡垂直堆疊，順序不變）。
（2026-12-08 校正文件落差：OneBrain 靜態槽原寫在左欄，D3④ 之後已移到**頁底全寬單一槽、位於兩欄之後**，不在任何欄內；槽的位置由 `test_ui_v3_mkt_onebrain_slot_page_bottom.py` 與 `test_ui_v3_market_guard_gaps_layout_browser.py` 守住，本檔只管 8:4 兩欄。）
手機（Streamlit 欄在窄寬堆疊）DOM 順序＝左→右＝圖卡→Secondary→依據卡，與舊單欄順序相同。
判定函式 `layout_violations(top, evidence_codes)`；負控餵錯誤結構必須報出。
"""
from __future__ import annotations

from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")
_EXPECT_CODES = ("MKT-1", "MKT-2", "MKT-3")


def layout_violations(columns: list) -> list:
    """`columns`＝頂層欄清單 [(權重, 其內 data-card 代碼清單, 其內是否含 uv3-chart 圖)]（巢狀的 Secondary 欄不算頂層）。"""
    out = []
    if len(columns) != 2:
        return [("頂層欄數不是 2", len(columns))]
    (w_main, codes_main, chart_main), (w_side, codes_side, chart_side) = columns
    if abs(w_main - 8 / 12) > 1e-6 or abs(w_side - 4 / 12) > 1e-6:
        out.append(("欄寬不是 8:4", w_main, w_side))
    if not chart_main or chart_side:
        out.append(("主圖不在左 8 欄",))
    if tuple(c for c in codes_side if c in _EXPECT_CODES) != _EXPECT_CODES:
        out.append(("依據卡不在右欄或順序改變", codes_side))
    if any(c in _EXPECT_CODES for c in codes_main):
        out.append(("依據卡殘留在左欄", codes_main))
    return out


def _codes(node) -> list:
    import re
    found = []
    for c in getattr(node, "children", {}).values():
        if getattr(c, "type", None) == "markdown":
            found += re.findall(r'data-card="(MKT-\d)"', str(c.value))
        found += _codes(c)
    return found


def _has_chart(node) -> bool:
    return any((getattr(c, "type", None) == "markdown" and "uv3-chart" in str(c.value)) or _has_chart(c) for c in getattr(node, "children", {}).values())


def _top_columns(at) -> list:
    """頁面頂層（at.main 直屬）中，子節點全是 column 的容器＝頂層欄列；巢狀在欄內的 Secondary 欄不算。回傳第一個含 ≥2 欄者。"""
    for box in at.main.children.values():
        kids = list(getattr(box, "children", {}).values())
        if len(kids) >= 2 and all(getattr(k, "type", None) == "column" for k in kids):
            return [(k.proto.weight, _codes(k), _has_chart(k)) for k in kids]
    return []


def _run(monkeypatch):
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(key=ms.KEY), ms.table()))
    return streamlit_testing.AppTest.from_file(APP, default_timeout=60).run()


def test_market_page_is_8_4_with_evidence_cards_in_the_right_column_unchanged_in_order(monkeypatch):
    at = _run(monkeypatch)
    assert not at.exception
    top = _top_columns(at)
    assert layout_violations(top) == [], top


def test_negative_controls_wrong_layouts_are_flagged():
    ok = [(2 / 3, [], True), (1 / 3, list(_EXPECT_CODES), False)]
    assert layout_violations(ok) == []
    assert layout_violations([(0.5, [], True), (0.5, list(_EXPECT_CODES), False)])                 # 不是 8:4
    assert layout_violations([(2 / 3, list(_EXPECT_CODES), True), (1 / 3, [], False)])             # 依據卡仍在左
    assert layout_violations([(2 / 3, [], False), (1 / 3, list(_EXPECT_CODES), True)])             # 圖在右
    assert layout_violations([(2 / 3, [], True), (1 / 3, ["MKT-2", "MKT-1", "MKT-3"], False)])     # 順序被改
    assert layout_violations([(1.0, [], True)])                                                    # 單欄（舊版）
