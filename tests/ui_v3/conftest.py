# -*- coding: utf-8 -*-
"""tests/ui_v3 共用：每個測試後把 `ui_v3.app_preview` 的三個來源模式常數還原成進測試前的值。

為什麼需要：`AppTest.from_string(...)` 的腳本會在**同一份已匯入的模組**上改 `AST_SOURCE_MODE`／`AI_SOURCE_MODE`／`EXP_SOURCE_MODE`
（預設已改為 `unwired`＝No-Fake；測舊 FAKE／示範路徑的測試必須明示模式），若沒還原，會把非預設模式洩漏給後面的測試。
只還原這三個常數；不改任何產品行為、不放寬任何斷言。
"""
from __future__ import annotations

import pytest

_NAMES = ("AST_SOURCE_MODE", "AI_SOURCE_MODE", "EXP_SOURCE_MODE")


@pytest.fixture(autouse=True)
def _restore_app_preview_source_modes():
    try:
        import ui_v3.app_preview as mod
    except Exception:   # noqa: BLE001 — 沒有 streamlit 的環境不受影響
        yield
        return
    saved = {name: getattr(mod, name) for name in _NAMES}
    yield
    for name, value in saved.items():
        setattr(mod, name, value)
