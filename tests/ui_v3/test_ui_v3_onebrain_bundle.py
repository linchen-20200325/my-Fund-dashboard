# -*- coding: utf-8 -*-
"""OneBrain 唯一 composition root（`ui_v3/adapters/onebrain_bundle.py`）— No-Fake A4 版（總管 #7375300320）：root 現在**只有 real 模式**。

重點（全部離線、不取數、無 Provider）：
V2  real＝空包＝證據不足；舊 `demo` 模式／`ai_view`／頁投影／`_PAGE_MAP`／`DEMO_INPUT_VERSION` 已**不存在**（負控：存在即紅、`demo` 模式請求→ValueError）
V3  session 隔離與失效：記錄鍵／內容鍵／real 空包不變量；兩個 session 各自一份；模組內無 cache／模組層容器
V5  產品樹（ui_v3）**沒有任何** `test_mode=True`、沒有 `FAKE-*` 合成卡；`admit(` 呼叫點恰一處（root，`test_mode=False`）
V7  AI 關閉：全程沒有 Provider；子行程 sys.modules 無 AI／網路 client
合成證據只在 `tests/fixtures/ui_v3_fixtures/onebrain_demo.py`（夾具）；本檔用它餵「偽造記錄」負控與純 renderer（`onebrain_slot`）測試——產品路徑不再有任何示範證據來源。
⚠️ 本檔**不含**任何守衛修改（`ui_v3_guard_lib`／`test_onebrain_offline_guard` 的收緊另在 G 同鏈差額）。
"""
from __future__ import annotations

import ast
import pathlib
import re
import subprocess
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from services.onebrain import evidence_input as ei  # noqa: E402  tests/ 為 FAKE 隔離守衛的豁免區
from ui_v3.adapters import onebrain_bundle as ob  # noqa: E402
from ui_v3_fixtures import onebrain_demo  # noqa: E402  測試夾具（tests/fixtures；No-Fake A4 自產品樹搬入）
from ui_v3.viewmodels import ai_demo as vm  # noqa: E402

_SENTINEL = "should_never_show"
_FORBIDDEN = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")
_SLUGS = ("mkt", "ast", "exp")


def _demo(state: str):
    return onebrain_demo.demo_bundle(state)


# ───────── V2：real＝空包＝證據不足；demo 面已移除 ─────────
def test_real_mode_is_an_empty_bundle_with_insufficient_slices_and_no_normal_wording():
    s: dict = {}
    rec = ob.session_bundle(s, "real")
    assert (rec.mode, rec.state_id, rec.version) == ("real", None, "none")
    assert rec.bundle.approved == () and rec.bundle.refused == () and rec.bundle.data_gaps == ()
    slices = onebrain_demo.demo_slices(rec.bundle)                          # 用夾具投影驗「空包投影＝證據不足」（產品不再有投影入口）
    for slug in _SLUGS:
        sl = slices[slug]
        assert sl.approved == () and sl.status == "insufficient"
        assert all(sl.view(l) == () and sl.reason_gaps(l) == () for l in ei.LENSES)
    assert not _FORBIDDEN.search(repr(slices))


def test_the_demo_surface_is_gone_from_the_product_root_and_the_demo_mode_is_refused():
    for name in ("MODE_DEMO", "ai_view", "projection_or_none", "slice_for", "_PAGE_MAP", "_SLUG_TO_PAGE", "DEMO_INPUT_VERSION", "demo_bundle", "build_view"):
        assert not hasattr(ob, name), name
    assert ob.MODES == ("real",)
    s: dict = {}
    good = ob.session_bundle(s, "real")
    for bad in ("demo", "prod", "", "REAL", None):
        with pytest.raises(ValueError):
            ob.session_bundle(s, bad)
    assert s[ob.SESSION_KEY] is good                                         # 失敗不改動既有記錄
    with pytest.raises(TypeError):
        ob.session_bundle(s, "real", "3")                                    # 不再接受示範狀態參數
    s[ob.SESSION_KEY] = "not a record"                                       # session 內被塞入垃圾 → 當作不存在、重建
    assert isinstance(ob.session_bundle(s, "real"), ob.SessionBundle)


