# -*- coding: utf-8 -*-
"""跨頁返回「保留原篩選條件」純邏輯（r06 V1.0 必達；AI2 裁定 D-F2＝S1 影子鍵、D-F4＝不要求刷新保留、D-F5＝純函式模組；**隔離、未掛載**）。

為什麼需要（FACT，B 實測 #1296 c7479502849）：`st.page_link` 換頁時，Streamlit 會清掉離開頁面的 **widget key** 狀態，
返回後篩選控件回預設；非 widget 的 session 鍵則存活。做法＝**影子鍵**：
- `remember(session, specs)`：頁面**渲染 widget 之後**呼叫，把 widget 目前的值抄一份到影子鍵（只抄驗證通過的值）。
- `keep(session, specs)`：頁面**渲染 widget 之前**呼叫（widget 實例化之後再寫 key 會被 Streamlit 拒絕）；
  只在「widget key 不在 session、影子鍵在、值通過驗證」時把影子還原成 widget key 的初值。
- `forget(session, keys)`：使用者按「重設」或刪除條件列時清掉影子（否則下次返回會把已清掉的值救回來）。

邊界（逐條有測試鎖）：
1. **只存在該使用者的 session**：不寫網址、cookie、localStorage、Sheet、檔案，不用 JS／custom component、不新增依賴（AST 鎖：import 只能是 `__future__`／`dataclasses`／`typing`）。
2. **刷新不保留**（D-F4）：session 重建＝回預設；本檔不假裝記得更久。
3. **只碰 spec 宣告的 key 與其影子鍵**；不列舉、不迭代、不計數整個 session（測試以會對其他鍵／迭代拋錯的假 session 鎖定）。
4. **還原前必驗證**：值不在原選項集合、型別不符、超長 → 丟棄影子、回預設，**不報錯、不回顯值**（避免 selectbox 因選項已變而拋例外，也避免未驗證的值進頁面）。
5. **原值永不回顯**：沒有 f-string、`%`／`.format`、logging、print；例外訊息只有常數字樣。
6. 驗證器本身出錯（拋例外）＝視為不合法（fail closed），不外洩例外內容。
7. `fl_bc_next`（下一列編號）不進影子：還原 ids 後以 `reconcile_next` 校正為 max(ids)+1，新列不撞舊編號。
8. 範圍（D-F1）以 `recommended_keys()` 為預設（AI2 推薦集合）；**可由呼叫端配置**（傳不同 specs）；漂移守衛測試比對頁面常數。**文案（D-F3）不在本檔**。

不處理（誠實限制）：捲動位置（Streamlit 不還原，需 JS，G2／D3 已禁）；刷新後保留；🌍 三個 radio 與 🎯 動態條件列的真實頁面行為（尚待 AppTest／真瀏覽器，NV）；
`fl_query_input` 是使用者輸入（可能反映關注標的）：預設納入但標為敏感（`include_query_input=False` 可關），值只在 session、有長度上限。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, Optional, Tuple

__all__ = (
    "SHADOW_PREFIX", "shadow_key", "KeepSpec", "keep", "remember", "forget",
    "one_of", "subset_of", "bounded_text", "int_list", "or_none", "recommended_keys", "reconcile_next",
)

SHADOW_PREFIX = "uv3_keep__"   # 影子鍵的名字空間（widget key 一律不得以它開頭）


def shadow_key(key: str) -> str:
    """widget key → 它的影子鍵名。"""
    return SHADOW_PREFIX + key


# ── 驗證器（純函式：吃一個值，回 bool；不拋、不回顯）──────────────────────────────────────────────────
def _same(value: Any, option: Any) -> bool:
    return type(value) is type(option) and value == option      # 嚴格型別：bool 不等於 int、str 子類別不收


def one_of(options: Iterable[Any]) -> Callable[[Any], bool]:
    """單選：值必須（嚴格型別）等於某個選項。"""
    opts = tuple(options)

    def _v(value: Any) -> bool:
        return any(_same(value, o) for o in opts)

    return _v


def subset_of(options: Iterable[Any]) -> Callable[[Any], bool]:
    """多選：值必須是 list，元素皆為選項、無重複、數量不超過選項數。"""
    opts = tuple(options)

    def _v(value: Any) -> bool:
        if type(value) is not list or len(value) > len(opts):
            return False
        for i, item in enumerate(value):
            if not any(_same(item, o) for o in opts):
                return False
            if any(_same(item, other) for other in value[:i]):
                return False
        return True

    return _v


def bounded_text(max_len: int) -> Callable[[Any], bool]:
    """文字輸入：必須是（精確的）str 且不超過上限。"""
    if type(max_len) is not int or max_len < 0:
        raise ValueError("max_len 必須是非負整數")

    def _v(value: Any) -> bool:
        return type(value) is str and len(value) <= max_len

    return _v


def int_list(max_len: int, max_value: int) -> Callable[[Any], bool]:
    """整數編號清單（如條件列編號）：list、元素為（非 bool）整數且 0..max_value、數量有上限、無重複。"""
    if type(max_len) is not int or type(max_value) is not int or max_len < 0 or max_value < 0:
        raise ValueError("上限必須是非負整數")

    def _v(value: Any) -> bool:
        if type(value) is not list or len(value) > max_len:
            return False
        for i, item in enumerate(value):
            if type(item) is not int or item < 0 or item > max_value or item in value[:i]:
                return False
        return True

    return _v


def or_none(validator: Callable[[Any], bool]) -> Callable[[Any], bool]:
    """允許 `None`（如 `selectbox(index=None)` 的未選）。"""

    def _v(value: Any) -> bool:
        return value is None or validator(value)

    return _v


@dataclass(frozen=True)
class KeepSpec:
    """一個要保留的控件：`key`＝widget key；`validate`＝值的驗證器（見上）。"""

    key: str
    validate: Callable[[Any], bool]

    def __post_init__(self) -> None:
        if type(self.key) is not str or not self.key:
            raise ValueError("key 必須是非空字串")
        if self.key.startswith(SHADOW_PREFIX):
            raise ValueError("key 不得使用影子鍵的名字空間")
        if not callable(self.validate):
            raise ValueError("validate 必須可呼叫")


def _is_valid(spec: KeepSpec, value: Any) -> bool:
    try:
        return spec.validate(value) is True
    except Exception:    # 驗證器自己出錯＝不合法（fail closed）；不外洩例外內容
        return False


def _copy(value: Any) -> Any:
    """list 淺拷貝（避免影子與 widget 共用同一個可變物件）；其餘（str／int／None）不可變。"""
    return list(value) if type(value) is list else value


def keep(session: Any, specs: Iterable[KeepSpec]) -> Tuple[str, ...]:
    """**widget 渲染之前**呼叫：還原影子。回傳「這次還原了哪些 key」（key 名來自呼叫端的 spec，不含任何值）。"""
    restored = []
    for spec in specs:
        shadow = shadow_key(spec.key)
        if spec.key in session or shadow not in session:
            continue                         # widget 現值優先；沒有影子就沒東西可還原
        value = session[shadow]
        if _is_valid(spec, value):
            session[spec.key] = _copy(value)
            restored.append(spec.key)
        else:
            del session[shadow]              # 壞影子：丟棄、回預設，不報錯
    return tuple(restored)


def remember(session: Any, specs: Iterable[KeepSpec]) -> Tuple[str, ...]:
    """**widget 渲染之後**呼叫：把目前值抄進影子。widget 這次沒渲染（key 不在 session）→ 影子不動；值不合法 → 清掉影子。"""
    saved = []
    for spec in specs:
        if spec.key not in session:
            continue
        shadow = shadow_key(spec.key)
        value = session[spec.key]
        if _is_valid(spec, value):
            session[shadow] = _copy(value)
            saved.append(spec.key)
        elif shadow in session:
            del session[shadow]
    return tuple(saved)


def forget(session: Any, keys: Iterable[str]) -> Tuple[str, ...]:
    """清掉指定 widget key 的**影子**（重設、刪除條件列時用；不動 widget key 本身）。"""
    dropped = []
    for key in keys:
        shadow = shadow_key(key)
        if shadow in session:
            del session[shadow]
            dropped.append(key)
    return tuple(dropped)


def reconcile_next(session: Any, ids_key: str, next_key: str) -> bool:
    """還原 ids 之後呼叫：保證「下一個列編號」> 現有最大編號，避免新列重用舊編號、撞到舊影子或現有列。

    `next_key` 若已是 >= max(ids)+1 的整數就不動；否則（不在、型別錯、偏小）校正為 max(ids)+1（ids 空＝0）。
    ids 不是「非負整數、無 bool」的 list（壞資料）→ 不動、回 False（fail closed，不猜）。回傳是否有改寫。
    """
    if ids_key not in session:
        return False
    ids = session[ids_key]
    if not isinstance(ids, list) or any(type(i) is not int or i < 0 for i in ids):
        return False
    floor = max(ids) + 1 if ids else 0
    if next_key in session:
        cur = session[next_key]
        if type(cur) is int and cur >= floor:
            return False
    session[next_key] = floor
    return True


# ── D-F1 預設範圍（AI2 推薦集合；可配置；與頁面常數的一致性由測試鎖）──────────────────────────────────────
def recommended_keys(include_query_input: bool = True) -> Dict[str, Tuple[str, ...]]:
    """頁 → 建議保留的 widget key。動態條件列的各列控件 key 由頁面依 `fl_bc_ids` 自行組出（不在此列舉）。"""
    exp = ["fl_bc_cols", "fl_bc_sort", "fl_bc_dir", "fl_bc_ids"]
    if include_query_input:
        exp.append("fl_query_input")
    return {"mkt": ("uv3_mkt_view", "uv3_mkt_period", "uv3_mkt_rates"), "exp": tuple(exp)}
