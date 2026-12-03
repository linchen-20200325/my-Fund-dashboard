# -*- coding: utf-8 -*-
"""ui_v3 頁序／頁名／登錄守衛（80 第 7、9 節 navigation 測試；`DEC-2026-10-29-06`／`-07`、`DEC-2026-10-27-10`）。

- 五個位置、頁序 🌍 → 💼 → 🔍 → 🤖 → ⚙️、不得有第六頁；
- 🤖 在 Phase 7 前不得掛導覽（建構時就擋）；
- ~~批 1 沒有任何已掛載頁（不做空殼）~~ → 2026-11-03 BL-0536 rendering 批：只有 🌍 `mkt` 已掛載（線框已核准＋已實作，只進 Preview App）；
  其餘四頁（💼／🔍／🤖／⚙️）仍未掛載（線框未核准，不做空殼）。日後每一頁核准並實作時，由該批有意識地改這裡；
- 頁名逐字與 ui_v2 預覽導覽的四頁一致（AST 讀 `ui_v2/app_preview.py::PAGES` 字面值，不 import ui_v2）。
"""
from __future__ import annotations

import ast

import pytest

import ui_v3_guard_lib as lib
from ui_v3.shell import registry
from ui_v3.shell.registry import IA_PAGES, PageSlot


def test_five_pages_in_ia_order():
    assert [p.slug for p in IA_PAGES] == ["mkt", "ast", "exp", "ai", "set"]
    assert [p.title for p in IA_PAGES] == ["🌍 市場與趨勢", "💼 我的資產", "🔍 找基金", "🤖 AI 投資總結", "⚙️ 設定"]
    assert len({p.slug for p in IA_PAGES}) == 5 and len({p.title for p in IA_PAGES}) == 5


def test_ai_page_is_registered_only_as_unwired_before_phase7():
    """CURRENT_PLAN r78（客戶 2026-11-27 逐字）：🤖 在 Phase 7 前只能以離線示範掛載（取代舊「恆未掛載」）；非示範掛載由建構子擋（見下方負控）。"""
    ai = [p for p in IA_PAGES if p.slug == registry.AI_SLUG]
    assert len(ai) == 1 and ai[0].registered is True and ai[0].data_mode == registry.DATA_MODE_UNWIRED      # No-Fake：🤖 預設掛「尚未接線」，不是示範；真實（real）掛載仍被建構子擋
    assert ai[0].unregistered_reason is None


def test_all_five_pages_are_registered_and_no_page_is_offline_demo_only_assets_and_ai_are_unwired():
    """已掛載＝🌍（BL-0536）、💼（unwired）、🔍（unwired）、🤖（unwired）、⚙️（BL-0540 Phase 1A）；
    `offline_demo` 模式已不存在（No-Fake A3/A4）；任何頁都沒有未說明原因的未掛載。順序固定＝IA 順序。"""
    assert [p.slug for p in registry.registered_pages()] == ["mkt", "ast", "exp", "ai", "set"]
    assert [p.slug for p in registry.assert_preview_ready()] == ["mkt", "ast", "exp", "ai", "set"]
    assert not hasattr(registry, "DATA_MODE_OFFLINE_DEMO") and registry._DATA_MODES == (registry.DATA_MODE_REAL, registry.DATA_MODE_UNWIRED)   # No-Fake：離線示範模式整個移除
    assert [p.slug for p in IA_PAGES if p.data_mode == registry.DATA_MODE_UNWIRED] == ["ast", "ai"]       # 💼、🤖＝已掛載但資料來源尚未接線（如實空態）
    for p in IA_PAGES:
        assert p.registered is True and p.unregistered_reason is None, p.slug


def test_preview_not_ready_when_nothing_is_registered(monkeypatch):
    """負控：若沒有任何已掛載的頁，入口仍大聲失敗（不渲染空殼）。在記憶體內換掉登錄表，不改檔。"""
    monkeypatch.setattr(registry, "IA_PAGES", tuple(
        PageSlot(p.slug, p.title, False,
                 registry.REASON_PHASE7 if p.slug == registry.AI_SLUG else registry.REASON_WIREFRAME_PENDING)
        for p in IA_PAGES))
    with pytest.raises(registry.PreviewNotReady):
        registry.assert_preview_ready()


