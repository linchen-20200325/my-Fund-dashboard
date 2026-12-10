"""OB 離線證據輸入器（C-OB-EVIDENCE-OFFLINE-1）：獨立純函式，不接任何 UI／Provider／Runtime。

授權：GPT 總管 #1296 comment 7132782309（限定離線切片；不核准 Digest schema／Runtime；D2-G2 未宣稱通過）。
本模組**只做三件事**：
1. `admit()`：接收「既有已驗收准入結果」（`support_refs`／`contradicting_evidence_refs`／
   `rejected_metrics`／`data_gaps`／可信邊界＋三條權利軸），**R2／R3／R4 任一軸非 `ALLOWED`
   或輸入自相矛盾即整筆拒收**（`RJ3:rights_unverified`／`input_inconsistent`），被拒內容**不進入**輸出；
   獲准者**原樣**保留支持證據、反證、資料缺口、可信邊界。三主題（風險防禦／現金流／趨勢觀察）
   **共用同一份獲准證據**，只是不同視圖。
2. `EvidenceBundle.by_lens()`：同一獲准集合的主題視圖（不複製、不改寫）。
3. `explain()`：把「某主題視圖」交給**呼叫端注入**的 `AnalysisProvider`（預設不啟用）。
   AI 停用／無證據／逾時／錯誤／例外 一律回結構化結果、**不 raise**，且**證據欄位與規則數值逐位不變**——
   UI 永遠可以只顯示 `result.evidence`，不依賴 AI 文字。

⛔ 不重算、不改寫任何正式投資規則；沒有 Digest schema；沒有風險等級／行動／預測；
沒有網路、檔案、時鐘、環境變數（受 `tests/test_onebrain_offline_guard.py` 的 AST 白名單約束）。
缺值不補 0；沒有任何「正常」「無異常」狀態值：證據不足時 `status` 只會是 `insufficient`。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Mapping, Optional, Sequence

from services.onebrain.provider_interface import AnalysisProvider
from services.onebrain.provider_types import ProviderOutcome, ProviderRequest

LENS_RISK = "risk_defense"
LENS_CASHFLOW = "cashflow"
LENS_TREND = "trend_watch"
LENSES = (LENS_RISK, LENS_CASHFLOW, LENS_TREND)

RIGHT_AXES = ("R2", "R3", "R4")  # 進 OneBrain＝R2（顯示）∧R3（衍生）∧R4（AI 使用）
REASON_RJ3 = "RJ3:rights_unverified"
REASON_INCONSISTENT = "input_inconsistent"

CONTRADICTION_STATES = ("found", "not_found_in_window", "not_evaluable", "not_searched")
CARD_STATUSES = ("partial", "insufficient")
# 證據項裡不得出現的欄位（避免把結論／行動／評等夾帶進「證據」）
_FORBIDDEN_EVIDENCE_KEYS = frozenset(
    {"risk_level", "risk_cap", "action", "recommendation", "score", "rating", "verdict"}
)


class RightState(Enum):
    """權利值只有三種；`archived`／`DENY-SIGNAL`／`UNVERIFIED` 都不是授權值。"""

    ALLOWED = "ALLOWED"
    UNKNOWN = "UNKNOWN"
    DENY = "DENY"


@dataclass(frozen=True)
class RightGrant:
    """單一權利軸的宣告。`ALLOWED` 成立需：有依據引用、範圍涵蓋該軸、未過期未撤銷、非推論。"""

    state: str = "UNKNOWN"
    basis_ref: str = ""
    scope: tuple = ()
    synthetic: bool = False
    expired: bool = False
    revoked: bool = False
    inferred: bool = False


def effective_right(grant: object, axis: str) -> RightState:
    """把宣告折算成有效權利值（fail-closed：任何不確定、畸形或讀取例外都折成 UNKNOWN，不丟例外）。"""
    try:
        return _effective_right(grant, axis)
    except Exception:  # noqa: BLE001 — 權利檢查中的任何例外（含容器 __contains__／__iter__）一律 UNKNOWN
        return RightState.UNKNOWN


def _effective_right(grant: object, axis: str) -> RightState:
    if not isinstance(grant, RightGrant):
        return RightState.UNKNOWN
    raw = grant.state.strip().upper() if isinstance(grant.state, str) else ""
    if raw in ("DENY", "DENY-SIGNAL"):  # 舊詞 DENY-SIGNAL 正規化為 DENY（不是授權）
        return RightState.DENY
    if raw != "ALLOWED":
        return RightState.UNKNOWN
    if not (isinstance(grant.basis_ref, str) and grant.basis_ref.strip()):
        return RightState.UNKNOWN
    scope = grant.scope
    # scope 必須是 tuple／list／set／frozenset 確切型別（不是 str：避免 "R2R3R4" 子字串誤判）；
    # **完整校驗**：逐一走訪成純 tuple，每個元素都必須是 str（["R4", None] 不得獲准）；
    # 之後只對這個純 tuple 做成員判斷，**不呼叫容器自己的 __contains__**（子類可說謊或拋例外）。
    # 只認內建確切型別（不收子類：子類可覆寫 __contains__／__iter__ 說謊或拋例外 → fail-closed）
    if type(scope) not in (tuple, list, set, frozenset):
        return RightState.UNKNOWN
    elems = tuple(scope)
    # 元素也限確切內建 str（`type(x) is str`）：str 子類可覆寫 __eq__ 冒充任何軸，比較前先拒絕
    if not all(type(x) is str for x in elems) or type(axis) is not str or axis not in elems:
        return RightState.UNKNOWN
    if grant.expired is not False or grant.revoked is not False or grant.inferred is not False:
        return RightState.UNKNOWN
    # No-Fake（客戶 2026-12-03）：合成權利宣告在產品 API **永遠不放行**（沒有任何測試模式／旗標可開）；
    # 測試需要合成准入時只能走測試夾具目錄的輔助函式（不屬產品程式碼）。
    if grant.synthetic is not False:
        return RightState.UNKNOWN
    return RightState.ALLOWED


def _snapshot(obj: object) -> object:
    """深拷貝成純 dict／list／tuple／純量（輸出與輸入互不別名）。"""
    if isinstance(obj, Mapping):
        return {str(k): _snapshot(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_snapshot(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(_snapshot(v) for v in obj)
    return obj


def _ser(obj: object) -> str:
    """決定性序列化（排序鍵），供 provider 輸入文字與測試比對；不改寫任何值。"""
    if isinstance(obj, dict):
        return "{" + ",".join(f"{k}:{_ser(obj[k])}" for k in sorted(obj)) + "}"
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(_ser(v) for v in obj) + "]"
    return repr(obj)


@dataclass(frozen=True, slots=True)
class AdmittedCard:
    """既有准入結果（輸入）。`rights` 的鍵為 R2／R3／R4。"""

    card_id: str
    lens: tuple
    support_refs: tuple = ()
    contradicting_evidence_refs: tuple = ()
    contradiction_search: str = "not_searched"
    rejected_metrics: tuple = ()
    data_gaps: tuple = ()
    credibility_boundary: Optional[Mapping] = None
    rights: Optional[Mapping] = None
    card_status: str = "insufficient"

    def __post_init__(self) -> None:
        if not isinstance(self.card_id, str) or not self.card_id.strip():
            raise ValueError("card_id 不可為空")
        if not isinstance(self.lens, (list, tuple)) or not self.lens:
            raise ValueError("lens 不可為空")
        # 驗證時只迭代一次並固定成不可變 tuple：之後即使原 list 被改動或迭代會拋錯，路由用主題也不再變
        frozen = tuple(self.lens)
        if not frozen:
            raise ValueError("lens 不可為空")
        for lens in frozen:
            if type(lens) is not str or lens not in LENSES:
                raise ValueError("未知主題")
        object.__setattr__(self, "lens", frozen)
        if self.contradiction_search not in CONTRADICTION_STATES:
            raise ValueError("未知 contradiction_search")
        if self.card_status not in CARD_STATUSES:
            raise ValueError("card_status 只能是 partial／insufficient")


@dataclass(frozen=True)
class ApprovedEvidence:
    """獲准進入 OneBrain 的證據（原樣保留）。"""

    card_id: str
    lens: tuple
    support_refs: tuple
    contradicting_evidence_refs: tuple
    contradiction_search: str
    rejected_metrics: tuple  # 上游已拒指標（只作追溯；不是證據）
    data_gaps: tuple
    credibility_boundary: dict
    card_status: str


@dataclass(frozen=True)
class RefusedEvidence:
    """被拒收者：只留原因碼與權利狀態，**不含任何證據內容**。"""

    card_id: str
    reason_codes: tuple
    rights_detail: tuple  # ((軸, 有效值字串), …)
    data_gaps: tuple
    lens: tuple = ()  # 路由用主題（建構時已驗證的卡屬性，非證據內容）；供短解釋保留各主題的固定拒收缺口


def has_usable_support(item) -> bool:
    """D5：該卡是否有「可用的支持證據」（才可讓狀態／結論判 `partial`）。

    條件：`card_status` 不是 `insufficient`，且至少一筆支持證據同時帶有效 `source` 與 `as_of`（ISO 日期）。
    缺 source／as_of＝如實不可用（不補、不猜）；證據項本身仍原樣保留在 `support_refs`，只是不讓它撐起 `partial`。
    """
    if item.card_status == "insufficient":
        return False
    return any(
        isinstance(ref, Mapping) and _valid_source(ref.get("source")) and _PROVENANCE_CHECKS["as_of"](ref.get("as_of"))
        for ref in item.support_refs
    )


@dataclass(frozen=True)
class EvidenceBundle:
    approved: tuple
    refused: tuple

    @property
    def data_gaps(self) -> tuple:
        """彙總缺口（獲准者的缺口＋被拒者的缺口），以 `card_id:code` 標示來源。"""
        out = []
        for item in self.approved + self.refused:
            for code in item.data_gaps:
                out.append(f"{item.card_id}:{code}")
        return tuple(out)

    @property
    def status(self) -> str:
        """只有 `partial`／`insufficient`；**沒有任何『正常』『無異常』狀態**。"""
        return "partial" if any(has_usable_support(a) for a in self.approved) else "insufficient"

    def by_lens(self, lens: str) -> tuple:
        """同一份獲准集合的主題視圖（回傳同一批物件，不複製、不改寫）。"""
        if lens not in LENSES:
            raise ValueError("未知主題")
        return tuple(a for a in self.approved if lens in a.lens)


def _inconsistent(card: AdmittedCard) -> bool:
    """證據結構是否自相矛盾或畸形（fail-closed：任何無法確認的結構都視為矛盾；不丟例外、不夾帶內容）。"""
    try:
        seqs = (card.support_refs, card.contradicting_evidence_refs, card.rejected_metrics, card.data_gaps)
        if not all(isinstance(x, (tuple, list)) for x in seqs):
            return True
        rejected_names = set()
        for r in card.rejected_metrics:
            if not isinstance(r, Mapping):
                return True
            name = r.get("metric")
            if not isinstance(name, str):
                return True
            rejected_names.add(name)
        for ref in tuple(card.support_refs) + tuple(card.contradicting_evidence_refs):
            if not isinstance(ref, Mapping):
                return True
            if _FORBIDDEN_EVIDENCE_KEYS & set(ref.keys()):
                return True
            metric = ref.get("metric")
            if metric is not None and not isinstance(metric, str):
                return True
            if isinstance(metric, str) and metric in rejected_names:
                return True
        # D4：contradiction_search 與反證項必須自洽——found 必有反證項；not_found_in_window 不得帶反證項。
        # （not_evaluable／not_searched 的語意仍待裁，不在此判定。）
        n_counter = len(card.contradicting_evidence_refs)
        if card.contradiction_search == "found" and n_counter == 0:
            return True
        if card.contradiction_search == "not_found_in_window" and n_counter > 0:
            return True
        return False
    except Exception:  # noqa: BLE001 — 無法確認即視為矛盾
        return True


def _card_right_states(card: AdmittedCard) -> list:
    """逐軸折算權利；任何讀取例外（含 rights 對映的 get）→ 該卡三軸全 UNKNOWN（RJ3），不中斷批次。"""
    try:
        rights = card.rights if isinstance(card.rights, Mapping) else {}
        return [(axis, effective_right(rights.get(axis), axis)) for axis in RIGHT_AXES]
    except Exception:  # noqa: BLE001
        return [(axis, RightState.UNKNOWN) for axis in RIGHT_AXES]


def _routing_lens(card: AdmittedCard) -> tuple:
    """路由主題：直接從**基底類別**的 slot 描述器取建構時 `__post_init__` 已驗證寫入的不可變 tuple。

    `AdmittedCard` 為 `slots=True`：值存在 slot，不在實例 `__dict__`；此處以 `AdmittedCard.lens.__get__(card)`
    顯式走基底描述器，**不經** `card.lens`／子類覆寫的 `__getattribute__`／同名 property／子類 `__dict__` 描述器，
    子類無法在建構後讓此處回傳另一個合法主題。任何異常或型別不符 → ()（單卡隔離，不中斷批次）。
    （刻意不防禦惡意同程序反射，如以 `object.__setattr__` 繞過 frozen 直接改 slot——不在威脅邊界內。）
    """
    try:
        lens = AdmittedCard.lens.__get__(card)
        if type(lens) is tuple and lens and all(type(x) is str and x in LENSES for x in lens):
            return lens
    except Exception:  # noqa: BLE001
        pass
    return ()


def admit(cards: Sequence[AdmittedCard]) -> EvidenceBundle:
    """逐筆准入。R2／R3／R4 任一非 `ALLOWED`，或輸入自相矛盾 → 拒收（不丟例外、不洩漏內容）。

    No-Fake（客戶 2026-12-03）：產品 API **沒有合成證據准入模式，也沒有任何模式參數**——合成權利宣告
    （`RightGrant.synthetic`）一律拒收。測試需要合成准入時改用測試夾具目錄的 `synthetic_admit` 輔助（不屬產品程式碼）。
    """
    approved, refused = [], []
    for card in cards:
        if not isinstance(card, AdmittedCard):
            raise TypeError("cards 的每個元素必須是 AdmittedCard")
        states = _card_right_states(card)
        fixed_lens = _routing_lens(card)
        reasons = []
        gaps = []
        if any(s is not RightState.ALLOWED for _, s in states):
            # 權利不合：只回固定 RJ3；**不檢視證據內容**（不論其結構是否畸形，不外洩、不拋例外）
            reasons.append(REASON_RJ3)
            gaps.append("rights_unverified")
        elif _inconsistent(card):
            reasons.append(REASON_INCONSISTENT)
            gaps.append("input_inconsistent")
        if reasons:
            refused.append(
                RefusedEvidence(
                    card_id=card.card_id,
                    reason_codes=tuple(reasons),
                    rights_detail=tuple((a, s.value) for a, s in states),
                    data_gaps=tuple(gaps),
                    lens=fixed_lens,
                )
            )
            continue
        try:
            if not fixed_lens:
                raise ValueError("lens 無法固定")  # 無固定主題者不得獲准（落入下方固定 input_inconsistent 拒收）
            boundary = _snapshot(card.credibility_boundary) if isinstance(card.credibility_boundary, Mapping) else {}
            item = ApprovedEvidence(
                card_id=card.card_id,
                lens=fixed_lens,
                support_refs=_snapshot(card.support_refs),
                contradicting_evidence_refs=_snapshot(card.contradicting_evidence_refs),
                contradiction_search=card.contradiction_search,
                rejected_metrics=_snapshot(card.rejected_metrics),
                data_gaps=tuple(str(g) for g in card.data_gaps),
                credibility_boundary=boundary,
                card_status=card.card_status,
            )
        except Exception:  # noqa: BLE001 — 快照失敗：按卡回固定 input_inconsistent；不夾帶例外訊息／內容、不中斷其他卡
            refused.append(
                RefusedEvidence(
                    card_id=card.card_id,
                    reason_codes=(REASON_INCONSISTENT,),
                    rights_detail=tuple((a, s.value) for a, s in states),
                    data_gaps=("input_inconsistent",),
                    lens=fixed_lens,
                )
            )
            continue
        approved.append(item)
    return EvidenceBundle(approved=tuple(approved), refused=tuple(refused))


class ExplainStatus(Enum):
    DISABLED = "disabled"
    NO_EVIDENCE = "no_evidence"
    OK = "ok"
    FAILED = "failed"  # Provider 回報失敗／降級／逾時
    ERROR = "error"  # Provider 丟例外或回傳非預期型別


@dataclass(frozen=True)
class ExplanationResult:
    """`evidence` 永遠是同一份獲准證據視圖；`text` 只來自 Provider 且與證據分離。"""

    lens: str
    status: ExplainStatus
    evidence: tuple
    text: str = ""
    is_fake: bool = False
    failure_kind: str = ""


def _request_text(view: tuple) -> str:
    return "\n".join(
        _ser(
            {
                "card_id": a.card_id,
                "support_refs": a.support_refs,
                "contradicting_evidence_refs": a.contradicting_evidence_refs,
                "contradiction_search": a.contradiction_search,
                "data_gaps": a.data_gaps,
                "credibility_boundary": a.credibility_boundary,
            }
        )
        for a in view
    )


def explain(
    bundle: EvidenceBundle,
    lens: str,
    provider: Optional[AnalysisProvider] = None,
    *,
    enabled: bool = False,
    request_id: str = "ob-evidence-1",
    model: str = "ob-evidence-offline",
    timeout_seconds: float = 5.0,
) -> ExplanationResult:
    """取得某主題的解釋；任何 AI 問題都**不 raise、不影響 `evidence`**。"""
    if not isinstance(bundle, EvidenceBundle):
        raise TypeError("bundle 必須是 EvidenceBundle")
    view = bundle.by_lens(lens)
    if not enabled or provider is None:
        return ExplanationResult(lens=lens, status=ExplainStatus.DISABLED, evidence=view)
    if not any(has_usable_support(a) for a in view):
        return ExplanationResult(lens=lens, status=ExplainStatus.NO_EVIDENCE, evidence=view)
    try:
        request = ProviderRequest(
            request_id=request_id,
            model=model,
            input_text=_request_text(view),
            timeout_seconds=timeout_seconds,
            max_retries=0,
        )
        outcome = provider.invoke(request)
    except TimeoutError:
        return ExplanationResult(lens=lens, status=ExplainStatus.FAILED, evidence=view, failure_kind="timeout")
    except Exception:  # noqa: BLE001 — Provider 層任何例外都不得阻塞 UI；只回類別，不夾帶訊息
        return ExplanationResult(lens=lens, status=ExplainStatus.ERROR, evidence=view)
    if not isinstance(outcome, ProviderOutcome):
        return ExplanationResult(lens=lens, status=ExplainStatus.ERROR, evidence=view)
    if outcome.failure is not None:
        return ExplanationResult(
            lens=lens,
            status=ExplainStatus.FAILED,
            evidence=view,
            is_fake=outcome.failure.is_fake,
            failure_kind=outcome.failure.kind.value,
        )
    return ExplanationResult(
        lens=lens,
        status=ExplainStatus.OK,
        evidence=view,
        text=outcome.response.text,
        is_fake=outcome.response.is_fake,
    )


# ═════════════ 三主題短解釋（確定性骨架；AI 文字只是附帶欄位） ═════════════
# 「結論」只由獲准證據的**狀態**決定（固定句型），不是投資判斷、不是風險等級、不由 AI 產生。
CONCLUSION_INSUFFICIENT = "證據不足：本主題沒有任何獲准的支持證據。"
CONCLUSION_PARTIAL = "僅陳述證據狀態：已有獲准支持證據，另見反證與資料缺口；不構成投資判斷或行動建議。"
CONTRADICTION_TEXT = {
    "found": "有反面證據",
    "not_found_in_window": "未找到反面證據（不等於無反證）",
    "not_evaluable": "反證無法評估",
    "not_searched": "未搜尋反證",
}
# AI 附帶文字若含下列詞彙（行動／評等／無異常類），整段捨棄；AI 不得改寫結論或風控決策
_AI_TEXT_FORBIDDEN = ("買進", "賣出", "加碼", "減碼", "持有", "停損", "建議", "無異常", "低風險", "高風險",
                      "安全", "正常", "保證", "必漲", "必跌", "預測",
                      # 「風險有限」類（等同低風險評等）與安撫語：AI 不得替使用者下風險結論
                      "風險有限", "有限風險", "風險不大", "風險可控", "風險較低", "風險較高", "風險極低", "風險很低", "風險不高",
                      # 升降／比較方向：目前證據契約沒有「前後值／比較基準／已核變動」欄位，單一數值無法推斷升降，
                      # 方向與比較語一律不得出現在 AI 文字（待正式「變動證據」契約由總管／GPT 另案裁決後才能放行）
                      "上升", "上漲", "上揚", "上行", "走高", "攀升", "增加", "增長", "成長", "回升", "反彈", "拉升", "大漲", "飆",
                      "漲幅", "漲", "下跌", "下降", "下滑", "下挫", "下行", "走低", "減少", "衰退", "回落", "轉強", "轉弱", "惡化", "改善",
                      "跌幅", "跌", "高於", "低於", "高出", "超過", "不及", "優於", "劣於", "領先", "落後", "勝過", "突破", "跌破",
                      "擴大", "縮小", "提高", "降低", "增幅", "減幅", "▲", "▼", "↑", "↓", "⬆", "⬇", "↗", "↘",
                      # 以「字」表達的負號／損失語境：號誌無法由單一證據數值判定 → 一律拒（不得預設為正）
                      "負", "负", "減", "降", "虧", "亏", "賠", "赔", "損", "损", "赤字", "回撤", "縮水", "蒸發", "負報酬", "負成長",
                      # 比較結構／基準語（無「前後值／比較基準」契約，單一數值不得推出差異）：較、相比、前期、同期、變動、多了／少了…
                      "較", "相比", "相較", "對比", "比較", "比起", "比上", "比去年", "前期", "前一", "上期", "上月", "上週", "上周", "去年",
                      "同期", "前值", "前次", "變動", "變化", "差異", "差距", "多了", "少了", "多於", "少於", "大於", "小於", "更高", "更低",
                      "更多", "更少", "更大", "更小", "增", "升", "略高", "略低", "偏高", "偏低", "高出", "低出", "基準", "基期",
                      # 表負值或比較的位置詞（零下、以下、未達…）與極值詞：號誌不明或屬比較 → 拒
                      "零下", "以下", "以上", "未滿", "未達", "不足", "不到", "至少", "至多", "最多", "最少", "最高", "最低", "最大", "最小",
                      "比",   # 單字「比」（3.2 比 4.8）＝比較結構；連帶攔下「比率／比例／百分比」——fail-closed，接線前以真實文字校準
                      "無虞", "放心", "安心", "不必擔心", "不用擔心", "毋須擔心", "無須擔心", "穩健", "穩穩")


@dataclass(frozen=True)
class LensBrief:
    """某主題的短解釋：結論（確定性）＋證據＋反證＋缺口＋可信邊界；AI 文字另列、可為空。"""

    lens: str
    conclusion: str
    evidence: tuple
    counter_evidence: tuple
    contradiction_states: tuple
    contradiction_summary: tuple
    data_gaps: tuple
    credibility_boundary: dict
    ai_status: str
    ai_text: str = ""
    ai_is_fake: bool = False


FINGERPRINT_VERSION = "ob-fp-2"  # 指紋演算法版本；欄位集合或正規化語意改變時必須升版（ob-fp-2：卡內清單改多重集合，項目順序不影響指紋）（舊指紋不與新指紋相等）


def bundle_canonical_form(bundle: EvidenceBundle) -> str:
    """證據包「指紋輸入」的**唯一來源**（D7；取代原本兩處各自一套）。純函式、決定性。

    本套件的 AST 白名單不含 hashlib，所以這裡只產生規範化字串；雜湊由唯一 composition root 的
    `evidence_key` 做（內容鍵與畫面指紋兩處都經它）。

    納入：版本、每張獲准卡（card_id／lens／card_status／支持／反證／contradiction_search／被拒指標／缺口／可信邊界）、
    每張拒收卡（card_id／原因碼／權利明細／缺口／lens）、全域缺口。卡的先後順序、dict 鍵序、卡內支持／反證／被拒指標／缺口各清單的條目順序（純顯示順序）不影響結果（先排序／規範化）；`reason_codes`、`rights_detail` 順序保留（原因碼有先後語意）；新增或改動任一項（含只多一張拒收卡、只改 lens 或
    card_status）字串必變。不含 UI 狀態。
    """

    def _canon(node):
        """巢狀結構的規範形：dict 依鍵排序（鍵序不影響指紋）、set 排序；list／tuple 保留順序（順序是內容的一部分）。"""
        if isinstance(node, Mapping):
            return ("M", tuple(sorted(((repr(k), _canon(v)) for k, v in node.items()), key=lambda kv: kv[0])))
        if isinstance(node, (set, frozenset)):
            return ("S", tuple(sorted(repr(_canon(x)) for x in node)))
        if isinstance(node, (list, tuple)):
            return ("L", tuple(_canon(x) for x in node))
        return node

    def _bag(items) -> tuple:
        """卡內「清單」的多重集合規範形：先各自規範化再排序（保留重複次數）。support／反證／被拒指標／缺口都是**各自獨立的條目**，
        先後只是畫面顯示順序、不帶業務意義（沒有任何「第一筆優先」語意），改順序不應污染指紋。
        條目**內部**的巢狀 list／tuple（如時間序列值）仍保留順序——那才是內容。"""
        return tuple(sorted(repr(_canon(x)) for x in (items or ())))

    def _bound(a) -> tuple:
        return _canon(a.credibility_boundary if isinstance(a.credibility_boundary, Mapping) else {})

    # 獲准卡／拒收卡各自排序：同一批卡不論進來的順序，指紋相同
    parts = [FINGERPRINT_VERSION]
    parts += sorted(repr(("A", a.card_id, tuple(sorted(a.lens)), a.card_status, _bag(a.support_refs),
                          _bag(a.contradicting_evidence_refs), a.contradiction_search, _bag(a.rejected_metrics),
                          _bag(a.data_gaps), _bound(a))) for a in bundle.approved)
    parts += sorted(repr(("R", r.card_id, tuple(r.reason_codes), tuple(r.rights_detail), _bag(r.data_gaps), tuple(sorted(r.lens))))
                    for r in bundle.refused)
    parts.append(repr(("G", tuple(sorted(bundle.data_gaps)))))
    return "|".join(parts)


def _boundary_summary(view: tuple) -> dict:
    """可信邊界彙總：只彙總不改寫；`not_forecast` 恆為 True，不可被輸入覆寫。

    D13：`n_sources`＝本主題證據項（支持＋反證）**實際出現的相異有效來源數**。舊版把各卡自己宣告的 `n_sources` 加總，
    同一來源被多張卡引用會重複計入（兩卡各 2 個來源＝4，無法得知是否同源）。卡自己宣告的值不參與（不信任、不加總）；
    缺有效 `source` 的證據項不計入（不補、不猜）。與卡順序無關（集合）。
    """
    windows = []
    sources: set = set()
    for a in view:
        b = a.credibility_boundary if isinstance(a.credibility_boundary, dict) else {}
        w = b.get("window_hours")
        if type(w) is int:
            windows.append(w)
        for ref in a.support_refs + a.contradicting_evidence_refs:
            if isinstance(ref, Mapping) and _valid_source(ref.get("source")):
                sources.add(ref.get("source"))
    return {"n_cards": len(view), "n_sources": len(sources),
            "window_hours": (min(windows) if windows else None), "not_forecast": True}


# ── D6：AI 附帶文字的結構性檢查（不只靠黑名單）──────────────────────────────────────────
# 67 §3.3：AI 不得自己生成市場數字、補 Missing、改 threshold、推翻規則。規則：
# 1) 中文黑名單（既有）＋英文黑名單（買賣／持有／加減碼／建議／保證／無風險等；不分大小寫、以單字為界，全形字母先折半形）；
# 2) **數字必須對得上獲准證據**：文字中出現的每個數值（全形／千分位／百分號皆視為數字）都必須也出現在本主題獲准證據
#    （支持／反證項的值、可信邊界）中，任何一個對不上整段捨棄；證據裡沒有的數字＝AI 自己生成。
#    百分比不做換算：文字 `3.2%` 只對得上證據的 3.2，不對 0.032——寧可捨棄（fail-closed）；
# 3) 中文數詞＋單位（例：三成、兩倍、五個百分點）無法對照證據，一律捨棄。
# 4) 正負號：帶號比對（`+3.2` 不支持 `-3.2`、`-4.8` 不支持 `4.8`；不取 abs()）；升降／比較語（上升、higher…）在證據契約
#    缺「前後值／比較基準／已核變動」欄位前一律不得出現（單一數值不能推斷升降，也不能拿相同數字冒充前後值）。
# 5) 非 ASCII 數字字元（٣、𝟑、²、①、Ⅲ、½…）、不可見字元、拆字（b u y）一律 fail-closed。
# 6) 號誌（G1 c7585796781）：負號除 ASCII `-` 外，涵蓋各式破折號／減號／小型連字號／上下標減號／➖、以「字」表達（負、minus、negative、
#    虧損、loss…列入黑名單）、會計括號 `(3.2)`、後置負號 `3.2-`、未知符號緊鄰數字——**無法判定號誌＝整段拒收，不得預設為正**。
#    不可見字元改用 Unicode 類別（`str.isprintable` 對 Cf 等「Other」類為 False）＋填充字元／變體選擇器明列；各式空白折成一般空白。
#    二段拆字（`bu y`、`b-uy`、`買.進`）以「相鄰 2–3 段、其中一段 ≤2 字母、合併後為黑名單單字」與「中文去標點後比對」擋下。
# 7) 比較結構／基準語（P1 c7585868119）：較、相比、前期、vs、than、from…to、from／less／more、「從…到／由…至」…一律拒（以「結構標記詞」判定，
#    不只列舉升降動詞）；可見字元**白名單**（西里爾／希臘／阿拉伯／箭頭／幾何／表情符號等非白名單字元整段拒）。
# 8) 數字解析基線：`.5`＝0.5（不再讀成 5）；千分位只認「首組 1–3 位、其後每組恰 3 位」，`1,2,3`／`12,34`／`3,2`／`1.2.3` 無法解析 → 不造值、AI 文字整段拒。
#    負號在**至多 40 字內**找（遇數字、句讀即停）；負號與數字之間只容許空白、貨幣符號、「約」、≈、~、≤3 字母的大寫幣別碼（NT、US…），夾其他詞（`-approximately 3.2`）＝號誌不明→拒；括號（會計負數）一律拒。**單位錯配（數字對得上但單位／期間／來源配錯）不在本批**。
# 9) 可用性（誠實聲明）：fail-closed 的代價是**過度攔阻**——last／over／from／change／增／升／降／比（含「比率」「百分比」）…會讓一般英文／中文整段被捨棄；
#    AI 預設關閉，正式接線前**必須以真實文字校準**黑名單（列為接線前置，C1 登記）。獨立減號後的句讀（`-, 3.2`）、疊號（`-+3.2`）一律號誌不明→拒。
# ⚠️ **以上黑名單與結構檢查只是防線，不是「已完整驗證」**：已知限制——(a) 數字對得上某項證據但指標／單位／期間／來源配錯
#    （主題錯配）無法判定，需 AI 輸出改為結構化宣告（claim＋metric id＋單位＝新 schema，停在 Gate）；(b) 單一中文數字（一、二…）
#    與同形異字（西里爾字母等）無法在不誤殺下判斷；(c) 同義改寫、委婉語、其他語言可以繞過；(d) 拆字拆成 ≥4 段、夾入非標點字元（`b0y`）、同形異字（西里爾 `а`）仍可繞過——黑名單不可能窮盡，故 AI 預設關閉、正式接線前必須另有結構化輸出。AI 仍預設關閉、正式接線仍 HOLD。
# 本套件的 AST 白名單不含 re／unicodedata／decimal，故以下全為純字元掃描。
_AI_TEXT_FORBIDDEN_EN = ("buy", "sell", "hold", "add", "reduce", "trim", "accumulate", "overweight", "underweight",
                         "recommend", "recommendation", "should", "must", "advise", "advice", "guarantee", "guaranteed",
                         "safe", "risk-free", "no risk", "low risk", "high risk", "bullish", "bearish", "rally",
                         "will rise", "will fall", "forecast", "predict", "all clear", "nothing to worry",
                         "limited risk", "low-risk", "manageable risk", "no worries", "don't worry", "do not worry",
                         # 英文數字詞（AI 不得用文字繞過數字對照）：視同無法對照證據的數字
                         "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
                         "nineteen", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety",
                         "hundred", "thousand", "million", "billion", "percent", "percentage", "half", "double",
                         "triple", "dozen",
                         # 升降／比較方向（同中文：無前後值／比較基準契約，單一數值不得推斷升降）
                         "up", "down", "rise", "rises", "rose", "rising", "risen", "fall", "falls", "fell", "falling", "fallen",
                         "increase", "increased", "increases", "increasing", "decrease", "decreased", "decreases", "decreasing",
                         "higher", "lower", "gain", "gains", "gained", "drop", "drops", "dropped", "surge", "surged", "plunge",
                         "plunged", "climb", "climbed", "decline", "declined", "outperform", "underperform", "above", "below",
                         "exceed", "exceeds", "exceeded", "improve", "improved", "worsen", "worsened", "widen", "widened",
                         "narrow", "narrowed", "grow", "grew", "growth", "jump", "jumped", "slump", "soar", "tumble", "rebound",
                         "recover", "recovered", "breakout",
                         # 以「字」表達的負號／損失語境（同中文）
                         "minus", "negative", "neg", "loss", "losses", "lose", "loses", "lost", "deficit", "shortfall", "drawdown",
                         "debit", "short",
                         # 比較結構／基準語（同中文）：than、vs、versus、compared、relative、from…to、previous、change、more／less…
                         "than", "vs", "versus", "compare", "compared", "comparison", "relative", "relatively", "previous", "previously",
                         "prior", "earlier", "last", "change", "changed", "changes", "delta", "difference", "differences", "diff",
                         "more", "less", "fewer", "greater", "smaller", "larger", "bigger", "wider", "faster", "slower", "from",
                         "baseline", "benchmark", "since", "over", "under",
                         "beneath", "underneath", "beyond", "least", "most", "max", "min", "maximum", "minimum", "highest", "lowest",
                         "freezing")
_CN_DIGITS = "零〇一二兩两三四五六七八九十百千萬万億亿"
_CN_UNITS = ("個百分點", "个百分点", "百分點", "百分点", "成", "倍", "點", "点", "%", "元", "美元", "億", "亿", "萬", "万")


# 不可見／零寬字元：可被用來把詞拆開（`bu\u200by`、`買\u200b進`）而躲過黑名單，比對前一律先拿掉。
# 判定改用**類別**而非只靠列舉：`str.isprintable()` 對 Unicode「Other」類（Cc 控制、**Cf 格式字元**＝零寬／方向／標籤 U+E0000–E007F…、Cs、Co、Cn）
# 回 False；再補「可列印但不可見」的填充字元與變體選擇器（Hangul 填充 U+115F／1160／3164／FFA0、U+17B4／17B5、點字空白 U+2800、
# 變體選擇器 U+FE00–FE0F／E0100–E01EF、蒙古自由變體 U+180B–180F、結合字元黏著 U+034F）。
_INVISIBLE_EXTRA = frozenset("\u034f\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0")


def _is_invisible(c: str) -> bool:
    if c.isspace():
        return False
    o = ord(c)
    return (not c.isprintable() or c in _INVISIBLE_EXTRA or 0x180B <= o <= 0x180F or 0xFE00 <= o <= 0xFE0F
            or 0xE0100 <= o <= 0xE01EF or 0xE0000 <= o <= 0xE007F)


def _fold(text: str) -> str:
    """全形 ASCII（U+FF01–FF5E，含全形數字、字母、％、．、，）折成半形、各式空白（NBSP、全形空白、細空白…）一律折成一般空白、
    拿掉不可見字元（見 `_is_invisible`）；其餘字元不動。"""
    out = []
    for c in text:
        if _is_invisible(c):
            continue
        if c.isspace():
            out.append(" ")
        elif 0xFF01 <= ord(c) <= 0xFF5E:
            out.append(chr(ord(c) - 0xFEE0))
        else:
            out.append(c)
    return "".join(out)


def _visible_whitelisted(c: str) -> bool:
    """可見字元白名單（`_fold` 之後）：ASCII 可列印、Latin-1／Latin 擴充 A–B（U+00A0–024F）、一般標點與引號（U+2010–205E）、
    上下標與貨幣（U+2070–209F、20A0–20CF）、字母式符號（2100–214F）、數學運算子（2200–22FF）、CJK 標點／假名／漢字（含擴充 A、B–F、相容區）、
    全形貨幣（U+FFE0–FFE6）、以及 `_MINUS_CHARS`／`_PLUS_CHARS`（含 ➖➕）。**其餘一律不在白名單**（西里爾／希臘／阿拉伯／箭頭／幾何／
    表情符號…）：整段 fail-closed 拒收——同形異字與罕見符號不再逐一列舉。"""
    o = ord(c)
    return (0x20 <= o <= 0x7E or c in _MINUS_CHARS or c in _PLUS_CHARS or 0x00A0 <= o <= 0x024F or 0x2010 <= o <= 0x205E
            or 0x2070 <= o <= 0x20CF or 0x2100 <= o <= 0x214F or 0x2200 <= o <= 0x22FF or 0x3000 <= o <= 0x30FF
            or 0x3400 <= o <= 0x4DBF or 0x4E00 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF or 0xFFE0 <= o <= 0xFFE6
            or 0x20000 <= o <= 0x2FA1F)


def _has_nonwhitelisted_char(folded: str) -> bool:
    return any(not _visible_whitelisted(c) for c in folded)


def _has_from_to_structure(compact: str) -> bool:
    """中文「從…到／至…」「由…至」＝由前值推後值的變動結構，無比較基準契約 → 拒。"""
    return ("從" in compact and ("到" in compact or "至" in compact)) or ("由" in compact and "至" in compact)


def _has_foreign_numeric(folded: str) -> bool:
    """出現「ASCII 0-9 以外的數字字元」（阿拉伯-印度數字 ٣、數學粗體 𝟑、上標 ²、圈號 ①、羅馬 Ⅲ、分數 ½…；
    中文數字另有專規則）。這些字元無法折成 ASCII 去對照證據（AST 白名單不含 unicodedata），一律 fail-closed 整段捨棄。
    `str.isnumeric` 為內建字串方法，不需新增 import。接線／開 AI 前必修項（原 P1 繞過 `٣.٢`、`𝟑.𝟐`）。"""
    return any(c.isnumeric() and c not in "0123456789" and c not in _CN_DIGITS for c in folded)


def _has_spaced_out_letters(folded: str) -> bool:
    """連續 ≥3 個「單一英文字母」token（`b u y`、`s-e-l-l`、`h.o.l.d`）＝刻意拆字躲黑名單，整段捨棄。
    正常英文句不會有三個連續單字母詞（`a`／`I` 夾在一般詞之間不連續）。"""
    run, cur = 0, ""
    for c in folded.lower() + " ":
        if "a" <= c <= "z":
            cur += c
            continue
        if cur:
            run = run + 1 if len(cur) == 1 else 0
            if run >= 3:
                return True
            cur = ""
        if c not in " \t\n-_.·•|/,":      # 其他字元（含 CJK、數字）打斷連續
            run = 0
    return False


def _canon_number(tok: str) -> str:
    """數字字串正規化：去千分位、去整數前導零與小數尾零（`3.20`＝`3.2`、`007`＝`7`）。"""
    tok = tok.replace(",", "")
    whole, dot, frac = tok.partition(".")
    whole = whole.lstrip("0") or "0"
    frac = frac.rstrip("0")
    return whole + ("." + frac if frac else "")


# 負號／正號字元（全形 `－`、`＋` 已被 `_fold` 折成半形）：ASCII 連字號、數學減號、各式破折號／連字號、小型連字號 U+FE63、
# 上下標減號 U+207B／208B、➖ U+2796、修飾減號 U+02D7、亞美尼亞／希伯來／蒙古連字號、雙斜線連字號 U+2E3A…；正號同理。
_MINUS_CHARS = "-\u2212\u2010\u2011\u2012\u2013\u2014\u2015\u2043\u207b\u208b\u2796\u02d7\u058a\u05be\u1806\u2e3a\u2e3b\ufe58\ufe63"
_PLUS_CHARS = "+\u207a\u208a\u2795\ufe62"
# 緊鄰數字、**不影響號誌**的字元：英數字（含中日韓字）、空白、常見 ASCII 與中日韓標點。
# 其餘符號緊鄰數字＝號誌無法判定（不得預設為正）→ AI 文字整段捨棄。
_SIGN_NEUTRAL_PUNCT = frozenset(".,;:!?/\\'\"<>=~*&#@%_[]{}|^`$、。，；：！？「」『』〈〉《》【】〔〕…·・％€£¥￥₩₹₽¢₿≈")


def _signed(canon: str, negative: bool) -> str:
    """帶號規範形：負數前置 `-`（零不帶號：`-0`＝`0`）；正數與未標號者一律無前綴＝正。"""
    return "-" + canon if negative and canon != "0" else canon


def _number_tokens(folded: str) -> list:
    """`folded` 中所有數值 token：`[(start, end, tok)]`（連續的 0-9／`.`／`,`；兩端的 `.`／`,` 不算，例：句尾的 `3.2.` 取 `3.2`；
    **前導小數點**（`.5`、`-.5`；`.` 前不是數字）算進 token，不再被讀成 `5`）。"""
    out, cur, start = [], "", 0
    n = len(folded)
    for i, c in enumerate(folded + " "):
        if c in _DIGITS or (cur and c in ".,") or (not cur and c == "." and i + 1 < n and folded[i + 1] in _DIGITS):
            if not cur:
                start = i
            cur += c
            continue
        tok = cur.rstrip(".,")
        if tok:
            out.append((start, start + len(tok), tok))
        cur = ""
    return out


def _parse_number(tok: str):
    """token → 規範數字字串；**無法嚴格解析回 None（呼叫端必須拒收／略過，不得造出錯誤數值）**。
    合法：`123`、`3.2`、`.5`（＝0.5）、`1,234`、`1,234,567.89`（千分位只能是「首組 1–3 位、其後每組恰 3 位」）。
    不合法：`1,2,3`（舊版被讀成 123）、`12,34`、`3,2`（歐式小數）、`1.2.3`、`3.2,5`、`0,123`。"""
    if tok.count(".") > 1:
        return None
    whole, dot, frac = tok.partition(".")
    if "," in frac:
        return None
    if "," in whole:
        groups = whole.split(",")
        if not (1 <= len(groups[0]) <= 3 and (groups[0] == "0" or not groups[0].startswith("0")) and groups[0] != "0"
                and all(len(g) == 3 for g in groups[1:])):
            return None
    elif not whole and not dot:
        return None
    return _canon_number((whole.replace(",", "") or "0") + dot + frac)


_SIGN_WINDOW = 40         # 負號往前搜尋範圍（`-$3.2`、`−NT$3.2`、`－約 3.2`、`- approximately 3.2`）；超出範圍或夾非裝飾詞者另由 `_has_sign_ambiguity` 判不明→拒
_SIGN_STOP = frozenset(".。,，;；:：!！?？\n()（）[]")


def _token_is_negative(folded: str, start: int) -> bool:
    """token 前是不是負號。往前**至多 `_SIGN_WINDOW`（40）字**（遇數字、句讀、括號即停）找負號字元：找到＝負（保守：寧可要求證據為負數也不放過），
    中間可夾空白、貨幣符號（`$`、`NT$`、`US$`、`¥`…）、「約」、`≈`、`~`、英文修飾字；先遇到正號字元＝正。
    但**數字與數字之間的連字號是分隔不是負號**：緊鄰前一字元是數字（`2026-12-01`、`3-5`），或連字號兩側皆有空白且前面是數字（`3 - 5`）。"""
    j = start - 1
    steps = 0
    while j >= 0 and steps < _SIGN_WINDOW:
        c = folded[j]
        if c in _MINUS_CHARS:
            if j >= 1 and folded[j - 1] in _DIGITS:
                return False                                   # `3-5`、`2026-12-01`
            if j >= 1 and folded[j - 1] == " " and j + 1 < len(folded) and folded[j + 1] == " ":
                k = j - 1
                while k >= 0 and folded[k] == " ":
                    k -= 1
                if k >= 0 and folded[k] in _DIGITS:
                    return False                               # `3 - 5`
            return True
        if c in _PLUS_CHARS:
            return False
        if c in _DIGITS or c in _SIGN_STOP:
            return False
        j -= 1
        steps += 1
    return False


def _numbers_in(text: str) -> set:
    """文字中所有**帶號**數值（見 `_number_tokens`／`_token_is_negative`）。
    正負號必須與證據一致（`_evidence_numbers` 同規則）；`abs()` 或「數字曾出現」不放行。"""
    folded = _fold(text)
    out = set()
    for st, _en, tok in _number_tokens(folded):
        canon = _parse_number(tok)
        if canon is not None:                              # 無法嚴格解析的 token 不造值（AI 文字端另由 `_has_unparseable_number` 拒收）
            out.add(_signed(canon, _token_is_negative(folded, st)))
    return out


def _has_unparseable_number(folded: str) -> bool:
    """文字裡有無法嚴格解析的數字寫法（`1,2,3`、`12,34`、`3,2`、`1.2.3`…）＝無法判定其數值 → 整段拒收。"""
    return any(_parse_number(tok) is None for _st, _en, tok in _number_tokens(folded))


_SIGN_DECOR = frozenset(" $€£¥￥₩₹₽¢₿約≈~")


def _minus_with_foreign_words(folded: str, start: int) -> bool:
    """負號字元在 `_SIGN_WINDOW` 內、但與數字之間夾了「裝飾以外的東西」＝號誌不明：
    `-approximately 3.2`、`－大約是 3.2`，以及**獨立減號接不到數字**（`-, 3.2`、`-:3.2`、`-[3.2]`——中間是句讀／括號）。
    容許的裝飾：空白、貨幣符號、約、≈、~、以及 ≤3 個大寫英文字母的幣別碼（NT／US／HK／USD…）。
    搜尋遇到**數字**或**換行／句號 `。`** 才停（句讀 `,` `.` `:` `;` `!` `[` 不停，否則 `-, 3.2` 會被當成沒有減號）；`3-5` 型分隔不算。"""
    j, steps = start - 1, 0
    while j >= 0 and steps < _SIGN_WINDOW:
        c = folded[j]
        if c in _MINUS_CHARS:
            between = folded[j + 1:start]
            if j >= 1 and folded[j - 1] in _DIGITS:
                return False                                   # `3-5` 分隔，不是負號
            rest = "".join(ch for ch in between if ch not in _SIGN_DECOR)
            return bool(rest) and not (rest.isascii() and rest.isalpha() and rest.isupper() and len(rest) <= 3)
        if c in _DIGITS or c in "\n。":
            return False
        j -= 1
        steps += 1
    return False


def _has_stacked_signs(folded: str, start: int) -> bool:
    """緊鄰數字前連續 ≥2 個正負號字元（`-+3.2`、`+-3.2`、`--3.2`、`−−3.2`）＝號誌互相矛盾／雙重否定 → 不明。"""
    k = start - 1
    return k >= 1 and folded[k] in _MINUS_CHARS + _PLUS_CHARS and folded[k - 1] in _MINUS_CHARS + _PLUS_CHARS


def _has_sign_ambiguity(folded: str) -> bool:
    """號誌無法判定 → 依 GPT「證據不足整段拒收」，**不得預設為正**：
    ① 會計括號 `(3.2)`／`(3.2%)`／`($3.2)`／`(NT$3.2)`（括號＝負數的記法，但同樣常是一般括註）：往前 ≤6 字內有 `(`、往後 ≤4 字內有 `)`；
    ② 數字緊鄰（略過空白）**不在中性集合也不是正負號字元**的符號（`∸3.2`、`✖3.2`、emoji…）；
    ③ 後置負號 `3.2-`／`3.2−`（會計報表尾端負號）。"""
    n = len(folded)
    for st, en, _tok in _number_tokens(folded):
        lo, steps = st - 1, 0
        while lo >= 0 and steps < 6 and folded[lo] not in _DIGITS:
            if folded[lo] == "(":
                hi = en
                while hi < n and hi < en + 4 and folded[hi] not in _DIGITS:
                    if folded[hi] == ")":
                        return True
                    hi += 1
                break
            lo -= 1
            steps += 1
        if _minus_with_foreign_words(folded, st) or _has_stacked_signs(folded, st):
            return True
        j = st - 1
        while j >= 0 and folded[j] == " ":
            j -= 1
        if j >= 0:
            c = folded[j]
            if not (c.isalnum() or c in _SIGN_NEUTRAL_PUNCT or c in "()" or c in _MINUS_CHARS or c in _PLUS_CHARS):
                return True
        if en < n and folded[en] in _MINUS_CHARS and not (en + 1 < n and folded[en + 1] in _DIGITS):
            return True
    return False


def _evidence_numbers(view: tuple) -> set:
    """本主題獲准證據裡出現過的所有**帶號**數值（支持／反證項的巢狀值、可信邊界；bool 不算數字；不取絕對值）。"""
    nums: set = set()

    def collect(node) -> None:
        if isinstance(node, bool) or node is None:
            return
        if isinstance(node, (int, float)):
            if node == node and node not in (float("inf"), float("-inf")):  # 排除 NaN／inf
                nums.add(_signed(_canon_number(format(abs(node), "f") if isinstance(node, float) else str(abs(node))), node < 0))
        elif isinstance(node, str):
            nums.update(_numbers_in(node))
        elif isinstance(node, Mapping):
            for k, v in node.items():
                collect(k)
                collect(v)
        elif isinstance(node, (list, tuple, set, frozenset)):
            for v in node:
                collect(v)

    for a in view:
        collect(a.support_refs)
        collect(a.contradicting_evidence_refs)
        collect(a.credibility_boundary)
    collect(_boundary_summary(view))   # 畫面上顯示的彙總數字（卡數、相異來源數）也是獲准的證據數字
    return nums


_APOSTROPHES = frozenset("'’‘ʼ＇`´")   # 直／彎撇號等
def _apos_sub(text: str, repl: str) -> str:
    """把撇號連同其兩側空白換成 `repl`（離線守衛白名單不含 re，故手寫掃描）。"""
    out: list = []
    i, n = 0, len(text)
    while i < n:
        if text[i] in _APOSTROPHES:
            while out and out[-1].isspace():
                out.pop()
            out.append(repl)
            i += 1
            while i < n and text[i].isspace():
                i += 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _letter_hay(text: str) -> str:
    """只留 a-z 字母段、以單一空白相接（前後各補一空白）。"""
    words, cur = [], ""
    for c in text + " ":
        if "a" <= c <= "z":
            cur += c
        else:
            if cur:
                words.append(cur)
            cur = ""
    return " " + " ".join(words) + " "


def _has_forbidden_english(folded: str) -> bool:
    """撇號雙形比對（任一命中即攔；只留單一形會漏或誤殺）：
    ① 撇號→空白（don't→"don t"；should've→"should ve"；buy's→"buy s"，與 main 既有切法一致，黑名單單字 buy／sell／trim 照舊命中）；
    ② 撇號刪除（don't／don’t／dont／don ' t→"dont"，涵蓋黑名單條目 "don't worry"）。條目同形處理。"""
    low = folded.lower()
    hay_split = _letter_hay(_apos_sub(low, " "))
    hay_join = _letter_hay(_apos_sub(low, ""))
    for w in _AI_TEXT_FORBIDDEN_EN:
        a = " " + _letter_hay(_apos_sub(w, " ")).strip().replace("-", " ") + " "
        b = " " + _letter_hay(_apos_sub(w, "")).strip().replace("-", " ") + " "
        if a in hay_split or b in hay_join:
            return True
    return False


_CN_MULTIPLIERS = "十百千萬万億亿"


def _has_split_forbidden_english(folded: str) -> bool:
    """二段拆字（`bu y`、`b-uy`、`re duce`、`b.u.y`）：相鄰 2–3 個英文字母段（中間只隔空白／標點，遇數字或中日韓字即斷開）
    且其中**至少一段只有 1–2 個字母**，合併後恰為黑名單單字 → 視為刻意拆字。只比對單字條目（含連字號者不比）。
    ⚠️ 已知限制：拆成 ≥4 段、夾入非標點字元（如 `b0y`）、同形異字（西里爾）仍可繞過。"""
    singles = {w for w in _AI_TEXT_FORBIDDEN_EN if " " not in w and "-" not in w and "'" not in w}
    segs: list = []          # [(letters, hard_break_before)]
    cur, hard = "", True
    for c in folded.lower() + " ":
        if "a" <= c <= "z":
            cur += c
            continue
        if cur:
            segs.append((cur, hard))
            cur, hard = "", False
        if c.isalnum():       # 數字或中日韓字（非 a–z 的英數）＝斷開
            hard = True
    for i in range(len(segs)):
        for span in (2, 3):
            grp = segs[i:i + span]
            if len(grp) < span or any(g[1] for g in grp[1:]):
                continue
            if min(len(g[0]) for g in grp) <= 2 and "".join(g[0] for g in grp) in singles:
                return True
    return False


def _has_cn_number_with_unit(folded: str) -> bool:
    """中文數詞＋單位（三成、兩倍）；以及**無單位但明顯是數量**的中文數字：連續 ≥2 個數字字元（三五、二十、一百）
    或含位數詞（十百千萬億）。單一字（一、二、三…）當序數／量詞很常見（第一、一個），無法在不誤殺的前提下判斷，
    列為已知限制（PR 說明），不在此攔。"""
    i, n = 0, len(folded)
    while i < n:
        if folded[i] in _CN_DIGITS:
            j = i
            while j < n and folded[j] in _CN_DIGITS:
                j += 1
            run = folded[i:j]
            if len(run) >= 2 or any(c in _CN_MULTIPLIERS for c in run):
                return True
            rest = folded[j:].lstrip()
            if any(rest.startswith(u) for u in _CN_UNITS):
                return True
            i = j
        else:
            i += 1
    return False


def _clean_ai_text(text: str, view: tuple = ()) -> str:
    """回傳可用的 AI 文字；任何一項檢查不過 → 整段捨棄（空字串）。`view` 是本主題獲准證據（數字對照用；預設空＝文字不得含任何數字）。"""
    folded = _fold(text)
    compact = "".join(c for c in folded if c.isalnum())      # 中文詞中間夾空白／標點（`買 進`、`買.進`、`買-進`）也要抓
    if any(w in text or w in folded or w in compact for w in _AI_TEXT_FORBIDDEN):
        return ""
    if _has_nonwhitelisted_char(folded) or _has_from_to_structure(compact):
        return ""
    if _has_foreign_numeric(folded) or _has_spaced_out_letters(folded) or _has_sign_ambiguity(folded) or _has_unparseable_number(folded):
        return ""
    if _has_forbidden_english(folded) or _has_split_forbidden_english(folded) or _has_cn_number_with_unit(folded):
        return ""
    if not _numbers_in(text) <= _evidence_numbers(view):
        return ""
    return text


def brief_for_lens(bundle: EvidenceBundle, lens: str, provider: Optional[AnalysisProvider] = None, *,
                   enabled: bool = False, **explain_kwargs) -> LensBrief:
    """產出單一主題的短解釋。AI 未啟用／失敗／逾時／例外 → `ai_text=""`，其餘欄位完整、不阻塞。"""
    exp = explain(bundle, lens, provider, enabled=enabled, **explain_kwargs)
    view = exp.evidence
    support = tuple(ref for a in view for ref in a.support_refs)
    counter = tuple(ref for a in view for ref in a.contradicting_evidence_refs)
    states = tuple(a.contradiction_search for a in view)
    summary = tuple(CONTRADICTION_TEXT[s] for s in dict.fromkeys(states))
    gaps = tuple(f"{a.card_id}:{g}" for a in view for g in a.data_gaps)
    # 保留本主題有權取得的固定 reasons-only 拒收缺口（只有固定缺口碼；不讀、不洩露拒收內容，不添 support）
    gaps += tuple(f"{r.card_id}:{g}" for r in bundle.refused if lens in r.lens for g in r.data_gaps)
    # D5 補充：有支持證據項、但缺有效 source／as_of（或卡 insufficient）→ 結論是「證據不足」，同時用固定缺口碼說明原因
    # （與 `evidence` 仍列出該項並存時，畫面不會只看到「沒有證據」；不新增文案，只加固定碼）
    gaps += tuple(f"{a.card_id}:support_unusable" for a in view if a.support_refs and not has_usable_support(a))
    text = _clean_ai_text(exp.text, view) if exp.status is ExplainStatus.OK else ""
    status = "text_rejected" if (exp.status is ExplainStatus.OK and exp.text and not text) else exp.status.value
    return LensBrief(
        lens=lens,
        conclusion=CONCLUSION_PARTIAL if any(has_usable_support(a) for a in view) else CONCLUSION_INSUFFICIENT,
        evidence=support,
        counter_evidence=counter,
        contradiction_states=states,
        contradiction_summary=summary,
        data_gaps=gaps,
        credibility_boundary=_boundary_summary(view),
        ai_status=status,
        ai_text=text,
        ai_is_fake=exp.is_fake if text else False,
    )


def briefs_for_all_lenses(bundle: EvidenceBundle, provider: Optional[AnalysisProvider] = None, *,
                          enabled: bool = False, **explain_kwargs) -> dict:
    """三主題共用同一份 `bundle`；每個主題各自一份短解釋（Provider 至多各呼叫一次）。"""
    return {lens: brief_for_lens(bundle, lens, provider, enabled=enabled, **explain_kwargs) for lens in LENSES}


# ═════════════ AI-off 確定性摘要入口（C-OB-AIOFF-ENTRY-1；隔離候選，無正式 caller） ═════════════
def ai_off_briefs(cards: Sequence[AdmittedCard]) -> dict:
    """上游已准入卡 → 三主題確定性短解釋；**AI 永遠關閉**，不接 Provider。

    只有一個參數：`test_mode`／`enabled`／`provider`／任意 kwargs 都**無法**由呼叫端注入——
    權利一律以正式模式折算（產品 API 無合成准入），故 synthetic／UNKNOWN／DENY／撤回／到期／推論／
    缺依據的授權宣告整卡拒收（reasons-only，不進 support）。回傳 `{lens: LensBrief}`，三主題共用同一份
    獲准證據；`ai_status` 恆為 `disabled`、`ai_text` 恆為空；缺證據時只會是「證據不足」，沒有任何「正常／無異常」。

    注意：`admit()` 只檢查**傳入的宣告**，不代表宣告本身是可信的 attestation；本入口不新增任何權利來源。
    輸入必須是 `AdmittedCard` 序列（不收預建的 `EvidenceBundle`、字串、映射）。
    """
    if isinstance(cards, (str, bytes, bytearray, Mapping, EvidenceBundle)) or not hasattr(cards, "__iter__"):
        raise TypeError("cards 必須是 AdmittedCard 的序列")
    return briefs_for_all_lenses(admit(tuple(cards)), None, enabled=False)


# ═════════════ 證據來源／觀測日／取得日 只讀投影（C-OB-PROV-VIEW-1；隔離候選，無正式 caller） ═════════════
# 沿用既有 L1 provenance 慣例（`source`／`as_of`／`fetched_at`）與 `support_refs` 自由 dict；**不新增 schema、
# 不新增權利、不是 attestation**：只把「證據項自帶的宣告」原樣讀出並嚴格驗格式，缺／壞一律如實標記，**不補、不猜、不修**。
PROVENANCE_FIELDS = ("source", "as_of", "fetched_at")
_DIGITS = "0123456789"


def _all_digits(s: str) -> bool:
    return bool(s) and all(c in _DIGITS for c in s)  # 僅 ASCII 0-9（str.isdigit 會放行全形／其他文字數字）


def _is_iso_date(s: str) -> bool:
    if len(s) != 10 or s[4] != "-" or s[7] != "-" or not (_all_digits(s[:4]) and _all_digits(s[5:7]) and _all_digits(s[8:])):
        return False
    y, m, d = int(s[:4]), int(s[5:7]), int(s[8:])
    if y < 1 or not 1 <= m <= 12:
        return False
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    dim = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]
    return 1 <= d <= dim


def _is_iso_datetime_with_tz(s: str) -> bool:
    """`YYYY-MM-DDTHH:MM:SS[.fff]` ＋**必須**明示時區（`Z` 或 `±HH:MM`）；無時區不修復、一律視為壞值。"""
    if len(s) < 20 or s[10] != "T" or not _is_iso_date(s[:10]):
        return False
    rest = s[11:]
    if rest.endswith("Z"):
        body = rest[:-1]
    elif len(rest) > 6 and rest[-6] in "+-" and rest[-3] == ":":
        tz = rest[-5:]
        if not (_all_digits(tz[:2]) and _all_digits(tz[3:]) and int(tz[:2]) <= 23 and int(tz[3:]) <= 59):
            return False
        body = rest[:-6]
    else:
        return False
    clock, _, frac = body.partition(".")
    if len(clock) != 8 or clock[2] != ":" or clock[5] != ":":
        return False
    hh, mm, ss = clock[:2], clock[3:5], clock[6:]
    if not (_all_digits(hh) and _all_digits(mm) and _all_digits(ss)) or int(hh) > 23 or int(mm) > 59 or int(ss) > 59:
        return False
    return "." not in body or (_all_digits(frac) and len(frac) <= 9)


def _valid_source(v: object) -> bool:
    return type(v) is str and bool(v.strip())


_PROVENANCE_CHECKS = {"source": _valid_source,
                      "as_of": lambda v: type(v) is str and _is_iso_date(v),
                      "fetched_at": lambda v: type(v) is str and _is_iso_datetime_with_tz(v)}


@dataclass(frozen=True)
class EvidenceProvenance:
    """單一支持證據項的來源／觀測日／取得日。值要嘛是原字串、要嘛是 `None`（≠ 0、≠ 空字串）。

    `missing`＝證據項根本沒帶該欄；`invalid`＝帶了但型別／格式不合（值不採用、不修復）。兩者互斥。
    """

    lens: str
    ref_index: int
    metric: str
    source: Optional[str]
    as_of: Optional[str]
    fetched_at: Optional[str]
    missing: tuple
    invalid: tuple


def _provenance_rows(lens: str, refs: tuple) -> tuple:
    rows = []
    for i, ref in enumerate(refs):
        src = ref if isinstance(ref, Mapping) else {}
        values, missing, invalid = {}, [], []
        for name in PROVENANCE_FIELDS:
            if name not in src:
                values[name] = None
                missing.append(name)
            elif _PROVENANCE_CHECKS[name](src[name]):
                values[name] = src[name]
            else:
                values[name] = None
                invalid.append(name)
        metric = src.get("metric") if isinstance(src.get("metric"), str) else ""
        rows.append(EvidenceProvenance(lens=lens, ref_index=i, metric=metric, missing=tuple(missing),
                                       invalid=tuple(invalid), **values))
    return tuple(rows)


def evidence_provenance(brief: LensBrief) -> tuple:
    """`LensBrief.evidence` 的逐項 provenance 只讀投影（純函式；不改 brief、不讀拒收內容、不判新鮮度／好壞）。"""
    if not isinstance(brief, LensBrief):
        raise TypeError("brief 必須是 LensBrief")
    return _provenance_rows(brief.lens, brief.evidence)


def counter_evidence_provenance(brief: LensBrief) -> tuple:
    """`LensBrief.counter_evidence`（反證）的逐項 provenance 只讀投影；規則與 `evidence_provenance` 完全相同。

    `ref_index` 是該項在 `brief.counter_evidence` 內的位置（不是 `brief.evidence`）。反證項沒帶來源／日期＝如實缺值，
    不借用支持證據的欄位、不補、不猜；本函式不重新准入、不建立第二個 bundle、不判新鮮度。
    """
    if not isinstance(brief, LensBrief):
        raise TypeError("brief 必須是 LensBrief")
    return _provenance_rows(brief.lens, brief.counter_evidence)
