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


def real_ai_view(session_state):
    """🤖 頁的**非 FAKE 安全分支** view（F4；總管 #7306591948）：由同一個 session bundle 的 **real 模式**組裝（現況沒有任何合法證據 producer＝空包）。

    只組裝、不造卡、不 admit、不帶任何合成證據；session 內若殘留 demo 記錄（模式不符）會被 `session_bundle` 丟棄重建，**示範卡不會滲進來**。
    狀態恆為 `STATE_UNWIRED`；三主題的結論由 OneBrain 核心對空包給「證據不足」，AI 恆未啟用。
    若 real 包不是空的（現況不可能；日後有合法 producer 時必須另有授權與契約）→ 拒絕組裝，Fail Loud，**不在這裡放寬**。
    """
    import dataclasses

    from ui_v3.adapters import onebrain_demo
    from ui_v3.viewmodels.ai_demo import STATE_UNWIRED

    record = session_bundle(session_state, MODE_REAL)
    if tuple(record.bundle.approved) != () or tuple(record.bundle.refused) != ():
        raise ValueError("real 證據包非空：未有合法契約前不得顯示（Fail Loud，不猜、不放寬）")
    view = dataclasses.replace(onebrain_demo.view_from_bundle(record.bundle, "3"), state=STATE_UNWIRED)
    return with_provenance(view, record.bundle)     # 空包 → 每主題 provenance 恆為空（沒有證據項）；日後有合法 producer 時才會有列


def with_provenance(view, bundle):
    """把「已准入 bundle」各主題的證據項來源／資料日／取得時間（C 的 `evidence_provenance`／`counter_evidence_provenance` 只讀投影；支持與反證兩側分開）附到既有 view（F4；總管 #7309215507、#7346302177）。

    只讀既有契約：**不造卡、不 admit、不補值、不修格式、不讀被拒收卡的內容**（brief 只含獲准證據；拒收卡只留固定缺口碼）。
    缺欄＝`missing`、帶了但格式不合＝`invalid`（原字串不進 view）。同一份 `bundle` 與 `view` 必須同源：主題順序固定、證據項數量必須與 `evidence_notes` 一致，否則 ValueError。
    本函式**不是**放寬 real 空包守衛：real 路徑仍先驗空包（見 `real_ai_view`）；示範路徑（`ai_view`）不呼叫它，示範頁維持原樣。
    """
    import dataclasses

    from services.onebrain import evidence_input as ei
    from ui_v3.viewmodels.ai_demo import PROVENANCE_FIELDS, LENSES, ProvenanceRow

    if tuple(ei.PROVENANCE_FIELDS) != PROVENANCE_FIELDS:
        raise RuntimeError("來源／日期欄位代碼與 OneBrain 核心不一致")
    topics = []
    for topic in view.topics:
        if topic.lens not in LENSES:
            raise ValueError(f"未知主題 {topic.lens!r}")
        brief = ei.brief_for_lens(bundle, topic.lens, None, enabled=False)
        rows = ei.evidence_provenance(brief)
        if len(rows) != len(topic.evidence_notes):
            raise ValueError("view 與 bundle 不同源：證據項數量不一致")
        counter_rows = ei.counter_evidence_provenance(brief)    # 反證側：同一個 brief、同一規則；不借用支持側欄位
        if len(counter_rows) != len(brief.counter_evidence):
            raise RuntimeError("反證 provenance 列數與簡報反證項數不一致")

        def _row(r):
            return ProvenanceRow(r.ref_index, r.metric, r.source, r.as_of, r.fetched_at, tuple(r.missing), tuple(r.invalid))

        topics.append(dataclasses.replace(topic, provenance=tuple(_row(r) for r in rows), counter_provenance=tuple(_row(r) for r in counter_rows)))
    return dataclasses.replace(view, topics=tuple(topics))