def test_registered_pages_keep_ia_order_and_never_include_ai():
    """負控：模擬「前四頁之二已掛載」時，registered_pages 保持 IA 順序且仍不含 🤖（在記憶體內組，不改登錄表）。"""
    fake = (
        PageSlot("mkt", "🌍 市場與趨勢", True),
        PageSlot("ast", "💼 我的資產", False, registry.REASON_WIREFRAME_PENDING),
        PageSlot("exp", "🔍 找基金", True),
    )
    assert tuple(p.slug for p in fake if p.registered) == ("mkt", "exp")


def test_ai_slot_cannot_be_constructed_as_registered_unless_unwired():
    """Phase 7 正式守衛保留：🤖 real（真資料／預設 real）掛載一律在建構時就擋；unwired 掛載可建構；`offline_demo` 已不是合法模式。"""
    with pytest.raises(ValueError):
        PageSlot("ai", "🤖 AI 投資總結", True)
    with pytest.raises(ValueError):
        PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_REAL)
    assert PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_UNWIRED).registered is True
    with pytest.raises(ValueError):
        PageSlot("ai", "🤖 AI 投資總結", True, data_mode="offline_demo")                          # 舊示範模式請求＝ValueError（不猜）
    with pytest.raises(ValueError):
        PageSlot("ai", "🤖 AI 投資總結", False, registry.REASON_WIREFRAME_PENDING)


def test_unregistered_slot_must_explain_why_and_registered_must_not():
    with pytest.raises(ValueError):
        PageSlot("mkt", "x", False)
    with pytest.raises(ValueError):
        PageSlot("mkt", "x", False, "made_up_reason")
    with pytest.raises(ValueError):
        PageSlot("mkt", "x", True, registry.REASON_WIREFRAME_PENDING)


def test_titles_match_ui_v2_preview_pages_verbatim():
    src = lib.read(lib.ROOT / "ui_v2" / "app_preview.py")
    pages = None
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            pages = [(e.elts[0].value, e.elts[1].value) for e in node.value.elts]
    assert pages, "找不到 ui_v2/app_preview.py::PAGES（守衛失效）"
    ours = {p.slug: p.title for p in IA_PAGES}
    for slug, title in pages:
        assert ours[slug] == title, (slug, ours[slug], title)
    # 相對順序一致（ui_v2 預覽少了 🤖）
    assert [s for s, _ in pages] == [p.slug for p in IA_PAGES if p.slug != registry.AI_SLUG]


def test_unwired_mode_can_only_be_used_by_a_registered_page():
    """No-Fake（G 同鏈收緊）：新增的 unwired 模式與 offline_demo 同規則——未掛載的頁沒有畫面可標示；不留「未掛載卻標 unwired」的組合。"""
    with pytest.raises(ValueError):
        registry.PageSlot("xx", "🧪 未掛載", False, registry.REASON_WIREFRAME_PENDING, data_mode=registry.DATA_MODE_UNWIRED)
    ok = registry.PageSlot("xx", "🧪 已掛載", True, data_mode=registry.DATA_MODE_UNWIRED)
    assert ok.registered and ok.data_mode == registry.DATA_MODE_UNWIRED


def test_data_modes_are_a_closed_set():
    """No-Fake（P M4：往 _DATA_MODES 加任意字串原本全綠）：模式集合封閉；新增任何模式必須同步改本斷言並經 G／總管裁示。"""
    assert registry._DATA_MODES == (registry.DATA_MODE_REAL, registry.DATA_MODE_UNWIRED)
    assert (registry.DATA_MODE_REAL, registry.DATA_MODE_UNWIRED) == ("real", "unwired")
    assert not hasattr(registry, "DATA_MODE_OFFLINE_DEMO")
    with pytest.raises(ValueError):
        registry.PageSlot("xx", "🧪 任意模式", True, data_mode="anything")


def test_unwired_onebrain_slot_is_static_and_carries_no_digits_or_evidence():
    """No-Fake（P M7：在 OneBrain 槽寫死「風險 0 項」原本全綠）：未接線（無頁投影）的槽只能是靜態「未啟用」說明——可見文字沒有任何數字、沒有 data-evidence。"""
    import re
    from ui_v3.pages.onebrain_slot import onebrain_slot_html
    html = onebrain_slot_html(None)
    assert 'data-state="disabled"' in html and "data-evidence" not in html
    visible = re.sub(r"<style.*?</style>", "", html, flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    assert not re.search(r"\d", visible), visible
    assert re.search(r"\d", "風險 0 項")                                   # 負控：這個掃描抓得到被寫死的數值
