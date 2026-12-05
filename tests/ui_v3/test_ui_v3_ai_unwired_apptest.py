# -*- coding: utf-8 -*-
"""🤖 AI 投資總結頁「非 FAKE 安全分支」（資料來源尚未接線；總管 #7306591948 F4）的守衛。

固定的事實（皆有負控）：
1. `real_ai_view` 由唯一 session bundle 的 **real** 模式組裝：現況沒有任何合法證據 producer＝空包 → 三主題皆「證據不足」、沒有獲准證據／拒收／缺口、沒有指紋；
   狀態恆為 `STATE_UNWIRED`（不是示範狀態）；real 包若不是空的 → ValueError（Fail Loud，不在這裡放寬）。
2. **同 session 示範污染**：session 內已有示範 bundle（`FAKE-C1`…）→ unwired 頁**不得出現任何合成卡／示範字樣**；偽造的 real 記錄（內含示範包）被丟棄重建。
3. 畫面只說「資料來源尚未接線、三個主題尚未評估」：沒有示範橫幅／示範狀態單選／示範頁尾／指紋、沒有燈號、沒有「無異常／正常／低風險」類結論，也不把證據數當分數。
4. 唯一合法模式是 `unwired`（`offline_demo`／示範橫幅／示範狀態單選／頁尾／指紋已於 No-Fake A4 移除；明給 `offline_demo`＝未知模式 Fail Loud）；測試後常數必須還原（monkeypatch）。
5. 分支原始碼：不取數、不讀 `secrets`／`environ`、不 import 示範 adapter 以外的資料棧、不呼叫 Provider；`services.onebrain` 不在 ui 頁層。
⚠️ AppTest 不載入瀏覽器 CSS；390／1280 版面見瀏覽器實測（NOT 本檔）。這不是 Cloud／真機驗證（NOT VERIFIED）。
**本檔只證明「安全空態」**：不是完整 F4——真確定性摘要需要證據契約帶 來源／觀測日／取得日（見 #1296 具名差額），現有 `AdmittedCard` 沒有這些欄位。
"""
from __future__ import annotations

import ast
import pathlib
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from test_ui_v3_settings_health_page import Env, md  # noqa: E402
from test_ui_v3_no_engineering_leak_guard import _Visible  # noqa: E402

from ui_v3 import app_preview  # noqa: E402
from ui_v3.adapters import onebrain_bundle as ob  # noqa: E402
from ui_v3.pages import ai  # noqa: E402
from ui_v3.viewmodels import ai_demo as vm  # noqa: E402
from ui_v3.viewmodels import preview_wording as W  # noqa: E402
from _onebrain_fixtures import admit_synthetic  # noqa: E402  tests/ 共用測試夾具載入器（合成准入只在測試）
from ui_v3_fixtures import onebrain_demo  # noqa: E402  測試夾具（tests/fixtures；產品樹已無任何合成卡）

_FORBIDDEN = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")
_DEMO_MARKS = ("FAKE", "should_never_show", "合成", "示範")   # 任何一個出現在 unwired 頁＝示範內容滲入
_NAV_DEMO_LABEL = "示範頁"   # 導覽列的靜態旗標（`registry.IA_PAGES`，F4 不得改）；隨 cutover 同批處理（SF-O-8 同型），見 #1296 具名殘留。本檔只允許這一個詞


def _vis(html: str) -> str:
    p = _Visible()
    p.feed(html)
    return " ".join(p.parts)


def _script(mode: str) -> str:
    """AppTest 的 `from_file` 會把 app_preview.py 當全新腳本執行（模組常數改不到）；改用「import 模組、設常數、跑 main()」的腳本。"""
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview.AI_SOURCE_MODE = {mode!r}\napp_preview.main()\n"


def _demo_record():
    """舊示範記錄（mode="demo"）：產品 root 已不再產生它；測試用它當「session 污染」負控——real_ai_view／頁必須丟棄它，絕不顯示。"""
    bundle = onebrain_demo.demo_bundle("0")
    return ob.SessionBundle(mode="demo", state_id="0", version=onebrain_demo.DEMO_INPUT_VERSION, bundle=bundle, content_key=ob.evidence_key(bundle))


def _seeded(env, mode):
    at = env.session(_script(mode))
    at.session_state["ob_bundle"] = _demo_record()   # session 內已有示範形狀的記錄（含 FAKE-C1／FAKE-C2；只有測試夾具造得出來）
    return at


# ───────── 1. view：real 空包 ─────────

