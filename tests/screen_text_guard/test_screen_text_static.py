# -*- coding: utf-8 -*-
"""畫面層內部備註外露守衛｜靜態（fast lane）部分。**不需要 streamlit**；缺 streamlit 時畫面渲染那一半（`test_screen_text_rendered.py`）會誠實 skip，
本檔照跑，所以 skip 不會讓守衛整個消失。#1296 `NOTE-LEAK-GUARD`（承 `NOTE-LEAK-1364` #7426933290）。

涵蓋範圍（誠實寫明）：
- ✅ `ui_v3/viewmodels/*` 內所有字樣表（PendingWording 型、`*WORDING*` 字串表、`UNLOADED_TEXT`）與 `shared/ui_semantics/rules` 規則表的**文字**（執行期內省）。
- ✅ `ui_v3/pages/*.py` 的非 docstring 字串常數（頁面層不該自己寫文案）。
- ✅ `source`／`note` 欄不得進 `pending_span`／`pending` 等輸出（fast lane 直接呼叫輸出函式）。
- ❌ **未涵蓋**：`ui_v2/**` 的字串（ui_v2 沒有集中字樣表，文案散在 logic／live 內，靜態無法判斷哪些會上畫面）→ 只由渲染那一半涵蓋。
- ❌ 動態組出的句子（f-string 拼接後的結果）只在渲染那一半看得到。
"""

