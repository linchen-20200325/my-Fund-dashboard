# -*- coding: utf-8 -*-
"""⚙️ 資料健康度 S7 ①「取得完整度」資料層 view model（F5 四軸契約 §2 ①；**隔離、未掛載**；純 Python、frozen、建構時驗證）。

只做 F5 amendment（`docs/design/new_ui2_f5_four_axis_data_health_amendment_2026_12_07.md`）①欄**已定義**的部分：
- 分母＝每類「應有項」清單的項數；**清單由呼叫端注入**（本檔不寫死任何類別的清單；清單內容、已知無核准來源的 domain 是否計入、
  八類以外來源是否入分母、「ok 但缺證據」是否算分子——F5 皆標「待裁」，本檔**不自定**，只忠實承載注入的結果）。
- 分子＝清單內、狀態為 `ok` 的項數；其中證據欄位缺口（`GAP_FIELDS`）**另列** `ok_with_gaps`（現碼維持「算 ok、另列缺口」）。
- 清單內其餘項：`missing`／`failed`／`not_configured`／`undetermined` 各自獨立；清單內**沒有任何狀態列**者另計 `no_row`，
  **不併入 missing**（沒有狀態列≠來源回報缺值）。六個數字互斥、相加＝分母。
- 缺值語意（missing≠0）：
  · 類別沒有應有項清單（注入 `None`）→ 分母 `None`、`counts is None`（呼叫端以規則表「◇ 資料未備」呈現）；**不得出現 0／0、100%**；
  · 類別未被健康度評估（覆蓋態非 `covered`）→ 分母可有、`counts is None`（無從計數≠已取得 0 項）；
  · 空清單不是分母（拒絕）。
- 本檔**沒有任何比例、百分比、整體健康、加權欄位**，也沒有除法（測試以 AST 鎖定）；不讀時間、不取數、不呼叫 AI、不含畫面字樣。
- 不處理 ②正確性、③新鮮度、④OneBrain 分析完整度（F5 皆待裁或無分母）。
- **`no_row` 是內部計數，F5 未定義、待裁（AI2 工程內部裁定 2026-12-07）**：F5 ① 只定義 ok／missing／failed／not_configured／undetermined；
  「清單內沒有任何狀態列」這一類 F5 沒有寫。本檔把它獨立計數只為**不誤併入 missing**；它**不得配任何畫面字樣**、
  不得被讀成 F5 已定義的狀態，須由 F5 後續 amendment 裁示後才可上畫面。
- **取得完整度高≠可用≠已授權**（G W1）：本軸只說「應有項中有多少已取得」；資料正確性、新鮮度、分析完整度與資料權利（R2／R3／R4）
  都是另軸或另 Gate，本檔不承載、不推論。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional, Sequence, Tuple

from ui_v3.viewmodels.common import require_key
from ui_v3.viewmodels.settings_health import (
    COVERAGE_COVERED,
    HEALTH_CATEGORY_KEYS,
    STATE_FAILED,
    STATE_MISSING,
    STATE_NOT_CONFIGURED,
    STATE_OK,
    STATE_UNDETERMINED,
    SettingsHealthModel,
)

__all__ = (
    "BASIS_COUNTED", "BASIS_NO_EXPECTED_LIST", "BASIS_NOT_COUNTABLE", "BASES",
    "CompletenessCounts", "CategoryCompleteness", "CompletenessModel", "build_completeness",
)

BASIS_COUNTED = "counted"                      # 有清單且類別已評估：可計數
BASIS_NO_EXPECTED_LIST = "no_expected_list"    # 沒有應有項清單：沒有分母
BASIS_NOT_COUNTABLE = "not_countable"          # 有清單但類別未被評估：分母有、無從計數
BASES = (BASIS_COUNTED, BASIS_NO_EXPECTED_LIST, BASIS_NOT_COUNTABLE)

_COUNT_FIELDS = ("obtained", "missing", "failed", "not_configured", "undetermined", "no_row")


def _nonneg_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} 必須是非負整數，收到 {value!r}")
    return value


@dataclass(frozen=True)
class CompletenessCounts:
    """清單內六個互斥數字，相加＝分母。`ok_with_gaps` 是 `obtained` 的子集（另列，不改變相加關係）。

    ⚠️ `no_row`（清單內沒有任何狀態列）是**內部計數，F5 未定義、待裁**；**不得配畫面字樣**，也不得被讀成 F5 已定義的狀態。
    """

    obtained: int
    missing: int
    failed: int
    not_configured: int
    undetermined: int
    no_row: int
    ok_with_gaps: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for name in _COUNT_FIELDS:
            _nonneg_int(name, getattr(self, name))
        if not isinstance(self.ok_with_gaps, tuple) or any(isinstance(k, bool) or not isinstance(k, str) for k in self.ok_with_gaps):
            raise ValueError("ok_with_gaps 必須是 str 的 tuple")
        if len(set(self.ok_with_gaps)) != len(self.ok_with_gaps) or len(self.ok_with_gaps) > self.obtained:
            raise ValueError("ok_with_gaps 必須不重複，且是 obtained 的子集")

    @property
    def total(self) -> int:
        return sum(getattr(self, name) for name in _COUNT_FIELDS)


@dataclass(frozen=True)
class CategoryCompleteness:
    """一個類別的取得完整度。`denominator is None`／`counts is None` 都是「無從計數」，**不是 0**。"""

    category_key: str
    coverage: str
    expected_keys: Optional[Tuple[str, ...]]
    denominator: Optional[int]
    counts: Optional[CompletenessCounts]
    unexpected_keys: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.category_key not in HEALTH_CATEGORY_KEYS:
            raise ValueError(f"category_key 必須在 {HEALTH_CATEGORY_KEYS}，收到 {self.category_key!r}")
        if self.expected_keys is None:
            if self.denominator is not None or self.counts is not None or self.unexpected_keys:
                raise ValueError("沒有應有項清單時，分母、計數、清單外 key 都必須是缺值（不補 0）")
            return
        if not isinstance(self.expected_keys, tuple) or not self.expected_keys:
            raise ValueError("應有項清單必須是非空 tuple（空清單不是分母）")
        for key in self.expected_keys:
            require_key("expected key", key)
        if len(set(self.expected_keys)) != len(self.expected_keys):
            raise ValueError("應有項清單不得重複")
        if self.denominator != len(self.expected_keys):
            raise ValueError("分母必須等於應有項清單項數")
        if not isinstance(self.unexpected_keys, tuple) or set(self.unexpected_keys) & set(self.expected_keys):
            raise ValueError("清單外 key 必須是 tuple，且不得與應有項重疊")
        if self.coverage != COVERAGE_COVERED:
            if self.counts is not None or self.unexpected_keys:
                raise ValueError("類別未被評估時不得帶計數或清單外 key（沒有資料≠0 項）")
            return
        if not isinstance(self.counts, CompletenessCounts) or self.counts.total != self.denominator:
            raise ValueError("已評估類別的六個互斥計數相加必須等於分母")
        if not set(self.counts.ok_with_gaps) <= set(self.expected_keys):
            raise ValueError("ok_with_gaps 必須全在應有項清單內")

    @property
    def basis(self) -> str:
        if self.expected_keys is None:
            return BASIS_NO_EXPECTED_LIST
        return BASIS_COUNTED if self.counts is not None else BASIS_NOT_COUNTABLE


@dataclass(frozen=True)
class CompletenessModel:
    """八類固定順序；**沒有整體／全站欄位、沒有比例欄位**。"""

    categories: Tuple[CategoryCompleteness, ...]

    def __post_init__(self) -> None:
        if tuple(c.category_key for c in self.categories) != HEALTH_CATEGORY_KEYS:
            raise ValueError(f"categories 必須恰為 {HEALTH_CATEGORY_KEYS}（順序固定）")


def _checked_list(category: str, raw: object) -> Optional[Tuple[str, ...]]:
    if raw is None:
        return None
    if isinstance(raw, (str, bytes)) or not isinstance(raw, Sequence):
        raise ValueError(f"expected_items[{category!r}] 必須是 None 或 key 序列，收到 {type(raw).__name__}")
    keys = tuple(raw)
    if not keys:
        raise ValueError(f"expected_items[{category!r}] 是空清單：空清單不是分母（沒有清單請傳 None）")
    for key in keys:
        require_key(f"expected_items[{category!r}] 的 key", key)
    if len(set(keys)) != len(keys):
        raise ValueError(f"expected_items[{category!r}] 不得有重複 key")
    return keys


def build_completeness(model: SettingsHealthModel, *, expected_items: Mapping[str, Optional[Sequence[str]]]) -> CompletenessModel:
    """由健康度模型與**注入的**應有項清單組出取得完整度。純函式：同輸入同輸出。

    - `expected_items` 必須恰好給齊八類；值為 `None`（沒有清單）或非空、不重複的 key 序列；
    - 只有覆蓋態為 `covered` 的類別才計數；其餘類別有清單時只帶分母；
    - 該類別資料列的 key 不在清單內者列入 `unexpected_keys`，**不計入任何一個數字**。
    """
    if not isinstance(model, SettingsHealthModel):
        raise TypeError("model 必須是 SettingsHealthModel")
    if not isinstance(expected_items, Mapping) or set(expected_items) != set(HEALTH_CATEGORY_KEYS):
        raise ValueError(f"expected_items 必須恰好涵蓋 {HEALTH_CATEGORY_KEYS}")
    out = []
    for cat in model.categories:
        keys = _checked_list(cat.category_key, expected_items[cat.category_key])
        if keys is None:
            out.append(CategoryCompleteness(cat.category_key, cat.coverage, None, None, None))
            continue
        if cat.coverage != COVERAGE_COVERED:
            out.append(CategoryCompleteness(cat.category_key, cat.coverage, keys, len(keys), None))
            continue
        mine = {r.key: r for r in model.rows if r.category_key == cat.category_key}
        picked = [mine.get(k) for k in keys]
        counts = CompletenessCounts(
            obtained=sum(1 for r in picked if r is not None and r.state == STATE_OK),
            missing=sum(1 for r in picked if r is not None and r.state == STATE_MISSING),
            failed=sum(1 for r in picked if r is not None and r.state == STATE_FAILED),
            not_configured=sum(1 for r in picked if r is not None and r.state == STATE_NOT_CONFIGURED),
            undetermined=sum(1 for r in picked if r is not None and r.state == STATE_UNDETERMINED),
            no_row=sum(1 for r in picked if r is None),
            ok_with_gaps=tuple(r.key for r in picked if r is not None and r.state == STATE_OK and r.gaps),
        )
        unexpected = tuple(k for k in mine if k not in set(keys))
        out.append(CategoryCompleteness(cat.category_key, cat.coverage, keys, len(keys), counts, unexpected))
    return CompletenessModel(tuple(out))