def test_real_ai_view_is_the_empty_real_bundle_with_unwired_state():
    s: dict = {}
    view = ob.real_ai_view(s)
    assert view.state == vm.STATE_UNWIRED == "unwired" and vm.STATE_UNWIRED not in vm.STATE_IDS and vm.STATE_UNWIRED in vm.VIEW_STATES
    assert view.refused == () and view.global_gaps == () and view.fingerprint == vm.EMPTY_FINGERPRINT
    assert tuple(t.lens for t in view.topics) == vm.LENSES
    for t in view.topics:
        assert not t.has_evidence and t.evidence_notes == () and t.data_gaps == () and t.n_cards == 0 and t.n_sources == 0 and t.window_hours is None
        assert t.conclusion == "證據不足：本主題沒有任何獲准的支持證據。" and t.ai_status == "disabled"   # 確定性結論；AI 未啟用
    record = s[ob.SESSION_KEY]
    assert record.mode == ob.MODE_REAL and record.version == ob.REAL_VERSION and tuple(record.bundle.approved) == () and tuple(record.bundle.refused) == ()


def test_demo_states_and_the_unwired_state_are_disjoint_and_the_product_root_has_no_demo_entry():
    assert vm.STATE_IDS == ("0", "1", "2", "3")
    with pytest.raises(ValueError):
        vm.AiDemoView(state="bogus", fingerprint="—", topics=ob.real_ai_view({}).topics, refused=(), global_gaps=())
    assert not hasattr(ob, "ai_view")                                         # 示範入口已移除（No-Fake A4）；夾具的示範狀態只在 tests/fixtures
    with pytest.raises(ValueError):
        ob.view_from_bundle(ob.session_bundle({}, "real").bundle, "9")


def test_real_view_never_carries_demo_cards_even_when_the_session_already_holds_a_demo_shaped_record():
    s: dict = {"ob_bundle": _demo_record()}
    assert any(t.has_evidence for t in onebrain_demo.view_from_bundle(s["ob_bundle"].bundle, "0").topics)   # 前提：示範包確實有證據
    view = ob.real_ai_view(s)
    assert all(not t.has_evidence for t in view.topics) and view.refused == () and view.global_gaps == ()
    assert s[ob.SESSION_KEY].mode == ob.MODE_REAL                              # 示範形狀記錄被丟棄、重建為 real 空包
    assert tuple(s[ob.SESSION_KEY].bundle.approved) == ()


def test_forged_real_record_carrying_a_demo_bundle_is_dropped_not_shown():
    s: dict = {}
    demo_record = _demo_record()
    s[ob.SESSION_KEY] = ob.SessionBundle(mode=ob.MODE_REAL, state_id=None, version=ob.REAL_VERSION, bundle=demo_record.bundle,
                                         content_key=demo_record.content_key)   # 偽造：把示範包塞進 real 記錄
    view = ob.real_ai_view(s)
    assert all(not t.has_evidence for t in view.topics)
    assert tuple(s[ob.SESSION_KEY].bundle.approved) == ()


def test_a_non_empty_real_bundle_fails_loud_instead_of_being_displayed(monkeypatch):
    demo = onebrain_demo.demo_bundle("0")
    monkeypatch.setattr(ob, "_build", lambda key: demo)                        # 假裝 real 的 producer 回了示範包
    with pytest.raises(ValueError):
        ob.real_ai_view({})


def test_real_ai_view_source_has_no_card_construction_or_admit_or_test_mode():
    src = (_ROOT / "ui_v3/adapters/onebrain_bundle.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "real_ai_view")
    calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert not ({"admit", "AdmittedCard", "RightGrant", "demo_bundle", "build_view"} & calls), calls
    assert "test_mode" not in ast.unparse(fn)                                  # test_mode 不得出現在 real 路徑（合成卡只在 tests/fixtures）
    assert not [k for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Call) for k in n.keywords if k.arg == "test_mode"]   # 整檔沒有任何 test_mode 關鍵字（`admit([])`）


# ───────── 2. 呈現（純函式） ─────────

def test_unwired_note_and_footer_are_pending_wording_without_demo_or_approval_claims():
    for html in (ai.unwired_note_html(), ai.unwired_footer_html()):
        assert 'data-pending-wording="unwired_' in html
        text = _vis(html)
        assert not any(m in text for m in ("FAKE", "合成", "示範")) and not _FORBIDDEN.search(text), text
    assert "尚未載入合法真資料" in _vis(ai.unwired_note_html()) and "這不代表沒有風險" in _vis(ai.unwired_note_html())   # NOTE-LEAK-1364 N5：句首詞改為 G5 核准句子串
    assert not any(k in W.PREVIEW_PENDING_WORDING or W.is_approved(k) for k in vm.UNWIRED_WORDING)   # 不與既有字樣表重鍵、不冒充已核准


