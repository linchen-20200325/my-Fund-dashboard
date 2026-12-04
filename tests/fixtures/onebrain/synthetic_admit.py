"""測試夾具（僅限 tests/fixtures）：合成權利宣告的「測試用准入」。**不是產品程式碼。**

No-Fake Hard Rule（客戶 2026-12-03）：產品 API `services.onebrain.evidence_input.admit` 沒有任何合成准入模式——
`RightGrant.synthetic` 在產品路徑一律拒收。需要「讓合成卡通過准入」來測試下游行為的測試，只能用本檔：
它**只在呼叫期間**把產品內部的權利折算換成「合成宣告視同已放行」的版本，離開即還原；產品樹不 import 本檔。
語意與過去 `admit(cards, test_mode=True)` 逐位相同（任何 `synthetic is not False` 的宣告，在本輔助下視為非合成）。
載入方式：`import _onebrain_fixtures`（`tests/` 在 sys.path）→ `admit_synthetic(...)`；不依賴頂層名稱 `fixtures`。
"""

from __future__ import annotations

import contextlib
import dataclasses
from typing import Iterator, Sequence

from services.onebrain import evidence_input as ei


def _effective_right_allowing_synthetic(grant: object, axis: str) -> "ei.RightState":
    if isinstance(grant, ei.RightGrant) and grant.synthetic is not False:
        grant = dataclasses.replace(grant, synthetic=False)
    return _PRODUCT_EFFECTIVE_RIGHT(grant, axis)


_PRODUCT_EFFECTIVE_RIGHT = ei._effective_right


@contextlib.contextmanager
def synthetic_rights_allowed() -> Iterator[None]:
    """呼叫期間內，產品的權利折算把合成宣告視同已放行；離開（含例外）必定還原。"""
    saved = ei._effective_right
    ei._effective_right = _effective_right_allowing_synthetic
    try:
        yield
    finally:
        ei._effective_right = saved


def admit_synthetic(cards: Sequence["ei.AdmittedCard"]) -> "ei.EvidenceBundle":
    with synthetic_rights_allowed():
        return ei.admit(cards)


def effective_right_synthetic(grant: object, axis: str) -> "ei.RightState":
    with synthetic_rights_allowed():
        return ei.effective_right(grant, axis)