def test_view_from_bundle_is_a_pure_assembly_and_rejects_unknown_states():
    bundle = ob.session_bundle({}, "real").bundle
    v = ob.view_from_bundle(bundle, vm.STATE_UNWIRED)
    assert v.state == vm.STATE_UNWIRED and v.fingerprint == vm.EMPTY_FINGERPRINT and v.refused == ()
    assert all(t.ai_status in ("disabled", "no_evidence") and not t.has_evidence for t in v.topics)
    with pytest.raises(ValueError):
        ob.view_from_bundle(bundle, "9")


def test_real_ai_view_never_carries_demo_evidence_even_if_the_session_holds_a_demo_shaped_record():
    s: dict = {}
    forged = ob.SessionBundle("real", None, ob.REAL_VERSION, _demo("0"), content_key=ob.evidence_key(_demo("0")))
    s[ob.SESSION_KEY] = forged
    view = ob.real_ai_view(s)
    assert view.state == vm.STATE_UNWIRED and view.fingerprint == vm.EMPTY_FINGERPRINT
    assert all(not t.has_evidence and t.evidence_notes == () for t in view.topics)
    assert "FAKE-C" not in repr(view) and s[ob.SESSION_KEY] is not forged


# ───────── V3：session 隔離與失效 ─────────
def test_two_sessions_never_share_a_bundle():
    a, b = {}, {}
    ra, rb = ob.session_bundle(a, "real"), ob.session_bundle(b, "real")
    assert ra.bundle is not rb.bundle and a[ob.SESSION_KEY] is ra and b[ob.SESSION_KEY] is rb


def test_the_evidence_key_covers_refused_cards_even_when_the_approved_only_fingerprint_is_equal():
    b0, b2 = _demo("0"), _demo("2")
    assert onebrain_demo.view_from_bundle(b0, "0").fingerprint == onebrain_demo.view_from_bundle(b2, "2").fingerprint   # 顯示用指紋只計獲准卡（既有行為，不變）
    assert ob.evidence_key(b0) != ob.evidence_key(b2)                        # 失效／診斷用的鍵含拒收卡
    assert ob.evidence_key(_demo("3")) not in {ob.evidence_key(b0), ob.evidence_key(b2)}
    assert ob.evidence_key(b0) == ob.evidence_key(_demo("0"))                # 決定性