def test_unwired_cards_use_the_existing_insufficient_chip_and_make_no_normal_claim():
    view = ob.real_ai_view({})
    html = "".join(ai.summary_card_html(t) for t in view.topics) + ai.global_gaps_html(view) + ai.refused_html(view)
    html += "".join(ai.detail_html(view, t) for t in view.topics)
    text = _vis(html)
    assert html.count('data-concl="insufficient"') == 6 and 'data-concl="partial"' not in html
    assert not _FORBIDDEN.search(text), _FORBIDDEN.search(text)
    assert not any(m in text for m in _DEMO_MARKS), text
    assert 'data-state="unwired"' in html
    assert "無已知缺口" not in text and text.count("這是缺口，不是「沒有缺口」") == 4      # 全站＋三主題：沒有來源本身就是缺口，不得說「無已知缺口」


# ───────── 3. AppTest：真流程 ─────────

def _visit_ai(env, at):
    return env.visit(at, "ai")


def test_apptest_unwired_mode_has_no_demo_content_even_with_a_seeded_demo_session(monkeypatch):
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AI_SOURCE_MODE", app_preview.AI_SOURCE_MODE)   # 先登記還原（模組常數不得洩漏到後續測試）
    at = _visit_ai(env, _seeded(env, "unwired"))
    assert not at.exception, at.exception
    text = md(at)
    visible = _vis(text)
    assert visible.count(_NAV_DEMO_LABEL) == 0                                          # No-Fake：導覽不再有「示範頁」標示（registry 旗標已清除；總管 #7369931414）
    visible = visible.replace(_NAV_DEMO_LABEL, "")
    assert env.calls == 0                                                              # 沒取市場資料
    assert 'data-shell="unwired-note"' in text and 'data-unwired="1"' in text and 'data-shell="footer"' in text
    assert not any(k in W.PREVIEW_PENDING_WORDING for k in ("ai_demo_banner", "ai_demo_footer", "ai_demo_limit_note", "ai_summary_line")) and not any(k.startswith("ai_state_") for k in W.PREVIEW_PENDING_WORDING)   # 示範字樣鍵已移除
    assert not any(m in visible for m in _DEMO_MARKS), visible
    assert "獲准證據指紋" not in visible and len(at.radio) == 0                         # 沒有示範狀態單選、沒有指紋
    assert not _FORBIDDEN.search(visible), _FORBIDDEN.search(visible)
    assert "無已知缺口" not in visible
    assert text.count('data-concl="insufficient"') == 3 and 'data-concl="partial"' not in text
    assert at.session_state["ob_bundle"].mode == "real" and tuple(at.session_state["ob_bundle"].bundle.approved) == ()


def test_apptest_unwired_open_topic_and_back_flow_shows_zero_facts_not_scores(monkeypatch):
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AI_SOURCE_MODE", app_preview.AI_SOURCE_MODE)
    at = _visit_ai(env, _seeded(env, "unwired"))
    at.button(key="ai_open_risk_defense").click().run()
    assert not at.exception, at.exception
    detail = md(at)
    assert 'data-view="detail"' in detail and 'data-state="unwired"' in detail and 'data-unwired="1"' not in detail
    visible = _vis(detail).replace(_NAV_DEMO_LABEL, "")
    assert "卡片 0｜來源 0｜視窗 —｜非預測" in visible                                      # 計數只作事實陳述（來源／視窗缺值＝—，不是 0）
    assert not any(m in visible for m in _DEMO_MARKS) and not _FORBIDDEN.search(visible)
    at.button(key="ai_back").click().run()
    assert not at.exception and 'data-unwired="1"' in md(at)


def test_default_modes_of_all_three_pages_are_unwired_no_fake():
    assert (app_preview.AI_SOURCE_MODE, app_preview.AST_SOURCE_MODE, app_preview.EXP_SOURCE_MODE) == ("unwired", "unwired", "unwired")   # 總管 #7369931414 批准；限 preview


def test_the_offline_demo_mode_is_removed_and_an_explicit_offline_demo_request_fails_loud(monkeypatch):
    assert not hasattr(app_preview, "AI_SOURCE_MODE_OFFLINE_DEMO") and not hasattr(app_preview, "AST_SOURCE_MODE_OFFLINE_DEMO")
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AI_SOURCE_MODE", app_preview.AI_SOURCE_MODE)
    at = _visit_ai(env, env.session(_script("offline_demo")))
    assert at.exception and "AI_SOURCE_MODE" in str(at.exception[0].message)
    text = md(at)
    assert 'data-shell="demo-banner"' not in text and 'data-shell="unwired-note"' not in text and len(at.radio) == 0
    assert "ob_bundle" not in at.session_state.filtered_state                  # 沒有建任何示範 bundle


