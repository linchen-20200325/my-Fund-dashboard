# -*- coding: utf-8 -*-
"""🔍 找基金「依條件篩選」正式 UI 骨架的 view model（真資料就緒型；**第一批只有 UI 控件與契約預留**；純 Python、frozen、建構時驗證）。

授權：客戶 2026-12-03 裁示「核准 F3 找基金正式 UI 骨架（嚴禁 FAKE，保留空態與本機匯入介面）」（原文存檔於 #1296 總管 #7368540127）。
定位（先講清楚，避免被讀成「篩選功能已完成」）：
- 本檔**沒有任何基金、淨值或示範列**：`BrowseSnapshot.rows` 在本批**只接受空 tuple**（非空 → `BrowseContractError`，fail-closed）；
  日後 B 線合法真資料就緒時，由具名契約擴充列形狀，**不在這裡預先猜欄位或造假列**。
- **不執行任何篩選或排序**：控件只保存「本次瀏覽暫時」的設定（DEC-2026-11-14-01 方案 B：不存檔、不寫 `user_setting`、不保存跨次偏好）；
  沒有載入資料時一律如實顯示「尚未載入真資料（missing ≠ 0）」，**不顯示 N／M、不顯示 0 檔、不顯示「沒有符合的基金」**。
- 五種結果狀態互斥且彼此不混用：**未載入**≠**載入成功但資料集為空**≠**載入失敗**≠**拒收**≠**無法判定**。
- 條件列形式照 frozen 44 `EXP-1`：「欄位＋比較方向＋數值」，無預先勾選、無「常用條件」、無「套用」鍵；欄位母體取 `EXP-2` 規則欄（基金名稱、幣別、最近淨值日、最近淨值、近 12 個月配息佔淨值比）。
  數值留空或與欄位／方向不合 → **該列不生效**並逐列寫明原因，不自動修正、不丟棄該列、不補任何值。
- 排序只允 `EXP-4` 的既有欄位之「明確資料排序」；**缺值一律排最後、不當作 0**（契約常數 `SORT_MISSING_LAST`；本批沒有資料可排，只鎖契約）。
- 「本機合法快取／檔案匯入」只預留介面：`LocalImportSlot` 本批**只能是停用**（`enabled=True` → 拒絕）；不自動掃描本機／NAS、不讀檔、不上傳、不解析、不落地。
- 不 import services／repositories／infra／streamlit；不取數、不讀環境變數；EXP-0 結論文案一律取 `exp_counts`（不重造）。
"""
from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from typing import Optional, Sequence, Tuple

from ui_v3.viewmodels.exp_counts import TEXT_NO_CONDITION, ExpCountsConclusion, exp0_conclusion

__all__ = (
    "BrowseContractError", "BrowseState", "BrowseSnapshot", "ConditionRow", "BrowseControls", "LocalImportSlot", "ExpBrowseView",
    "FIELD_KEYS", "NUMERIC_FIELDS", "DATE_FIELDS", "TEXT_FIELDS", "OPERATORS", "FIELD_OPERATORS", "SORT_DIRECTIONS", "SORT_MISSING_LAST",
    "ROW_EFFECTIVE", "ROW_FIELD_UNSET", "ROW_OPERATOR_UNSET", "ROW_OPERATOR_NOT_ALLOWED", "ROW_VALUE_MISSING", "ROW_VALUE_INVALID",
    "SNAPSHOT_LOADED", "SNAPSHOT_FAILED", "SNAPSHOT_REFUSED", "SNAPSHOT_UNDETERMINED", "IMPORT_REASON_NOT_ADMITTED",
    "default_controls", "controls_from_inputs", "condition_state", "build_browse_view", "TEXT_NO_CONDITION",
)


class BrowseContractError(ValueError):
    """契約不符（fail-closed）。訊息只含欄位名與型別名，不回顯收到的值。"""