def test_the_evidence_key_changes_when_only_the_refused_cards_differ():
    b0 = _demo("0")
    quiet = ei.RefusedEvidence(card_id="Q-1", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    only_refused_differs = ei.EvidenceBundle(approved=b0.approved, refused=(quiet,))   # 獲准卡與全站缺口都相同，只多一張不帶缺口的拒收卡
    assert only_refused_differs.approved == b0.approved and only_refused_differs.data_gaps == b0.data_gaps
    assert ob.evidence_key(only_refused_differs) != ob.evidence_key(b0)


# ───────── V5／V3：AST 守住「唯一 admit 責任」與無快取 ─────────
def _calls(path: pathlib.Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and (getattr(n.func, "attr", None) == name or getattr(n.func, "id", None) == name)]


def _test_mode_value(call: ast.Call):
    kw = {k.arg: k.value for k in call.keywords}
    return kw["test_mode"].value if isinstance(kw.get("test_mode"), ast.Constant) else "NOT_LITERAL"


def test_the_product_tree_has_exactly_one_admit_call_site_with_test_mode_false_and_no_test_mode_true_or_synthetic_cards():
    files = sorted((_ROOT / "ui_v3").rglob("*.py"))
    sites = [(f.relative_to(_ROOT).as_posix(), c) for f in files for c in _calls(f, "admit")]
    assert [p for p, _ in sites] == ["ui_v3/adapters/onebrain_bundle.py"], sites
    assert [_test_mode_value(c) for _, c in sites] == [False]
    for f in files:                                                          # 產品樹任何檔都不得有 `test_mode=True`、不得有 FAKE-C* 合成卡
        src = f.read_text(encoding="utf-8")
        has_true = any(isinstance(n, ast.keyword) and n.arg == "test_mode" and isinstance(n.value, ast.Constant) and n.value.value is True
                       for n in ast.walk(ast.parse(src)))
        assert not has_true, f
        assert "FAKE-C" not in src and "SYNTH-DEMO" not in src, f
    assert not (_ROOT / "ui_v3" / "adapters" / "onebrain_demo.py").exists()   # 夾具已搬走；產品樹不得再有同名檔


def test_pages_never_import_onebrain_and_the_root_has_no_cache_provider_or_module_level_container():
    for f in (_ROOT / "ui_v3" / "pages").rglob("*.py"):
        assert "services.onebrain" not in f.read_text(encoding="utf-8"), f
    src = (_ROOT / "ui_v3" / "adapters" / "onebrain_bundle.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    assert not re.search(r"lru_cache|cache_data|cache_resource|\bcache\b|@st\.|provider|Provider|\.invoke\(", src.replace("不快取", "").replace("不建立任何 Provider", "").replace("provider=None", "").replace("provider,", "").replace("`provider`", ""))
    for stmt in tree.body:                                                   # 模組層沒有可變容器（dict／list／set）
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None:
            assert not isinstance(stmt.value, (ast.Dict, ast.List, ast.Set, ast.DictComp, ast.ListComp, ast.SetComp)), ast.unparse(stmt)
    top_imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert not any("services" in ast.unparse(n) for n in top_imports)        # 舊樹只在函式內 import


# ───────── V7：AI 關閉（子行程，乾淨的 sys.modules） ─────────
# 註：`services.onebrain.provider_interface`／`provider_types` 是 `evidence_input` 自己 import 的型別定義（抽象介面，不是 Provider 實作），不在禁列；
# 禁的是任何 AI／網路 client 與 `fake_provider`（Provider 實作）；另以 `ai_status ∈ {disabled, no_evidence}` 證明沒有任何 AI 文字路徑被走到。
def test_ai_stays_off_and_no_ai_or_network_client_is_loaded_in_a_clean_process():
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(_ROOT)!r})\n"
        "from ui_v3.adapters import onebrain_bundle as ob\n"
        "s = {}\n"
        "v = ob.real_ai_view(s)\n"
        "assert all(t.ai_status in ('disabled', 'no_evidence') for t in v.topics)\n"
        "ob.session_bundle(s, 'real')\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0] in {'requests','httpx','urllib3','aiohttp','openai','anthropic','yfinance','gspread','socketserver'} "
        "or m in ('google.generativeai', 'google.genai', 'services.onebrain.fake_provider'))\n"
        "print('BAD=' + repr(bad))\n"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-800:]
    assert "BAD=[]" in out.stdout, out.stdout


# ───────── AppTest：session_state 內只有一筆記錄、rerun 沿用同一物件 ─────────
def test_apptest_one_record_per_session_survives_reruns():
    from streamlit.testing.v1 import AppTest
    script = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nimport streamlit as st\nfrom ui_v3.adapters import onebrain_bundle as ob\n"
              "rec = ob.session_bundle(st.session_state, 'real')\n"
              "st.session_state['_ids'] = st.session_state.get('_ids', []) + [id(rec.bundle)]\n")
    at = AppTest.from_string(script, default_timeout=60).run()
    assert not at.exception
    at.run()                                                                  # rerun
    ids = at.session_state["_ids"]
    assert len(ids) == 2 and ids[0] == ids[1]                                 # 沿用同一物件
    assert [k for k in at.session_state.filtered_state if k == ob.SESSION_KEY] == [ob.SESSION_KEY]


# ───────── 實際 caller（`app_preview._render_ai`）只走 root 的 real 路徑：沒有第二條可達的 UI bundle 路徑 ─────────
def _render_ai_script() -> str:
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3.app_preview import _render_ai\n_render_ai()\n"