def test_unknown_ai_source_mode_fails_loud_instead_of_guessing_a_path(monkeypatch):
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AI_SOURCE_MODE", app_preview.AI_SOURCE_MODE)
    at = _visit_ai(env, env.session(_script("live")))
    assert at.exception and "AI_SOURCE_MODE" in str(at.exception[0].message)
    assert 'data-shell="unwired-note"' not in md(at) and 'data-shell="demo-banner"' not in md(at)


def test_the_module_constant_is_restored_between_tests():
    assert app_preview.AI_SOURCE_MODE == "unwired"


# ───────── 4. 分支原始碼 ─────────

def test_the_unwired_branch_source_reads_no_data_secrets_demo_state_or_provider():
    src = pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_render_ai_unwired")
    imports = sorted(ast.unparse(n) for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom)))
    calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
    assert imports == ["from ui_v3.adapters.onebrain_bundle import real_ai_view", "from ui_v3.pages import ai", "import streamlit as st"], imports
    assert calls == {"render_header_unwired", "render_body", "real_ai_view"}, calls
    assert not ({"load", "secrets", "environ", "fixtures", "ai_view", "demo_bundle", "build_view", "admit", "KEY_STATE", "render_header", "banner_html"} & names), names


def test_render_ai_routes_only_to_the_unwired_branch_and_fails_loud_on_any_other_mode():
    src = pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_render_ai")
    called = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert called == {"_render_ai_unwired"} or {"_render_ai_unwired"} <= called
    assert not ({"ai_view", "build_view", "demo_bundle", "view_from_bundle", "admit", "real_ai_view"} & called)
    assert any(isinstance(n, ast.Raise) for n in ast.walk(fn))                  # 未知模式 → raise（Fail Loud）
    assert app_preview.AI_SOURCE_MODE_UNWIRED == "unwired"


def test_ai_page_module_still_has_no_services_or_streamlit_at_module_level():
    tree = ast.parse((_ROOT / "ui_v3/pages/ai.py").read_text(encoding="utf-8"))
    top = {(n.module or "") if isinstance(n, ast.ImportFrom) else n.names[0].name for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))}
    assert not any(m.split(".")[0] in {"services", "repositories", "infra", "requests", "streamlit"} for m in top), top


# ───────── 5. 證據項來源／資料日／取得時間顯示（F4 後半；#7309215507／#7309767035；重用 C 的 `evidence_provenance` 只讀投影）─────────
# 現況沒有合法 producer（real 恆空包），所以**頁面上不會出現任何來源／日期列**；本節用「隔離的測試 bundle」證明顯示機制本身：
# 缺值如實、格式不合不採用、日期原樣、取得時間轉台北時間、拒收卡內容不洩、FAKE（示範）頁不被改動、real 空包守衛不放寬。

from services.onebrain import evidence_input as ei  # noqa: E402  tests/ 為 FAKE 隔離守衛的豁免區

_STAMP = "2026-11-02T06:30:00+00:00"


def _allowed():
    return {a: ei.RightGrant(state="ALLOWED", basis_ref="SYNTH-TEST", scope=("R2", "R3", "R4"), synthetic=True) for a in ("R2", "R3", "R4")}


def _prov_card(card_id, refs, lens=("risk_defense",), rights=None, gaps=()):
    return ei.AdmittedCard(card_id=card_id, lens=lens, support_refs=tuple(refs), contradiction_search="not_found_in_window", data_gaps=gaps,
                           credibility_boundary={"window_hours": 24, "n_sources": 1}, rights=_allowed() if rights is None else rights, card_status="partial")


def _view_with(cards):
    bundle = admit_synthetic(cards)
    return ob.with_provenance(onebrain_demo.view_from_bundle(bundle, "0"), bundle), bundle


def _vis_all(html: str) -> str:
    return _vis(html)