# ── 欄位母體（EXP-2／EXP-4 規則欄；基金代碼固定第一欄，不進條件與排序選項）──
FIELD_KEYS = ("fund_name", "ccy", "nav_date", "nav_value", "div_yield_12m")
NUMERIC_FIELDS = ("nav_value", "div_yield_12m")
DATE_FIELDS = ("nav_date",)
TEXT_FIELDS = ("fund_name", "ccy")

OPERATORS = ("gt", "lt", "eq")
#: 每個欄位允許的比較方向（大於／小於只能比數值或日期；文字欄只能「等於」）。
FIELD_OPERATORS = {
    "fund_name": ("eq",), "ccy": ("eq",), "nav_date": ("gt", "lt", "eq"), "nav_value": ("gt", "lt", "eq"), "div_yield_12m": ("gt", "lt", "eq"),
}
SORT_DIRECTIONS = ("asc", "desc")
#: 契約：排序時缺值一律排最後，不當作 0（本批沒有資料可排；常數只供呈現與測試鎖定）。
SORT_MISSING_LAST = True

# ── 條件列狀態（每列獨立；不生效的列保留在畫面上並寫明原因）──
ROW_EFFECTIVE = "effective"
ROW_FIELD_UNSET = "field_unset"
ROW_OPERATOR_UNSET = "operator_unset"
ROW_OPERATOR_NOT_ALLOWED = "operator_not_allowed"
ROW_VALUE_MISSING = "value_missing"
ROW_VALUE_INVALID = "value_invalid"
ROW_STATES = (ROW_EFFECTIVE, ROW_FIELD_UNSET, ROW_OPERATOR_UNSET, ROW_OPERATOR_NOT_ALLOWED, ROW_VALUE_MISSING, ROW_VALUE_INVALID)

# ── 資料快照狀態（呼叫端注入；None＝尚未載入）──
SNAPSHOT_LOADED = "loaded"
SNAPSHOT_FAILED = "failed"
SNAPSHOT_REFUSED = "refused"
SNAPSHOT_UNDETERMINED = "undetermined"
SNAPSHOT_STATUSES = (SNAPSHOT_LOADED, SNAPSHOT_FAILED, SNAPSHOT_REFUSED, SNAPSHOT_UNDETERMINED)

IMPORT_REASON_NOT_ADMITTED = "not_admitted"


class BrowseState(Enum):
    NOT_LOADED = "not_loaded"          # 尚未載入真資料（沒有任何快照）
    LOADED_EMPTY = "loaded_empty"      # 載入成功，資料集本身沒有任何基金（合法空結果）
    LOAD_FAILED = "load_failed"        # 載入失敗（不是沒有基金）
    REFUSED = "refused"                # 資料被拒收（權利／完整性等檢查未通過）
    UNDETERMINED = "undetermined"      # 無法判定資料是否可用


def _need(ok: bool, field: str, expected: str, value: object) -> None:
    if not ok:
        raise BrowseContractError(f"{field}: expected {expected}, got {type(value).__name__}") from None


@dataclass(frozen=True)
class BrowseSnapshot:
    """呼叫端注入的**唯讀**資料快照邊界。本批 `rows` 只能是空 tuple（沒有任何合法列形狀可接）。"""

    status: str
    reason_code: Optional[str] = None
    rows: Tuple[object, ...] = ()

    def __post_init__(self) -> None:
        _need(self.status in SNAPSHOT_STATUSES, "status", f"one of {SNAPSHOT_STATUSES}", self.status)
        _need(isinstance(self.rows, tuple), "rows", "tuple", self.rows)
        _need(len(self.rows) == 0, "rows", "empty tuple（本批不接受任何列；列形狀須由 B 線具名契約擴充）", self.rows)
        if self.status == SNAPSHOT_LOADED:
            _need(self.reason_code is None, "reason_code", "None when status is loaded", self.reason_code)
        else:
            _need(isinstance(self.reason_code, str) and bool(self.reason_code.strip()), "reason_code", "non-blank str when status is not loaded", self.reason_code)


