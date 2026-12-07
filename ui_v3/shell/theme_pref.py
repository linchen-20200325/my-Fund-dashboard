# -*- coding: utf-8 -*-
"""☀️／🌙 外觀偏好「記憶」純邏輯（客戶 2026-12-07 D3 核准；**隔離、未掛載**：沒有任何頁面或導覽呼叫它）。

只做客戶 D3 核准的範圍（#1296 c7477770308，部分取代 DEC-2026-11-11-03 G2 的 session-only）：
- **S1**：`session_state`（跨頁存活的底）＋ **S2**：單一網址鍵 `theme` 的鏡像（同網址刷新／書籤可保留）。
- 呼叫端把 `st.session_state`、`st.query_params` **當參數注入**；本檔不 import streamlit、不 import 任何其他模組（只有標準函式庫的型別）。

G c7477543523 八條必備（逐條落實，各有測試鎖）：
1. 只接受字面 `light`／`dark`（小寫、單一值）；其餘（非法、大小寫不符、空白、超長、重複鍵、非字串）一律 **fail closed＝淺色**，**不報錯**。
2. **原始值永不回顯**：本檔沒有 f-string、沒有 `%`／`.format`、沒有 logging、沒有 print、沒有 raise 帶值；回傳值只可能是兩個常數字串之一。
3. **只讀寫 `theme` 一個網址鍵**：不列舉、不計數、不迭代網址參數（測試以會對「碰到其他鍵／迭代」拋錯的假映射鎖定）。
4. 不新增其他網址偏好或資料；不碰 OAuth 參數（`code`／`state`／`scope`…）——本檔不認識它們。
5. 不寫 cookie／localStorage、無 JS／custom component、無新依賴、不寫帳號／Sheet／外部儲存（AST 鎖：import 只能是 `__future__`／`dataclasses`／`typing`）。
6. 誠實限制（供說明字樣用，**字樣本身待客戶核**）：只有「同網址刷新／書籤」會保留；**非永久、非跨裝置**；沒有參數的新分頁預設淺色；
   換頁（`st.page_link` 預設清空網址參數）後，S1 仍記得，下一次渲染才把偏好**重新寫回**網址——**換頁後立刻刷新可能回到淺色**（尚待實測，NOT VERIFIED）。
7. 惡意值與其他網址鍵負控：見測試。
8. AppTest／真瀏覽器的換頁、刷新、新分頁、OAuth 清參數四情境與 rerun／首繪：**本檔沒有驗證**（純邏輯單元測試只證映射正確）；寫入是否額外觸發 rerun：NOT VERIFIED。

解析順序（`resolve_theme`）：
- 這個 session 還沒有偏好（剛開啟／剛刷新）→ 讀網址：單一合法值就採用；沒有參數＝淺色（預設）；非法＝淺色（fail closed）。
- session 已有偏好 → **以 session 為準**（它跨頁存活）；網址只是鏡像，不一致時把網址改成 session 的值。
- 鏡像只寫 `theme` 一個鍵：深色 → `theme=dark`；淺色 → **刪除** `theme`（沒有參數就是預設淺色，不在網址留多餘值；非法值也因此被清掉）。

本檔**不**決定任何顏色、字樣或版面（那些屬色票／UI 批與客戶核准的文案）；「外觀≠資料≠已授權」：偏好只影響外觀，不改任何資料、金融語意或 `STATUS_TONES`。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

__all__ = (
    "MODE_LIGHT", "MODE_DARK", "MODES", "DEFAULT_MODE", "THEME_QUERY_KEY", "THEME_SESSION_KEY",
    "SOURCE_SESSION", "SOURCE_URL", "SOURCE_DEFAULT", "SOURCE_FAIL_CLOSED",
    "ThemeResolution", "parse_mode", "read_url_mode", "resolve_theme", "set_theme",
)

MODE_LIGHT = "light"
MODE_DARK = "dark"
MODES = (MODE_LIGHT, MODE_DARK)
DEFAULT_MODE = MODE_LIGHT
THEME_QUERY_KEY = "theme"                 # 網址上**唯一**會讀寫的鍵
THEME_SESSION_KEY = "ui_v3_theme_mode"    # session_state 的鍵（ui_v3 自己的名字空間；不與網址鍵同名）

SOURCE_SESSION = "session"          # 沿用 session 內已有的偏好
SOURCE_URL = "url"                  # session 沒有偏好、網址有單一合法值
SOURCE_DEFAULT = "default"          # 兩邊都沒有 → 預設淺色
SOURCE_FAIL_CLOSED = "fail_closed"  # 網址有值但不合法 → 淺色（不回顯值）

_MAX_LEN = max(len(m) for m in MODES)   # 超過合法值最大長度的字串不進比對


@dataclass(frozen=True)
class ThemeResolution:
    """`mode` 只可能是 `light`／`dark`；`source` 只說「從哪來」，**不帶任何原始值**。"""

    mode: str
    source: str

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError("mode 不在允許的兩個值內")
        if self.source not in (SOURCE_SESSION, SOURCE_URL, SOURCE_DEFAULT, SOURCE_FAIL_CLOSED):
            raise ValueError("source 不在允許的集合內")


def parse_mode(raw: Any) -> Optional[str]:
    """單一原始值 → `light`／`dark`；任何不合法的輸入（非字串、大小寫不符、空白、超長…）回 `None`。永不拋錯、永不回傳原值。"""
    if type(raw) is not str:           # str 子類別、bytes、數字、清單、None 一律不收
        return None
    if len(raw) > _MAX_LEN:
        return None
    for mode in MODES:
        if raw == mode:
            return mode                # 回傳的是我們自己的常數，不是 raw
    return None


def read_url_mode(params: Any) -> Optional[str]:
    """讀網址 `theme` 鍵（**只**碰這一個鍵）：單一合法值 → `light`／`dark`；沒有參數、重複鍵、非法值 → `None`。"""
    state, mode = _probe(params)
    return mode if state == _VALID else None


_ABSENT, _VALID, _INVALID = "absent", "valid", "invalid"


def _probe(params: Any):
    """(狀態, 模式)：只用 `THEME_QUERY_KEY` 這一個鍵；先用 `get_all`（Streamlit 的 QueryParams 有），沒有再用 `get`。"""
    getter = getattr(params, "get_all", None)
    if callable(getter):
        values = getter(THEME_QUERY_KEY)
    else:
        one = params.get(THEME_QUERY_KEY)
        values = [] if one is None else (list(one) if type(one) in (list, tuple) else [one])
    if type(values) is not list:
        return _INVALID, None
    if not values:
        return _ABSENT, None
    if len(values) != 1:               # 重複鍵：不挑一個，fail closed
        return _INVALID, None
    mode = parse_mode(values[0])
    return (_VALID, mode) if mode is not None else (_INVALID, None)


def _mirror(params: Any, mode: str, url_state: str, url_mode: Optional[str]) -> None:
    """把網址調成 `mode` 的鏡像；只動 `theme` 一個鍵，且只在需要時才寫（避免多餘 rerun）。"""
    if mode == MODE_DARK:
        if not (url_state == _VALID and url_mode == MODE_DARK):
            params[THEME_QUERY_KEY] = MODE_DARK
    elif url_state != _ABSENT:         # 淺色＝沒有參數；合法的 light、非法值、重複鍵都清掉
        del params[THEME_QUERY_KEY]


def resolve_theme(session: Any, params: Any) -> ThemeResolution:
    """每次渲染呼叫一次：決定目前模式，並把 session 與網址對齊。`session`＝`st.session_state`、`params`＝`st.query_params`（皆為注入）。"""
    url_state, url_mode = _probe(params)
    held = parse_mode(session.get(THEME_SESSION_KEY))      # session 內的值也要驗（可能被別處寫壞）
    if held is not None:
        mode, source = held, SOURCE_SESSION
    elif url_state == _VALID:
        mode, source = url_mode, SOURCE_URL
    elif url_state == _INVALID:
        mode, source = DEFAULT_MODE, SOURCE_FAIL_CLOSED
    else:
        mode, source = DEFAULT_MODE, SOURCE_DEFAULT
    session[THEME_SESSION_KEY] = mode
    _mirror(params, mode, url_state, url_mode)
    return ThemeResolution(mode=mode, source=source)


def set_theme(session: Any, params: Any, mode: Any) -> ThemeResolution:
    """使用者按了切換：寫 session，再鏡像到網址。`mode` 不合法一律當淺色（fail closed、不報錯、不回顯）。"""
    chosen = parse_mode(mode)
    final = chosen if chosen is not None else DEFAULT_MODE
    url_state, url_mode = _probe(params)
    session[THEME_SESSION_KEY] = final
    _mirror(params, final, url_state, url_mode)
    return ThemeResolution(mode=final, source=SOURCE_SESSION if chosen is not None else SOURCE_FAIL_CLOSED)
