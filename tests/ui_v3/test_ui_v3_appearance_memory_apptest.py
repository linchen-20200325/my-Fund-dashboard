# -*- coding: utf-8 -*-
"""D3 暗色切片：外觀偏好記憶的**應用層**行為（AppTest；客戶核准 #1296 c7477770308；G c7477543523 八條中的 (1)(3)(4)(7)(8-rerun/首繪)）。

`theme_pref` 的純邏輯單元測試在 `test_ui_v3_shell_theme_pref.py`；本檔驗證「掛到 `app_preview.main()` 之後」的真實行為：
- 網址 `?theme=dark` → 第一次渲染就是暗色（首繪不先淺後深）；沒有參數／非法值／重複鍵／大小寫不符／超長 → 淺色、不報錯、原值不出現在畫面；
- 只讀寫 `theme` 一個鍵：其他網址鍵（含 OAuth 的 `code`／`state`／`scope`）不被讀、不被新增、不被複製、不被刪除；
- 暗色時網址有 `theme=dark`；切回明亮後網址沒有 `theme`；清掉網址（模擬 OAuth 成功後清參數）後，下一次渲染由 session 重新鏡像；
- 模式只影響外觀：兩種模式下頁面文字（資料、狀態）完全相同。
真瀏覽器（刷新、換頁、新分頁）見 `test_ui_v3_appearance_memory_browser.py`。
"""
from __future__ import annotations

from pathlib import Path

import pytest

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

import market_stubs as ms
from ui_v3.adapters import market_page as adapter
from ui_v3.design import tokens
from ui_v3.shell import theme_pref

APP = str(Path(__file__).resolve().parents[2] / "ui_v3" / "app_preview.py")
_DARK_BG = tokens.PALETTE_DARK["color.page.bg"]
_LIGHT_BG = tokens.PALETTE["color.page.bg"]


def _run(monkeypatch, params=None):
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(key=ms.KEY), ms.table()))
    at = streamlit_testing.AppTest.from_file(APP, default_timeout=60)
    for k, v in (params or {}).items():
        at.query_params[k] = v
    return at.run()


def _param(at, key):
    """AppTest 的 query_params 取值是 list（同一鍵可重複）；單一值取唯一元素。"""
    v = at.query_params[key]
    return v[0] if isinstance(v, list) and len(v) == 1 else v


def _css_text(at) -> str:
    return "".join(str(m.value) for m in at.markdown if "<style>" in str(m.value))


def _is_dark(at) -> bool:
    css = _css_text(at)
    return f"background:{_DARK_BG}" in css and f"background:{_LIGHT_BG}" not in css.split("[data-testid=\"stHeader\"]")[0]


def _visible_text(at) -> str:
    import re
    return re.sub(r"<style>.*?</style>", "", "".join(str(m.value) for m in at.markdown), flags=re.S)


def test_default_is_light_and_url_stays_clean(monkeypatch):
    at = _run(monkeypatch)
    assert not at.exception and not _is_dark(at)
    assert tokens.active_mode() == "light"                      # 渲染結束已 reset，不殘留
    assert "theme" not in at.query_params


def test_url_dark_renders_dark_on_first_paint_and_keeps_param(monkeypatch):
    at = _run(monkeypatch, {"theme": "dark"})
    assert not at.exception and _is_dark(at)
    assert _param(at, "theme") == "dark"
    assert at.session_state[theme_pref.THEME_SESSION_KEY] == "dark"
    assert tokens.active_mode() == "light"                      # 不污染下一次 run


_ILLEGAL = ["DARK", "Dark", " dark", "dark ", "darkk", "x" * 5000, "", "<b>ZQXJ-echo</b>", "dark;color:ZQXJ", "1", "true"]


@pytest.mark.parametrize("raw", _ILLEGAL)
def test_illegal_values_fail_closed_to_light_without_error(monkeypatch, raw):
    at = _run(monkeypatch, {"theme": raw})
    assert not at.exception and not _is_dark(at)
    assert "theme" not in at.query_params                       # 非法值被清掉（鏡像只留淺色＝沒有參數）


