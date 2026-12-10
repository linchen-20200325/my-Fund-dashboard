# -*- coding: utf-8 -*-
"""【FAKE】🤖 離線示範的測試夾具（原 `ui_v3/adapters/onebrain_demo.py`；No-Fake A4 搬入 tests/fixtures）。

⛔ 只供測試：固定合成證據卡（`FAKE-*`）＋合成准入輔助（`admit_synthetic`；產品 API 無合成准入）都只能出現在 tests/。產品樹（`ui_v3/`、`services/` 非 onebrain 核心）不得 import 本檔
（守衛：`tests/ui_v3/test_ui_v3_fixtures_are_fake_guard.py`；`tests/test_onebrain_offline_guard.py` 的 FAKE 隔離不再豁免任何 ui_v3 檔）。
`view_from_bundle`（純組裝）已上移到產品 root `ui_v3/adapters/onebrain_bundle.py`；本檔只提供示範狀態設定（provider 替身／啟用旗標）與合成卡。
"""
from __future__ import annotations

FAKE_FIXTURE = True   # 模組層明示（tests/ui_v3/test_ui_v3_fixtures_are_fake_guard.py：每個夾具模組都必須宣告）

from ui_v3.adapters import onebrain_bundle
from ui_v3.viewmodels.ai_demo import STATE_IDS, AiDemoView

__all__ = ("DEMO_INPUT_VERSION", "PAGE_MAP", "SLUG_TO_PAGE", "build_view", "demo_bundle", "demo_slices", "view_from_bundle")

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
                        support_refs=({"metric": "nav_7d_range", "note": "（合成）近 7 日淨值區間資料", "source": "test_src", "as_of": "2026-12-01"},),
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
    """示範狀態 → 同一份獲准證據包（`EvidenceBundle`）。**唯一**建構合成卡並以測試輔助 `admit_synthetic` 准入的地方。未知狀態 → ValueError（不猜）。"""
    if state not in _CFG or state not in STATE_IDS:
        raise ValueError(f"未知示範狀態 {state!r}")
    from _onebrain_fixtures import admit_synthetic  # tests/ 共用夾具載入器（合成准入只在測試；產品 API 沒有此能力）
    from services.onebrain import evidence_input as ei

    cfg = _CFG[state]
    # 狀態 3＝空證據包：不輸入任何卡（不補假缺口、不補「正常」結論）；三主題由 OneBrain 核心自己給「證據不足」
    return admit_synthetic([] if cfg["empty"] else _cards(ei, cfg["rejected"]))   # 合成權利只在測試輔助下放行


def view_from_bundle(bundle, state: str) -> AiDemoView:
    """同一份 bundle ＋ 示範狀態 → `AiDemoView`（示範狀態只決定 provider 替身／啟用旗標；組裝走產品 root 的純函式）。未知狀態 → ValueError。"""
    if state not in _CFG or state not in STATE_IDS:
        raise ValueError(f"未知示範狀態 {state!r}")
    cfg = _CFG[state]
    provider = _FailingStubProvider() if cfg["enabled"] else None
    return onebrain_bundle.view_from_bundle(bundle, state, provider=provider, enabled=cfg["enabled"])


def build_view(state: str) -> AiDemoView:
    """示範狀態 → `AiDemoView`（相容入口：`view_from_bundle(demo_bundle(state), state)`）。未知狀態 → ValueError（不猜）。"""
    return view_from_bundle(demo_bundle(state), state)


# 示範用「卡→頁」固定對照（原 onebrain_bundle._PAGE_MAP；示範暫定，不是契約）：三頁各至少一筆獲准證據；被拒收卡 FAKE-C3 只以固定缺口碼出現在 market。
PAGE_MAP = (
    ("FAKE-C1", ("market", "assets", "fund_search")),
    ("FAKE-C2", ("assets",)),
    ("FAKE-C3", ("market",)),
)
SLUG_TO_PAGE = (("mkt", "market"), ("ast", "assets"), ("exp", "fund_search"))


def demo_slices(bundle, page_map=PAGE_MAP) -> dict:
    """測試用：示範 bundle → `{slug: PageSlice|None}`（原產品 root 的 projection_or_none／slice_for；產品已無任何呼叫者）。畸形配置／bundle → 全 None。"""
    from services.onebrain.page_slice import PageMapError, project_pages

    try:
        projection = project_pages(bundle, {k: v for k, v in page_map})
    except (PageMapError, TypeError):
        return {slug: None for slug, _ in SLUG_TO_PAGE}
    return {slug: projection.page(page) for slug, page in SLUG_TO_PAGE}
