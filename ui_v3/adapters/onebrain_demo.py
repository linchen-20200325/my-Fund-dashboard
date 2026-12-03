# -*- coding: utf-8 -*-
"""🤖 離線示範頁的 adapter（CURRENT_PLAN r78）：固定合成證據卡 → `services.onebrain.evidence_input`（#1341）→ `AiDemoView`。

⛔ 只有本檔取得 `services.onebrain`（`ui_v3` import 守衛：只有 adapters/ 可以；`tests/test_onebrain_offline_guard.py` 的 FAKE 隔離只對本檔精確豁免）。
- 全為固定合成資料（`FAKE-*`）；不取數、不讀個人資料、不呼叫任何 Provider、不產生任何 AI 文字；「AI 啟用但失敗」＝本檔的測試替身（只會 raise）。
- 三主題共用同一份獲准證據；權利任一軸非 ALLOWED 的卡整筆拒收，view model 只帶固定原因碼（內容不進輸出）。
- `services.onebrain` 只在函式內 import（「import ui_v3 不得載入舊樹」守衛）。
"""
from __future__ import annotations

from ui_v3.viewmodels.ai_demo import EMPTY_FINGERPRINT, LENSES, STATE_IDS, AiDemoView, RefusedCard, TopicView

__all__ = ("DEMO_INPUT_VERSION", "build_view", "demo_bundle", "view_from_bundle")

_CFG = {"0": dict(rejected=False, enabled=False, empty=False), "1": dict(rejected=False, enabled=True, empty=False),
        "2": dict(rejected=True, enabled=False, empty=False), "3": dict(rejected=False, enabled=False, empty=True)}


class _FailingStubProvider:
    """測試替身：只會失敗，不產生任何文字（不是 AI、不是 Provider）。"""

    def invoke(self, request):  # noqa: ARG002
        raise RuntimeError("stub failure (demo)")


def _cards(ei, include_rejected: bool) -> list:
    allowed = {a: ei.RightGrant(state="ALLOWED", basis_ref="SYNTH-DEMO", scope=("R2", "R3", "R4"), synthetic=True) for a in ("R2", "R3", "R4")}
    unknown_r4 = dict(allowed, R4=ei.RightGrant(state="UNKNOWN"))
    cards = [
        ei.AdmittedCard(card_id="FAKE-C1", lens=(ei.LENS_RISK, ei.LENS_TREND),
                        support_refs=({"metric": "nav_7d_range", "note": "（合成）近 7 日淨值區間資料"},),
                        contradiction_search="not_found_in_window", data_gaps=("nav_window_7d_only",),
                        credibility_boundary={"window_hours": 168, "n_sources": 1}, rights=allowed, card_status="partial"),
        ei.AdmittedCard(card_id="FAKE-C2", lens=(ei.LENS_CASHFLOW,), support_refs=(), contradiction_search="not_searched",
                        credibility_boundary={}, rights=allowed, card_status="insufficient"),
    ]
    if include_rejected:   # 被拒收卡的內容含哨兵字串；畫面不得出現（測試鎖定）
        cards.append(ei.AdmittedCard(card_id="FAKE-C3", lens=(ei.LENS_RISK, ei.LENS_CASHFLOW),
                                     support_refs=({"metric": "should_never_show", "note": "（合成）被拒收卡的內容——畫面不得出現"},),
                                     contradiction_search="found", credibility_boundary={}, rights=unknown_r4, card_status="partial"))
    return cards


# 明確的輸入版本鍵：示範合成卡的內容／結構一旦改變，必須同時改這個值（root 以它判斷 session 內的舊 bundle 已失效）。
DEMO_INPUT_VERSION = "demo-v1"


def demo_bundle(state: str):
    """示範狀態 → 同一份獲准證據包（`EvidenceBundle`）。**唯一**出現 `test_mode=True` 與合成卡的地方。未知狀態 → ValueError（不猜）。"""
    if state not in _CFG or state not in STATE_IDS:
        raise ValueError(f"未知示範狀態 {state!r}")
    from services.onebrain import evidence_input as ei

    cfg = _CFG[state]
    # 狀態 3＝空證據包：不輸入任何卡（不補假缺口、不補「正常」結論）；三主題由 OneBrain 核心自己給「證據不足」
    return ei.admit([] if cfg["empty"] else _cards(ei, cfg["rejected"]), test_mode=True)   # test_mode：合成權利才放行


def view_from_bundle(bundle, state: str) -> AiDemoView:
    """同一份 bundle ＋ 示範狀態 → `AiDemoView`（純組裝；不 admit、不造卡）。未知狀態 → ValueError。"""
    if state not in _CFG or state not in STATE_IDS:
        raise ValueError(f"未知示範狀態 {state!r}")
    import hashlib

    from services.onebrain import evidence_input as ei

    if tuple(ei.LENSES) != LENSES:
        raise RuntimeError("三主題代碼與 OneBrain 核心不一致")
    cfg = _CFG[state]
    provider = _FailingStubProvider() if cfg["enabled"] else None
    briefs = {lens: ei.brief_for_lens(bundle, lens, provider, enabled=cfg["enabled"]) for lens in LENSES}
    parts = [repr((a.card_id, a.support_refs, a.contradicting_evidence_refs, a.contradiction_search, a.data_gaps,
                   sorted(a.credibility_boundary.items()))) for a in bundle.approved]
    fingerprint = hashlib.sha256("|".join(parts).encode()).hexdigest()[:12] if bundle.approved else EMPTY_FINGERPRINT
    topics = tuple(TopicView(
        lens=lens, conclusion=b.conclusion, evidence_notes=tuple(str(r.get("note", "")) for r in b.evidence),
        contradiction_text="；".join(b.contradiction_summary), data_gaps=tuple(b.data_gaps),
        n_cards=b.credibility_boundary["n_cards"], n_sources=b.credibility_boundary["n_sources"],
        window_hours=b.credibility_boundary["window_hours"], ai_status=b.ai_status) for lens, b in briefs.items())
    return AiDemoView(state=state, fingerprint=fingerprint, topics=topics,
                      refused=tuple(RefusedCard(r.card_id, tuple(r.reason_codes)) for r in bundle.refused), global_gaps=tuple(bundle.data_gaps))


def build_view(state: str) -> AiDemoView:
    """示範狀態 → `AiDemoView`（相容入口：`view_from_bundle(demo_bundle(state), state)`）。未知狀態 → ValueError（不猜）。"""
    return view_from_bundle(demo_bundle(state), state)
