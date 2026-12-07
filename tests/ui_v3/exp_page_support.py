# -*- coding: utf-8 -*-
"""🔍 頁 AppTest 的共用小工具（不是測試檔）。由已退役的 FAKE 頁測試檔 `test_ui_v3_exp_fake_mount_apptest.py` 抽出、**行為逐字不變**：
`submit`（送出單檔查詢）、`exp_key_ok`／`exp_keys`（🔍 的 session 鍵只准 `fl_` 系，外加精確等於 `ob_bundle` 的單一共用根鍵）。"""
from __future__ import annotations

from test_ui_v3_settings_health_page import PAGE_KEY
from ui_v3.pages import exp_lookup as page

_THEME_KEY = "ui_v3_theme_mode"   # Shell 擁有的外觀偏好鍵（客戶 2026-12-07 核准 #1296 c7477770308 S1；字面常數，不從 theme_pref 推導）
_SHADOW_PREFIX = "uv3_keep__"   # filter_keep 影子鍵前綴（字面常數，不從模組推導）
_OB_ROOT_KEY = "ob_bundle"   # 唯一的共用根鍵例外（總管 #7298684418）；刻意寫成字面常數，不從 root 模組推導


def submit(at, code: str):
    at.text_input(key=page.KEY_INPUT).set_value(code)
    at.button[0].click()
    return at.run()


def exp_key_ok(k: str) -> bool:
    """🔍 的 session 鍵只准 `fl_` 系，外加**精確等於** `ob_bundle` 的單一共用根鍵與**精確等於** `ui_v3_theme_mode` 的 Shell 外觀偏好鍵（不是前綴、不是大小寫變體）。
    old→new（D3 暗色切片）：舊＝只有 fl_ 系＋ob_bundle；新＝再加 Shell 擁有的單一外觀鍵（`app_preview.main()` 每次渲染經 `theme_pref.resolve_theme` 寫入）；其餘鍵仍一律不准。"""
    if k.startswith(_SHADOW_PREFIX):   # old→new（D-F3 接線）：filter_keep 影子鍵＝固定前綴＋「本頁合法 fl_ 鍵」；不是任意 `uv3_keep__*`，也不巢狀
        inner = k[len(_SHADOW_PREFIX):]
        return inner.startswith("fl_") and not inner.startswith(_SHADOW_PREFIX)
    return k.startswith(("fl_", "FormSubmitter:fl_")) or k in (_OB_ROOT_KEY, _THEME_KEY)


def exp_keys(at) -> set:
    return {k for k in at.session_state.filtered_state if k != PAGE_KEY}
