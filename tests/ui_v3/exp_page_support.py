# -*- coding: utf-8 -*-
"""🔍 頁 AppTest 的共用小工具（不是測試檔）。由已退役的 FAKE 頁測試檔 `test_ui_v3_exp_fake_mount_apptest.py` 抽出、**行為逐字不變**：
`submit`（送出單檔查詢）、`exp_key_ok`／`exp_keys`（🔍 的 session 鍵只准 `fl_` 系，外加精確等於 `ob_bundle` 的單一共用根鍵）。"""
from __future__ import annotations

from test_ui_v3_settings_health_page import PAGE_KEY
from ui_v3.pages import exp_lookup as page

_OB_ROOT_KEY = "ob_bundle"   # 唯一的共用根鍵例外（總管 #7298684418）；刻意寫成字面常數，不從 root 模組推導


def submit(at, code: str):
    at.text_input(key=page.KEY_INPUT).set_value(code)
    at.button[0].click()
    return at.run()


def exp_key_ok(k: str) -> bool:
    """🔍 的 session 鍵只准 `fl_` 系，外加**精確等於** `ob_bundle` 的單一共用根鍵（不是前綴、不是大小寫變體）。"""
    return k.startswith(("fl_", "FormSubmitter:fl_")) or k == _OB_ROOT_KEY


def exp_keys(at) -> set:
    return {k for k in at.session_state.filtered_state if k != PAGE_KEY}
