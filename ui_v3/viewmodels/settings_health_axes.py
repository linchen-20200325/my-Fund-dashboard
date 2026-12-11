# -*- coding: utf-8 -*-
"""⚙️ 資料健康度 F5 四軸候選：②正確性、④OneBrain 分析完整度（P1 候選；**隔離、未掛載**；純 Python、frozen、建構時驗證）。

依據：GPT #1296 c7581269117（12/11「資料健康中心集中化」）＋F5 amendment §2②④。**候選、待核；未知只占位，不自定門檻／公式／清單。**
①取得完整度＝`settings_health_completeness.py`；③新鮮度＝`settings_health_freshness.py`（已存在，本檔不重寫）。

硬規則（每條有負控測試）：
1. **四軸各自獨立、不合成**：`FourAxes` 只有四個軸欄位，沒有 overall／score／total／health／light 類欄位；
   ④的輸入**不含**①②③任何結果（OneBrain 完整度不冒資料健康）。
2. **投資結論燈≠資料健康**：本檔沒有任何燈號／結論／評等／行動輸入或輸出，也不 import 任何訊號／燈號模組（AST 鎖定）。
3. **資料權利獨立、不併軸**：沒有任何 rights／權利欄位輸入或輸出；權利狀態不影響②④的分子與分母（只有 ④ 的 `rights_unverified`
   「維度」是呼叫端另給的清單，單獨計數、不進分子、不與他維相加）。
4. **不把延遲當距今、不用 TTL 冒新鮮度**：③不在本檔；本檔沒有任何時間／TTL 輸入（AST 鎖定無 datetime／time import）。
5. **②正確性**：取數成功≠已驗證；**必要檢查全數明確通過**才 `passed`；必要檢查清單未核（None／空）＝`undetermined`
   （原因 `required_checks_unapproved`），**不是通過、也不是缺資料**；任一必要檢查 `fail`＝`failed`（勝過 undetermined）；
   缺結果／未知值（任何不是明確 `pass` 者）＝`undetermined`（fail-closed，未知≠pass）；
   `not_applicable` **須證**：`applicable=False` 且帶 `na_basis_ref`（已核適用規則的引用）才成立；沒有依據引用＝`undetermined`
   （原因 `not_applicable_unproven`），不推論、不因「沒資料」就算不適用。
   **完整計數／適用分母（是否扣除不適用項）的定義待核**：本檔只給互斥四態計數與母集大小，**不提供**「適用分母」或任何比例。
6. **分母**：母集由呼叫端以「應檢查／應分析的項目鍵清單」注入；`None`＝母集未定→`population_undefined`，**不產生計數與任何比例**
   （呈現語意：應取得項目尚未確定，無法計算比例）；已定義但為空＝`zero_denominator`（**不得 0／0、0%、100%**）。
   母集內沒有對應輸入列的項目計為 `undetermined`（原因 `no_result_row`），不當通過；母集外的輸入列只列入 `outside_population`，不進分子。
7. **沒有比例／百分比欄位、沒有「完整」「正常」狀態**；④ 各維度（未讀／拒收／過期／反證缺口／權利未核）各自計數、**互不相加、不產生單一「未完成」數**。
8. **④ 兩層母集（GPT c7581269117 12/11 13:39）**：`demand`＝全需求覆蓋母集（應取得／應分析的全部需求項）；`qualified`＝其中**已證合法合格**者。
   已完成分析的分子**只算 qualified**；權利未核／拒收／過期／反證缺口／未讀**分列於全需求覆蓋**（對 demand 計數），
   **不入已完成分子**；**未證合法者不得混入合格分母**；來源被權利隔離＝其需求項仍在 demand、計入 `rights_unverified`，
   **不得因隔離而縮小分母或稱完整**。`qualified ⊄ demand` 當場拋錯；`qualified` 未定＝分子不可判定（`qualified_undefined`）。
   完整計數與適用分母的正式定義待核（BL-0527／D2-G2），本檔不提供比例、不提供「完整」。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Optional, Sequence, Tuple

__all__ = (
    "CHECK_PASS", "CHECK_FAIL", "CHECK_UNDETERMINED", "CHECK_RESULTS",
    "ITEM_PASSED", "ITEM_FAILED", "ITEM_UNDETERMINED", "ITEM_NOT_APPLICABLE",
    "BASIS_POPULATION_UNDEFINED", "BASIS_ZERO_DENOMINATOR", "BASIS_EVALUABLE", "BASIS_QUALIFIED_UNDEFINED",
    "REASON_REQUIRED_CHECKS_UNAPPROVED", "REASON_NA_UNPROVEN", "REASON_NO_RESULT_ROW", "REASON_CHECK_FAILED", "REASON_CHECK_NOT_RUN",
    "CorrectnessInput", "ItemResult", "CorrectnessAxis", "build_correctness",
    "OneBrainDims", "OneBrainAxis", "build_onebrain_completeness", "FourAxes",
)

CHECK_PASS = "pass"
CHECK_FAIL = "fail"
CHECK_UNDETERMINED = "undetermined"
CHECK_RESULTS = (CHECK_PASS, CHECK_FAIL, CHECK_UNDETERMINED)

ITEM_PASSED = "passed"
ITEM_FAILED = "failed"
ITEM_UNDETERMINED = "undetermined"
ITEM_NOT_APPLICABLE = "not_applicable"

BASIS_POPULATION_UNDEFINED = "population_undefined"   # 母集未定：無從計數（≠0）；呈現「應取得項目尚未確定，無法計算比例」
BASIS_ZERO_DENOMINATOR = "zero_denominator"           # 母集已定義但為空：不得 0／0、0%、100%
BASIS_EVALUABLE = "evaluable"

REASON_REQUIRED_CHECKS_UNAPPROVED = "required_checks_unapproved"
REASON_NA_UNPROVEN = "not_applicable_unproven"
REASON_NO_RESULT_ROW = "no_result_row"
REASON_CHECK_FAILED = "check_failed"
REASON_CHECK_NOT_RUN = "check_not_run_or_undetermined"


def _key(name: str, v: object) -> str:
    if type(v) is not str or not v.strip():
        raise ValueError(f"{name} 必須是非空字串，收到 {v!r}")
    return v


def _keys(name: str, v: object) -> Optional[Tuple[str, ...]]:
    """None＝母集（清單）未定；否則必須是不重複的非空字串序列。"""
    if v is None:
        return None
    if isinstance(v, (str, bytes)) or not isinstance(v, (list, tuple, set, frozenset)):
        raise TypeError(f"{name} 必須是序列或 None，收到 {type(v).__name__}")
    items = tuple(_key(name, x) for x in v)
    if len(set(items)) != len(items):
        raise ValueError(f"{name} 不得有重複項（母集以身分鍵去重，不靠計數去重）")
    return items


# ───────────────────────────── ②正確性 ─────────────────────────────

@dataclass(frozen=True)
class CorrectnessInput:
    """一個資料項的正確性輸入。`required_checks`＝已核的必要檢查 id（None／空＝清單未核）；`results`＝已執行檢查的結果。
    `applicable=False` 必須由呼叫端依已核適用規則明示（本檔不推論不適用）。**沒有 rights／fetch_ok／ok 之類欄位。**"""

    key: str
    required_checks: Optional[Tuple[str, ...]] = None
    results: Mapping[str, str] = field(default_factory=dict)
    applicable: bool = True
    na_basis_ref: Optional[str] = None   # `applicable=False` 的依據引用（已核適用規則）；沒有＝不適用未證

    def __post_init__(self) -> None:
        _key("key", self.key)
        if self.required_checks is not None:
            object.__setattr__(self, "required_checks", _keys("required_checks", self.required_checks))
        if not isinstance(self.results, Mapping):
            raise TypeError("results 必須是對映")
        for cid in self.results:
            _key("check id", cid)
        if type(self.applicable) is not bool:
            raise TypeError("applicable 必須是 bool（不推論、不接受 None）")
        if self.na_basis_ref is not None:
            _key("na_basis_ref", self.na_basis_ref)
            if self.applicable is True:
                raise ValueError("applicable=True 不得帶不適用依據")


@dataclass(frozen=True)
class ItemResult:
    key: str
    state: str                       # passed／failed／undetermined／not_applicable
    reason_code: Optional[str]       # passed 與 not_applicable 為 None；其餘必帶
    failed_checks: Tuple[str, ...] = ()
    unrun_checks: Tuple[str, ...] = ()


def _judge_item(item: CorrectnessInput) -> ItemResult:
    if item.applicable is False:
        if item.na_basis_ref is None:   # 不適用須證；沒有依據引用＝無法判定，不是不適用
            return ItemResult(item.key, ITEM_UNDETERMINED, REASON_NA_UNPROVEN)
        return ItemResult(item.key, ITEM_NOT_APPLICABLE, None)
    req = item.required_checks
    if not req:   # None 或空 → 清單未核；不是通過、不是缺資料
        return ItemResult(item.key, ITEM_UNDETERMINED, REASON_REQUIRED_CHECKS_UNAPPROVED)
    failed = tuple(c for c in req if item.results.get(c) == CHECK_FAIL)
    if failed:    # fail 勝過 undetermined
        return ItemResult(item.key, ITEM_FAILED, REASON_CHECK_FAILED, failed_checks=failed)
    unrun = tuple(c for c in req if item.results.get(c) != CHECK_PASS)   # 缺、undetermined、任何未知值都不是 pass
    if unrun:
        return ItemResult(item.key, ITEM_UNDETERMINED, REASON_CHECK_NOT_RUN, unrun_checks=unrun)
    return ItemResult(item.key, ITEM_PASSED, None)


@dataclass(frozen=True)
class CorrectnessAxis:
    """②正確性（單一範圍；呼叫端可對八類各建一份）。計數互斥且相加＝denominator；**沒有比例／整體欄位**。"""

    basis: str
    denominator: Optional[int]
    passed: Optional[int]
    failed: Optional[int]
    undetermined: Optional[int]
    not_applicable: Optional[int]
    item_results: Tuple[ItemResult, ...] = ()
    outside_population: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        counts = (self.passed, self.failed, self.undetermined, self.not_applicable)
        if self.basis == BASIS_POPULATION_UNDEFINED:
            if self.denominator is not None or any(c is not None for c in counts) or self.item_results:
                raise ValueError("母集未定時分母、計數、逐項結果都必須是缺值（無從計數≠0）")
            return
        if self.basis == BASIS_ZERO_DENOMINATOR:
            if self.denominator != 0 or any(c != 0 for c in counts) or self.item_results:
                raise ValueError("zero_denominator 的分母與計數必須是 0 且沒有逐項結果")
            return
        if self.basis != BASIS_EVALUABLE or not isinstance(self.denominator, int) or self.denominator <= 0:
            raise ValueError("evaluable 的分母必須是正整數")
        if sum(counts) != self.denominator or len(self.item_results) != self.denominator:
            raise ValueError("四態計數必須互斥且加總＝分母")


def build_correctness(population: Optional[Sequence[str]], inputs: Sequence[CorrectnessInput]) -> CorrectnessAxis:
    """純函式、同輸入同輸出；不讀時間、不取數、不排序以外的改寫。`population`＝應檢查項目鍵（None＝未定）。"""
    pop = _keys("population", population)
    rows = tuple(inputs)
    if not all(isinstance(r, CorrectnessInput) for r in rows):
        raise TypeError("inputs 必須全是 CorrectnessInput")
    by_key = {}
    for r in rows:
        if r.key in by_key:
            raise ValueError(f"重複的輸入鍵 {r.key!r}")
        by_key[r.key] = r
    if pop is None:
        return CorrectnessAxis(BASIS_POPULATION_UNDEFINED, None, None, None, None, None)
    if not pop:
        return CorrectnessAxis(BASIS_ZERO_DENOMINATOR, 0, 0, 0, 0, 0)
    item_results = tuple(_judge_item(by_key[k]) if k in by_key else ItemResult(k, ITEM_UNDETERMINED, REASON_NO_RESULT_ROW) for k in pop)
    n = {s: sum(1 for v in item_results if v.state == s) for s in (ITEM_PASSED, ITEM_FAILED, ITEM_UNDETERMINED, ITEM_NOT_APPLICABLE)}
    return CorrectnessAxis(BASIS_EVALUABLE, len(pop), n[ITEM_PASSED], n[ITEM_FAILED], n[ITEM_UNDETERMINED],
                           n[ITEM_NOT_APPLICABLE], item_results, tuple(sorted(set(by_key) - set(pop))))


# ───────────────────────────── ④OneBrain 分析完整度 ─────────────────────────────

BASIS_QUALIFIED_UNDEFINED = "qualified_undefined"   # 全需求母集已定，但「已證合法合格」子集未定：分子不可判定


@dataclass(frozen=True)
class OneBrainDims:
    """各維度各自的證據鍵清單（None＝該維度無法判定／未提供，**不是 0**）。維度之間不相加；一律對**全需求母集**計數。"""

    unread: Optional[Tuple[str, ...]] = None
    refused: Optional[Tuple[str, ...]] = None
    expired: Optional[Tuple[str, ...]] = None
    counter_gap: Optional[Tuple[str, ...]] = None
    rights_unverified: Optional[Tuple[str, ...]] = None

    def __post_init__(self) -> None:
        for name in ("unread", "refused", "expired", "counter_gap", "rights_unverified"):
            object.__setattr__(self, name, _keys(name, getattr(self, name)))


@dataclass(frozen=True)
class OneBrainAxis:
    """④OneBrain 分析完整度（兩層母集；**計數待核、無比例、無「完整」欄位**）。

    - `demand_total`：全需求覆蓋母集大小；`qualified_total`：其中已證合法合格者；`analyzed`：qualified 內已完成分析者（唯一分子）。
    - 各維度（含 `not_qualified`＝demand 中未證合法合格者）都對 **demand** 計數、互不相加、不入分子；None＝該維度無法判定。
    """

    basis: str
    demand_total: Optional[int]
    qualified_total: Optional[int]
    analyzed: Optional[int]
    not_qualified: Optional[int]
    unread: Optional[int]
    refused: Optional[int]
    expired: Optional[int]
    counter_gap: Optional[int]
    rights_unverified: Optional[int]
    outside_demand: Tuple[str, ...] = ()
    analyzed_not_qualified: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        dims = (self.not_qualified, self.unread, self.refused, self.expired, self.counter_gap, self.rights_unverified)
        if self.basis == BASIS_POPULATION_UNDEFINED:
            if any(x is not None for x in (self.demand_total, self.qualified_total, self.analyzed) + dims):
                raise ValueError("全需求母集未定時，所有計數都必須是缺值（無從計數≠0）")
            return
        if self.basis == BASIS_ZERO_DENOMINATOR:
            if self.demand_total != 0 or self.qualified_total != 0 or self.analyzed != 0 or any(d not in (None, 0) for d in dims):
                raise ValueError("zero_denominator 的母集與分子必須是 0")
            return
        if not isinstance(self.demand_total, int) or self.demand_total <= 0:
            raise ValueError("全需求母集大小必須是正整數")
        if self.basis == BASIS_QUALIFIED_UNDEFINED:
            if self.qualified_total is not None or self.analyzed is not None or self.not_qualified is not None:
                raise ValueError("合格子集未定時，合格分母／分子／未合格數都必須是缺值")
        elif self.basis == BASIS_EVALUABLE:
            if not isinstance(self.qualified_total, int) or not 0 <= self.qualified_total <= self.demand_total:
                raise ValueError("合格母集必須在 0..全需求母集")
            if not isinstance(self.analyzed, int) or not 0 <= self.analyzed <= self.qualified_total:
                raise ValueError("分子必須在 0..合格母集（不得灌入未合格者）")
            if self.not_qualified != self.demand_total - self.qualified_total:
                raise ValueError("未合格數必須等於全需求母集 − 合格母集")
        else:
            raise ValueError(f"未知的 basis {self.basis!r}")
        for d in dims[1:]:
            if d is not None and not 0 <= d <= self.demand_total:
                raise ValueError("維度計數必須在 0..全需求母集")


def build_onebrain_completeness(demand: Optional[Sequence[str]], qualified: Optional[Sequence[str]],
                                analyzed: Sequence[str], dims: Optional[OneBrainDims] = None) -> OneBrainAxis:
    """純函式。**簽章刻意不含①②③的任何結果**。
    `demand`＝全需求覆蓋母集（None＝未定）；`qualified`＝其中已證合法合格者（None＝未定；必須是 demand 的子集，否則拋錯）。
    分子＝`analyzed ∩ qualified`；不在 qualified 的「已分析」只列 `analyzed_not_qualified`，不灌分子；不在 demand 者列 `outside_demand`。
    各維度只對 demand 計數；權利隔離的來源其需求項仍留在 demand（不縮分母）。"""
    dem = _keys("demand", demand)
    done = _keys("analyzed", tuple(analyzed) if analyzed is not None else ())
    d = dims if dims is not None else OneBrainDims()
    if not isinstance(d, OneBrainDims):
        raise TypeError("dims 必須是 OneBrainDims")
    if dem is None:
        return OneBrainAxis(BASIS_POPULATION_UNDEFINED, None, None, None, None, None, None, None, None, None)
    qual = _keys("qualified", qualified)
    if qual is not None and not set(qual) <= set(dem):
        raise ValueError("qualified 必須是 demand 的子集（未證合法者不得混入合格分母，也不得憑空多出需求）")
    D = set(dem)

    def cnt(xs):
        return None if xs is None else len(D & set(xs))

    if not dem:
        if qual:
            raise ValueError("全需求母集為空時 qualified 也必須為空")
        return OneBrainAxis(BASIS_ZERO_DENOMINATOR, 0, 0, 0, None if qual is None else 0, cnt(d.unread), cnt(d.refused),
                            cnt(d.expired), cnt(d.counter_gap), cnt(d.rights_unverified), tuple(sorted(done)))
    outside = tuple(sorted(set(done) - D))
    if qual is None:
        return OneBrainAxis(BASIS_QUALIFIED_UNDEFINED, len(D), None, None, None, cnt(d.unread), cnt(d.refused),
                            cnt(d.expired), cnt(d.counter_gap), cnt(d.rights_unverified), outside, ())
    Q = set(qual)
    return OneBrainAxis(BASIS_EVALUABLE, len(D), len(Q), len(Q & set(done)), len(D - Q), cnt(d.unread), cnt(d.refused),
                        cnt(d.expired), cnt(d.counter_gap), cnt(d.rights_unverified), outside,
                        tuple(sorted((set(done) & D) - Q)))


# ───────────────────────────── 四軸並列（不合成）─────────────────────────────

@dataclass(frozen=True)
class FourAxes:
    """四軸並列承載：①②③④ 各自獨立物件，**只有這四個欄位**（沒有整體／總分／燈號）。①③型別由呼叫端注入（既有 VM）。"""

    completeness: object
    correctness: CorrectnessAxis
    freshness: object
    onebrain: OneBrainAxis

    def __post_init__(self) -> None:
        if not isinstance(self.correctness, CorrectnessAxis) or not isinstance(self.onebrain, OneBrainAxis):
            raise TypeError("②④ 必須是本檔的 CorrectnessAxis／OneBrainAxis")
        if self.completeness is None or self.freshness is None:
            raise ValueError("①③ 必須由呼叫端提供（缺值不以預設補）")
