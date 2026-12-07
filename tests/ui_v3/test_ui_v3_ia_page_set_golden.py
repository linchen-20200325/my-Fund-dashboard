# -*- coding: utf-8 -*-
"""S0 備料：頁集合（IA）**黃金快照＋結構不變量**（只加守衛、不改產品碼、不降任何既有守衛；R05-SLICE-PLAN／S0 計畫 c7471583076）。

目的：S0（頁集合改制）會同時改 slug 順序、頁名、🤖 槽。這份快照把「現在的頁集合」逐欄釘住，並把**與具體頁名無關**的結構不變量先固定，
讓 S0 的 PR 只能**有意識地**改快照（diff 一眼可讀），而不是在多個守衛檔裡悄悄漂移。
1. 黃金快照 `GOLDEN_IA`：`IA_PAGES` 每頁的 (slug, title, registered, unregistered_reason, data_mode)＋`nav_items` 每項的 (icon, name, available, short_key, soon_key)。
   **S0 合併時必須同一個 PR 內改本檔的 `GOLDEN_IA`（連同 C 的契約 amendment 與 Copy 核定字串）**；本檔不預寫未核准的新字串。
2. 結構不變量（S0 前後都必須成立，與頁名無關）：恰五頁、slug／title 各自唯一；導覽順序＝IA 順序；`available`＝`registered`；
   手機短標每個 ≤3 字（五格固定橫排的容量啟發式；實測見 `test_ui_v3_top_nav_browser`）；未掛載項的旁註只能是核准的兩個鍵之一；
   🤖（`ai` slug，若存在）永遠不得 `registered ∧ real`。
3. 負控：每條不變量與快照比對，在記憶體內現編違規資料，守衛函式必須轉紅；乾淨資料必須綠。

NOT：不放行任何頁、不改契約文件、不改字樣。
"""
from __future__ import annotations

import pytest

from shared.ui_semantics import rules
from ui_v3.shell import nav, registry
from ui_v3.shell.registry import IA_PAGES, PageSlot

#: 現行（S0 前）頁集合。S0 的 PR 須在同一個提交內更新這份快照。
GOLDEN_IA = {
    "pages": (
        ("mkt", "🌍 市場與趨勢", True, None, "real"),
        ("ast", "💼 我的資產", True, None, "unwired"),
        ("exp", "🔍 找基金", True, None, "real"),
        ("ai", "🤖 AI 投資總結", True, None, "unwired"),
        ("set", "⚙️ 設定", True, None, "real"),
    ),
    "nav": (
        ("🌍", "市場與趨勢", True, "shell_nav_short_mkt", "shell_nav_soon"),
        ("💼", "我的資產", True, "shell_nav_short_ast", "shell_nav_soon"),
        ("🔍", "找基金", True, "shell_nav_short_exp", "shell_nav_soon"),
        ("🤖", "AI 投資總結", True, "shell_nav_short_ai", "shell_nav_not_open"),
        ("⚙️", "設定", True, "shell_nav_short_set", "shell_nav_soon"),
    ),
}
_SOON_KEYS = {"shell_nav_soon", "shell_nav_not_open"}
_SHORT_MAX_CHARS = 3


def _pages(pages=None):
    return tuple((p.slug, p.title, p.registered, p.unregistered_reason, p.data_mode) for p in (IA_PAGES if pages is None else pages))


def _nav(pages=None):
    return tuple((i.icon, i.name, i.available, i.short_key, i.soon_key) for i in nav.nav_items(pages))


def golden_violations(pages) -> list:
    out = []
    if _pages(pages) != GOLDEN_IA["pages"]:
        out.append("pages_differ_from_golden")
    if _nav(pages) != GOLDEN_IA["nav"]:
        out.append("nav_differs_from_golden")
    return out


