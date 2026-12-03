# -*- coding: utf-8 -*-
"""🤖 離線示範頁（CURRENT_PLAN r78；客戶 2026-11-27 逐字：限定 `offline_demo` 掛載）的守衛。

鎖定：
1. 三主題代碼與 `services.onebrain.evidence_input.LENSES` 逐字相同（view model 不 import services，所以用常數＋本測試對照）。
2. AI-off／失敗／拒收：證據與規則指紋逐位不變；被拒收卡的內容（哨兵字串）不進 view model 與任何輸出 HTML；拒收只顯示固定原因碼。
3. 頁（pages/ai.py）不 import services、不 import 網路／Provider 模組；只有 adapter 取得 `services.onebrain`，且只在函式內。
4. 字樣鍵齊全、全為暫時字樣（不冒充已核准）。
5. AppTest：總結 → 主題詳情 → 返回；狀態切換；沒有例外。
6. Phase 7 守衛保留：🤖 非示範掛載一律在建構時被擋。
"""
import ast
import pathlib
import re
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT))

from services.onebrain import evidence_input as ei  # noqa: E402  tests/ 為 FAKE 隔離守衛的豁免區
from ui_v3_fixtures import onebrain_demo  # noqa: E402  測試夾具（tests/fixtures；No-Fake A4 自產品樹搬入）
from ui_v3.pages import ai  # noqa: E402
from ui_v3.viewmodels import ai_demo as vm  # noqa: E402
from ui_v3.viewmodels import preview_wording as W  # noqa: E402

_SENTINEL = "should_never_show"


def _imports(path: pathlib.Path) -> set:
    mods = set()
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(n, ast.Import):
            mods |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module)
    return mods


def test_lens_codes_match_the_onebrain_core_verbatim():
    assert vm.LENSES == tuple(ei.LENSES)
    assert set(ai.TOPIC_KEYS) == set(ei.LENSES)


@pytest.mark.parametrize("state", vm.STATE_IDS)
def test_all_html_is_free_of_rejected_card_content(state):
    view = onebrain_demo.build_view(state)
    html = ai.refused_html(view) + ai.global_gaps_html(view)
    for t in view.topics:
        html += ai.summary_card_html(t) + ai.detail_html(view, t)
    assert _SENTINEL not in html and _SENTINEL not in repr(view)   # view model 本身就不含被拒收內容
    if state == "2":
        assert "FAKE-C3" in html and "RJ3:rights_unverified" in html   # 只顯示卡號與固定原因碼
    else:
        assert 'data-block="refused"' not in html and view.refused == ()


def test_rule_fingerprint_and_evidence_are_identical_across_ai_off_failed_and_refused_states():
    views = {s: onebrain_demo.build_view(s) for s in ("0", "1", "2")}   # 空證據包（"3"）本來就是另一組證據，另有專屬測試
    assert len({v.fingerprint for v in views.values()}) == 1   # 拒收卡不進獲准集合；AI 狀態不改證據
    for lens in vm.LENSES:
        assert {views["0"].topic(lens).evidence_notes, views["1"].topic(lens).evidence_notes} and \
            views["0"].topic(lens).evidence_notes == views["1"].topic(lens).evidence_notes
        assert views["0"].topic(lens).conclusion == views["1"].topic(lens).conclusion == views["2"].topic(lens).conclusion


def test_ai_failure_state_has_no_ai_text_and_statuses_are_structured():
    off, failed = onebrain_demo.build_view("0"), onebrain_demo.build_view("1")
    assert off.topic("risk_defense").ai_status == "disabled" and failed.topic("risk_defense").ai_status == "error"
    assert failed.topic("cashflow").ai_status == "no_evidence"   # 無證據時不呼叫替身
    html = "".join(ai.detail_html(failed, t) for t in failed.topics)
    assert "stub failure" not in html   # 替身例外訊息不上畫面


def test_unknown_state_is_rejected_not_guessed():
    with pytest.raises(ValueError):
        onebrain_demo.build_view("9")
    with pytest.raises(ValueError):
        vm.AiDemoView("9", "x", (), (), ())