def test_with_provenance_reads_values_verbatim_and_flags_missing_and_invalid_without_repair():
    refs = ({"metric": "m_full", "note": "n1", "source": "FundClear", "as_of": "2026-11-01", "fetched_at": _STAMP},
            {"metric": "m_none", "note": "n2"},
            {"metric": "m_bad", "note": "n3", "source": "  ", "as_of": "2026/11/01", "fetched_at": "2026-11-02T06:30:00"},     # 空白來源／斜線日期／無時區
            {"metric": "m_type", "note": "n4", "source": 7, "as_of": 20261101, "fetched_at": None})
    view, _ = _view_with([_prov_card("C-1", refs)])
    rows = view.topic("risk_defense").provenance
    assert [(r.ref_index, r.metric) for r in rows] == [(0, "m_full"), (1, "m_none"), (2, "m_bad"), (3, "m_type")]
    assert (rows[0].source, rows[0].as_of, rows[0].fetched_at, rows[0].missing, rows[0].invalid) == ("FundClear", "2026-11-01", _STAMP, (), ())
    assert (rows[1].source, rows[1].as_of, rows[1].fetched_at, rows[1].missing, rows[1].invalid) == (None, None, None, ("source", "as_of", "fetched_at"), ())
    assert (rows[2].source, rows[2].as_of, rows[2].fetched_at, rows[2].missing, rows[2].invalid) == (None, None, None, (), ("source", "as_of", "fetched_at"))
    assert rows[3].invalid == ("source", "as_of", "fetched_at") and rows[3].missing == ()   # fetched_at=None 是「帶了但不是字串」→ invalid（不當成沒帶）
    assert view.topic("cashflow").provenance == () and view.topic("trend_watch").provenance == ()     # 沒有證據的主題：沒有列（不是「0 列」的假資料）


def test_provenance_html_shows_dates_verbatim_converts_fetched_at_to_taipei_and_never_shows_invalid_raw_values():
    refs = ({"metric": "m_full", "note": "n1", "source": "FundClear", "as_of": "2026-11-01", "fetched_at": _STAMP},
            {"metric": "m_none", "note": "n2"},
            {"metric": "m_bad", "note": "n3", "source": "<img src=x onerror=alert(1)>  ", "as_of": "2026/11/01", "fetched_at": "NOT-A-DATE"})
    view, _ = _view_with([_prov_card("C-1", refs)])
    html = ai.detail_html(view, view.topic("risk_defense"))
    text = _vis(html)
    assert 'data-block="provenance"' in html and "FundClear" in text and "2026-11-01" in text and "2026-11-02 14:30" in text   # 06:30Z＝台北 14:30（不補、不改日期）
    assert html.count('data-prov-missing=') == 3 and html.count('data-prov-invalid=') == 2                             # 第二項三欄缺；第三項的 as_of／fetched_at 壞（來源是非空字串＝有效值）
    assert "2026/11/01" not in html and "NOT-A-DATE" not in html                                                          # 壞值原字串不進畫面
    assert "<img" not in html and "&lt;img src=x onerror=alert(1)&gt;" in html                                           # 有效但含敵意字元的來源：只以跳脫文字顯示，不會變成標籤
    assert "資料未備" in text and "無法判定" in text and "不判斷新鮮度或可信度" in text
    assert not _FORBIDDEN.search(text) and "最新" not in text and "已更新" not in text and "過期" not in text            # 不下新鮮度／好壞結論


def test_a_view_without_provenance_rows_draws_no_provenance_block_and_the_unwired_page_is_unchanged():
    demo = onebrain_demo.build_view("0")
    assert all(t.provenance == () for t in demo.topics)                          # 夾具示範 view 不帶（合成卡沒有來源／日期宣告）
    assert 'data-block="provenance"' not in "".join(ai.detail_html(demo, t) for t in demo.topics)
    unwired = ob.real_ai_view({})
    assert all(t.provenance == () for t in unwired.topics) and 'data-block="provenance"' not in "".join(ai.detail_html(unwired, t) for t in unwired.topics)


def test_rejected_card_content_and_fake_cards_never_leak_into_the_provenance_block():
    leaky = {"metric": "should_never_show", "note": "REJECT-NOTE", "source": "REJECT-SOURCE", "as_of": "2026-01-01", "fetched_at": _STAMP}
    rejected = _prov_card("C-REJ", (leaky,), rights=dict(_allowed(), R4=ei.RightGrant(state="UNKNOWN")))
    ok = _prov_card("C-OK", ({"metric": "m", "note": "ok-note", "source": "S1", "as_of": "2026-11-01", "fetched_at": _STAMP},))
    view, bundle = _view_with([rejected, ok])
    assert tuple(r.card_id for r in bundle.refused) == ("C-REJ",)
    html = "".join(ai.detail_html(view, t) for t in view.topics) + ai.refused_html(view)
    for secret in ("should_never_show", "REJECT-NOTE", "REJECT-SOURCE", "2026-01-01"):
        assert secret not in html, secret
    assert "S1" in html and "ok-note" in html
    assert [r.source for r in view.topic("risk_defense").provenance] == ["S1"]


