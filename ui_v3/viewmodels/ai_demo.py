# -*- coding: utf-8 -*-
"""🤖 離線示範頁的 view model（CURRENT_PLAN r78；純資料、只用標準函式庫、不 import streamlit／services）。

頁只吃這裡的 dataclass；資料由 `adapters/onebrain_demo.py` 從 OneBrain 證據輸入器（#1341）組出。全為固定合成示意，不是 AI 結論、不是真實資料。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

LENSES = ("risk_defense", "cashflow", "trend_watch")   # 與 `services.onebrain.evidence_input.LENSES` 逐字相同（測試鎖定）
STATE_IDS = ("0", "1", "2", "3")   # 0＝證據可用｜AI 停用；1＝AI 啟用但失敗（測試替身）；2＝含 1 張權利未核證卡（被拒收）；3＝空證據包（無任何證據輸入＝資料不足）
EMPTY_FINGERPRINT = "—"   # 空證據包沒有獲准證據，指紋缺值；不用「空集合的雜湊」冒充一個有值的指紋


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

    def __post_init__(self) -> None:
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
        if self.state not in STATE_IDS:
            raise ValueError(f"未知示範狀態 {self.state!r}")
        if tuple(t.lens for t in self.topics) != LENSES:
            raise ValueError("三主題必須依序齊備")

    def topic(self, lens: str) -> TopicView:
        return next(t for t in self.topics if t.lens == lens)
