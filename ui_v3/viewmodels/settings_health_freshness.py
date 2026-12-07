# -*- coding: utf-8 -*-
"""⚙️ 資料健康度 S7 ③「新鮮度」資料層 view model（F5 四軸契約 §2 ③；**隔離、未掛載**；純 Python、frozen、建構時驗證）。

只做 F5 amendment（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md`）③欄**已定義**的部分：
- 分母＝**有 `as_of`（資料日）的 `ok` 列**；`ok` 但沒有 `as_of` 者**不判新鮮度**，另列 `no_as_of_keys`（缺值，呼叫端以規則表「◇ 資料未備」呈現）。
- 有 `as_of` 的列**只承載**「延遲日數」（取得日−資料日，日曆日；算式住 `services/v2_domain/freshness.delay_days`，
  **由呼叫端注入**，本檔不重寫、不 import services）與恆為 `undetermined` 的 `freshness_state`（規則表對映「⬜ 門檻待裁示」）。
- **不判新舊、不寫「正常」**：本檔沒有任何門檻、沒有 fresh／stale 分支、沒有任何天數常數（測試以 AST 鎖定模組內只有 0／1 兩個整數）；
  不引 CLAUDE §2.4 與 `shared/ttls.py` 的數字。
- **不讀現在時間**：沒有 datetime／time 的 import（AST 鎖定）；因此這裡的是「延遲」，**不是距今**。
- **待裁（F5 §2 ③；本檔不自定）**：新鮮度門檻整組（Q-05）；採「延遲」或「距今」；是否另有新時間來源。
- 缺值語意（missing≠0）：延遲算不出來時（沒有 `fetched_at`、或注入的算式拒絕輸入）`delay_days is None` 並帶原因碼，**不補 0、不以他欄代替**；
  類別未被評估（非 `covered`）→ 分母 `None`（無從計數≠0 項）。
- 取得完整度的 `no_row`（F5 未定義）與本檔無關；本檔不處理 ①②④，也沒有比例／百分比／整體欄位、沒有除法。
- **F5 未定義、待裁（不得配畫面字樣）**：原因碼 `fetched_at_missing`／`delay_unreadable` 與異常旗標 `negative_delay` 在 F5 ③ 皆無對映；
  本檔只如實承載，不得據以配任何畫面字樣、顏色或燈號，呈現方式待裁。
- **`BASIS_NONE_JUDGEABLE`（類別已評估、分母真的是 0）的呈現不得為「0／0」、百分比或「0 項新鮮」**；呈現方式待裁，本檔不自定。
- **新鮮度資訊≠可用≠已授權**：有延遲日數不代表資料正確、可分析或已取得權利（另軸、另 Gate）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Optional, Tuple

from ui_v3.viewmodels.common import FRESH_UNDETERMINED, optional_text, require_key
from ui_v3.viewmodels.settings_health import (
    COVERAGE_COVERED,
    HEALTH_CATEGORY_KEYS,
    STATE_OK,
    SettingsHealthModel,
)

__all__ = (
    "REASON_FETCHED_AT_MISSING", "REASON_DELAY_UNREADABLE", "ANOMALY_NEGATIVE_DELAY",
    "BASIS_NOT_EVALUATED", "BASIS_NONE_JUDGEABLE", "BASIS_JUDGEABLE",
    "FreshnessRow", "CategoryFreshness", "FreshnessModel", "build_freshness",
)

REASON_FETCHED_AT_MISSING = "fetched_at_missing"   # F5 未定義，待裁；不得配畫面字樣。 沒有取得時間：算不出延遲（不以現在、不以 as_of 代替）
REASON_DELAY_UNREADABLE = "delay_unreadable"       # F5 未定義，待裁；不得配畫面字樣。 注入的延遲算式拒絕了這組日期（格式／時區）；不補值
ANOMALY_NEGATIVE_DELAY = "negative_delay"          # F5 未定義，待裁；不得配畫面字樣。 取得日早於資料日：如實承載負值並標記，不修正、不判好壞
_REASONS = (REASON_FETCHED_AT_MISSING, REASON_DELAY_UNREADABLE)

BASIS_NOT_EVALUATED = "not_evaluated"       # 類別未被評估：分母 None
BASIS_NONE_JUDGEABLE = "none_judgeable"     # 分母 0 的呈現不得為 0／0、百分比或「0 項新鮮」，待裁。 類別已評估，但沒有「ok 且有 as_of」的列：分母是真的 0
BASIS_JUDGEABLE = "judgeable"               # 有可承載延遲的列


@dataclass(frozen=True)
class FreshnessRow:
    """有 `as_of` 的 ok 列。`freshness_state` 恆為 `undetermined`（門檻待裁示）；延遲日數是事實，不是新舊判定。"""

    key: str
    category_key: str
    as_of: str
    fetched_at: Optional[str]
    delay_days: Optional[int]
    reason_code: Optional[str] = None
    anomaly: Optional[str] = None
    freshness_state: str = FRESH_UNDETERMINED

    def __post_init__(self) -> None:
        require_key("key", self.key)
        if self.category_key not in HEALTH_CATEGORY_KEYS:
            raise ValueError(f"category_key 必須在 {HEALTH_CATEGORY_KEYS}，收到 {self.category_key!r}")
        optional_text("as_of", self.as_of)
        if self.as_of is None:
            raise ValueError("沒有 as_of 的列不進新鮮度分母")
        optional_text("fetched_at", self.fetched_at)
        if self.freshness_state != FRESH_UNDETERMINED:
            raise ValueError("門檻未裁示前 freshness_state 只能是 undetermined")
        if self.delay_days is None:
            if self.reason_code not in _REASONS or self.anomaly is not None:
                raise ValueError("算不出延遲時必須帶原因碼，且不得帶 anomaly（缺值≠0）")
            if (self.reason_code == REASON_FETCHED_AT_MISSING) != (self.fetched_at is None):
                raise ValueError("fetched_at_missing 必須且只能在沒有取得時間時成立")
        else:
            if isinstance(self.delay_days, bool) or not isinstance(self.delay_days, int):
                raise ValueError(f"delay_days 必須是整數或 None，收到 {self.delay_days!r}")
            if self.reason_code is not None or self.fetched_at is None:
                raise ValueError("有延遲日數時不得帶原因碼，且必須有取得時間")
            if (self.delay_days < 0) != (self.anomaly == ANOMALY_NEGATIVE_DELAY) or self.anomaly not in (None, ANOMALY_NEGATIVE_DELAY):
                raise ValueError("負的延遲日數必須且只能帶 negative_delay")


@dataclass(frozen=True)
class CategoryFreshness:
    """一個類別。`denominator is None`＝類別未被評估（無從計數，**不是 0**）；0＝已評估但沒有可判列。"""

    category_key: str
    coverage: str
    denominator: Optional[int]
    rows: Tuple[FreshnessRow, ...] = ()
    no_as_of_keys: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.category_key not in HEALTH_CATEGORY_KEYS:
            raise ValueError(f"category_key 必須在 {HEALTH_CATEGORY_KEYS}，收到 {self.category_key!r}")
        if self.coverage != COVERAGE_COVERED:
            if self.denominator is not None or self.rows or self.no_as_of_keys:
                raise ValueError("類別未被評估時，分母、列、缺 as_of 清單都必須是缺值（沒有資料≠0 項）")
            return
        if isinstance(self.denominator, bool) or not isinstance(self.denominator, int) or self.denominator != len(self.rows):
            raise ValueError("分母必須等於可承載延遲的列數")
        if not isinstance(self.rows, tuple) or any(r.category_key != self.category_key for r in self.rows):
            raise ValueError("rows 必須是同類別 FreshnessRow 的 tuple")
        keys = [r.key for r in self.rows] + list(self.no_as_of_keys)
        if len(set(keys)) != len(keys):
            raise ValueError("同一個 key 不得同時出現在多處或重複")

    @property
    def basis(self) -> str:
        if self.denominator is None:
            return BASIS_NOT_EVALUATED
        return BASIS_JUDGEABLE if self.denominator else BASIS_NONE_JUDGEABLE


@dataclass(frozen=True)
class FreshnessModel:
    """八類固定順序；**沒有整體欄位、沒有比例欄位、沒有任何新舊判定**。"""

    categories: Tuple[CategoryFreshness, ...]

    def __post_init__(self) -> None:
        if tuple(c.category_key for c in self.categories) != HEALTH_CATEGORY_KEYS:
            raise ValueError(f"categories 必須恰為 {HEALTH_CATEGORY_KEYS}（順序固定）")


def _delay_of(delay_fn: Callable[[str, str], int], as_of: str, fetched_at: Optional[str]) -> tuple:
    """回傳 `(delay_days, reason_code, anomaly)`。注入的算式拒絕輸入（`ValueError`／`TypeError`）→ 原因碼，不補值；回傳非整數＝呼叫端 bug，當場炸。"""
    if fetched_at is None:
        return None, REASON_FETCHED_AT_MISSING, None
    try:
        days = delay_fn(as_of, fetched_at)
    except (ValueError, TypeError):
        return None, REASON_DELAY_UNREADABLE, None
    if isinstance(days, bool) or not isinstance(days, int):
        raise TypeError(f"delay_fn 必須回傳 int，收到 {days!r}")
    return days, None, (ANOMALY_NEGATIVE_DELAY if days < 0 else None)


def build_freshness(model: SettingsHealthModel, *, delay_fn: Callable[[str, str], int]) -> FreshnessModel:
    """由健康度模型組出新鮮度承載。純函式：同輸入（含同一個 `delay_fn`）同輸出；不讀時間、不取數。

    - 只有覆蓋態為 `covered` 的類別才有分母；其餘類別分母 `None`；
    - 只有 `ok` 且有 `as_of` 的列進分母；`ok` 但無 `as_of` 者列入 `no_as_of_keys`；非 `ok` 的列不在本軸判定（它們的狀態由其他軸呈現）；
    - `delay_fn(as_of, fetched_at)` 由呼叫端注入（現行算式＝`services.v2_domain.freshness.delay_days`）。
    """
    if not isinstance(model, SettingsHealthModel):
        raise TypeError("model 必須是 SettingsHealthModel")
    if not callable(delay_fn):
        raise TypeError("delay_fn 必須可呼叫")
    out = []
    for cat in model.categories:
        if cat.coverage != COVERAGE_COVERED:
            out.append(CategoryFreshness(cat.category_key, cat.coverage, None))
            continue
        rows, no_as_of = [], []
        for r in model.rows:
            if r.category_key != cat.category_key or r.state != STATE_OK:
                continue
            if r.as_of is None:
                no_as_of.append(r.key)
                continue
            days, reason, anomaly = _delay_of(delay_fn, r.as_of, r.fetched_at)
            rows.append(FreshnessRow(r.key, r.category_key, r.as_of, r.fetched_at, days, reason, anomaly))
        out.append(CategoryFreshness(cat.category_key, cat.coverage, len(rows), tuple(rows), tuple(no_as_of)))
    return FreshnessModel(tuple(out))
