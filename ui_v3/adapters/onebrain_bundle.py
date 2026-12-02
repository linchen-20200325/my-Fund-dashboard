# -*- coding: utf-8 -*-
"""OneBrain 的**唯一 composition root**（G1 最小切片；隔離候選，未掛載、未接任何正式 caller）。

一個 session 只持有**一份**獲准證據包（`EvidenceBundle`）；🤖 離線示範頁與 🌍／💼／🔍 三頁的投影都從**同一個物件**取用，
不各自造卡、不造第二核心、不新增證據欄位。只做四件事：

1. 固定對照常數：`_PAGE_MAP`（card_id→頁面集合）與 `_SLUG_TO_PAGE`（registry slug→投影頁名）。以 tuple 單處定義，
   不由請求／使用者資料組成；**不含任何判斷、文字、分數**。
2. `session_bundle(session_state, mode, state_id)`：session 內只存**一筆不可變記錄** `SessionBundle(mode, state_id, version, bundle, content_key)`，
   鍵名固定 `ob_bundle`。讀取時比對請求的 `(mode, state_id, version)` 與內容鍵（含拒收卡），real 另驗「包必為空」不變量；**任一不符就丟棄並重建，絕不沿用舊卡／偽造記錄**；不存多份、不快取。
   - `demo`：委派 `onebrain_demo.demo_bundle(state_id)`（唯一出現 `test_mode=True` 與合成卡的檔案）；版本＝`DEMO_INPUT_VERSION`。
     狀態 3 一律走自己的空證據包，不借用其他狀態。
   - `real`：`admit([], test_mode=False)`——現況沒有任何合法核證的證據 producer，所以永遠是空包（＝證據不足；這是正確的現況，不是缺陷）；
     版本固定 `"none"`，日後有合法 producer 才由其提供版本（本批不發明欄位）。**本檔不含 `test_mode=True`**。
3. `projection_or_none(bundle)`：`project_pages` 固定對照；**只接** `PageMapError`／`TypeError`→回 `None`（確定性畫面照常、只是不顯示 OneBrain 槽）；
   其他例外照常上拋（不吞）；`routing_diagnostics` 不外傳。
4. `slice_for(projection, slug)`：以固定對照取該頁投影；設定頁／未知 slug→`None`。

AI 全程關閉（不建立任何 Provider、不呼叫任何 AI）；確定性畫面不依賴 AI。`services.onebrain` 只在函式內 import。
本檔沒有 streamlit 依賴：session 以參數（mapping）傳入，才可離線測試。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

MODE_DEMO = "demo"
MODE_REAL = "real"
MODES = (MODE_DEMO, MODE_REAL)
SESSION_KEY = "ob_bundle"            # session 內唯一鍵（只存一筆不可變記錄）
REAL_VERSION = "none"                # real 目前沒有合法證據 producer＝沒有證據版本

# 固定對照（tuple；單處定義）。demo 卡對照使三頁各至少有一筆獲准證據（空包不能當「同一份 bundle」的證明）；
# 被拒收卡 FAKE-C3 只會以固定缺口碼出現在 market 的缺口清單。「card→頁」為示範暫定，**不是契約**。
_PAGE_MAP = (
    ("FAKE-C1", ("market", "assets", "fund_search")),
    ("FAKE-C2", ("assets",)),
    ("FAKE-C3", ("market",)),
)
_SLUG_TO_PAGE = (("mkt", "market"), ("ast", "assets"), ("exp", "fund_search"))


@dataclass(frozen=True)
class SessionBundle:
    """session 內的唯一記錄：請求鍵 `(mode, state_id, version)` ＋ 那一份獲准證據包。"""

    mode: str
    state_id: Optional[str]
    version: str
    bundle: object
    content_key: str = ""      # 建立當下 `evidence_key(bundle)`；讀取時重算比對（記錄被竄改／偽造的內容與鍵不符→丟棄）


def _request_key(mode: str, state_id: Optional[str]) -> tuple:
    if mode == MODE_DEMO:
        from ui_v3.adapters import onebrain_demo

        return (MODE_DEMO, state_id, onebrain_demo.DEMO_INPUT_VERSION)
    if mode == MODE_REAL:
        return (MODE_REAL, None, REAL_VERSION)     # real 與示範狀態無關
    raise ValueError(f"未知模式 {mode!r}")


def _build(key: tuple):
    mode, state_id, _version = key
    if mode == MODE_DEMO:
        from ui_v3.adapters import onebrain_demo

        return onebrain_demo.demo_bundle(state_id)   # 未知示範狀態 → ValueError（不猜）
    from services.onebrain import evidence_input as ei

    return ei.admit([], test_mode=False)             # 無合法證據 → 空包（approved 0／refused 0）


def _record_is_trustworthy(record: object, key: tuple) -> bool:
    """已存記錄可沿用的條件：型別正確、請求鍵相等、內容鍵相符；**real 另加不變量**——現況沒有任何合法證據 producer，real 的包必為空
    （approved 與 refused 皆空）。偽造的 real 記錄（例如塞入以 `test_mode=True` admit 的示範包）會違反此不變量而被丟棄重建。
    日後有合法 producer 時，改由該 producer 的版本／簽章取代此不變量，**不得在此放寬**。"""
    from services.onebrain import evidence_input as ei

    if not isinstance(record, SessionBundle) or (record.mode, record.state_id, record.version) != key:
        return False
    bundle = record.bundle
    if not isinstance(bundle, ei.EvidenceBundle):
        return False
    if record.mode == MODE_REAL and (tuple(bundle.approved) != () or tuple(bundle.refused) != ()):
        return False
    return record.content_key == evidence_key(bundle)


def session_bundle(session_state, mode: str, state_id: Optional[str] = None) -> SessionBundle:
    """取（或重建）本 session 的唯一證據包記錄。請求鍵與已存記錄不相等、或記錄不可信 → 丟棄舊記錄、重建；否則沿用同一物件。"""
    key = _request_key(mode, state_id)
    record = session_state.get(SESSION_KEY)
    if _record_is_trustworthy(record, key):
        return record
    bundle = _build(key)
    record = SessionBundle(mode=key[0], state_id=key[1], version=key[2], bundle=bundle, content_key=evidence_key(bundle))
    session_state[SESSION_KEY] = record
    return record


def evidence_key(bundle) -> str:
    """證據包的內容鍵：**含獲准卡與被拒收卡**（只看獲准卡的指紋會忽略拒收／版本變動）。純函式，供失效檢查與診斷。"""
    import hashlib

    parts = [repr(("A", a.card_id, a.support_refs, a.contradicting_evidence_refs, a.contradiction_search, a.data_gaps,
                   sorted(a.credibility_boundary.items()))) for a in bundle.approved]
    parts += [repr(("R", r.card_id, tuple(r.reason_codes), tuple(r.data_gaps), tuple(r.lens))) for r in bundle.refused]
    parts.append(repr(("G", tuple(bundle.data_gaps))))
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:12]


def projection_or_none(bundle):
    """以**固定對照**（`_PAGE_MAP`，單處定義，呼叫端不能傳入）投影；配置畸形（`PageMapError`）或 bundle 畸形（`TypeError`）→ None
    （不顯示槽，確定性畫面照常）。其他例外照常上拋（不吞）。測試要注入畸形配置時以 monkeypatch 換 `_PAGE_MAP`，不開正式簽名。"""
    from services.onebrain.page_slice import PageMapError, project_pages

    try:
        return project_pages(bundle, {k: v for k, v in _PAGE_MAP})
    except (PageMapError, TypeError):
        return None


def slice_for(projection, slug: str):
    """registry slug → 該頁投影；設定頁／未知 slug／無投影 → None。"""
    page = dict(_SLUG_TO_PAGE).get(slug)
    if projection is None or page is None:
        return None
    return projection.page(page)


def ai_view(session_state, state_id: str):
    """🤖 離線示範頁的 view：由**同一個 session bundle** 組裝（不另造卡）。"""
    from ui_v3.adapters import onebrain_demo

    record = session_bundle(session_state, MODE_DEMO, state_id)
    return onebrain_demo.view_from_bundle(record.bundle, state_id)