@dataclass(frozen=True)
class ConditionRow:
    """一列暫時條件：欄位＋比較方向＋數值（都可能尚未選／填）。不補預設值、不猜。"""

    field_key: Optional[str] = None
    operator: Optional[str] = None
    value_text: str = ""

    def __post_init__(self) -> None:
        _need(self.field_key is None or self.field_key in FIELD_KEYS, "field_key", f"None or one of {FIELD_KEYS}", self.field_key)
        _need(self.operator is None or self.operator in OPERATORS, "operator", f"None or one of {OPERATORS}", self.operator)
        _need(isinstance(self.value_text, str), "value_text", "str", self.value_text)


def _is_number(text: str) -> bool:
    try:
        return isfinite(float(text.strip()))
    except (ValueError, OverflowError):
        return False


def _is_iso_date(text: str) -> bool:
    try:
        _dt.date.fromisoformat(text.strip())
    except ValueError:
        return False
    return True


def condition_state(row: ConditionRow) -> str:
    """單列狀態（純函式）。只有 `effective` 的列才計入生效條件數；其餘保留在畫面上並寫明原因，不自動修正、不丟棄。"""
    if not isinstance(row, ConditionRow):
        raise BrowseContractError(f"row: expected ConditionRow, got {type(row).__name__}")
    if row.field_key is None:
        return ROW_FIELD_UNSET
    if row.operator is None:
        return ROW_OPERATOR_UNSET
    if row.operator not in FIELD_OPERATORS[row.field_key]:
        return ROW_OPERATOR_NOT_ALLOWED
    text = row.value_text.strip()
    if not text:
        return ROW_VALUE_MISSING
    if row.field_key in NUMERIC_FIELDS:
        return ROW_EFFECTIVE if _is_number(text) else ROW_VALUE_INVALID
    if row.field_key in DATE_FIELDS:
        return ROW_EFFECTIVE if _is_iso_date(text) else ROW_VALUE_INVALID
    return ROW_EFFECTIVE   # 文字欄：任何非空白文字（逐字比對由日後資料層負責，本批不執行）


@dataclass(frozen=True)
class BrowseControls:
    """本次瀏覽的暫時控件狀態（不存檔、不跨次保存）。"""

    conditions: Tuple[ConditionRow, ...] = ()
    visible_columns: Tuple[str, ...] = FIELD_KEYS
    sort_field: Optional[str] = None
    sort_direction: str = "asc"

    def __post_init__(self) -> None:
        _need(isinstance(self.conditions, tuple) and all(isinstance(c, ConditionRow) for c in self.conditions), "conditions", "tuple of ConditionRow", self.conditions)
        _need(isinstance(self.visible_columns, tuple) and len(set(self.visible_columns)) == len(self.visible_columns)
              and all(c in FIELD_KEYS for c in self.visible_columns), "visible_columns", f"tuple of unique keys from {FIELD_KEYS}", self.visible_columns)
        _need(self.sort_field is None or self.sort_field in self.visible_columns, "sort_field", "None or a visible column", self.sort_field)
        _need(self.sort_direction in SORT_DIRECTIONS, "sort_direction", f"one of {SORT_DIRECTIONS}", self.sort_direction)

    @property
    def effective_count(self) -> int:
        return sum(1 for c in self.conditions if condition_state(c) == ROW_EFFECTIVE)


def default_controls() -> BrowseControls:
    """初始狀態：零條件、所有規則欄顯示、不排序（EXP-1 無預先勾選；EXP-4 不預選排序欄）。"""
    return BrowseControls()


def controls_from_inputs(conditions: Sequence[ConditionRow], visible_columns: Sequence[str], sort_field: Optional[str], sort_direction: str) -> Tuple[BrowseControls, bool]:
    """把 widget 讀值整理成 `BrowseControls`；排序欄位所指的欄被取消勾選 → 排序回到不排序，回傳 `sort_was_reset=True`（畫面要寫一行說明）。"""
    columns = tuple(visible_columns)
    reset = sort_field is not None and sort_field not in columns
    return BrowseControls(tuple(conditions), columns, None if reset else sort_field, sort_direction), reset


