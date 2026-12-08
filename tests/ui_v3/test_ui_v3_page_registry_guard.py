# -*- coding: utf-8 -*-
"""ui_v3 頁序／頁名／登錄守衛（80 第 7、9 節 navigation 測試；`DEC-2026-10-29-06`／`-07`、`DEC-2026-10-27-10`）。

- 五個位置、不得有第六頁；頁序（S0，客戶 c7471691818／C #1397）📊 市場 → 🎯 標的 → 💼 持有 → 👤 我的 → 🗂 資料與設定；
- 🤖 在 Phase 7 前不得掛導覽（建構時就擋）；
- 已掛載的頁：mkt、exp、ast（unwired）、set；「我的」`my` 未掛載＝可見不可進、既有「開發中」、無 renderer、不做空殼
  （見 `test_my_is_never_mounted_and_has_no_renderer`）。日後每一頁核准並實作時，由該批有意識地改這裡；
- 頁名與 ui_v2 預覽導覽的對映以 S0 對映表為準（AST 讀 `ui_v2/app_preview.py::PAGES` 字面值，不 import ui_v2）。
"""
from __future__ import annotations

import ast

import pytest

import ui_v3_guard_lib as lib
from ui_v3.shell import registry
from ui_v3.shell.registry import IA_PAGES, PageSlot


def test_five_pages_in_ia_order():
    # 舊值 slug mkt／ast／exp／ai／set；title 🌍 市場與趨勢／💼 我的資產／🔍 找基金／🤖 AI 投資總結／⚙️ 設定 → 新值（契約錨點：客戶 c7471691818、D3 ① c7471411671、C #1397）
    assert [p.slug for p in IA_PAGES] == ["mkt", "exp", "ast", "my", "set"]
    assert [p.title for p in IA_PAGES] == ["📊 市場", "🎯 標的", "💼 持有", "👤 我的", "🗂 資料與設定"]
    assert len({p.slug for p in IA_PAGES}) == 5 and len({p.title for p in IA_PAGES}) == 5


def test_my_slot_is_visible_but_not_enterable_and_has_a_reason_and_no_page_for_ai_remains_in_navigation():
    """S0／P1：「我的」＝未掛載（可見不可進、既有「開發中」）；🤖 已不在 IA_PAGES（D3 ① 移除獨立 AI 頁方向）。"""
    my = [p for p in IA_PAGES if p.slug == "my"]
    assert len(my) == 1 and my[0].registered is False and my[0].unregistered_reason == registry.REASON_WIREFRAME_PENDING
    assert not [p for p in IA_PAGES if p.slug == registry.AI_SLUG]


