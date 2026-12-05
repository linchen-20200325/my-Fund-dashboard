# -*- coding: utf-8 -*-
"""🤖 離線示範頁的 view model（CURRENT_PLAN r78；純資料、只用標準函式庫、不 import streamlit／services）。

頁只吃這裡的 dataclass；資料由 `adapters/onebrain_demo.py` 從 OneBrain 證據輸入器（#1341）組出。全為固定合成示意，不是 AI 結論、不是真實資料。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

LENSES = ("risk_defense", "cashflow", "trend_watch")   # 與 `services.onebrain.evidence_input.LENSES` 逐字相同（測試鎖定）
STATE_IDS = ("0", "1", "2", "3")   # 0＝證據可用｜AI 停用；1＝AI 啟用但失敗（測試替身）；2＝含 1 張權利未核證卡（被拒收）；3＝空證據包（無任何證據輸入＝資料不足）
# 非 FAKE 安全分支（F4；總管 #7306591948）：🤖 頁在「資料來源尚未接線」時的 view 狀態。**不是示範狀態**：不進 `STATE_IDS`（示範單選鈕不變），
# 只表示「這份 view 來自唯一 session bundle 的 real 模式（現況沒有任何合法證據 producer＝空包）」。
STATE_UNWIRED = "unwired"
VIEW_STATES = STATE_IDS + (STATE_UNWIRED,)
EMPTY_FINGERPRINT = "—"   # 空證據包沒有獲准證據，指紋缺值；不用「空集合的雜湊」冒充一個有值的指紋


PROVENANCE_FIELDS = ("source", "as_of", "fetched_at")   # 與 `services.onebrain.evidence_input.PROVENANCE_FIELDS` 逐字相同（測試鎖定）


@dataclass(frozen=True)
class ProvenanceRow:
    """單一支持證據項的來源／資料日／取得時間（F4；C 的 `evidence_provenance` 只讀投影的畫面形狀）。純資料、不 import services。

    值要嘛是證據項自帶的原字串、要嘛是 `None`（≠ 0、≠ 空字串）；`missing`＝證據項沒帶該欄；`invalid`＝帶了但格式不合（值不採用、不修復、原字串不進畫面）。
    三者互斥且與值一致：有值的欄位不得同時標 missing／invalid；沒值的欄位必須標其中一個。本列**不是**可信度、不是新鮮度、不是 attestation。
    """

    ref_index: int
    metric: str
    source: Optional[str]
    as_of: Optional[str]
    fetched_at: Optional[str]
    missing: Tuple[str, ...] = ()
    invalid: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.ref_index, bool) or not isinstance(self.ref_index, int) or self.ref_index < 0:
            raise ValueError("ref_index 必須是非負整數")
        if not isinstance(self.metric, str):
            raise ValueError("metric 必須是字串")
        for flag in (self.missing, self.invalid):
            if not isinstance(flag, tuple) or any(f not in PROVENANCE_FIELDS for f in flag):
                raise ValueError(f"missing／invalid 必須是 {PROVENANCE_FIELDS} 的子集 tuple")
        if set(self.missing) & set(self.invalid):
            raise ValueError("同一欄位不得同時是 missing 與 invalid")
        for name in PROVENANCE_FIELDS:
            value = getattr(self, name)
            if value is not None and (type(value) is not str or not value.strip()):
                raise ValueError(f"{name} 必須是非空字串或 None")
            flagged = name in self.missing or name in self.invalid
            if (value is None) != flagged:
                raise ValueError(f"{name}：沒有值必須標 missing 或 invalid，有值不得標記")


@dataclass(frozen=True)
class TopicView:
    lens: str
    conclusion: str
    evidence_notes: Tuple[str, ...]
    contradiction_text: str
    data_gaps: Tuple[str, ...]
    n_cards: int
    n_sources: int
    window_hours: Optional[int]
    ai_status: str
    provenance: Tuple[ProvenanceRow, ...] = ()   # 預設空：示範頁不帶（合成卡沒有來源／日期宣告）；只有 `onebrain_bundle.with_provenance` 會填
    counter_provenance: Tuple[ProvenanceRow, ...] = ()   # 反證項的來源／日期（同上規則；`ref_index` 是該項在**反證清單**內的位置，不是支持清單）；預設空

    def __post_init__(self) -> None:
        if not isinstance(self.provenance, tuple) or not all(isinstance(r, ProvenanceRow) for r in self.provenance):
            raise ValueError("provenance 必須是 ProvenanceRow 的 tuple")
        if not isinstance(self.counter_provenance, tuple) or not all(isinstance(r, ProvenanceRow) for r in self.counter_provenance):
            raise ValueError("counter_provenance 必須是 ProvenanceRow 的 tuple")
        if self.lens not in LENSES:
            raise ValueError(f"未知主題 {self.lens!r}")

    @property
    def has_evidence(self) -> bool:
        return bool(self.evidence_notes)


@dataclass(frozen=True)
class RefusedCard:
    card_id: str
    reason_codes: Tuple[str, ...]   # 只有固定原因碼；被拒收卡的內容不進 view model


@dataclass(frozen=True)
class AiDemoView:
    state: str
    fingerprint: str
    topics: Tuple[TopicView, ...]
    refused: Tuple[RefusedCard, ...]
    global_gaps: Tuple[str, ...]

    def __post_init__(self) -> None:
        if self.state not in VIEW_STATES:
            raise ValueError(f"未知 view 狀態 {self.state!r}")
        if tuple(t.lens for t in self.topics) != LENSES:
            raise ValueError("三主題必須依序齊備")

    def topic(self, lens: str) -> TopicView:
        return next(t for t in self.topics if t.lens == lens)


# ── 非 FAKE 安全分支的暫時字樣（F4；執行組暫擬 PENDING，待客戶定字；**不是**正式字樣）──────────────────────────────────────
# 放在本檔而非 `preview_wording.py`（F4 授權檔界不含該檔）；鍵不加 `ai_` 前綴，以免與既有 `ai_*` 暫時字樣守衛的掃描混淆。
# 字樣只陳述「資料來源尚未接線、三主題尚未評估」：不說「沒有風險」「無異常」，不給燈號，不把證據數當分數。
UNWIRED_WORDING = {
    "unwired_note": "尚未載入合法真資料：目前沒有任何已核證的證據輸入，三個主題都尚未評估。這不代表沒有風險，只是沒有可供評估的證據；AI 未啟用，也不呼叫任何 AI。",
    "unwired_summary": "總結｜尚未載入合法真資料｜三個主題尚未評估",
    "unwired_gap": "尚未載入合法真資料：沒有任何可評估的證據。這是缺口，不是「沒有缺口」。",
    "unwired_footer": "PREVIEW · AI 未啟用 · 尚未載入合法真資料",
}
UNWIRED_SOURCE = "執行組暫擬（F4 非 FAKE 安全分支；總管 #7306591948；暫行字樣、待客戶定字，不得升格）；NOTE-LEAK-1364 N4／N5 句首詞改為 G5 核准句子串「尚未載入合法真資料」（#1296 comment 7409842452；總管2 讀回核可 7431413609）"


def unwired_text(key: str) -> str:
    """查暫時字樣；未知鍵 KeyError（不猜）。"""
    return UNWIRED_WORDING[key]


# 來源／日期區塊的暫時字樣（F4；執行組暫擬 PENDING，待客戶定字；標籤沿用 ⚙️ 健康度頁既有的來源／資料日／取得時間字樣，不另造）。
PROVENANCE_WORDING = {
    "prov_title": "來源與日期（證據項自帶的宣告；本頁不判斷新鮮度或可信度）",
    "prov_counter_title": "反證項的來源與日期（證據項自帶的宣告；本頁不判斷新鮮度或可信度）",
    "prov_item": "第 {n} 項",
}


def provenance_text(key: str, **fields: object) -> str:
    """查來源／日期區塊暫時字樣；未知鍵 KeyError（不猜）。"""
    template = PROVENANCE_WORDING[key]
    return template.format(**fields) if fields else template