def test_page_does_not_import_services_or_network_modules_and_only_the_adapter_loads_onebrain_lazily():
    page = _imports(_ROOT / "ui_v3" / "pages" / "ai.py")
    assert not any(m.split(".")[0] in {"services", "repositories", "infra", "requests", "httpx", "urllib", "socket", "http", "subprocess", "os", "sys", "asyncio"} for m in page), page
    adapter_path = _ROOT / "ui_v3" / "adapters" / "onebrain_bundle.py"   # 唯一還取得 services.onebrain 的產品檔（No-Fake A4：onebrain_demo 已搬進 tests/fixtures）
    top = [n for n in ast.parse(adapter_path.read_text(encoding="utf-8")).body if isinstance(n, (ast.Import, ast.ImportFrom))]
    top_mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else n.names[0].name for n in top}
    assert not any(m.startswith("services") for m in top_mods), top_mods   # 模組層不得載入舊樹；只在函式內 import
    src = adapter_path.read_text(encoding="utf-8")
    assert "provider_interface" not in src and "fake_provider" not in src   # 不 import 任何 Provider 實作


def test_every_wording_key_used_exists_and_is_pending_not_approved():
    src = (_ROOT / "ui_v3" / "pages" / "ai.py").read_text(encoding="utf-8")
    keys = set(re.findall(r'"(ai_[a-z0-9_]+)"', src))
    keys |= set(ai.TOPIC_KEYS.values()) | set(ai._AI_STATUS_KEYS.values())
    keys -= {"ai_demo_state", "ai_demo_topic"}   # session 鍵，不是字樣鍵
    keys = {k for k in keys if not k.startswith("ai_open_") and k != "ai_back_"}
    for k in keys:
        assert k in W.PREVIEW_PENDING_WORDING and not W.is_approved(k), k
    assert W.text("ai_open_topic", topic="X") and W.text("ai_boundary_line", cards=1, sources=1, window=1)


def _run(view_expr: str = "real_ai_view(st.session_state)"):
    """產品的 unwired 頁路徑（`real_ai_view`＝real 模式空包）；`view_expr` 可換成夾具 view（只有測試能造合成卡）。"""
    from streamlit.testing.v1 import AppTest
    script = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nsys.path.insert(0, {str(_ROOT / 'tests' / 'fixtures')!r})\n"
              "import streamlit as st\nfrom ui_v3.adapters.onebrain_bundle import real_ai_view\nfrom ui_v3_fixtures import onebrain_demo\nfrom ui_v3.pages import ai\n"
              f"ai.render_header_unwired()\nai.render_body({view_expr})\n")
    return AppTest.from_string(script, default_timeout=60).run()


def test_apptest_summary_detail_back_on_the_unwired_page_without_any_state_switch():
    at = _run()
    assert not at.exception
    assert [t.value for t in at.title] == ["🤖 AI 投資總結"]
    assert [b.label for b in at.button] == [W.text("ai_open_topic", topic=W.text(ai.TOPIC_KEYS[l])) for l in vm.LENSES]
    assert len(at.radio) == 0                                              # No-Fake：沒有示範狀態單選
    at.button[0].click().run()
    assert not at.exception and at.session_state[ai.KEY_TOPIC] == "risk_defense"
    assert [b.label for b in at.button] == [W.text("ai_back")]
    assert 'data-view="detail"' in "".join(m.value for m in at.markdown)
    at.button[0].click().run()
    assert at.session_state[ai.KEY_TOPIC] is None and len(at.button) == 3


def test_apptest_refused_cards_show_only_fixed_codes_when_a_fixture_view_is_rendered_by_the_page():
    at = _run('onebrain_demo.build_view("2")')                              # 夾具 view（測試專用）：頁仍只顯示固定原因碼，不顯示拒收內容
    html = "".join(m.value for m in at.markdown)
    assert not at.exception and 'data-block="refused"' in html and _SENTINEL not in html


def test_phase7_guard_is_kept_non_demo_mount_of_ai_is_rejected():
    from ui_v3.shell import registry
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True)
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_REAL)
    assert registry.PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_OFFLINE_DEMO).registered