def invariant_violations(pages) -> list:
    out = []
    if len(pages) != 5:
        out.append("not_exactly_five_pages")
    if len({p.slug for p in pages}) != len(pages) or len({p.title for p in pages}) != len(pages):
        out.append("slug_or_title_not_unique")
    items = nav.nav_items(pages)
    if [i.slug for i in items] != [p.slug for p in pages]:
        out.append("nav_order_differs_from_ia_order")
    if any(i.available != p.registered for i, p in zip(items, pages)):
        out.append("available_not_equal_registered")
    for i in items:
        label = rules.APPROVED_WORDING.get(i.short_key)
        text = getattr(label, "text", label)
        if not isinstance(text, str) or not text:
            out.append(f"short_label_missing:{i.slug}")
        elif len(text) > _SHORT_MAX_CHARS:
            out.append(f"short_label_too_long:{i.slug}")
        if i.soon_key not in _SOON_KEYS:
            out.append(f"soon_key_not_approved:{i.slug}")
    if any(p.slug == registry.AI_SLUG and p.registered and p.data_mode != registry.DATA_MODE_UNWIRED for p in pages):
        out.append("ai_registered_real")
    return out


# ───────────── 現況必須綠 ─────────────
def test_current_ia_equals_golden_snapshot():
    assert golden_violations(IA_PAGES) == []


def test_current_ia_satisfies_structural_invariants():
    assert invariant_violations(IA_PAGES) == []


# ───────────── 負控：現編違規，守衛函式必須轉紅 ─────────────
def _replace(pages, slug, **kw):
    out = []
    for p in pages:
        if p.slug == slug:
            fields = dict(slug=p.slug, title=p.title, registered=p.registered, unregistered_reason=p.unregistered_reason, data_mode=p.data_mode)
            fields.update(kw)
            out.append(PageSlot(**fields))
        else:
            out.append(p)
    return tuple(out)


def test_negative_control_golden_catches_rename_reorder_and_flag_changes():
    assert "pages_differ_from_golden" in golden_violations(_replace(IA_PAGES, "exp", title="🔍 標的"))
    assert "pages_differ_from_golden" in golden_violations(tuple(reversed(IA_PAGES)))
    assert "pages_differ_from_golden" in golden_violations(_replace(IA_PAGES, "set", registered=False, unregistered_reason=registry.REASON_WIREFRAME_PENDING, data_mode="real"))
    assert "pages_differ_from_golden" in golden_violations(IA_PAGES[:4])


def test_negative_control_invariants_catch_each_structural_violation():
    assert "not_exactly_five_pages" in invariant_violations(IA_PAGES + (PageSlot("zz", "🧪 第六頁", False, registry.REASON_WIREFRAME_PENDING),))
    assert "slug_or_title_not_unique" in invariant_violations(_replace(IA_PAGES, "set", title="🔍 找基金"))
    ai_real = list(IA_PAGES)
    # PageSlot 自己的建構檢查會擋 ai＋real；用 object.__setattr__ 繞過，證明**守衛本身**也抓得到
    bad = PageSlot("ai", "🤖 AI 投資總結", True, None, registry.DATA_MODE_UNWIRED)
    object.__setattr__(bad, "data_mode", registry.DATA_MODE_REAL)
    ai_real[3] = bad
    assert "ai_registered_real" in invariant_violations(tuple(ai_real))


def test_negative_control_short_label_capacity(monkeypatch):
    patched = dict(rules.APPROVED_WORDING)
    patched["shell_nav_short_exp"] = "找一檔基金"          # 以純字串補丁（守衛以 getattr(.., "text", ..) 同時接受物件與字串）
    monkeypatch.setattr(rules, "APPROVED_WORDING", patched)
    assert "short_label_too_long:exp" in invariant_violations(IA_PAGES)


def test_negative_control_missing_short_key_turns_red(monkeypatch):
    patched = dict(rules.APPROVED_WORDING)
    patched.pop("shell_nav_short_set")
    monkeypatch.setattr(rules, "APPROVED_WORDING", patched)
    assert "short_label_missing:set" in invariant_violations(IA_PAGES)


@pytest.mark.parametrize("bad_key", ["shell_nav_short_mkt", "shell_unknown", ""])
def test_negative_control_unapproved_soon_key_turns_red(monkeypatch, bad_key):
    real = nav.nav_items

    def patched(pages=None):
        return tuple(__import__("dataclasses").replace(i, soon_key=bad_key) if i.slug == "set" else i for i in real(pages))

    monkeypatch.setattr(nav, "nav_items", patched)
    assert "soon_key_not_approved:set" in invariant_violations(IA_PAGES)