def test_the_real_caller_uses_only_the_root_real_view_and_no_ui_file_can_build_a_bundle_or_demo_view_on_its_own():
    src = (_ROOT / "ui_v3" / "app_preview.py").read_text(encoding="utf-8")
    fns = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    assert "_onebrain_slice" not in fns and "_onebrain_demo_slot_allowed" not in fns   # 跨頁示範槽讀取已移除
    called = {getattr(c.func, "id", getattr(c.func, "attr", None)) for c in ast.walk(fns["_render_ai_unwired"]) if isinstance(c, ast.Call)}
    assert "real_ai_view" in called and not ({"build_view", "demo_bundle", "view_from_bundle", "admit", "ai_view", "session_bundle"} & called)
    for f in (_ROOT / "ui_v3").rglob("*.py"):                                # 除 root 外，沒有任何檔取用造 bundle／view 的入口
        text = f.read_text(encoding="utf-8")
        if f.name == "onebrain_bundle.py":
            continue
        assert not re.search(r"\b(build_view|demo_bundle|view_from_bundle|real_ai_view)\b", text) or f.name == "app_preview.py", f
    root_src = (_ROOT / "ui_v3" / "adapters" / "onebrain_bundle.py").read_text(encoding="utf-8")
    assert "build_view" not in root_src and "demo_bundle" not in root_src


def test_apptest_real_caller_keeps_one_bundle_across_topic_navigation_and_has_no_state_radio():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    assert not at.exception and len(at.radio) == 0                            # No-Fake：沒有示範狀態單選
    first = at.session_state[ob.SESSION_KEY]
    assert first.mode == "real" and first.bundle.approved == () and first.bundle.refused == ()
    for i, lens in enumerate(ei.LENSES):                                     # 三主題進出：不重建 bundle
        at.button[i].click().run()
        assert not at.exception and at.session_state["ai_demo_topic"] == lens
        at.button[0].click().run()
        assert at.session_state["ai_demo_topic"] is None and len(at.button) == 3
    assert at.session_state[ob.SESSION_KEY] is first
    html = "".join(m.value for m in at.markdown)
    assert "FAKE-C" not in html and 'data-block="refused"' not in html and 'data-concl="partial"' not in html and not _FORBIDDEN.search(html)


def test_apptest_two_real_sessions_hold_separate_bundles():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    b = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    ra, rb = a.session_state[ob.SESSION_KEY], b.session_state[ob.SESSION_KEY]
    assert ra.bundle is not rb.bundle and not a.exception and not b.exception


def test_real_and_non_unwired_mounts_stay_guarded_and_the_page_never_imports_the_root_or_onebrain():
    from ui_v3.shell import registry
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True)
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_REAL)
    tree = ast.parse((_ROOT / "ui_v3" / "pages" / "ai.py").read_text(encoding="utf-8"))
    mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [])}
    assert not any(m.split(".")[0] == "services" or m.endswith("onebrain_bundle") or m.endswith("onebrain_demo") for m in mods), mods   # 頁只吃 view（以 import 判定，不看 docstring）


# ───────── F-G1-1（P #7295187262）：偽造／竄改的 session 記錄不得讓示範證據從 real 車道進入 ─────────
def test_a_forged_real_record_holding_demo_evidence_is_discarded_and_rebuilt_empty():
    s: dict = {}
    forged = ob.SessionBundle("real", None, ob.REAL_VERSION, _demo("0"), content_key=ob.evidence_key(_demo("0")))
    s[ob.SESSION_KEY] = forged                                               # 鍵吻合、內容鍵也自洽，但 real 的包不可能非空
    rec = ob.session_bundle(s, "real")
    assert rec is not forged and rec.bundle.approved == () and rec.bundle.refused == ()
    slices = onebrain_demo.demo_slices(rec.bundle)
    assert all(not slices[sl].approved and slices[sl].status == "insufficient" for sl in _SLUGS)
    assert s[ob.SESSION_KEY] is rec                                          # 偽造記錄已被正式記錄取代