def test_import_guard_allows_onebrain_only_for_the_single_demo_adapter():
    """負控：同樣的 import 放在其他 adapters 檔、pages、viewmodels，或換成其他 onebrain 模組，守衛必須轉紅。
    （總管 #7293575023 具名修訂：原「單一 demo adapter」例外的意圖改為**兩個精確路徑**——demo adapter 與 composition root；下方原負控一條未刪，
    兩個路徑各自的模組白名單另由 `test_import_guard_allows_onebrain_only_for_the_two_exact_paths` 鎖定。）"""
    import ui_v3_guard_lib as lib
    ok = "from services.onebrain import evidence_input\n"
    assert lib.import_violations(lib.ONEBRAIN_DEMO_ADAPTER, ok) == []
    for rel in ("ui_v3/adapters/assets_page.py", "ui_v3/adapters/onebrain_demo2.py", "ui_v3/pages/ai.py", "ui_v3/viewmodels/ai_demo.py"):
        assert lib.import_violations(rel, ok), rel
    assert lib.import_violations(lib.ONEBRAIN_DEMO_ADAPTER, "from services.onebrain import fake_provider\n"), "evidence_input 以外的 onebrain 模組仍禁"
    assert lib.import_violations(lib.ONEBRAIN_DEMO_ADAPTER, "from services.onebrain.fake_provider import FakeProvider\n")


# ───────── SF-C-PAGE-2：空證據包是獨立的可選示範狀態（資料不足；不虛構缺口、不出現「正常」結論、不經 Provider） ─────────
_EMPTY_STATE = "3"


def test_empty_state_is_a_selectable_demo_state_and_the_other_states_are_unchanged():
    assert vm.STATE_IDS == ("0", "1", "2", "3") and onebrain_demo._CFG.keys() == set(vm.STATE_IDS)
    for s in ("0", "1", "2"):
        v = onebrain_demo.build_view(s)
        assert v.fingerprint != vm.EMPTY_FINGERPRINT and v.topic("risk_defense").has_evidence


def test_empty_state_view_has_no_evidence_no_invented_gaps_no_refusals_and_a_missing_fingerprint():
    v = onebrain_demo.build_view(_EMPTY_STATE)
    assert v.fingerprint == vm.EMPTY_FINGERPRINT and v.refused == () and v.global_gaps == ()
    for t in v.topics:
        assert (t.has_evidence, t.evidence_notes, t.data_gaps, t.n_cards, t.n_sources, t.window_hours) == (False, (), (), 0, 0, None)
        assert t.ai_status == "disabled"                                  # 不啟用 AI、不呼叫替身
        assert "資料不足" in t.conclusion or t.conclusion == ei.CONCLUSION_INSUFFICIENT
        assert 'data-concl="insufficient"' in ai.chip_html(t)
        d = ai.detail_html(v, t)
        assert "—" in d and "window=0" not in d and "視窗 0" not in d and ai._sym("undetermined") in d     # 缺值＝「—」，不是 0
    html = ai.refused_html(v) + ai.global_gaps_html(v) + "".join(ai.summary_card_html(t) + ai.detail_html(v, t) for t in v.topics)
    assert 'data-block="refused"' not in html and "（無已知缺口）" in W.text("ai_no_gaps") and W.text("ai_no_gaps") in html
    assert not re.search(r"無異常|低風險|高風險|安全|正常", html)


def test_empty_real_view_apptest_operations_still_work_and_never_claim_a_normal_result():
    at = _run()
    assert not at.exception and len(at.button) == 3
    assert [b.label for b in at.button] == [W.text("ai_open_topic", topic=W.text(ai.TOPIC_KEYS[l])) for l in vm.LENSES]    # 操作入口仍在
    summary = "".join(m.value for m in at.markdown)
    assert 'data-unwired="1"' in summary and 'data-block="refused"' not in summary and "data-fp=" not in summary    # 沒有指紋行、沒有示範狀態標籤
    for i, lens in enumerate(vm.LENSES):
        at.button[i].click().run()
        assert not at.exception and at.session_state[ai.KEY_TOPIC] == lens
        detail = "".join(m.value for m in at.markdown)
        assert 'data-concl="insufficient"' in detail and 'data-concl="partial"' not in detail
        at.button[0].click().run()
        assert at.session_state[ai.KEY_TOPIC] is None
    assert not re.search(r"無異常|低風險|高風險|安全|正常", "".join(m.value for m in at.markdown))


