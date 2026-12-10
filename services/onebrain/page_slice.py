"""OB 頁面投影（C-OB-PAGE-SLICE-1）：把同一份已准入證據按「固定頁面對照」切成各頁視圖。純函式、離線、無 UI／Provider／Runtime。

授權：客戶 #1296 comment 7186798715 第 5 項（有前置條件的頁面投影四檔施工授權）；前置（#1354 入 main、
新 main push Gate）已由總管 r127 #7248588699 核定成立。D2-G2／Digest schema／snapshot／as_of 仍 HOLD。

投影只做一件事：`project_pages(bundle, page_map)` → `PageProjection`。

* **同一已准入物件**：各頁視圖中的證據就是 `bundle.approved` 內的**同一個** `ApprovedEvidence`（不複製、不改寫、
  不新增 support／schema 欄位）。持有端遵守唯讀契約；**不保證**抵抗直接修改 bundle 內部可變容器
  （`dict`／`list`）——深不可變屬另案，須先裁定證據所有權。
* **固定 page_map**：呼叫端注入 `{card_id: 頁面集合}`；頁面集合固定為 `market`／`assets`／`fund_search`
  （設定頁無 OneBrain，故不在其中）。投影開頭先把 `page_map` 固定成不可變副本；之後改動原 dict 不影響已產出的投影。
* **`global_gaps` 原樣**：逐位等於 `bundle.data_gaps`（不追加、不過濾、不重排）。
* **路由診斷與證據分離**：三個碼 `page_unassigned`／`page_map_unknown_id`／`duplicate_id` 只放在獨立的
  `routing_diagnostics`（格式 `card_id:code`），**僅供開發診斷**，不入客戶分析／證據／support／`global_gaps`／頁面缺口。
* **歧義不分配**：同一 `card_id` 在 `approved`／`refused` 合計出現超過一次 → 不進任何頁，只記 `duplicate_id`。
* **reasons-only 拒收**：被拒卡只以固定缺口碼出現；對照指向該頁、且拒收卡的 `lens` 含該主題才進該頁該主題的
  缺口清單。`lens=()`（無固定主題）者只在 `global_gaps`。拒收內容零洩漏、不增 support。
* **非法配置 fail-closed（Fail Loud）**：頁面 id 非法、`page_map` 型別／鍵／值畸形 → `PageMapError`（`ValueError`
  子類）；bundle 結構畸形 → `TypeError`。此錯誤**只限投影層**：呼叫端須接住它並讓確定性畫面照常顯示、只是不顯示
  OneBrain 槽（投影失敗不得阻塞確定性 UI；屬日後接線契約，不屬本切片實作）。
* **AI 不屬投影**：本模組不呼叫 Provider、不產生任何文字、沒有 `ai_text`；AI 停用／失敗不影響投影輸出。
* **決定性**：同輸入同輸出（純函式、無時鐘、無隨機、無網路）；證據不足時 `status` 只會是 `insufficient`，
  沒有「正常」「無異常」之類的值。

⛔ 不新增證據欄位、不重算、不接 snapshot／as_of、不碰 Digest／Runtime／Provider／AI USE。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from services.onebrain.evidence_input import (
    LENSES,
    ApprovedEvidence,
    EvidenceBundle,
    RefusedEvidence,
    has_usable_support,
)

PAGE_MARKET = "market"
PAGE_ASSETS = "assets"
PAGE_FUND_SEARCH = "fund_search"
PAGES = (PAGE_MARKET, PAGE_ASSETS, PAGE_FUND_SEARCH)  # 固定集合；設定頁無 OneBrain

DIAG_PAGE_UNASSIGNED = "page_unassigned"
DIAG_UNKNOWN_ID = "page_map_unknown_id"
DIAG_DUPLICATE_ID = "duplicate_id"
ROUTING_DIAGNOSTIC_CODES = (DIAG_PAGE_UNASSIGNED, DIAG_UNKNOWN_ID, DIAG_DUPLICATE_ID)

STATUS_PARTIAL = "partial"
STATUS_INSUFFICIENT = "insufficient"


class PageMapError(ValueError):
    """`page_map` 配置非法（頁面 id、鍵、值或型別）；Fail Loud，只限投影層。"""


@dataclass(frozen=True)
class PageSlice:
    """單一頁面的視圖：每個主題一份「同一批獲准物件」的唯讀視圖＋該頁該主題的 reasons-only 拒收缺口。"""

    page: str
    lens_views: tuple  # ((lens, (ApprovedEvidence, …)), …)，依 LENSES 固定順序
    lens_gaps: tuple  # ((lens, ("card_id:code", …)), …)，只含拒收卡的固定缺口碼

    def view(self, lens: str) -> tuple:
        """該頁某主題的獲准證據（`bundle.approved` 內的同一批物件）。"""
        for name, items in self.lens_views:
            if name == lens:
                return items
        raise ValueError("未知主題")

    def reason_gaps(self, lens: str) -> tuple:
        """該頁某主題的 reasons-only 拒收缺口（固定缺口碼；不含任何證據內容）。"""
        for name, gaps in self.lens_gaps:
            if name == lens:
                return gaps
        raise ValueError("未知主題")

    @property
    def approved(self) -> tuple:
        """該頁所有獲准物件（去重、依 bundle 順序；同一物件不重複）。"""
        seen: list = []
        for _, items in self.lens_views:
            for item in items:
                if not any(item is s for s in seen):
                    seen.append(item)
        return tuple(seen)

    @property
    def status(self) -> str:
        """只有 `partial`／`insufficient`；**沒有任何『正常』『無異常』狀態**。"""
        return STATUS_PARTIAL if any(has_usable_support(a) for a in self.approved) else STATUS_INSUFFICIENT


@dataclass(frozen=True)
class PageProjection:
    """投影結果。`routing_diagnostics` 僅供開發診斷，不得進客戶畫面、證據、support 或缺口。"""

    pages: tuple  # (PageSlice, …)，依 PAGES 固定順序
    global_gaps: tuple  # 逐位等於 bundle.data_gaps
    routing_diagnostics: tuple  # ("card_id:code", …)；僅開發診斷

    def page(self, name: str) -> PageSlice:
        for sl in self.pages:
            if sl.page == name:
                return sl
        raise PageMapError("未知頁面")


def freeze_page_map(page_map: object) -> tuple:
    """驗證並固定 `page_map`：回傳 `((card_id, (page, …)), …)`（不可變、頁面依 PAGES 順序且去重）。

    任何畸形（非 Mapping、鍵非確切 `str` 或為空白、值非 tuple／list／set／frozenset、頁面非確切 `str` 或不在
    `PAGES`、空頁面集合、迭代時丟例外）一律 `PageMapError`——不靜默忽略、不部分接受。
    """
    if not isinstance(page_map, Mapping):
        raise PageMapError("page_map 必須是 Mapping")
    try:
        entries = [(k, v) for k, v in page_map.items()]
    except Exception as exc:  # noqa: BLE001 — 子類 items() 丟例外也視為畸形配置（只保留類別，不夾帶訊息）
        raise PageMapError("page_map 無法走訪") from exc
    frozen = []
    for key, value in entries:
        if type(key) is not str or not key.strip():
            raise PageMapError("page_map 的鍵必須是非空 str")
        if type(value) not in (tuple, list, set, frozenset):
            raise PageMapError("page_map 的值必須是 tuple／list／set／frozenset")
        names = tuple(value)
        if not names:
            raise PageMapError("page_map 的頁面集合不可為空")
        for name in names:
            if type(name) is not str or name not in PAGES:
                raise PageMapError("page_map 含非法頁面 id")
        frozen.append((key, tuple(p for p in PAGES if p in names)))
    return tuple(frozen)


def _validated_bundle(bundle: object) -> tuple:
    """回傳 `(approved, refused)` 兩個 tuple；結構畸形 → `TypeError`（Fail Loud）。"""
    if not isinstance(bundle, EvidenceBundle):
        raise TypeError("bundle 必須是 EvidenceBundle")
    approved = tuple(bundle.approved)
    refused = tuple(bundle.refused)
    for item in approved:
        if not isinstance(item, ApprovedEvidence) or type(item.card_id) is not str:
            raise TypeError("bundle.approved 含非 ApprovedEvidence 或 card_id 非 str")
    for item in refused:
        if not isinstance(item, RefusedEvidence) or type(item.card_id) is not str:
            raise TypeError("bundle.refused 含非 RefusedEvidence 或 card_id 非 str")
    return approved, refused


def project_pages(bundle: EvidenceBundle, page_map: Mapping) -> PageProjection:
    """把已准入的 `bundle` 依固定 `page_map` 投影成各頁視圖（純函式；不呼叫 Provider、不產生文字）。"""
    fixed = freeze_page_map(page_map)  # 先固定：之後改動原 page_map 不影響本次投影
    approved, refused = _validated_bundle(bundle)
    global_gaps = tuple(bundle.data_gaps)  # 原樣；不追加、不過濾

    counts: dict = {}
    for item in approved + refused:
        counts[item.card_id] = counts.get(item.card_id, 0) + 1
    ambiguous = {cid for cid, n in counts.items() if n > 1}

    mapping = {cid: pages for cid, pages in fixed}
    diagnostics: list = []
    # 歧義 ID（approved 內重複，或同時出現在 approved／refused）：不分配，只記診斷（依首次出現順序）
    seen_dup: set = set()
    for item in approved + refused:
        if item.card_id in ambiguous and item.card_id not in seen_dup:
            seen_dup.add(item.card_id)
            diagnostics.append(f"{item.card_id}:{DIAG_DUPLICATE_ID}")
    # 獲准卡無對照：不進任何頁
    for item in approved:
        if item.card_id not in ambiguous and item.card_id not in mapping:
            diagnostics.append(f"{item.card_id}:{DIAG_PAGE_UNASSIGNED}")
    # 對照含 bundle 不存在的 card_id：不影響任何頁
    for cid in sorted(mapping):
        if cid not in counts:
            diagnostics.append(f"{cid}:{DIAG_UNKNOWN_ID}")

    slices = []
    for page in PAGES:
        lens_views = []
        lens_gaps = []
        for lens in LENSES:
            items = tuple(
                a for a in approved
                if a.card_id not in ambiguous and page in mapping.get(a.card_id, ()) and lens in a.lens
            )
            gaps = tuple(
                f"{r.card_id}:{g}"
                for r in refused
                if r.card_id not in ambiguous and page in mapping.get(r.card_id, ()) and lens in r.lens
                for g in r.data_gaps
            )
            lens_views.append((lens, items))
            lens_gaps.append((lens, gaps))
        slices.append(PageSlice(page=page, lens_views=tuple(lens_views), lens_gaps=tuple(lens_gaps)))
    return PageProjection(pages=tuple(slices), global_gaps=global_gaps, routing_diagnostics=tuple(diagnostics))
