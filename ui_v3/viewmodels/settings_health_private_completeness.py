# -*- coding: utf-8 -*-
"""⚙️ 資料健康度 ①「取得完整度」之**私人持倉母集**純函式（基金／淨值／持股明細／配息四類；**隔離、未掛載、無真 caller**）。

依據：客戶裁示 c7479863480（F5 私人持倉母集：核准僅限四類完整度母集用途、同一身分私人隔離 session；不進公開 repo／data_cache／URL／log／共用快取／跨案／OneBrain 母集／外送；
不新增持久化、不新增讀取／寫入授權；未能合法取得或未定義清單＝無法判定；零分母不顯示 0%／100%；確證無持倉與未取得分開）、B c7478777131 §1／§8、AI2 派工（合成資料）。
**母集用途核准≠來源權利核准≠實際讀取授權**：本檔**不讀任何真 Sheets／NAS／檔案／網路**，輸入全由呼叫端注入；實際私人持倉讀取的原 Gate／HOLD 不變。

## 契約（逐條有測試鎖）
1. **母集＝呼叫端注入的 `HoldingsList`**（持有基金身分鍵清單；**身分已由資料層解析、必須唯一**——本檔不做去重、不猜身分：重複鍵＝建構時拒絕；去重口徑屬 F5 待核項，不在本檔）。
2. **四種清單狀態且互不混用**（輸出的 `basis`）：
   - `counted`：清單已取得且非空 → 分母＝持有基金數 N；
   - `confirmed_no_holdings`：**確證無持倉**（呼叫端明示已確證）→ 分母 0、**不算任何計數、不產生比例**；不是「未取得」；
   - `list_not_obtained`：**未能合法取得**清單 → 分母／計數皆缺值（`None`）＝無法判定；
   - `list_undefined`：清單**尚未定義** → 同上，但原因不同、分開承載。
   後三者**絕不補 0／100%**，也不彼此併成同一態。
3. **只有 `counted` 才有計數**：每類六個互斥數字（取得 ok／missing／failed／not_configured／undetermined／no_row）相加＝分母；`ok_with_gaps`（ok 但證據欄缺口）只是 `obtained` 的**子集計數**（只存個數，不存缺哪些、不存基金鍵）。
4. **同一身分隔離**：每列狀態帶 `owner_id`，與清單 `owner_id` 不同者**一律不計入任何數字**，只累計 `excluded_foreign_rows`（個數，不含任何識別）；不同身分的兩次呼叫**互不影響**（模組內無任何可變全域狀態、無快取）。
5. **同鍵多列**（同基金同類）：全同＝一列；**互相矛盾＝`undetermined`**（fail closed，不取最樂觀）。清單外基金的列：不計入、只累計 `outside_list_rows`（個數）。母集內某基金某類**沒有任何列**＝`no_row`（≠ missing；也不是「0 項已取得」）。
6. **輸出不含任何私值**：結果物件只有類別名、狀態碼、整數；**沒有基金鍵、沒有 `owner_id`、沒有比例／百分比／整體欄位**；輸入物件的 `repr` 已遮蔽私欄（不經意 log 也不洩漏）；例外訊息僅常數字樣。
7. **本檔沒有除法、沒有比例、沒有字串組裝、沒有 log／print、沒有 I/O／網路／檔案／環境變數、沒有持久化或快取**（AST 鎖）；不讀時間；不含畫面字樣（Copy Gate）。

## 不處理（誠實限制）
真實持倉讀取與其授權；去重身分口徑（F5 待核）；各類別「項目」是否一基金一項（本檔假設：一基金×一類＝一項，若 F5 裁示不同須另案）；②正確性、③新鮮度（已有 VM）、④OneBrain 分析完整度；任何畫面字樣。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from ui_v3.viewmodels.settings_health import (
    GAP_FIELDS,
    HEALTH_CATEGORY_KEYS,
    HEALTH_STATES,
    STATE_FAILED,
    STATE_MISSING,
    STATE_NOT_CONFIGURED,
    STATE_OK,
    STATE_UNDETERMINED,
)

__all__ = (
    "PRIVATE_CATEGORIES", "LIST_OBTAINED", "LIST_CONFIRMED_NONE", "LIST_NOT_OBTAINED", "LIST_UNDEFINED", "LIST_STATES",
    "BASIS_COUNTED", "BASIS_CONFIRMED_NO_HOLDINGS", "BASIS_LIST_NOT_OBTAINED", "BASIS_LIST_UNDEFINED",
    "HoldingsList", "StatusRow", "PrivateCounts", "PrivateCategory", "PrivateCompleteness", "build_private_completeness",
)

PRIVATE_CATEGORIES = ("fund", "nav", "holdings", "dividend")

LIST_OBTAINED = "obtained"
LIST_CONFIRMED_NONE = "confirmed_none"
LIST_NOT_OBTAINED = "not_obtained"
LIST_UNDEFINED = "undefined"
LIST_STATES = (LIST_OBTAINED, LIST_CONFIRMED_NONE, LIST_NOT_OBTAINED, LIST_UNDEFINED)

BASIS_COUNTED = "counted"
BASIS_CONFIRMED_NO_HOLDINGS = "confirmed_no_holdings"
BASIS_LIST_NOT_OBTAINED = "list_not_obtained"
BASIS_LIST_UNDEFINED = "list_undefined"

_KEY_MAX = 100


def _key_ok(v: object) -> bool:
    return type(v) is str and 0 < len(v) <= _KEY_MAX and v == v.strip() and v.isprintable()


def _count_ok(v: object) -> bool:
    return type(v) is int and v >= 0


@dataclass(frozen=True)
class HoldingsList:
    """呼叫端注入的私人持倉母集。`owner_id`／`fund_keys` 為私欄（`repr` 已遮蔽）。"""
    owner_id: str = field(repr=False)
    state: str
    fund_keys: Tuple[str, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if not _key_ok(self.owner_id):
            raise ValueError("invalid owner")
        if self.state not in LIST_STATES:
            raise ValueError("invalid list state")
        if type(self.fund_keys) is not tuple:
            raise ValueError("invalid fund keys")
        if any(not _key_ok(k) for k in self.fund_keys):
            raise ValueError("invalid fund key")
        if len(set(self.fund_keys)) != len(self.fund_keys):
            raise ValueError("duplicate fund key")
        if (self.state == LIST_OBTAINED) != bool(self.fund_keys):
            raise ValueError("list state and keys disagree")


@dataclass(frozen=True)
class StatusRow:
    """某基金某類的取得狀態（資料層給）。`owner_id`／`fund_key` 為私欄（`repr` 已遮蔽）。"""
    owner_id: str = field(repr=False)
    fund_key: str = field(repr=False)
    category: str
    state: str
    gap_fields: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not (_key_ok(self.owner_id) and _key_ok(self.fund_key)):
            raise ValueError("invalid key")
        if self.category not in PRIVATE_CATEGORIES:
            raise ValueError("invalid category")
        if self.state not in HEALTH_STATES:
            raise ValueError("invalid state")
        if type(self.gap_fields) is not tuple or any(g not in GAP_FIELDS for g in self.gap_fields):
            raise ValueError("invalid gap fields")
        if self.gap_fields and self.state != STATE_OK:
            raise ValueError("gaps only on ok")


@dataclass(frozen=True)
class PrivateCounts:
    """六個互斥數字，相加＝分母；`ok_with_gaps` 是 `obtained` 的子集個數。"""
    obtained: int
    missing: int
    failed: int
    not_configured: int
    undetermined: int
    no_row: int
    ok_with_gaps: int

    def __post_init__(self) -> None:
        for v in (self.obtained, self.missing, self.failed, self.not_configured, self.undetermined, self.no_row, self.ok_with_gaps):
            if not _count_ok(v):
                raise ValueError("invalid count")
        if self.ok_with_gaps > self.obtained:
            raise ValueError("gaps exceed obtained")

    @property
    def total(self) -> int:
        return self.obtained + self.missing + self.failed + self.not_configured + self.undetermined + self.no_row


@dataclass(frozen=True)
class PrivateCategory:
    """一類的私人母集完整度。`denominator is None`＝無從計數；`denominator == 0`＝**確證無持倉**（不是 0 項取得、不產生比例）。"""
    category: str
    basis: str
    denominator: Optional[int]
    counts: Optional[PrivateCounts]

    def __post_init__(self) -> None:
        if self.category not in PRIVATE_CATEGORIES:
            raise ValueError("invalid category")
        if self.basis == BASIS_COUNTED:
            if not (type(self.denominator) is int and self.denominator >= 1) or not isinstance(self.counts, PrivateCounts) or self.counts.total != self.denominator:
                raise ValueError("counted needs matching counts")
        elif self.basis == BASIS_CONFIRMED_NO_HOLDINGS:
            if self.denominator != 0 or self.counts is not None:
                raise ValueError("confirmed none has zero denominator and no counts")
        elif self.basis in (BASIS_LIST_NOT_OBTAINED, BASIS_LIST_UNDEFINED):
            if self.denominator is not None or self.counts is not None:
                raise ValueError("uncountable basis has no denominator")
        else:
            raise ValueError("invalid basis")


@dataclass(frozen=True)
class PrivateCompleteness:
    """四類固定順序；**沒有整體欄位、沒有比例欄位、沒有任何基金鍵或身分**。兩個個數只是隔離／範圍的對帳數字。"""
    categories: Tuple[PrivateCategory, ...]
    excluded_foreign_rows: int
    outside_list_rows: int

    def __post_init__(self) -> None:
        if tuple(c.category for c in self.categories) != PRIVATE_CATEGORIES:
            raise ValueError("categories fixed")
        if not (_count_ok(self.excluded_foreign_rows) and _count_ok(self.outside_list_rows)):
            raise ValueError("invalid count")


_BASIS_BY_LIST_STATE = {
    LIST_CONFIRMED_NONE: BASIS_CONFIRMED_NO_HOLDINGS,
    LIST_NOT_OBTAINED: BASIS_LIST_NOT_OBTAINED,
    LIST_UNDEFINED: BASIS_LIST_UNDEFINED,
}


def build_private_completeness(holdings: HoldingsList, rows: Iterable[StatusRow]) -> PrivateCompleteness:
    """清單＋狀態列 → 四類完整度。純函式、無狀態、不讀任何外部來源；結果不含私值。"""
    if not isinstance(holdings, HoldingsList):
        raise ValueError("invalid holdings")
    foreign = 0
    outside = 0
    cells: Dict[Tuple[str, str], List[StatusRow]] = {}
    members = set(holdings.fund_keys)
    for row in rows:
        if not isinstance(row, StatusRow):
            raise ValueError("invalid row")
        if row.owner_id != holdings.owner_id:
            foreign += 1
            continue
        if row.fund_key not in members:
            outside += 1
            continue
        cells.setdefault((row.fund_key, row.category), []).append(row)
    out: List[PrivateCategory] = []
    for cat in PRIVATE_CATEGORIES:
        if holdings.state != LIST_OBTAINED:
            basis = _BASIS_BY_LIST_STATE[holdings.state]
            out.append(PrivateCategory(cat, basis, 0 if basis == BASIS_CONFIRMED_NO_HOLDINGS else None, None))
            continue
        tally = {STATE_OK: 0, STATE_MISSING: 0, STATE_FAILED: 0, STATE_NOT_CONFIGURED: 0, STATE_UNDETERMINED: 0, "no_row": 0}
        gaps = 0
        for key in holdings.fund_keys:
            found = cells.get((key, cat))
            if not found:
                tally["no_row"] += 1
                continue
            first = found[0]
            if all((r.state, r.gap_fields) == (first.state, first.gap_fields) for r in found):
                tally[first.state] += 1
                if first.state == STATE_OK and first.gap_fields:
                    gaps += 1
            else:
                tally[STATE_UNDETERMINED] += 1          # 同格互相矛盾：fail closed，不取最樂觀
        counts = PrivateCounts(tally[STATE_OK], tally[STATE_MISSING], tally[STATE_FAILED], tally[STATE_NOT_CONFIGURED],
                               tally[STATE_UNDETERMINED], tally["no_row"], gaps)
        out.append(PrivateCategory(cat, BASIS_COUNTED, len(holdings.fund_keys), counts))
    return PrivateCompleteness(tuple(out), foreign, outside)