@pytest.mark.parametrize("code", ["failed", "text_rejected", "ok", "zzz_unknown", "<b>x</b>", ""])
def test_ai_status_codes_never_show_raw_in_text_or_attributes_and_unknown_codes_degrade_to_undetermined(code):
    v = onebrain_demo.build_view("0")
    t = vm.TopicView(lens="risk_defense", conclusion="c", evidence_notes=("n",), contradiction_text="", data_gaps=(), n_cards=1,
                     n_sources=1, window_hours=1, ai_status=code)
    html = ai.detail_html(v, t)
    status = re.search(r'<div class="uv3-ai-status" data-ai="([^"]*)">(.*?)</div>', html, re.S)
    assert status
    attr, visible = status.group(1), re.sub(r"<[^>]+>", "", status.group(2))
    known = code in {"disabled", "error", "no_evidence", "failed", "text_rejected", "ok"}   # 與 OneBrain brief 的真實狀態碼逐字相同（寫死，不從頁的映射表推導）
    assert (code in ai._AI_STATUS_KEYS) == known
    assert attr == (code if known else "unknown")                          # 屬性只會是已知碼或固定的 unknown，原碼不外洩
    if code:
        assert code not in visible                                         # 使用者看得到的文字永遠不含原碼
        if not known:
            assert code not in html.split('class="uv3-ai-status"', 1)[1]   # 未映射的原碼連屬性裡也不出現
    assert ai._sym("undetermined") in visible
    assert W.text(f"ai_status_{code}" if known else "ai_status_unknown") in visible   # 已知碼＝自己專屬的字樣（不是通用的「無法判定」）；未知碼＝無法判定


_FORBIDDEN_WORDING = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")


def test_all_new_status_and_state_wording_is_pending_and_free_of_action_rating_or_normal_words():
    keys = [k for k in W.PREVIEW_PENDING_WORDING if k.startswith(("ai_status_", "ai_state_"))]
    assert {"ai_status_failed", "ai_status_text_rejected", "ai_status_ok", "ai_status_unknown"} <= set(keys)
    assert not any(k.startswith("ai_state_") for k in keys)                  # No-Fake：示範狀態字樣已移除
    for k in keys:
        assert not W.is_approved(k), k                                       # 新字樣一律暫時（待客戶定字），不冒充已核准
        assert not _FORBIDDEN_WORDING.search(W.text(k)), (k, W.text(k))


def test_import_guard_allows_onebrain_only_for_the_two_exact_paths():
    """兩個精確路徑（demo adapter、composition root）各有自己的模組白名單；相似檔名、其他層、其他 onebrain 模組、Provider、動態 import 仍紅；demo 原例外不擴。"""
    import ui_v3_guard_lib as lib
    demo, root = lib.ONEBRAIN_DEMO_ADAPTER, lib.ONEBRAIN_ROOT_ADAPTER
    assert (demo, root) == ("ui_v3/adapters/onebrain_demo.py", "ui_v3/adapters/onebrain_bundle.py")
    root_ok = "from services.onebrain import evidence_input as ei\nfrom services.onebrain.page_slice import PageMapError, project_pages\n"
    assert lib.import_violations(root, root_ok) == []
    for rel in ("ui_v3/adapters/onebrain_bundle2.py", "ui_v3/adapters/x/onebrain_bundle.py", "ui_v3/pages/onebrain_bundle.py",
                "ui_v3/viewmodels/onebrain_bundle.py", "ui_v3/onebrain_bundle.py", "ui_v3/adapters/assets_page.py", "ui_v3/pages/ai.py"):
        assert lib.import_violations(rel, root_ok), rel                       # 相似檔名／任意頁／其他層仍紅
    for bad in ("from services.onebrain import fake_provider\n", "from services.onebrain.fake_provider import FakeProvider\n",
                "from services.onebrain import provider_interface\n", "from services.onebrain.provider_types import AnalysisRequest\n",
                "from services.onebrain.page_slice import PageSlice\n", "import importlib\n", "__import__('services.onebrain.fake_provider')\n",
                "from services.fund_service import x\n", "import requests\n"):
        assert lib.import_violations(root, bad), bad                          # root 只准 evidence_input／page_slice 所需符號
    assert lib.import_violations(demo, "from services.onebrain.page_slice import project_pages\n"), "demo adapter 的原例外不擴（不得取得 page_slice）"
    assert lib.import_violations(demo, "from services.onebrain import evidence_input\n") == []                 # 原例外照舊