import pathlib
import re
import string
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _p in (str(_HERE), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import screen_text_checks as C  # noqa: E402
import screen_text_terms as T  # noqa: E402


# ═════════ 1. 詞表與白名單本身 ═════════

def test_禁詞表自檢_正控全中_負控全不中_必備詞齊全():
    C.check_controls()


def test_負控_刪掉一個禁詞_自檢必紅():
    shrunk = tuple(t for t in T.FORBIDDEN if t[0] != "hold_word")
    with pytest.raises(AssertionError, match="hold_word"):
        C.check_controls(shrunk)


def test_負控_詞表寫太寬或寫壞_自檢必紅():
    broken = tuple((n, (r"NEVERMATCH" if n == "dec_code" else p), pos, neg) for n, p, pos, neg in T.FORBIDDEN)
    with pytest.raises(AssertionError, match="dec_code"):
        C.check_controls(broken)
    too_wide = tuple((n, (r".*" if n == "bl_code" else p), pos, neg) for n, p, pos, neg in T.FORBIDDEN)
    with pytest.raises(AssertionError, match="bl_code"):
        C.check_controls(too_wide)


@pytest.mark.parametrize("sample", ["建議 HOLD", "依 DEC-1 辦理", "見 #1234", "BL-0345 已完成", "POC 版", "Phase 7 前", "待客戶定字", "暫行字樣", "docs/v2/82"])
def test_檢查器抓得到新加的內部字樣(sample):
    assert C.find_leaks(f"一句新的畫面文字：{sample}。") != []


def test_白名單是整句逐字_不是詞級():
    maintained = next(e for e in T.MAINTAINED if e.id == "U1")
    assert C.find_leaks(maintained.sentence) == []
    assert C.find_leaks(maintained.source_text) != [], "原始碼寫法（含 EXP-4 等內部代號）不是畫面上的那句，不得被白名單放行"
    # 同一個詞（SSOT）出現在白名單句以外 → 仍然抓得到
    assert C.find_leaks(maintained.sentence + " 另一句也寫了 SSOT。") == ["ssot_word"]
    n4 = next(e for e in T.MAINTAINED if e.id == "N4")   # NOTE-LEAK-1364：N4 改字後列維持類（句內仍含 PREVIEW）
    assert C.find_leaks(n4.sentence) == []
    assert C.find_leaks(n4.sentence + " 新句子：資料來源尚未接線。") == ["not_wired_phrase"]


def test_待裁決用語不得擴散到白名單以外的句子():
    for sample in ("新增一句：尚未接線", "PREVIEW 模式", "沒有已核准的來源"):
        assert C.find_leaks(sample) != [], sample


def test_白名單條目都有唯一id與非空句子():
    ids = [e.id for e in T.MAINTAINED + T.PENDING_RULING]
    assert len(ids) == len(set(ids)) and all(e.sentence.strip() for e in T.MAINTAINED + T.PENDING_RULING)
    assert all(e.id in {x.id for x in T.PENDING_RULING} for e in T.PENDING_RULING if e.id in T.SHORT_EXACT_ONLY)


# ═════════ 2. 字樣表（執行期內省）＋白名單不是空轉／沒過期 ═════════

_ROWS = C.collect_wording()
_ENTRIES = _ROWS and C.dedupe_texts(_ROWS)


def test_內省真的收到字樣表_不是空掃():
    tables = {t for t, *_ in _ROWS}
    for must in ("preview_wording.PREVIEW_PENDING_WORDING", "assets_preview_wording.ASSETS_PREVIEW_WORDING",
                 "exp_lookup_wording.FUND_LOOKUP_PENDING", "ai_demo.UNWIRED_WORDING", "assets_page.ASSETS_PENDING_WORDING",
                 "nas_diag_wording.NAS_DIAG_WORDING", "rules.APPROVED_WORDING", "unloaded.UNLOADED_TEXT"):
        assert must in tables, (must, sorted(tables))
    assert len(_ROWS) > 300


def test_字樣表沒有新的內部字樣外露():
    leaks = [(t, k, x[:60], C.find_table_leaks(t, k, x)) for t, k, x in _ENTRIES if C.find_table_leaks(t, k, x)]
    assert leaks == [], leaks


def test_負控_在字樣表塞一句HOLD或DEC_必紅():
    for sample in ("建議 HOLD", "依 DEC-1", "見 #1234"):
        assert C.find_table_leaks("preview_wording.PREVIEW_PENDING_WORDING", "x_new", sample) != []


def test_白名單綁位置_登記位置放行_同句出現在別的位置照樣判外露():
    """SF-2：放行＝整句相同**且**(表, 鍵) 是登記位置。"""
    n11 = next(e for e in T.PENDING_RULING if e.id == "N11")
    (table, key), = n11.locs
    assert C.find_table_leaks(table, key, n11.static_text) == []                                # 登記位置：放行
    assert C.find_table_leaks("preview_wording.PREVIEW_PENDING_WORDING", "dup_key", n11.static_text) != []   # 另一張表新增同句：外露
    assert C.find_table_leaks(table, "another_key", n11.static_text) != []                      # 同一張表、別的鍵：外露
    assert C.find_table_leaks(table, key, n11.static_text + "。") != []                         # 同位置但改了字：外露


def test_白名單每一列都登記了位置():
    assert [e.id for e in T.MAINTAINED + T.PENDING_RULING if not e.locs] == []
    assert set(T.LOCS) == {e.id for e in T.MAINTAINED + T.PENDING_RULING}, "LOCS 與白名單列不一一對應"


def test_白名單每一個登記位置都對得回現在的字樣_沒有過期():
    stale = C.stale_locations(_ROWS)
    assert stale == [], f"白名單過期（位置已不存在或字已改；裁決後請把該列移除）：{stale}"


def test_負控_原列改字但另一列殘留同句_過期檢查必紅():
    """假保活：原位置改字，同一句卻還留在另一張表——舊做法（看全表）會綠，現在逐位置檢查必紅。"""
    n11 = next(e for e in T.PENDING_RULING if e.id == "N11")
    (table, key), = n11.locs
    rows = [r for r in _ROWS if (r[0], r[1]) != (table, key)]
    rows.append((table, key, "已改成新的說法", None, None))                                   # 原位置：已裁決改字
    rows.append(("preview_wording.PREVIEW_PENDING_WORDING", "dup_key", n11.static_text, None, None))   # 同句殘留在別處
    assert any(e_id == "N11" for e_id, _ in C.stale_locations(rows)), "過期檢查被殘留的同句騙過（假保活）"
    # 位置整個被刪也算過期
    rows2 = [r for r in _ROWS if (r[0], r[1]) != (table, key)]
    assert any(e_id == "N11" for e_id, _ in C.stale_locations(rows2))


def test_ui_v2白名單綁函式_函式內找不到原句就過期():
    u1 = next(e for e in T.MAINTAINED if e.id == "U1")
    assert C.stale_locations(_ROWS, entries=(u1,)) == []
    assert C.stale_locations(_ROWS, entries=(u1,), ui_v2_consts=lambda path, func: ["別的句子"]) != []


def test_私有清單沒有公開表漏掉的孤兒():
    """靜態掃描只看公開表；`_LIST` 之類私有清單的每一列都必須已在公開表裡，否則那一列掃不到。"""
    assert C.private_orphans() == []


# ═════════ 3. source／note 欄不得上畫面 ═════════

def _fill(template: str) -> dict:
    return {f: "X" for _lit, f, _spec, _conv in string.Formatter().parse(template) if f}


def _outputs():
    """每個「畫面用輸出函式」× 每個鍵的輸出（fast lane 可直接呼叫的那幾個）。"""
    from ui_v3.viewmodels import exp_lookup_wording as EL
    from ui_v3.viewmodels import preview_wording as PW

    outs = []
    for key, w in PW.PREVIEW_PENDING_WORDING.items():
        outs.append(("preview_wording.pending_span", key, w.source, PW.pending_span(key, **_fill(w.text))))
        outs.append(("preview_wording.span", key, w.source, PW.span(key, **_fill(w.text))))
    for key, w in EL.FUND_LOOKUP_PENDING.items():
        outs.append(("exp_lookup_wording.pending", key, w.source, EL.pending(key, **_fill(w.text))))
    return outs


def test_輸出函式的HTML不含source欄():
    outs = _outputs()
    assert len(outs) > 100
    leaked = [(fn, key) for fn, key, src, html in outs if src and len(src) >= 8 and src in html]
    assert leaked == [], leaked


def test_負控_把source串進pending_span輸出_必紅(monkeypatch):
    from ui_v3.viewmodels import preview_wording as PW

    real = PW.pending_span
    monkeypatch.setattr(PW, "pending_span", lambda key, **f: real(key, **f) + PW.PREVIEW_PENDING_WORDING[key].source)
    outs = _outputs()
    leaked = [(fn, key) for fn, key, src, html in outs if src and len(src) >= 8 and src in html]
    assert leaked, "守衛抓不到 source 串進輸出：它是空的"


def test_規則表source與note不在任何字樣表文字裡():
    srcs = C.source_strings(_ROWS)
    assert len(srcs) > 20
    hit = [(t, k) for t, k, x in _ENTRIES for s in srcs if s in x]
    assert hit == [], hit


# ═════════ 4. 頁面層不得自己寫內部字樣 ═════════

def test_頁面層字串常數沒有內部字樣():
    consts = C.page_string_constants()
    assert len(consts) > 50, "掃描範圍過小：頁面層沒掃到東西"
    leaks = [(f, s[:50], C.find_leaks(s)) for f, s in consts if C.find_leaks(s)]
    assert leaks == [], leaks


def test_負控_頁面層塞一句HOLD_必紅():
    assert C.find_leaks("持有 HOLD 建議") == ["hold_word"]


def test_禁詞表只有一份_其他檔不得另存():
    """單一常數：本資料夾內只有 `screen_text_terms.py` 定義禁詞 regex（例如 `DEC-\\d`）。"""
    needle = "DEC-" + r"\d"
    owners = [p.name for p in _HERE.glob("*.py") if needle in p.read_text(encoding="utf-8") and p.name != "screen_text_terms.py"]
    # 本檔與 checks 只在字串樣本／註解提到 DEC-，不含 regex 形式
    assert owners == [], owners


def test_必備禁詞清單是寫死的字面集合_不隨詞表縮減():
    """`REQUIRED_FORBIDDEN_NAMES` 若由 `FORBIDDEN` 推導，刪詞時必備清單一起縮，`check_controls` 永遠不紅。"""
    import inspect

    src = inspect.getsource(T)
    assert "frozenset(name for name" not in src
    assert T.REQUIRED_FORBIDDEN_NAMES == {n for n, *_ in T.FORBIDDEN}