def test_with_provenance_refuses_a_view_from_a_different_bundle():
    view, _ = _view_with([_prov_card("C-1", ({"metric": "m", "note": "n"},))])
    other = admit_synthetic([_prov_card("C-2", ({"metric": "a", "note": "x"}, {"metric": "b", "note": "y"}))])
    with pytest.raises(ValueError):
        ob.with_provenance(view, other)                                           # 證據項數量不同源 → Fail Loud


def test_real_empty_bundle_guard_is_not_loosened_by_the_provenance_display(monkeypatch):
    demo = onebrain_demo.demo_bundle("0")
    monkeypatch.setattr(ob, "_build", lambda key: demo)
    with pytest.raises(ValueError):
        ob.real_ai_view({})                                                       # 非空 real 包仍 Fail Loud；provenance 不是繞過這個守衛的出口


def test_provenance_row_validates_value_flag_consistency():
    vm_ = vm.ProvenanceRow
    assert vm_(0, "m", "S", "2026-11-01", _STAMP).missing == ()
    for bad in (lambda: vm_(0, "m", None, "2026-11-01", _STAMP),                      # 沒有值卻沒標記
                lambda: vm_(0, "m", "S", "2026-11-01", _STAMP, missing=("source",)),   # 有值卻標 missing
                lambda: vm_(0, "m", None, "2026-11-01", _STAMP, missing=("source",), invalid=("source",)),   # 兩者並存
                lambda: vm_(0, "m", "", "2026-11-01", _STAMP, invalid=("source",)),    # 空字串不是值
                lambda: vm_(-1, "m", "S", "2026-11-01", _STAMP),
                lambda: vm_(0, "m", "S", "2026-11-01", _STAMP, missing=("bogus",))):
        with pytest.raises(ValueError):
            bad()
    assert tuple(ei.PROVENANCE_FIELDS) == vm.PROVENANCE_FIELDS


