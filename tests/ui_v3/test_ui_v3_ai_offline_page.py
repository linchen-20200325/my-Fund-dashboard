# -*- coding: utf-8 -*-
"""🤖 離線示範頁（`ui_v3/pages/ai.py`）的**呈現層**測試（CURRENT_PLAN r128 增量 #7278432670：C 準備第五頁離線呈現候選）。

範圍＝純呈現：輸入是 `AiDemoView`（由「同一份已准入 `EvidenceBundle`」或空 bundle 組出）；不測 adapter、registry、app_preview。
不呼叫 Provider（只用「只會 raise 的測試替身」模擬 AI 啟用但失敗）、不取數、不讀個人資料、不碰網路。
鎖定（補 A 的 `test_ui_v3_ai_offline_demo.py` 沒有涵蓋的缺口，不重複其已有案例）：
1. **空 bundle＝資料不足**：三主題皆「證據不足」、無任何「正常／無異常」狀態、全域缺口顯示「無已知缺口」。
2. **共用缺口逐字**：`global_gaps`（含無固定主題的拒收缺口）原樣、依序、各出現一次。
3. **HTML 逃逸**：證據註記、缺口碼、卡號、反證文字、未知 AI 狀態碼中的 `<`／`&`／引號不得進成標籤。
4. **禁用字樣**：任何狀態渲染出的 HTML 不得出現行動／評等／「正常」「無異常」類字樣（「非預測」例外）。
5. **AI 啟用但失敗／停用**：證據與缺口逐位相同；替身例外訊息不上畫面。
6. **AppTest**：空 view 與含拒收 view 的總結→詳情→返回；無效的主題 session 值回到總結；示範橫幅與頁尾恆在。
原已知缺口（未知 AI 狀態碼 `failed`／`text_rejected`／`ok` 把英文原碼顯示在畫面上，SF-C-PAGE-1）已修好，三個 strict xfail 標記已移除、斷言不變。
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from _onebrain_fixtures import admit_synthetic  # noqa: E402  tests/ 共用測試夾具載入器（合成准入只在測試）
from services.onebrain import evidence_input as ei  # noqa: E402  tests/ 為 FAKE 隔離守衛的豁免區
from ui_v3.pages import ai  # noqa: E402
from ui_v3.viewmodels import ai_demo as vm  # noqa: E402
from ui_v3.viewmodels import preview_wording as W  # noqa: E402

_SENTINEL = "should_never_show"
_HOSTILE = '<img src=x onerror=alert(1)>&"\''
# 「不構成…行動建議」（OneBrain 固定結論句）與「非預測」是否定句，不算違規；其餘行動／評等／正常類字樣一律不得出現
_FORBIDDEN = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")


def _allowed():
    return {a: ei.RightGrant(state="ALLOWED", basis_ref="SYNTH-TEST", scope=("R2", "R3", "R4"), synthetic=True) for a in ("R2", "R3", "R4")}


def _card(card_id, lens, notes=(), gaps=(), contra="not_found_in_window", rights=None):
    return ei.AdmittedCard(
        card_id=card_id, lens=lens, support_refs=tuple({"metric": f"m_{i}", "note": n, "source": "test_src", "as_of": "2026-12-01"} for i, n in enumerate(notes)),
        contradiction_search=contra, data_gaps=tuple(gaps), credibility_boundary={"window_hours": 24, "n_sources": 1},
        rights=_allowed() if rights is None else rights, card_status="partial" if notes else "insufficient")


class _FailingStub:
    """測試替身：只會失敗，不產生文字（不是 Provider）。"""

    def invoke(self, request):  # noqa: ARG002
        raise RuntimeError("stub failure SECRET_TRACE")


def view_from_bundle(bundle, *, state="0", provider=None, enabled=False) -> vm.AiDemoView:
    """測試內的轉換（鏡射 adapter 的組裝步驟；本檔不依賴 adapter，專測頁的呈現）。"""
    briefs = {lens: ei.brief_for_lens(bundle, lens, provider, enabled=enabled) for lens in vm.LENSES}
    topics = tuple(vm.TopicView(
        lens=lens, conclusion=b.conclusion, evidence_notes=tuple(str(r.get("note", "")) for r in b.evidence),
        contradiction_text="；".join(b.contradiction_summary), data_gaps=tuple(b.data_gaps),
        n_cards=b.credibility_boundary["n_cards"], n_sources=b.credibility_boundary["n_sources"],
        window_hours=b.credibility_boundary["window_hours"], ai_status=b.ai_status) for lens, b in briefs.items())
    return vm.AiDemoView(state=state, fingerprint="test-fp", topics=topics,
                         refused=tuple(vm.RefusedCard(r.card_id, tuple(r.reason_codes)) for r in bundle.refused),
                         global_gaps=tuple(bundle.data_gaps))


def all_html(view) -> str:
    out = ai.unwired_note_html() + ai.unwired_footer_html() + ai.refused_html(view) + ai.global_gaps_html(view)
    for t in view.topics:
        out += ai.summary_card_html(t) + ai.detail_html(view, t)
    return out


def rich_bundle():
    refused = ei.AdmittedCard(card_id="REJ-1", lens=(ei.LENS_RISK,), support_refs=({"metric": _SENTINEL, "note": "x"},),
                              rights={**_allowed(), "R4": ei.RightGrant(state="UNKNOWN")}, card_status="partial")
    return admit_synthetic([_card("A-1", (ei.LENS_RISK, ei.LENS_TREND), notes=("近 7 日區間",), gaps=("window_short",)),
                     _card("A-2", (ei.LENS_CASHFLOW,)), refused])


# ───────── 1｜空 bundle＝資料不足 ─────────
def test_empty_bundle_is_insufficient_everywhere_and_never_normal():
    b = admit_synthetic([])
    assert b.approved == () and b.refused == () and b.data_gaps == ()
    view = view_from_bundle(b)
    assert [t.lens for t in view.topics] == list(vm.LENSES)
    for t in view.topics:
        assert t.has_evidence is False and t.conclusion == ei.CONCLUSION_INSUFFICIENT
        assert t.n_cards == 0 and t.n_sources == 0 and t.window_hours is None and t.data_gaps == ()
        assert 'data-concl="insufficient"' in ai.chip_html(t) and 'data-concl="partial"' not in ai.chip_html(t)
        assert ai._sym("undetermined") in ai.chip_html(t)                      # ⬜ 取規則表符號
        assert "—" in ai.detail_html(view, t)                                   # 視窗缺值顯示「—」，不是 0
    assert ai.refused_html(view) == ""
    assert "（無已知缺口）" in W.text("ai_no_gaps") or W.text("ai_no_gaps") in ai.global_gaps_html(view)
    assert not _FORBIDDEN.search(all_html(view))


def test_empty_bundle_missing_values_are_not_rendered_as_zero_evidence():
    view = view_from_bundle(admit_synthetic([]))
    html = all_html(view)
    assert ai._sym("undetermined") in html
    assert "window=0" not in html and "視窗 0" not in html                      # 缺視窗不得寫成 0


# ───────── 2｜共用缺口逐字、依序、各一次 ─────────
def test_global_gaps_are_shown_verbatim_in_order_and_once():
    lensless = ei.RefusedEvidence(card_id="NOLENS", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(),
                                  data_gaps=("input_inconsistent",), lens=())
    approved = rich_bundle()
    b = ei.EvidenceBundle(approved=approved.approved, refused=approved.refused + (lensless,))
    view = view_from_bundle(b)
    assert view.global_gaps == b.data_gaps and "NOLENS:input_inconsistent" in view.global_gaps
    html = ai.global_gaps_html(view)
    positions = [html.index(f"<code>{g}</code>") for g in view.global_gaps]
    assert positions == sorted(positions)                                       # 依序
    assert all(html.count(f"<code>{g}</code>") == 1 for g in view.global_gaps)  # 各一次
    for t in view.topics:                                                       # 無固定主題的缺口只在全域，不在任何主題詳情
        assert "NOLENS" not in ai.detail_html(view, t)


# ───────── 3｜HTML 逃逸 ─────────
def test_hostile_strings_never_become_markup():
    refused = ei.AdmittedCard(card_id=f"REJ{_HOSTILE}", lens=(ei.LENS_RISK,), support_refs=({"metric": "m", "note": "x"},),
                              rights={**_allowed(), "R3": ei.RightGrant(state="DENY")}, card_status="partial")
    b = admit_synthetic([_card(f"OK{_HOSTILE}", (ei.LENS_RISK,), notes=(f"note {_HOSTILE}",), gaps=(f"gap{_HOSTILE}",)), refused])
    view = view_from_bundle(b)
    html = all_html(view)
    assert "<img" not in html and "onerror=alert(1)>" not in html
    assert "&lt;img" in html                                                    # 逃逸後仍看得到內容
    topic = vm.TopicView(lens="risk_defense", conclusion="c", evidence_notes=(_HOSTILE,), contradiction_text=_HOSTILE,
                         data_gaps=(_HOSTILE,), n_cards=1, n_sources=1, window_hours=1, ai_status=_HOSTILE)
    detail = ai.detail_html(view, topic)
    assert "<img" not in detail and "&lt;img" in detail


# ───────── 4｜禁用字樣（含各示範狀態） ─────────
@pytest.mark.parametrize("enabled", [False, True])
def test_no_action_rating_or_normal_wording_in_any_rendering(enabled):
    view = view_from_bundle(rich_bundle(), provider=_FailingStub() if enabled else None, enabled=enabled)
    html = all_html(view)
    assert not _FORBIDDEN.search(html), _FORBIDDEN.search(html)
    assert "非預測" in html                                                     # 可信邊界恆標非預測


# ───────── 5｜AI 啟用但失敗／停用：證據不變、不洩例外訊息 ─────────
def test_ai_failure_and_ai_off_render_identical_evidence_and_never_leak_the_exception():
    b = rich_bundle()
    off = view_from_bundle(b)
    failed = view_from_bundle(b, provider=_FailingStub(), enabled=True)
    for lens in vm.LENSES:
        a, f = off.topic(lens), failed.topic(lens)
        assert (a.evidence_notes, a.data_gaps, a.contradiction_text, a.conclusion) == (f.evidence_notes, f.data_gaps, f.contradiction_text, f.conclusion)
    assert off.global_gaps == failed.global_gaps and off.refused == failed.refused
    text = all_html(failed)
    assert "SECRET_TRACE" not in text and "stub failure" not in text and _SENTINEL not in text
    assert failed.topic("risk_defense").ai_status == "error" and off.topic("risk_defense").ai_status == "disabled"
    assert W.text("ai_status_error") in ai.detail_html(failed, failed.topic("risk_defense"))
    assert W.text("ai_status_disabled") in ai.detail_html(off, off.topic("risk_defense"))


def test_rendering_is_deterministic_for_the_same_bundle():
    b = rich_bundle()
    assert all_html(view_from_bundle(b)) == all_html(view_from_bundle(b))


# ───────── SF-C-PAGE-1：真實 brief 狀態碼（failed／text_rejected／ok）與未知碼不得把英文原碼顯示給使用者（原 strict xfail，已修好、標記移除） ─────────
@pytest.mark.parametrize("code", ["failed", "text_rejected", "ok"])
def test_known_gap_unmapped_ai_status_codes_must_not_be_shown_raw(code):
    topic = vm.TopicView(lens="risk_defense", conclusion=ei.CONCLUSION_PARTIAL, evidence_notes=("n",), contradiction_text="",
                         data_gaps=(), n_cards=1, n_sources=1, window_hours=1, ai_status=code)
    view = view_from_bundle(rich_bundle())
    html = ai.detail_html(view, topic)
    assert f">{code}<" not in html


# ───────── 6｜AppTest ─────────
def _script(body: str) -> str:
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\n{body}"


def _apptest(view_expr: str):
    from streamlit.testing.v1 import AppTest
    body = ("import test_ui_v3_ai_offline_page as T\nfrom ui_v3.pages import ai\n"
            f"view = {view_expr}\nai.render_body(view)\n")
    script = _script(f"sys.path.insert(0, {str(pathlib.Path(__file__).parent)!r})\n" + body)
    return AppTest.from_string(script, default_timeout=60).run()


@pytest.mark.parametrize("view_expr", ["T.view_from_bundle(T.admit_synthetic([]))", "T.view_from_bundle(T.rich_bundle())"])
def test_apptest_summary_detail_back_for_empty_and_rich_views(view_expr):
    at = _apptest(view_expr)
    assert not at.exception
    assert [b.label for b in at.button] == [W.text("ai_open_topic", topic=W.text(ai.TOPIC_KEYS[l])) for l in vm.LENSES]
    html = "".join(m.value for m in at.markdown)
    assert 'data-view="summary"' in html and 'data-block="global-gaps"' in html and 'data-shell="footer"' in html
    assert not _FORBIDDEN.search(html)
    for i, lens in enumerate(vm.LENSES):
        at.button[i].click().run()
        assert not at.exception and at.session_state[ai.KEY_TOPIC] == lens
        assert [b.label for b in at.button] == [W.text("ai_back")]
        detail = "".join(m.value for m in at.markdown)
        assert f'data-topic="{lens}"' in detail and 'data-view="detail"' in detail and detail.count("<details") == 4
        assert "—" in detail or "視窗" in detail
        at.button[0].click().run()
        assert at.session_state[ai.KEY_TOPIC] is None and len(at.button) == 3


def test_apptest_invalid_topic_session_value_falls_back_to_summary():
    from streamlit.testing.v1 import AppTest
    body = ("import test_ui_v3_ai_offline_page as T\nfrom ui_v3.pages import ai\nimport streamlit as st\n"
            "st.session_state[ai.KEY_TOPIC] = 'not_a_lens'\nai.render_body(T.view_from_bundle(T.rich_bundle()))\n")
    at = AppTest.from_string(_script(f"sys.path.insert(0, {str(pathlib.Path(__file__).parent)!r})\n" + body), default_timeout=60).run()
    assert not at.exception and at.session_state[ai.KEY_TOPIC] is None and len(at.button) == 3


def test_apptest_header_is_the_unwired_header_with_no_demo_banner_no_state_radio_and_fixed_title():
    from streamlit.testing.v1 import AppTest
    body = "from ui_v3.pages import ai\nai.render_header_unwired()\n"
    at = AppTest.from_string(_script(body), default_timeout=60).run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🤖 AI 投資總結"]
    html = "".join(m.value for m in at.markdown)
    assert 'data-shell="unwired-note"' in html
    assert 'data-shell="demo-banner"' not in html and 'data-shell="demo-note"' not in html   # No-Fake：沒有示範橫幅
    assert len(at.radio) == 0                                                  # 沒有示範狀態單選
    assert not hasattr(ai, "render_header") and not hasattr(ai, "banner_html") and not hasattr(ai, "footer_html") and not hasattr(ai, "KEY_STATE")