@dataclass(frozen=True)
class LocalImportSlot:
    """「本機合法快取／檔案匯入」介面預留。本批**只能是停用**：不掃描、不讀檔、不上傳、不解析、不落地。"""

    enabled: bool = False
    reason_code: str = IMPORT_REASON_NOT_ADMITTED

    def __post_init__(self) -> None:
        _need(self.enabled is False, "enabled", "False（本批未准入，不得啟用）", self.enabled)
        _need(self.reason_code == IMPORT_REASON_NOT_ADMITTED, "reason_code", IMPORT_REASON_NOT_ADMITTED, self.reason_code)


@dataclass(frozen=True)
class ExpBrowseView:
    """🔍 下區整體 view model。`counts` 只有資料集已載入（`LOADED_EMPTY`）才有；其餘狀態**結構上不帶**任何 N／M／0 檔。"""

    state: BrowseState
    reason_code: Optional[str]
    controls: BrowseControls
    counts: Optional[ExpCountsConclusion]
    import_slot: LocalImportSlot

    def __post_init__(self) -> None:
        _need(isinstance(self.state, BrowseState), "state", "BrowseState", self.state)
        _need(isinstance(self.controls, BrowseControls), "controls", "BrowseControls", self.controls)
        _need(isinstance(self.import_slot, LocalImportSlot), "import_slot", "LocalImportSlot", self.import_slot)
        if self.state is BrowseState.LOADED_EMPTY:
            _need(isinstance(self.counts, ExpCountsConclusion), "counts", "ExpCountsConclusion when loaded_empty", self.counts)
        else:
            _need(self.counts is None, "counts", "None unless the dataset is loaded（未載入／失敗／拒收／無法判定不得有 N／M）", self.counts)
        if self.state in (BrowseState.LOAD_FAILED, BrowseState.REFUSED, BrowseState.UNDETERMINED):
            _need(isinstance(self.reason_code, str) and bool(self.reason_code.strip()), "reason_code", "non-blank str", self.reason_code)
        else:
            _need(self.reason_code is None, "reason_code", "None", self.reason_code)


_STATE_OF_SNAPSHOT = {SNAPSHOT_LOADED: BrowseState.LOADED_EMPTY, SNAPSHOT_FAILED: BrowseState.LOAD_FAILED,
                      SNAPSHOT_REFUSED: BrowseState.REFUSED, SNAPSHOT_UNDETERMINED: BrowseState.UNDETERMINED}


def build_browse_view(snapshot: Optional[BrowseSnapshot], controls: BrowseControls) -> ExpBrowseView:
    """（快照，控件）→ 整體 view model。純函式：不取數、不讀時間、不補值。

    - `snapshot is None` → `NOT_LOADED`（沒有 N／M）；
    - `loaded` 且（本批必為）零列 → `LOADED_EMPTY`：生效條件數為 0 → 「尚未設定條件」；否則 EXP-0 文案 N＝0、M＝0（資料集本身為空，這是**合法的真 0**，與「未載入」不同）；
    - `failed`／`refused`／`undetermined` → 各自獨立狀態＋固定原因碼，不帶計數。
    """
    if not isinstance(controls, BrowseControls):
        raise BrowseContractError(f"controls: expected BrowseControls, got {type(controls).__name__}")
    if snapshot is None:
        return ExpBrowseView(BrowseState.NOT_LOADED, None, controls, None, LocalImportSlot())
    if not isinstance(snapshot, BrowseSnapshot):
        raise BrowseContractError(f"snapshot: expected BrowseSnapshot or None, got {type(snapshot).__name__}")
    state = _STATE_OF_SNAPSHOT[snapshot.status]
    counts = exp0_conclusion(controls.effective_count, 0, 0) if state is BrowseState.LOADED_EMPTY else None
    return ExpBrowseView(state, snapshot.reason_code, controls, counts, LocalImportSlot())