@pytest.mark.parametrize("raw", ["<b>ZQXJ-echo</b>", "dark;color:ZQXJ", "ZQXJ" * 300])
def test_illegal_raw_value_is_never_echoed_into_page_css_or_text(monkeypatch, raw):
    at = _run(monkeypatch, {"theme": raw})
    page_html = _css_text(at) + _visible_text(at) + "".join(str(e.value) for e in at.exception)
    assert "ZQXJ" not in page_html, "原始值不得回顯到畫面／CSS／錯誤"


def test_duplicate_theme_keys_fail_closed(monkeypatch):
    monkeypatch.setattr(adapter, "load", lambda sources: (ms.view(key=ms.KEY), ms.table()))
    at = streamlit_testing.AppTest.from_file(APP, default_timeout=60)
    at.query_params["theme"] = ["dark", "light"]
    at.run()
    assert not at.exception and not _is_dark(at)


def test_only_the_theme_key_is_touched_and_oauth_params_are_never_copied_or_added(monkeypatch):
    # 淺色＋OAuth 參數：theme_pref 只能碰 theme，code／state／scope 原樣不動、不新增任何鍵
    at = _run(monkeypatch, {"code": "c0de", "state": "st4te", "scope": "s", "foo": "bar"})
    assert not at.exception and not _is_dark(at)
    assert {k: _param(at, k) for k in ("code", "state", "scope", "foo")} == {"code": "c0de", "state": "st4te", "scope": "s", "foo": "bar"}
    assert "theme" not in at.query_params
    # 暗色＋其他鍵：只新增／保留 theme，其他鍵不變
    at2 = _run(monkeypatch, {"theme": "dark", "code": "c0de", "state": "st4te", "foo": "bar"})
    assert _is_dark(at2) and _param(at2, "theme") == "dark"
    assert {k: _param(at2, k) for k in ("code", "state", "foo")} == {"code": "c0de", "state": "st4te", "foo": "bar"}
    assert sorted(at2.query_params.keys()) == ["code", "foo", "state", "theme"]


def test_oauth_style_param_clear_is_remirrored_from_session_on_next_render(monkeypatch):
    at = _run(monkeypatch, {"theme": "dark"})
    assert _is_dark(at)
    at.query_params.clear()                                     # 模擬 OAuth 成功後清掉全部網址參數
    at.run()
    assert _is_dark(at), "S1 session_state 仍記得；清參數後下一次渲染不得掉回明亮"
    assert _param(at, "theme") == "dark"                   # 下一次渲染把偏好重新鏡像回網址（只寫 theme）
    assert sorted(at.query_params.keys()) == ["theme"]


def test_appearance_radio_switches_and_mirrors_url_both_ways(monkeypatch):
    # 設定頁在 AppTest 無法換頁；直接以 set_theme 驗證 S1／S2 的雙向鏡像與下一次渲染的模式
    at = _run(monkeypatch)
    assert not _is_dark(at)
    theme_pref.set_theme(at.session_state, at.query_params, "dark")
    at.run()
    assert _is_dark(at) and _param(at, "theme") == "dark"
    theme_pref.set_theme(at.session_state, at.query_params, "light")
    at.run()
    assert not _is_dark(at) and "theme" not in at.query_params


def test_mode_changes_appearance_only_page_text_and_structure_are_identical(monkeypatch):
    import re
    plain = lambda at: re.sub(r"<[^>]*>", "", _visible_text(at))     # 去掉標籤與屬性（圖表線色 hex 屬於外觀），只比人看得到的文字
    light, dark = _run(monkeypatch), _run(monkeypatch, {"theme": "dark"})
    assert plain(light) == plain(dark) and len(plain(light)) > 200, "兩種模式的頁面文字（資料、狀態、字樣）必須完全相同"
    assert [type(c).__name__ for c in light.main] == [type(c).__name__ for c in dark.main]


def test_negative_control_is_dark_detector_actually_distinguishes_modes(monkeypatch):
    """負控：偵測器本身必須能分辨——暗色頁的暗色底存在、明亮頁沒有；否則上面所有「是暗色／不是暗色」斷言都可能空轉。"""
    assert _DARK_BG not in _css_text(_run(monkeypatch)) and _DARK_BG in _css_text(_run(monkeypatch, {"theme": "dark"}))
