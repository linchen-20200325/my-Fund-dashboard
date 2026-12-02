# -*- coding: utf-8 -*-
"""離線示範掛載的**未授權模式拒絕**負控（只增不減；總管 #7337413742 要求保留的負控中，原件沒有各自獨立測試的兩條）。

1. `data_mode="offline_demo"` 只能用在**已掛載**的頁（未掛載的頁沒有畫面可示範）→ 其他組合建構時就 `ValueError`。
2. 🤖 在 Phase 7 前只能以離線示範掛載：非示範（預設 real、或明給 real）掛載一律 `ValueError`；未知 `data_mode` 也拒。
3. OneBrain 證據輸入器只准 `ui_v3/adapters/onebrain_demo.py` 這**單一精確路徑**匯入：其他 adapters（含名稱相似者）一律違規。
純記憶體內建構／字串掃描；不改任何 repo 檔、不連網。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

import ui_v3_guard_lib as lib  # noqa: E402

from ui_v3.shell import registry  # noqa: E402
from ui_v3.shell.registry import PageSlot  # noqa: E402


def test_offline_demo_mode_is_refused_on_an_unregistered_page():
    with pytest.raises(ValueError):
        PageSlot("ast", "💼 我的資產", False, registry.REASON_WIREFRAME_PENDING, data_mode=registry.DATA_MODE_OFFLINE_DEMO)
    assert PageSlot("ast", "💼 我的資產", True, data_mode=registry.DATA_MODE_OFFLINE_DEMO).registered is True      # 正向對照：已掛載可用


def test_unknown_data_mode_and_non_demo_ai_mount_are_refused():
    for bad in ("live", "demo", "OFFLINE_DEMO", "", None):
        with pytest.raises(ValueError):
            PageSlot("ast", "💼 我的資產", True, data_mode=bad)
    for kwargs in ({}, {"data_mode": registry.DATA_MODE_REAL}):
        with pytest.raises(ValueError):
            PageSlot(registry.AI_SLUG, "🤖 AI 投資總結", True, **kwargs)


@pytest.mark.parametrize("rel", ["ui_v3/adapters/assets_page.py", "ui_v3/adapters/onebrain_demo2.py", "ui_v3/adapters/sub/onebrain_demo.py",
                                 "ui_v3/onebrain_demo.py", "ui_v3/pages/ai.py", "ui_v3/viewmodels/ai_demo.py"])
def test_only_the_single_exact_demo_adapter_may_import_the_onebrain_evidence_input(rel):
    src = "from services.onebrain import evidence_input\n"
    assert lib.import_violations(rel, src), rel
    assert lib.import_violations(lib.ONEBRAIN_DEMO_ADAPTER, src) == []                                   # 正向對照：精確路徑可