def test_a_real_record_with_only_refused_cards_is_also_discarded():
    s: dict = {}
    quiet = ei.RefusedEvidence(card_id="Q-1", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    only_refused = ei.EvidenceBundle(approved=(), refused=(quiet,))
    s[ob.SESSION_KEY] = ob.SessionBundle("real", None, ob.REAL_VERSION, only_refused, content_key=ob.evidence_key(only_refused))
    assert ob.session_bundle(s, "real").bundle.refused == ()


def test_a_tampered_real_record_whose_content_does_not_match_its_key_is_discarded():
    s: dict = {}
    good = ob.session_bundle(s, "real")
    tampered = ob.SessionBundle(good.mode, good.state_id, good.version, _demo("2"), content_key=good.content_key)       # 內容換成示範包、鍵沒跟著換
    s[ob.SESSION_KEY] = tampered
    rebuilt = ob.session_bundle(s, "real")
    assert rebuilt is not tampered and rebuilt.bundle.refused == () and rebuilt.bundle.approved == () and ob.evidence_key(rebuilt.bundle) == rebuilt.content_key
    s[ob.SESSION_KEY] = ob.SessionBundle(good.mode, good.state_id, good.version, "not a bundle", content_key="x")        # 非 bundle 型別
    assert isinstance(ob.session_bundle(s, "real").bundle, ei.EvidenceBundle)
    s[ob.SESSION_KEY] = ob.SessionBundle("real", "3", good.version, good.bundle, content_key=good.content_key)           # 請求鍵不符（state_id 非 None）
    assert ob.session_bundle(s, "real").state_id is None


def test_an_honest_record_is_still_reused_as_the_same_object():
    s: dict = {}
    first = ob.session_bundle(s, "real")
    assert ob.session_bundle(s, "real") is first and first.content_key == ob.evidence_key(first.bundle)


# ═════════ OneBrain 解釋槽（純 renderer）：產品槽恆為靜態「未啟用」；以下以夾具投影驗 renderer 對真實 slice 形狀的呈現規則（未來有合法 producer 時才會用到） ═════════
import types  # noqa: E402

from ui_v3.pages import onebrain_slot  # noqa: E402

_RAW = re.compile(r"FAKE-|RJ3|rights_unverified|input_inconsistent|nav_window_7d_only|should_never_show|被拒收卡的內容|routing|page_unassigned|duplicate_id")
_NO_NORMAL = re.compile(r"正常|無異常|低風險|高風險|安全|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")


def _vis(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def _slices(state: str):
    bundle = _demo(state)
    return bundle, onebrain_demo.demo_slices(bundle)


def test_the_static_slot_is_byte_identical_when_no_projection_is_given():
    html = onebrain_slot.onebrain_slot_html()
    assert html == onebrain_slot.onebrain_slot_html(None)
    assert 'data-state="disabled"' in html and "data-evidence" not in html and "未啟用" in html
    from ui_v3.pages import exp_lookup
    assert "data-evidence" not in exp_lookup.onebrain_slot_html() and 'data-state="disabled"' in exp_lookup.onebrain_slot_html()


@pytest.mark.parametrize("slug", _SLUGS)
def test_state_0_slot_shows_the_approved_count_of_that_page_from_the_shared_bundle_and_never_raw_codes(slug):
    rec, sl = _slices("0")
    html = onebrain_slot.onebrain_slot_html(sl[slug])
    n = len(sl[slug].approved)
    assert n >= 1 and 'data-state="disabled"' in html and 'data-evidence="available"' in html and 'role="note"' in html
    assert f"{n} 項" in _vis(html) and "未啟用" in _vis(html) and "示範" in _vis(html)                   # 數字取自同一批獲准物件；示範標示不可省
    assert not re.search(r"<(a|button|input|form)\b", html)
    assert not _RAW.search(html) and not _NO_NORMAL.search(_vis(html))
    assert {"FAKE-C1"} <= {a.card_id for a in sl[slug].approved}                                          # 該頁的證據確實來自 session bundle 內的卡


def test_state_0_page_counts_follow_the_fixed_page_map_not_a_shared_total():
    _, sl = _slices("0")
    assert [len(sl[s].approved) for s in _SLUGS] == [1, 2, 1]                                             # market／assets／fund_search 各自的獲准數
    counts = [re.search(r"(\d+) 項", _vis(onebrain_slot.onebrain_slot_html(sl[s]))).group(1) for s in _SLUGS]
    assert counts == ["1", "2", "1"]


def test_state_2_only_the_market_slot_mentions_the_refused_card_and_only_through_fixed_wording():
    bundle, sl = _slices("2")
    mkt = onebrain_slot.onebrain_slot_html(sl["mkt"])
    assert 'data-evidence="available"' in mkt and W_text("onebrain_slot_gap_rights") in _vis(mkt).replace("  ", " ") or W_text("onebrain_slot_gap_rights") in mkt
    for slug in ("ast", "exp"):
        assert W_text("onebrain_slot_gap_rights") not in onebrain_slot.onebrain_slot_html(sl[slug]), slug
    for slug in _SLUGS:
        html = onebrain_slot.onebrain_slot_html(sl[slug])
        assert not _RAW.search(html), slug                                                                # 卡號、原碼、拒收內容都不外露
    assert [r.card_id for r in bundle.refused] == ["FAKE-C3"]


@pytest.mark.parametrize("slug", _SLUGS)
def test_state_3_and_real_slots_are_honest_insufficient_with_the_undetermined_symbol(slug):
    from shared.ui_semantics import rules
    for bundle in (_demo("3"), ob.session_bundle({}, "real").bundle):
        sl = onebrain_demo.demo_slices(bundle)[slug]
        html = onebrain_slot.onebrain_slot_html(sl)
        assert 'data-evidence="insufficient"' in html and 'data-state="disabled"' in html
        assert rules.ENTRIES["undetermined"].symbol in _vis(html) and W_text("onebrain_slot_insufficient") in _vis(html)
        assert " 項" not in _vis(html) and not _NO_NORMAL.search(_vis(html)) and not _RAW.search(html)


def test_unknown_gap_codes_never_reach_the_screen_and_a_non_slice_is_a_loud_type_error():
    fake_item = types.SimpleNamespace(card_id="Z-1", data_gaps=("zzz_unknown_code", "nav_window_7d_only"))
    fake = types.SimpleNamespace(approved=(fake_item,), reason_gaps=lambda lens: ("Z-2:another_unknown",) if lens == "cashflow" else ())
    html = onebrain_slot.onebrain_slot_html(fake)
    assert "zzz_unknown_code" not in html and "another_unknown" not in html and "Z-1" not in html and "Z-2" not in html
    assert W_text("onebrain_slot_gap_other") in html and W_text("onebrain_slot_gap_window") in html
    assert html.count(W_text("onebrain_slot_gap_other")) == 1                                              # 未知碼只歸一句，不逐碼列
    for bad in (object(), "slice", 3, {"approved": ()}):
        with pytest.raises(TypeError):
            onebrain_slot.onebrain_slot_html(bad)


def W_text(key: str) -> str:
    from ui_v3.viewmodels import preview_wording as W
    return W.text(key)


def test_exp_page_does_not_import_the_slot_module_and_rejects_a_malformed_evidence_pair():
    from ui_v3.pages import exp_lookup
    tree = ast.parse((_ROOT / "ui_v3" / "pages" / "exp_lookup.py").read_text(encoding="utf-8"))
    mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    assert not any("onebrain" in m for m in mods), mods                       # 🔍 的 import 白名單不變（原守衛：test_import_allowlists_hold_for_both_files）
    for bad in ("x", ("available",), ("available", 3), ["available", "<b>"], ("weird", "<b>x</b>")):
        with pytest.raises((TypeError, ValueError)):
            exp_lookup.onebrain_slot_html(bad)


def test_exp_slot_keeps_its_own_frame_and_only_adds_the_evidence_block_when_given_a_slice():
    from ui_v3.pages import exp_lookup
    _, sl = _slices("0")
    html = exp_lookup.onebrain_slot_html(onebrain_slot.evidence_parts(sl["exp"]))
    assert html.startswith('<div class="fl-slot" data-block="onebrain-slot" data-state="disabled" data-evidence="available"')
    assert f"{len(sl['exp'].approved)} 項" in _vis(html) and not _RAW.search(html)



# ───────── 產品 caller：🌍／💼 的槽恆走靜態「未啟用」，🔍 沒有槽；沒有任何入口讀示範 bundle ─────────
def test_the_product_callers_pass_no_projection_to_the_slot_and_never_touch_the_bundle_record():
    src = (_ROOT / "ui_v3" / "app_preview.py").read_text(encoding="utf-8")
    fns = {n.name: n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef)}
    for name in ("_render_mkt", "_render_ast_unwired", "_render_exp_unwired"):
        used = {getattr(c.func, "id", getattr(c.func, "attr", None)) for c in ast.walk(fns[name]) if isinstance(c, ast.Call)}
        assert not ({"session_bundle", "projection_or_none", "slice_for", "demo_bundle", "build_view", "view_from_bundle", "admit", "_onebrain_slice"} & used), name
    mkt_render = [c for c in ast.walk(fns["_render_mkt"]) if isinstance(c, ast.Call) and getattr(c.func, "attr", None) == "render"
                  and getattr(c.func.value, "id", None) == "mkt"]
    assert len(mkt_render) == 1 and isinstance(mkt_render[0].args[1], ast.Constant) and mkt_render[0].args[1].value is None   # 🌍 槽參數恆為 None
    slot_render = [c for c in ast.walk(fns["_render_ast_unwired"]) if isinstance(c, ast.Call) and getattr(c.func, "attr", None) == "render"
                   and getattr(c.func.value, "id", None) == "onebrain_slot"]
    assert len(slot_render) == 1 and isinstance(slot_render[0].args[0], ast.Constant) and slot_render[0].args[0].value is None   # 💼 槽參數恆為 None


def test_apptest_ast_unwired_page_renders_exactly_one_static_slot_and_never_writes_the_bundle_record():
    from streamlit.testing.v1 import AppTest
    script = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3.app_preview import _render_ast\n_render_ast()\n"
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception
    html = "".join(m.value for m in at.markdown)
    assert html.count('data-block="onebrain-slot"') == 1 and 'data-state="disabled"' in html and "data-evidence" not in html and not _RAW.search(html)
    assert ob.SESSION_KEY not in at.session_state.filtered_state


def test_apptest_market_page_renders_exactly_one_static_slot_without_evidence_and_stays_operable():
    from streamlit.testing.v1 import AppTest
    script = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(pathlib.Path(__file__).parent)!r})\n"
              "import market_stubs as ms\nfrom ui_v3.adapters import market_page as adapter\nadapter.load = lambda sources: (ms.view(), ms.table())\n"
              "from ui_v3.app_preview import _render_mkt\n_render_mkt()\n")
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception
    html = "".join(m.value for m in at.markdown)
    assert html.count('data-block="onebrain-slot"') == 1 and "data-evidence" not in html and not _RAW.search(html)
    assert ob.SESSION_KEY not in at.session_state.filtered_state            # 🌍 不再建立／讀取任何 OneBrain bundle


def test_apptest_real_exp_page_never_shows_a_slot_and_never_writes_the_bundle_record():
    from streamlit.testing.v1 import AppTest
    script = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3.app_preview import _render_exp\n_render_exp()\n"      # 預設即 unwired（No-Fake）
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception and 'data-block="onebrain-slot"' not in "".join(m.value for m in at.markdown)
    at.text_input[0].set_value("ABC123")
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert 'data-block="onebrain-slot"' not in "".join(m.value for m in at.markdown)
    keys = {k for k in at.session_state.filtered_state if not k.startswith(("fl_", "FormSubmitter:fl_"))}
    assert keys == set(), keys                                                                              # 🔍 不再碰共用根鍵 `ob_bundle`；只有 fl_ 系