def test_provenance_display_source_has_no_network_secret_or_card_construction():
    src = (_ROOT / "ui_v3/adapters/onebrain_bundle.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "with_provenance")
    calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert not ({"admit", "AdmittedCard", "RightGrant", "demo_bundle", "build_view", "get", "environ"} & calls), calls
    assert "test_mode" not in ast.unparse(fn)


def test_real_ai_view_routes_through_with_provenance_exactly_once(monkeypatch):
    # 現況 real 恆空包，輸出與「不經 with_provenance」相同（等價變異）；以呼叫監看鎖定接線：日後有合法 producer 時顯示機制不會被悄悄繞過。
    calls = []
    real = ob.with_provenance
    monkeypatch.setattr(ob, "with_provenance", lambda view, bundle: calls.append((view.state, tuple(bundle.approved))) or real(view, bundle))
    ob.real_ai_view({})
    assert calls == [(vm.STATE_UNWIRED, ())]
    calls.clear()
    onebrain_demo.view_from_bundle(onebrain_demo.demo_bundle("0"), "0")           # 夾具的示範組裝不經過 with_provenance
    assert calls == []


# ───────── 6. 跨頁唯一 OneBrain 一致性（總管 #7312604351）→ No-Fake A4：槽讀示範 bundle 的政策與入口已整個移除 ─────────
# 舊規則（`_onebrain_demo_slot_allowed`／`_onebrain_slice` 的 fail-closed 矩陣）守的是「示範證據不得跨頁不一致」；現在**沒有任何頁讀示範 bundle**，所以改守「入口不存在」與「整頁流程零示範證據」。

from ui_v3.pages import onebrain_slot  # noqa: E402


def _restore_modes(monkeypatch):
    for name in ("AI_SOURCE_MODE", "AST_SOURCE_MODE", "EXP_SOURCE_MODE"):
        monkeypatch.setattr(app_preview, name, getattr(app_preview, name))   # 先登記還原：模組常數不得洩漏到後續測試


def test_the_cross_page_demo_slot_entry_points_are_gone_from_app_preview():
    assert not hasattr(app_preview, "_onebrain_slice") and not hasattr(app_preview, "_onebrain_demo_slot_allowed")
    src = pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")
    assert "session_bundle" not in src and "projection_or_none" not in src and "slice_for" not in src and "MODE_DEMO" not in src


def _script_modes(**modes) -> str:
    sets = "".join(f"app_preview.{k} = {v!r}\n" for k, v in modes.items())
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\n{sets}app_preview.main()\n"


def test_apptest_all_unwired_pages_share_one_safe_no_evidence_state_across_navigation(monkeypatch):
    env = Env(monkeypatch)
    _restore_modes(monkeypatch)
    static = onebrain_slot.onebrain_slot_html()
    at = env.session(_script_modes(AI_SOURCE_MODE="unwired", AST_SOURCE_MODE="unwired", EXP_SOURCE_MODE="unwired"))
    at.session_state["ob_bundle"] = _demo_record()                          # 先在 session 放一份示範形狀記錄（新 session 污染負控）
    seen = {}
    for slug in ("mkt", "ast", "exp", "ai", "mkt"):
        at = env.visit(at, slug)
        assert not at.exception, (slug, at.exception)
        text = md(at)
        seen.setdefault(slug, text)
        assert 'data-evidence="available"' not in text and 'data-evidence="insufficient"' not in text, slug       # 沒有任何頁帶示範證據面
        assert not any(m in _vis(text).replace(_NAV_DEMO_LABEL, "") for m in ("FAKE", "should_never_show", "合成", "獲准證據")), slug
        if slug in ("mkt", "ast"):
            assert text.count('data-block="onebrain-slot"') == 1 and static in text, slug                          # 槽存在者：靜態未啟用槽（位元組同預設）
    ai_text = seen["ai"]
    assert 'data-unwired="1"' in ai_text and ai_text.count('data-concl="insufficient"') == 3                       # 🤖：尚未接線、三主題證據不足
    assert at.session_state["ob_bundle"].mode == "real"                                                          # 🤖 造訪時 root 把先前的示範形狀記錄換成 real 空包
    assert tuple(at.session_state["ob_bundle"].bundle.approved) == ()


# ───────── 6. 反證項的來源／資料日／取得時間（總管 #7346302177；重用 C 的 `counter_evidence_provenance`，支持與反證兩側分開）─────────
# 同樣只能用「隔離的明標合成 bundle」證明顯示機制；real 路徑現況恆空包，所以真實流程的頁面上仍不會出現任何列（休眠接線，不是新的可見證據）。

def _counter_card(card_id, support, counter, lens=("risk_defense",), rights=None):
    return ei.AdmittedCard(card_id=card_id, lens=lens, support_refs=tuple(support), contradicting_evidence_refs=tuple(counter),
                           contradiction_search="found", credibility_boundary={"window_hours": 24, "n_sources": 1},
                           rights=_allowed() if rights is None else rights, card_status="partial")


_SUP = ({"metric": "s_full", "note": "support-1", "source": "SUP-SRC", "as_of": "2026-11-01", "fetched_at": _STAMP},)
_CTR = ({"metric": "c_full", "note": "counter-1", "source": "CTR-SRC", "as_of": "2026-10-30", "fetched_at": "2026-11-03T01:00:00+00:00"},
        {"metric": "c_none", "note": "counter-2"},
        {"metric": "c_bad", "note": "counter-3", "source": "<img src=x onerror=alert(1)>", "as_of": "10/30", "fetched_at": "BAD"})


def test_counter_provenance_is_read_from_the_counter_side_only_and_never_borrows_support_fields():
    view, _ = _view_with([_counter_card("C-1", _SUP, _CTR)])
    top = view.topic("risk_defense")
    assert [(r.ref_index, r.metric, r.source) for r in top.provenance] == [(0, "s_full", "SUP-SRC")]           # 支持側不受反證內容影響
    rows = top.counter_provenance
    assert [(r.ref_index, r.metric) for r in rows] == [(0, "c_full"), (1, "c_none"), (2, "c_bad")]            # ref_index 以反證清單為準
    assert (rows[0].source, rows[0].as_of, rows[0].fetched_at, rows[0].missing, rows[0].invalid) == ("CTR-SRC", "2026-10-30", "2026-11-03T01:00:00+00:00", (), ())
    assert (rows[1].source, rows[1].as_of, rows[1].fetched_at, rows[1].missing) == (None, None, None, ("source", "as_of", "fetched_at"))   # 沒帶＝缺，不借支持側的 SUP-SRC
    assert rows[2].source == "<img src=x onerror=alert(1)>" and rows[2].invalid == ("as_of", "fetched_at") and rows[2].as_of is None
    assert view.topic("cashflow").counter_provenance == () and view.topic("trend_watch").counter_provenance == ()


def test_counter_provenance_html_sits_inside_the_counter_section_shows_dates_verbatim_and_escapes_hostile_text():
    view, _ = _view_with([_counter_card("C-1", _SUP, _CTR)])
    html = ai.detail_html(view, view.topic("risk_defense"))
    sec = html[html.index('data-sec="counter"'):html.index('data-sec="gaps"')]
    assert 'data-block="counter-provenance"' in sec and 'data-block="provenance"' not in sec          # 反證區只放反證側；支持側仍在證據區
    assert 'data-block="provenance"' in html[html.index('data-sec="evidence"'):html.index('data-sec="counter"')]
    text = _vis(sec)
    assert "CTR-SRC" in text and "2026-10-30" in text and "2026-11-03 09:00" in text and "SUP-SRC" not in text   # 01:00Z＝台北 09:00；支持來源不出現在反證區
    assert "10/30" not in sec and "BAD" not in sec and "<img" not in sec and "&lt;img src=x onerror=alert(1)&gt;" in sec
    assert "資料未備" in text and "無法判定" in text and "不判斷新鮮度或可信度" in text
    assert not _FORBIDDEN.search(text) and "沒有反證" not in text and "無反證" not in text and "最新" not in text and "過期" not in text


def test_no_counter_items_draw_no_counter_provenance_block_and_fixture_demo_and_unwired_pages_are_unchanged():
    view, _ = _view_with([_prov_card("C-1", _SUP)])                                      # 只有支持、沒有反證項
    assert all(t.counter_provenance == () for t in view.topics)
    assert 'data-block="counter-provenance"' not in "".join(ai.detail_html(view, t) for t in view.topics)
    demo = onebrain_demo.build_view("0")
    assert all(t.counter_provenance == () for t in demo.topics)
    unwired = ob.real_ai_view({})
    assert all(t.counter_provenance == () for t in unwired.topics)
    assert 'data-block="counter-provenance"' not in "".join(ai.detail_html(v, t) for v in (demo, unwired) for t in v.topics)


def test_rejected_card_counter_content_never_leaks_into_the_counter_provenance_block():
    leaky = ({"metric": "never_counter", "note": "REJ-COUNTER", "source": "REJ-CTR-SRC", "as_of": "2026-01-02", "fetched_at": _STAMP},)
    rejected = _counter_card("C-REJ", _SUP, leaky, rights=dict(_allowed(), R3=ei.RightGrant(state="UNKNOWN")))
    ok = _counter_card("C-OK", ({"metric": "m", "note": "ok", "source": "S1", "as_of": "2026-11-01", "fetched_at": _STAMP},), _CTR[:1])
    view, bundle = _view_with([rejected, ok])
    assert tuple(r.card_id for r in bundle.refused) == ("C-REJ",)
    html = "".join(ai.detail_html(view, t) for t in view.topics) + ai.refused_html(view)
    for secret in ("never_counter", "REJ-COUNTER", "REJ-CTR-SRC", "2026-01-02"):
        assert secret not in html, secret
    assert [r.source for r in view.topic("risk_defense").counter_provenance] == ["CTR-SRC"]


def test_counter_provenance_view_type_is_enforced_and_with_provenance_still_refuses_another_bundles_view():
    with pytest.raises(ValueError):
        vm.TopicView(lens="risk_defense", conclusion="x", evidence_notes=(), contradiction_text="", data_gaps=(), n_cards=0, n_sources=0,
                     window_hours=None, ai_status="disabled", counter_provenance=["not a tuple"])    # type: ignore[arg-type]
    with pytest.raises(ValueError):
        vm.TopicView(lens="risk_defense", conclusion="x", evidence_notes=(), contradiction_text="", data_gaps=(), n_cards=0, n_sources=0,
                     window_hours=None, ai_status="disabled", counter_provenance=("raw",))          # type: ignore[arg-type]
    view, _ = _view_with([_counter_card("C-1", _SUP, _CTR[:1])])
    other = admit_synthetic([_counter_card("C-2", _SUP + _SUP, _CTR[:1])])
    with pytest.raises(ValueError):
        ob.with_provenance(view, other)                                                          # 支持項數量不同源仍 Fail Loud


def test_real_ai_view_refuses_a_real_bundle_with_only_refused_cards_not_just_approved_ones(monkeypatch):
    # SF-P-4（P #7346145857）：`refused` 非空即 Fail Loud 的分支需要獨立負控——注入「無獲准、僅有拒收」的包（現況 real 恆空包，只能以 monkeypatch 注入）。
    rejected = _counter_card("C-REJ", _SUP, _CTR[:1], rights=dict(_allowed(), R4=ei.RightGrant(state="UNKNOWN")))
    only_refused = admit_synthetic([rejected])
    assert tuple(only_refused.approved) == () and len(only_refused.refused) == 1
    monkeypatch.setattr(ob, "_build", lambda key: only_refused)
    monkeypatch.setattr(ob, "_record_is_trustworthy", lambda record, key: False)                 # 不讓 session 內的舊記錄影響本案（每次都重建）
    with pytest.raises(ValueError):
        ob.real_ai_view({})