def test_ai_phase7_anchor_is_migrated_equivalently_nothing_can_put_ai_back_as_real():
    """Phase 7 錨點的等效遷移（舊斷言：IA 內的 🤖 槽 registered∧unwired 且無 reason；任何 real 掛載被建構子擋）。
    新：IA 內沒有 🤖 槽（上一條），**且**建構子的 Phase 7 守衛原樣保留——日後有人把 ai 放回導覽也只能是 unwired（見 test_ai_slot_cannot_be_constructed…）。
    負控：在記憶體內把 ai 槽放回 `IA_PAGES`，本檔的頁集合斷言必須轉紅。"""
    from test_ui_v3_ia_page_set_golden import golden_violations, invariant_violations   # 真守衛函式（不是註解）：放回 ai 必須讓它們回報
    assert golden_violations(IA_PAGES) == [] and invariant_violations(IA_PAGES) == []      # 正向：現行頁集合乾淨
    fake = tuple(IA_PAGES) + (PageSlot(registry.AI_SLUG, "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_UNWIRED),)
    assert [p.slug for p in fake] != ["mkt", "exp", "ast", "my", "set"] and len(fake) == 6
    assert golden_violations(fake) and invariant_violations(fake)                           # 負控：ai 槽放回→兩個守衛函式都轉紅
    swapped = tuple(PageSlot(registry.AI_SLUG, "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_UNWIRED) if p.slug == "my" else p for p in IA_PAGES)
    assert golden_violations(swapped)                                                       # 負控：以 ai 取代「我的」（五槽不變）也轉紅
    assert registry.AI_SLUG == "ai" and registry.REASON_PHASE7 == "phase7_onebrain_not_enabled"


def test_registered_pages_and_unwired_pages_after_s0_and_no_page_is_offline_demo():
    """已掛載＝📊、🎯（unwired 空態骨架，仍 real 模式的是 mkt／set）、💼（unwired）、🗂；「我的」未掛載（有原因）。
    `offline_demo` 模式已不存在（No-Fake A3/A4）。順序固定＝IA 順序。舊值：registered＝mkt／ast／exp／ai／set；unwired＝ast／ai。"""
    assert [p.slug for p in registry.registered_pages()] == ["mkt", "exp", "ast", "set"]
    assert [p.slug for p in registry.assert_preview_ready()] == ["mkt", "exp", "ast", "set"]
    assert not hasattr(registry, "DATA_MODE_OFFLINE_DEMO") and registry._DATA_MODES == (registry.DATA_MODE_REAL, registry.DATA_MODE_UNWIRED)   # No-Fake：離線示範模式整個移除
    assert [p.slug for p in IA_PAGES if p.data_mode == registry.DATA_MODE_UNWIRED] == ["ast"]       # 💼＝已掛載但資料來源尚未接線（如實空態）；🤖 已移出
    for p in IA_PAGES:
        if p.slug == "my":
            assert p.registered is False and p.unregistered_reason == registry.REASON_WIREFRAME_PENDING
        else:
            assert p.registered is True and p.unregistered_reason is None, p.slug


def _renderer_slugs_in_main() -> set:
    """AST 讀 `ui_v3/app_preview.py::main` 內 `renderers = {...}` 的字面鍵（不 import streamlit）。"""
    tree = ast.parse(lib.read(lib.ROOT / "ui_v3" / "app_preview.py"))
    main = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "main")
    for n in ast.walk(main):
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "renderers" for t in n.targets) and isinstance(n.value, ast.Dict):
            return {k.value for k in n.value.keys if isinstance(k, ast.Constant)}
    raise AssertionError("找不到 app_preview.main 的 renderers 字面表（守衛失效）")


def test_my_is_never_mounted_and_has_no_renderer():
    """明名負控「my 不得掛載」（S0 §2 第 1／6 列、§3：可見不可進＋既有「開發中」，不造空殼，registry 契約不改）。
    本測試自己轉紅，不靠 golden 間接擋下：(1) 登錄表的 my 必須未掛載且帶原因；(2) 掛載進導覽的頁集不含 my；
    (3) app_preview 的 renderers 沒有 my；(4) 負控——在記憶體內把 my 改成已掛載，已掛載頁集與 renderers 的差集恰為 {my}（入口端 Fail Loud 見下一條）。"""
    my = next(p for p in IA_PAGES if p.slug == "my")
    assert my.registered is False and my.unregistered_reason == registry.REASON_WIREFRAME_PENDING
    assert "my" not in [p.slug for p in registry.registered_pages()]
    assert "my" not in _renderer_slugs_in_main()
    # 負控：改成已掛載（在記憶體內，不改登錄表檔）→ my 進入已掛載頁集；沒有 renderer 所以入口必須 NotImplementedError
    mounted = tuple(PageSlot(p.slug, p.title, True) if p.slug == "my" else p for p in IA_PAGES)
    assert "my" in [p.slug for p in mounted if p.registered]
    assert {p.slug for p in mounted if p.registered} - _renderer_slugs_in_main() == {"my"}


def test_mounting_my_without_a_renderer_makes_the_preview_entry_fail_loud(monkeypatch):
    """上一條的入口端負控（需 streamlit：main() 先 import streamlit；缺 streamlit 的直譯器只跳過本條，CI 會跑）。"""
    pytest.importorskip("streamlit")
    from ui_v3 import app_preview
    mounted = tuple(PageSlot(p.slug, p.title, True) if p.slug == "my" else p for p in IA_PAGES)
    monkeypatch.setattr(registry, "IA_PAGES", mounted)
    with pytest.raises(NotImplementedError, match="my"):
        app_preview.main()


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
        PageSlot("mkt", "📊 市場", True),
        PageSlot("ast", "💼 持有", False, registry.REASON_WIREFRAME_PENDING),
        PageSlot("exp", "🎯 標的", True),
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


#: S0 跨 ui_v2 守衛的等效改寫（客戶 c7471691818：跨 ui_v2 守衛須有等效性；ui_v2 不改、凍結 44／57 不動）。
#: 舊斷言：ui_v3 每個頁名與 ui_v2 預覽導覽逐字相同，且相對順序一致。S0 之後 ui_v3 頁名依客戶核准改名，故改為**明列對映表**——
#: (1) ui_v2 預覽的 slug／頁名仍必須是下列「舊值」（ui_v2 有任何改動即轉紅）；(2) ui_v3 同 slug 的頁名必須是下列「新值」；(3) 兩邊 slug 集合的關係固定。
_S0_TITLE_MAP = {"mkt": ("🌍 市場與趨勢", "📊 市場"), "ast": ("💼 我的資產", "💼 持有"), "exp": ("🔍 找基金", "🎯 標的"), "set": ("⚙️ 設定", "🗂 資料與設定")}


def _ui_v2_pages():
    src = lib.read(lib.ROOT / "ui_v2" / "app_preview.py")
    pages = None
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PAGES" for t in node.targets):
            pages = [(e.elts[0].value, e.elts[1].value) for e in node.value.elts]
    assert pages, "找不到 ui_v2/app_preview.py::PAGES（守衛失效）"
    return pages


def map_guard_violations(v2_pages, ours: dict, ours_order: list) -> list:
    """真守衛函式（正向測試與負控共用）：ui_v2 預覽（舊值）↔ ui_v3（新值）的 S0 對映。回傳違規清單，空＝乾淨。"""
    out = []
    if dict(v2_pages) != {s: old for s, (old, _new) in _S0_TITLE_MAP.items()}:
        out.append("ui_v2_pages_changed")            # ui_v2 不在 S0 範圍；改動須另走原 Gate
    for slug, _title in v2_pages:
        if ours.get(slug) != _S0_TITLE_MAP.get(slug, (None, None))[1]:
            out.append(f"ui_v3_title_mismatch:{slug}")
    if [s for s, _ in v2_pages] != ["mkt", "ast", "exp", "set"]:
        out.append("ui_v2_order_changed")             # ui_v2 順序不變（舊值）
    if [s for s in ours_order if s in dict(v2_pages)] != ["mkt", "exp", "ast", "set"]:
        out.append("ui_v3_order_not_s0")              # ui_v3 新順序（標的先於持有；r05）
    return out


def test_titles_map_to_ui_v2_preview_pages_through_the_approved_s0_rename_table():
    ours = {p.slug: p.title for p in IA_PAGES}
    assert map_guard_violations(_ui_v2_pages(), ours, [p.slug for p in IA_PAGES]) == []


def test_negative_control_a_renamed_ui_v3_title_or_a_changed_ui_v2_title_turns_the_map_guard_red():
    """負控：餵給**同一個**守衛函式的壞輸入必須讓它回報。"""
    v2, ours = _ui_v2_pages(), {p.slug: p.title for p in IA_PAGES}
    order = [p.slug for p in IA_PAGES]
    assert "ui_v3_title_mismatch:exp" in map_guard_violations(v2, dict(ours, exp="🔍 找基金"), order)   # 舊頁名殘留
    assert "ui_v2_pages_changed" in map_guard_violations([(s, "🎯 標的" if s == "exp" else t) for s, t in v2], ours, order)
    assert "ui_v2_order_changed" in map_guard_violations(list(reversed(v2)), ours, order)
    assert "ui_v3_order_not_s0" in map_guard_violations(v2, ours, ["mkt", "ast", "exp", "my", "set"])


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
    html = onebrain_slot_html()
    assert 'data-state="disabled"' in html and "data-evidence" not in html
    visible = re.sub(r"<style.*?</style>", "", html, flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", visible)
    assert not re.search(r"\d", visible), visible
    assert re.search(r"\d", "風險 0 項")                                   # 負控：這個掃描抓得到被寫死的數值
