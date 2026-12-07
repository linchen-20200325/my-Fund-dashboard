# -*- coding: utf-8 -*-
"""五頁登錄表：頁序、頁名、是否掛載（純資料；不 import streamlit、不 import 任何頁）。

依據：80 第 7 節（五頁）、`DEC-2026-10-26-01`／`DEC-2026-10-29-06`（五頁 IA、不得有第六頁）、
`DEC-2026-10-29-07`（🤖 在 Phase 7 前不掛導覽）、`DEC-2026-10-27-10`／`-12`（不做空殼）。

- 頁序：🌍 → 💼 → 🔍 → 🤖 → ⚙️；頁名逐字與 `ui_v2/app_preview.py::PAGES` 的四頁一致（守衛：
  `tests/ui_v3/test_ui_v3_page_registry_guard.py` 以 AST 讀 ui_v2 檔，不 import）。
- url_path 沿用 ui_v2 慣例（mkt／ast／exp／set；🤖 取 `ai`，80 第 4.2 節建議）。
- **`registered` 是「已有核准 wireframe 且已實作的頁」**。批 1 沒有任何一頁，五頁皆 False；
  逐頁 wireframe 經客戶核准、實作後，由該批**有意識地**把對應頁改為 True 並同步改守衛。
  ~~批 1 恆為空~~ → 2026-11-03 BL-0536 rendering 批：🌍 `mkt` 改 True（只進 Preview App；其餘四頁維持 False；狀態更新，不是漏刪）。
  2026-11-21 BL-0540 Phase 1A：⚙️ `set` 改 True（客戶逐字裁示，僅本地 Preview 第一切片；`ast`／`exp`／`ai` 維持 False；狀態更新，不是漏刪）。
  2026-11-22 Gate-M 方案 2a：🔍 `exp` 改 True（客戶 #7073251388 選方案 B、總管 #7073385776 核可狹窄例外；僅本地 Preview 的 FAKE 頁，頁級＋卡級永久標示 FAKE，不接真來源；`ast`／`ai` 維持 False；狀態更新，不是漏刪）。
  2026-11-25 A-AST-MOUNT-FAKE-1：💼 `ast` 改 True 且 `data_mode="offline_demo"`（客戶方案甲）；~~offline_demo~~ → 2026-12-03 改 `unwired` 並移除 `offline_demo` 模式（No-Fake 硬規則 #7368586709；狀態更新，不是漏刪）。
- 🤖 `ai`：Phase 7（OneBrain）之前**只能** `registered=True ∧ data_mode=unwired`（~~offline_demo~~：CURRENT_PLAN r78 限定授權的示範模式已於 2026-12-03 移除；建構時擋掉任何 real 掛載）。~~Phase 7 之前禁止 registered=True~~（狀態更新，不是漏刪；舊理由「不掛空殼／不冒充 AI」仍成立，unwired 頁不帶任何合成內容、不呼叫 Provider）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

REASON_WIREFRAME_PENDING = "wireframe_not_approved"  # 逐頁 wireframe 尚未經客戶核准／尚未實作
REASON_PHASE7 = "phase7_onebrain_not_enabled"  # DEC-2026-10-29-07：Phase 7 才加入導覽
_REASONS = (REASON_WIREFRAME_PENDING, REASON_PHASE7)

AI_SLUG = "ai"

DATA_MODE_REAL = "real"                # 預設：頁面資料來自正式載入端（或尚未掛載）
DATA_MODE_UNWIRED = "unwired"          # 資料來源尚未接線：頁面如實顯示空態／尚未接線，沒有任何示範或假資料（No-Fake 硬規則 #7368586709；總管 #7369931414）
_DATA_MODES = (DATA_MODE_REAL, DATA_MODE_UNWIRED)   # 2026-12-03：`offline_demo` 已移除（No-Fake 硬規則 #7368586709；總管 #7375300320 A3/A4；狀態更新，不是漏刪）


@dataclass(frozen=True)
class PageSlot:
    """IA 的一個位置。`registered=False` 時必須說明原因；`ai` 不得在 Phase 7 前 registered。"""

    slug: str
    title: str
    registered: bool = False
    unregistered_reason: Optional[str] = None
    data_mode: str = DATA_MODE_REAL

    def __post_init__(self) -> None:
        if self.data_mode not in _DATA_MODES:
            raise ValueError(f"data_mode 必須 ∈ {_DATA_MODES}")
        if self.data_mode == DATA_MODE_UNWIRED and not self.registered:
            raise ValueError("「尚未接線」只能用於已掛載的頁（未掛載的頁沒有畫面可標示；收緊 unwired 新增模式的組合空間）")
        if not self.slug or not self.title:
            raise ValueError("slug 與 title 不得為空")
        if self.registered and self.unregistered_reason is not None:
            raise ValueError("已掛載的頁不得帶 unregistered_reason")
        if not self.registered and self.unregistered_reason not in _REASONS:
            raise ValueError(f"未掛載的頁必須帶 unregistered_reason ∈ {_REASONS}")
        if self.slug == AI_SLUG and self.registered and self.data_mode != DATA_MODE_UNWIRED:
            raise ValueError("🤖 頁在 Phase 7（OneBrain Gate）前只能以尚未接線（unwired）掛導覽；真實（real）掛載一律禁止（DEC-2026-10-29-07；離線示範已移除，No-Fake）")
        if self.slug == AI_SLUG and not self.registered and self.unregistered_reason != REASON_PHASE7:
            raise ValueError("🤖 頁的未掛載原因必須是 Phase 7")


# 頁序與頁名：80 第 7 節；與 ui_v2 預覽導覽的四頁逐字一致。
IA_PAGES: Tuple[PageSlot, ...] = (
    PageSlot("mkt", "📊 市場", True),   # 2026-11-03：線框已核准（DEC-2026-11-03-01）、Preview rendering 實作（BL-0536）；2026-12-07 S0：頁名依客戶 c7471691818 核准（原「🌍 市場與趨勢」）
    PageSlot("exp", "🎯 標的", True),   # 僅本地 Preview；頁內為 F3「尚未載入真資料」空態骨架，不接任何真來源（原「🔍 找基金」；S0 改序與改名，slug 不變）
    PageSlot("ast", "💼 持有", True, data_mode=DATA_MODE_UNWIRED),   # 僅本地 Preview 的 unwired 頁（資料來源尚未接線）；不讀個人持倉、不取數、沒有任何示範或假資料（原「💼 我的資產」）
    PageSlot("my", "👤 我的", False, REASON_WIREFRAME_PENDING),   # S0／P1：可見不可進＋既有「開發中」（G1＝A；客戶 c7471411671 ①、c7471691818）；無 renderer、無空殼頁；取代原 🤖 槽
    PageSlot("set", "🗂 資料與設定", True),   # 2026-11-21：BL-0540 Phase 1A 客戶裁示（#7056447977）——僅本地 Preview、唯讀市場與利率健康度；不是全站、不是搬遷（原「⚙️ 設定」）
)


def registered_pages() -> Tuple[PageSlot, ...]:
    """目前實際掛載進導覽的頁（保持 IA 順序）。~~批 1 恆為空 tuple~~ → 目前只有 🌍（見模組 docstring）。"""
    return tuple(p for p in IA_PAGES if p.registered)


class PreviewNotReady(RuntimeError):
    """沒有任何已核准且已實作的頁時，preview 入口拒絕啟動（Fail Loud；不畫空殼）。"""


def assert_preview_ready() -> Tuple[PageSlot, ...]:
    pages = registered_pages()
    if not pages:
        raise PreviewNotReady(
            "ui_v3 preview 沒有任何已核准並實作的頁；依「不做空殼」，入口不註冊任何頁、也不渲染任何使用者可見內容。"
        )
    return pages
