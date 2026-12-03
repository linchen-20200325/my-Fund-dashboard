# -*- coding: utf-8 -*-
"""G1 隔離探針：唯一 composition root（`ui_v3/adapters/onebrain_bundle.py`）— 同一份獲准 bundle 供 🤖 頁與三頁投影消費。

驗收（P #7281007623 §二／總管 #7281691143；全部離線、不取數、無 Provider）：
V1′ 非空 demo 證據：🤖 view 所依據的 bundle 與三頁 slice 內的獲准物件 `is` 同一個；拒收內容零洩漏
V2  real＝空包：三頁 slice 皆空、狀態只會是 insufficient、無「正常／無異常」類詞
V3  session 隔離與失效（mode／示範狀態 0–3／輸入版本）；兩個 session 各自一份；模組內無 cache／模組層容器
V4  fail-closed：畸形 page_map／畸形 bundle → None；非契約例外照常上拋
V5  `test_mode=True` 只在 demo adapter；root 的 admit 恰一處且 `test_mode=False`；ui_v3 內 admit( 呼叫點恰 2 處
V7  AI 關閉：全程沒有 Provider；子行程 sys.modules 無 AI／網路 client
⚠️ 本檔**不含**任何守衛修改。`ui_v3_guard_lib`／`test_onebrain_offline_guard` 對新檔 `onebrain_bundle.py` 的放行屬待具名正式授權（不在本檔處理）。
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
from ui_v3.adapters import onebrain_demo  # noqa: E402
from ui_v3.viewmodels import ai_demo as vm  # noqa: E402

_SENTINEL = "should_never_show"
_FORBIDDEN = re.compile(r"無異常|低風險|高風險|安全|正常|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")
_SLUGS = ("mkt", "ast", "exp")


def _proj(bundle):
    p = ob.projection_or_none(bundle)
    assert p is not None
    return p


# ───────── V1′：同一份 bundle、同一批物件（非空 demo 證據；空 real 不是證明） ─────────
def test_ai_view_and_the_three_page_slices_consume_the_same_bundle_object(monkeypatch):
    s: dict = {}
    seen = []
    real = onebrain_demo.view_from_bundle
    monkeypatch.setattr(onebrain_demo, "view_from_bundle", lambda bundle, state: (seen.append(bundle), real(bundle, state))[1])
    view = ob.ai_view(s, "0")
    rec = s[ob.SESSION_KEY]
    assert len(seen) == 1 and seen[0] is rec.bundle                         # 🤖 view 是由 session 內那一份 bundle 組的（沒有另造）
    proj = _proj(rec.bundle)
    assert len(rec.bundle.approved) >= 2
    for slug in _SLUGS:
        sl = ob.slice_for(proj, slug)
        assert sl is not None and sl.approved, slug                          # 三頁各至少一筆獲准證據（不靠空包）
        for lens in ei.LENSES:
            for item in sl.view(lens):
                assert any(item is a for a in rec.bundle.approved)           # 同一個物件，不是複本
    # 🤖 view 的證據文字就是這些同一批物件的文字（兩邊逐字一致）
    notes_in_view = {n for t in view.topics for n in t.evidence_notes}
    notes_in_slices = {str(r.get("note", "")) for slug in _SLUGS for a in ob.slice_for(proj, slug).approved for r in a.support_refs}
    assert notes_in_view and notes_in_view <= notes_in_slices


def test_state_0_1_share_the_same_evidence_but_each_state_gets_its_own_bundle_object():
    s: dict = {}
    r0 = ob.session_bundle(s, "demo", "0")
    assert ob.session_bundle(s, "demo", "0") is r0                           # 同鍵＝沿用同一物件（不重複 admit）
    r1 = ob.session_bundle(s, "demo", "1")
    assert r1 is not r0 and r1.bundle is not r0.bundle                       # 換狀態＝丟棄舊的、重建
    assert [a.card_id for a in r1.bundle.approved] == [a.card_id for a in r0.bundle.approved]


# ───────── 拒收：內容零洩漏、只有固定缺口碼 ─────────
def test_refused_card_content_never_leaks_into_any_slice_or_view_and_only_fixed_gap_codes_remain():
    s: dict = {}
    view = ob.ai_view(s, "2")
    rec = s[ob.SESSION_KEY]
    assert [r.card_id for r in rec.bundle.refused] == ["FAKE-C3"]
    proj = _proj(rec.bundle)
    blob = repr(proj) + repr(view)
    assert _SENTINEL not in blob and "被拒收卡的內容" not in blob
    market = ob.slice_for(proj, "mkt")
    gaps = {g for lens in ei.LENSES for g in market.reason_gaps(lens)}
    assert gaps and all(re.fullmatch(r"FAKE-C3:[a-z_]+", g) for g in gaps)  # 只有「卡號:固定缺口碼」
    for slug in ("ast", "exp"):                                              # 對照沒有指向的頁看不到
        assert all(not ob.slice_for(proj, slug).reason_gaps(l) for l in ei.LENSES)
    assert all(a.card_id != "FAKE-C3" for slug in _SLUGS for a in ob.slice_for(proj, slug).approved)


# ───────── V3：session 隔離與失效 ─────────
def test_switching_state_never_reuses_old_cards_and_the_empty_state_never_borrows_another_bundle():
    s: dict = {}
    r0 = ob.session_bundle(s, "demo", "0")
    r2 = ob.session_bundle(s, "demo", "2")
    assert r2.bundle is not r0.bundle and [r.card_id for r in r2.bundle.refused] == ["FAKE-C3"]
    r3 = ob.session_bundle(s, "demo", "3")
    assert r3.bundle is not r2.bundle and r3.bundle.approved == () and r3.bundle.refused == ()   # 狀態 3＝自己的空包，拒收卡不殘留
    assert all(not ob.slice_for(_proj(r3.bundle), sl).approved for sl in _SLUGS)
    r0b = ob.session_bundle(s, "demo", "0")
    assert r0b is not r0 and r0b.bundle is not r0.bundle                     # 切回 0＝重建（可相等，不可 is 舊物件）
    assert [a.card_id for a in r0b.bundle.approved] == [a.card_id for a in r0.bundle.approved]
    assert set(s) == {ob.SESSION_KEY}                                        # 只存一筆、鍵名固定


def test_mode_and_input_version_changes_invalidate_the_stored_record(monkeypatch):
    s: dict = {}
    d0 = ob.session_bundle(s, "demo", "0")
    real = ob.session_bundle(s, "real")
    assert real is not d0 and real.mode == "real" and real.bundle.approved == () and real.bundle.refused == ()
    assert real.bundle is not d0.bundle
    d0b = ob.session_bundle(s, "demo", "0")
    assert d0b is not d0                                                      # real→demo 也不沿用舊的 demo 卡
    monkeypatch.setattr(onebrain_demo, "DEMO_INPUT_VERSION", "demo-v2")
    d0c = ob.session_bundle(s, "demo", "0")
    assert d0c is not d0b and d0c.version == "demo-v2"                       # 輸入版本變動＝失效重建
    assert ob.session_bundle(s, "demo", "0") is d0c


def test_two_sessions_never_share_a_bundle():
    a, b = {}, {}
    ra, rb = ob.session_bundle(a, "demo", "0"), ob.session_bundle(b, "demo", "0")
    assert ra.bundle is not rb.bundle and a[ob.SESSION_KEY] is ra and b[ob.SESSION_KEY] is rb
    ob.session_bundle(a, "demo", "2")
    assert b[ob.SESSION_KEY] is rb and not rb.bundle.refused                 # 一個 session 切狀態不影響另一個


def test_the_evidence_key_covers_refused_cards_even_when_the_approved_only_fingerprint_is_equal():
    s: dict = {}
    b0, b2 = ob.session_bundle(s, "demo", "0").bundle, ob.session_bundle(s, "demo", "2").bundle
    assert onebrain_demo.view_from_bundle(b0, "0").fingerprint == onebrain_demo.view_from_bundle(b2, "2").fingerprint   # 顯示用指紋只計獲准卡（既有行為，不變）
    assert ob.evidence_key(b0) != ob.evidence_key(b2)                        # 失效／診斷用的鍵含拒收卡
    assert ob.evidence_key(ob.session_bundle(s, "demo", "3").bundle) not in {ob.evidence_key(b0), ob.evidence_key(b2)}
    assert ob.evidence_key(b0) == ob.evidence_key(ob.session_bundle({}, "demo", "0").bundle)     # 決定性


def test_the_evidence_key_changes_when_only_the_refused_cards_differ():
    s: dict = {}
    b0 = ob.session_bundle(s, "demo", "0").bundle
    quiet = ei.RefusedEvidence(card_id="Q-1", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    only_refused_differs = ei.EvidenceBundle(approved=b0.approved, refused=(quiet,))   # 獲准卡與全站缺口都相同，只多一張不帶缺口的拒收卡
    assert only_refused_differs.approved == b0.approved and only_refused_differs.data_gaps == b0.data_gaps
    assert ob.evidence_key(only_refused_differs) != ob.evidence_key(b0)


def test_unknown_mode_or_state_is_rejected_not_guessed_and_does_not_poison_the_session():
    s: dict = {}
    good = ob.session_bundle(s, "demo", "0")
    for bad in (("prod", "0"), ("demo", "9"), ("demo", None)):
        with pytest.raises(ValueError):
            ob.session_bundle(s, *bad)
    assert s[ob.SESSION_KEY] is good                                         # 失敗不改動既有記錄
    s[ob.SESSION_KEY] = "not a record"                                       # session 內被塞入垃圾 → 當作不存在、重建
    assert isinstance(ob.session_bundle(s, "demo", "0"), ob.SessionBundle)


# ───────── V2：real＝空包＝證據不足；fail-closed ─────────
def test_real_mode_is_an_empty_bundle_with_insufficient_slices_and_no_normal_wording():
    s: dict = {}
    rec = ob.session_bundle(s, "real", "3")                                  # 傳入示範狀態也不影響 real
    assert (rec.mode, rec.state_id, rec.version) == ("real", None, "none")
    proj = _proj(rec.bundle)
    for slug in _SLUGS:
        sl = ob.slice_for(proj, slug)
        assert sl.approved == () and sl.status == "insufficient"
        assert all(sl.view(l) == () and sl.reason_gaps(l) == () for l in ei.LENSES)
    assert not _FORBIDDEN.search(repr(proj))
    assert ob.slice_for(proj, "settings") is None and ob.slice_for(proj, "xyz") is None and ob.slice_for(None, "mkt") is None


@pytest.mark.parametrize("bad_map", [
    (("FAKE-C1", ("nope",)),), (("FAKE-C1", ()),), (("", ("market",)),), ((1, ("market",)),), (("FAKE-C1", "market"),),
    (("FAKE-C1", ("market", 3)),), (("FAKE-C1", ["settings"]),), (("FAKE-C1", None),),
])
def test_a_malformed_page_map_degrades_to_none_instead_of_raising(bad_map, monkeypatch):
    monkeypatch.setattr(ob, "_PAGE_MAP", bad_map)                            # 正式簽名不接受 page_map；測試以 monkeypatch 換固定對照
    bundle = ob.session_bundle({}, "demo", "0").bundle
    assert ob.projection_or_none(bundle) is None


def test_the_public_projection_signature_takes_only_the_bundle():
    import inspect
    assert list(inspect.signature(ob.projection_or_none).parameters) == ["bundle"]


def test_a_malformed_bundle_degrades_to_none_but_unrelated_exceptions_propagate(monkeypatch):
    assert ob.projection_or_none(object()) is None                           # TypeError → None
    import services.onebrain.page_slice as ps

    def boom(*_a, **_k):
        raise RuntimeError("not a contract error")
    monkeypatch.setattr(ps, "project_pages", boom)
    with pytest.raises(RuntimeError):
        ob.projection_or_none(ob.session_bundle({}, "demo", "0").bundle)


# ───────── V5／V3：AST 守住「唯一 admit 責任」與無快取 ─────────
def _calls(path: pathlib.Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and (getattr(n.func, "attr", None) == name or getattr(n.func, "id", None) == name)]


def _test_mode_value(call: ast.Call):
    kw = {k.arg: k.value for k in call.keywords}
    return kw["test_mode"].value if isinstance(kw.get("test_mode"), ast.Constant) else "NOT_LITERAL"


def test_admit_responsibility_is_exactly_two_call_sites_and_test_mode_true_lives_only_in_the_demo_adapter():
    files = sorted((_ROOT / "ui_v3").rglob("*.py"))
    sites = [(f.relative_to(_ROOT).as_posix(), c) for f in files for c in _calls(f, "admit")]
    assert sorted(p for p, _ in sites) == ["ui_v3/adapters/onebrain_bundle.py", "ui_v3/adapters/onebrain_demo.py"], sites
    by = {p: _test_mode_value(c) for p, c in sites}
    assert by == {"ui_v3/adapters/onebrain_bundle.py": False, "ui_v3/adapters/onebrain_demo.py": True}
    for f in files:                                                          # `test_mode=True` 字面只出現在 demo adapter
        src = f.read_text(encoding="utf-8")
        has_true = any(isinstance(n, ast.keyword) and n.arg == "test_mode" and isinstance(n.value, ast.Constant) and n.value.value is True
                       for n in ast.walk(ast.parse(src)))
        assert has_true == (f.name == "onebrain_demo.py"), f


def test_pages_never_import_onebrain_and_the_root_has_no_cache_provider_or_module_level_container():
    for f in (_ROOT / "ui_v3" / "pages").rglob("*.py"):
        assert "services.onebrain" not in f.read_text(encoding="utf-8"), f
    src = (_ROOT / "ui_v3" / "adapters" / "onebrain_bundle.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    assert not re.search(r"lru_cache|cache_data|cache_resource|\bcache\b|@st\.|provider|Provider|\.invoke\(", src.replace("不快取", "").replace("不建立任何 Provider", ""))
    for stmt in tree.body:                                                   # 模組層沒有可變容器（dict／list／set）
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)) and stmt.value is not None:
            assert not isinstance(stmt.value, (ast.Dict, ast.List, ast.Set, ast.DictComp, ast.ListComp, ast.SetComp)), ast.unparse(stmt)
    top_imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert not any("services" in ast.unparse(n) for n in top_imports)        # 舊樹只在函式內 import


# ───────── V7：AI 關閉（子行程，乾淨的 sys.modules） ─────────
# 註：`services.onebrain.provider_interface`／`provider_types` 是 `evidence_input` 自己 import 的型別定義（抽象介面，不是 Provider 實作），不在禁列；
# 禁的是任何 AI／網路 client 與 `fake_provider`（Provider 實作）；另以 `ai_status ∈ {disabled, error, no_evidence}` 證明沒有任何 AI 文字路徑被走到。
def test_ai_stays_off_and_no_ai_or_network_client_is_loaded_in_a_clean_process():
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(_ROOT)!r})\n"
        "from ui_v3.adapters import onebrain_bundle as ob\n"
        "s = {}\n"
        "for st in ('0', '1', '2', '3'):\n"
        "    v = ob.ai_view(s, st)\n"
        "    assert all(t.ai_status in ('disabled', 'error', 'no_evidence') for t in v.topics), st\n"
        "ob.session_bundle(s, 'real')\n"
        "bad = sorted(m for m in sys.modules if m.split('.')[0] in {'requests','httpx','urllib3','aiohttp','openai','anthropic','yfinance','gspread','socketserver'} "
        "or m in ('google.generativeai', 'google.genai', 'services.onebrain.fake_provider'))\n"
        "print('BAD=' + repr(bad))\n"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr[-800:]
    assert "BAD=[]" in out.stdout, out.stdout


# ───────── AppTest：session_state 內只有一筆記錄、rerun 沿用同一物件、切狀態重建 ─────────
def test_apptest_one_record_per_session_survives_reruns_and_state_switches():
    from streamlit.testing.v1 import AppTest
    script = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nimport streamlit as st\nfrom ui_v3.adapters import onebrain_bundle as ob\n"
              "state = st.radio('s', ['0', '2', '3'], key='w')\nrec = ob.session_bundle(st.session_state, 'demo', state)\n"
              "st.session_state['_ids'] = st.session_state.get('_ids', []) + [id(rec.bundle)]\n")
    at = AppTest.from_string(script, default_timeout=60).run()
    assert not at.exception
    at.run()                                                                  # 同狀態 rerun
    ids = at.session_state["_ids"]
    assert len(ids) == 2 and ids[0] == ids[1]                                 # 沿用同一物件
    at.radio[0].set_value("2").run()
    assert at.session_state["_ids"][-1] != ids[0] and not at.exception        # 換狀態＝新物件
    assert [k for k in at.session_state.filtered_state if k == ob.SESSION_KEY] == [ob.SESSION_KEY]


#: 舊示範路徑的明示模式（預設已改 unwired＝No-Fake；以下測試守的是**舊示範 bundle 路徑**，所以必須明示；待舊路徑刪除時一併退役）。
_LEGACY = ("import ui_v3.app_preview as _A\n_A.AST_SOURCE_MODE = 'offline_demo'\n_A.AI_SOURCE_MODE = 'offline_demo'\n_A.EXP_SOURCE_MODE = 'fake_preview'\n")


# ───────── 實際 offline_demo caller（`app_preview._render_ai`）改走 root（總管 #7293575023）：沒有第二條可達的 UI bundle 路徑 ─────────
def _render_ai_script() -> str:
    return (f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\n{_LEGACY}from ui_v3.app_preview import _render_ai\n_render_ai()\n")


def test_the_real_offline_demo_caller_uses_the_root_and_no_ui_file_can_build_a_bundle_on_its_own():
    src = (_ROOT / "ui_v3" / "app_preview.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_render_ai")
    called = {getattr(c.func, "id", getattr(c.func, "attr", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert "ai_view" in called and not ({"build_view", "demo_bundle", "view_from_bundle", "admit"} & called)
    imported = {m for n in ast.walk(fn) if isinstance(n, ast.ImportFrom) for m in [n.module or ""]}
    assert "ui_v3.adapters.onebrain_bundle" in imported and "ui_v3.adapters.onebrain_demo" not in imported
    for f in (_ROOT / "ui_v3").rglob("*.py"):                                # 除 adapters 的兩個檔外，沒有任何檔取用造 bundle／view 的入口
        text = f.read_text(encoding="utf-8")
        if f.name in ("onebrain_demo.py", "onebrain_bundle.py"):
            continue
        assert not re.search(r"\b(build_view|demo_bundle|view_from_bundle)\b", text), f
    root_src = (_ROOT / "ui_v3" / "adapters" / "onebrain_bundle.py").read_text(encoding="utf-8")
    assert "build_view" not in root_src                                      # root 不用相容入口；它只在測試／非 UI 用途存在


def test_apptest_real_caller_state_cycle_builds_exactly_one_bundle_per_state_change_and_topics_return(monkeypatch):
    from streamlit.testing.v1 import AppTest
    builds = []
    real = onebrain_demo.demo_bundle
    monkeypatch.setattr(onebrain_demo, "demo_bundle", lambda state: (builds.append(state), real(state))[1])
    at = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    assert not at.exception and builds == ["0"]
    first = at.session_state[ob.SESSION_KEY]
    for i, lens in enumerate(ei.LENSES):                                     # 三主題進出：不重建 bundle
        at.button[i].click().run()
        assert not at.exception and at.session_state["ai_demo_topic"] == lens
        at.button[0].click().run()
        assert at.session_state["ai_demo_topic"] is None and len(at.button) == 3
    assert builds == ["0"] and at.session_state[ob.SESSION_KEY] is first
    at.radio[0].set_value("2").run()
    assert not at.exception and builds == ["0", "2"] and "FAKE-C3" in "".join(m.value for m in at.markdown)
    second = at.session_state[ob.SESSION_KEY]
    assert second is not first and second.state_id == "2" and [r.card_id for r in second.bundle.refused] == ["FAKE-C3"]
    at.radio[0].set_value("3").run()
    third = at.session_state[ob.SESSION_KEY]
    html = "".join(m.value for m in at.markdown)
    assert builds == ["0", "2", "3"] and third.bundle.approved == () and third.bundle.refused == ()
    assert 'data-block="refused"' not in html and "FAKE-C3" not in html and 'data-concl="partial"' not in html   # 拒收卡不殘留、空包＝證據不足
    at.radio[0].set_value("0").run()
    fourth = at.session_state[ob.SESSION_KEY]
    assert builds == ["0", "2", "3", "0"] and fourth is not first and fourth.bundle is not first.bundle        # 切回 0＝重建，不沿用舊物件
    assert 'data-concl="partial"' in "".join(m.value for m in at.markdown)
    for i, lens in enumerate(ei.LENSES):                                     # 切回後三主題仍可進出
        at.button[i].click().run()
        assert not at.exception and at.session_state["ai_demo_topic"] == lens
        at.button[0].click().run()


def test_apptest_two_real_sessions_hold_separate_bundles_and_the_page_view_comes_from_the_session_record():
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    b = AppTest.from_string(_render_ai_script(), default_timeout=60).run()
    ra, rb = a.session_state[ob.SESSION_KEY], b.session_state[ob.SESSION_KEY]
    assert ra.bundle is not rb.bundle
    a.radio[0].set_value("2").run()
    assert b.session_state[ob.SESSION_KEY] is rb and a.session_state[ob.SESSION_KEY].state_id == "2"
    # 畫面上的證據文字＝該 session 記錄那一份 bundle 的證據（同一物件經 view 組裝；沒有另一份）
    rec = a.session_state[ob.SESSION_KEY]
    notes = {str(r.get("note", "")) for item in rec.bundle.approved for r in item.support_refs}
    html = "".join(m.value for m in a.markdown)
    a.button[0].click().run()
    detail = "".join(m.value for m in a.markdown)
    assert notes and any(n in detail or n in html for n in notes)


def test_real_and_non_demo_mounts_stay_guarded_and_the_page_never_imports_the_root_or_onebrain():
    from ui_v3.shell import registry
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True)
    with pytest.raises(ValueError):
        registry.PageSlot("ai", "🤖 AI 投資總結", True, data_mode=registry.DATA_MODE_REAL)
    tree = ast.parse((_ROOT / "ui_v3" / "pages" / "ai.py").read_text(encoding="utf-8"))
    mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [])}
    assert not any(m.split(".")[0] == "services" or m.endswith("onebrain_bundle") or m.endswith("onebrain_demo") for m in mods), mods   # 頁只吃 view（以 import 判定，不看 docstring）


# ───────── F-G1-1（P #7295187262）：偽造／竄改的 session 記錄不得讓示範證據從 real 車道進入投影 ─────────
def _demo_bundle_with_cards():
    return ob.session_bundle({}, "demo", "0").bundle


def test_a_forged_real_record_holding_demo_evidence_is_discarded_and_rebuilt_empty():
    s: dict = {}
    forged = ob.SessionBundle("real", None, ob.REAL_VERSION, _demo_bundle_with_cards(), content_key=ob.evidence_key(_demo_bundle_with_cards()))
    s[ob.SESSION_KEY] = forged                                               # 鍵吻合、內容鍵也自洽，但 real 的包不可能非空
    rec = ob.session_bundle(s, "real")
    assert rec is not forged and rec.bundle.approved == () and rec.bundle.refused == ()
    proj = _proj(rec.bundle)
    assert all(not ob.slice_for(proj, sl).approved and ob.slice_for(proj, sl).status == "insufficient" for sl in _SLUGS)
    assert s[ob.SESSION_KEY] is rec                                          # 偽造記錄已被正式記錄取代


def test_a_real_record_with_only_refused_cards_is_also_discarded():
    s: dict = {}
    quiet = ei.RefusedEvidence(card_id="Q-1", reason_codes=(ei.REASON_INCONSISTENT,), rights_detail=(), data_gaps=(), lens=())
    only_refused = ei.EvidenceBundle(approved=(), refused=(quiet,))
    s[ob.SESSION_KEY] = ob.SessionBundle("real", None, ob.REAL_VERSION, only_refused, content_key=ob.evidence_key(only_refused))
    assert ob.session_bundle(s, "real").bundle.refused == ()


def test_a_tampered_demo_record_whose_content_does_not_match_its_key_is_discarded():
    s: dict = {}
    good = ob.session_bundle(s, "demo", "0")
    other = ob.session_bundle({}, "demo", "2").bundle
    tampered = ob.SessionBundle(good.mode, good.state_id, good.version, other, content_key=good.content_key)            # 內容換成別狀態的包、鍵沒跟著換
    s[ob.SESSION_KEY] = tampered
    rebuilt = ob.session_bundle(s, "demo", "0")
    assert rebuilt is not tampered and rebuilt.bundle.refused == () and ob.evidence_key(rebuilt.bundle) == rebuilt.content_key
    s[ob.SESSION_KEY] = ob.SessionBundle(good.mode, good.state_id, good.version, "not a bundle", content_key="x")      # 非 bundle 型別
    assert isinstance(ob.session_bundle(s, "demo", "0").bundle, ei.EvidenceBundle)


def test_an_honest_record_is_still_reused_as_the_same_object():
    s: dict = {}
    for mode, st in (("demo", "0"), ("demo", "2"), ("demo", "3"), ("real", None)):
        first = ob.session_bundle(s, mode, st)
        assert ob.session_bundle(s, mode, st) is first and first.content_key == ob.evidence_key(first.bundle)


# ═════════ 三頁解釋槽消費同一 session bundle 的頁投影（總管 #7296239651；offline_demo；PENDING 字樣，非正式版面批准） ═════════
import types  # noqa: E402

from ui_v3.pages import onebrain_slot  # noqa: E402

_RAW = re.compile(r"FAKE-|RJ3|rights_unverified|input_inconsistent|nav_window_7d_only|should_never_show|被拒收卡的內容|routing|page_unassigned|duplicate_id")
_NO_NORMAL = re.compile(r"正常|無異常|低風險|高風險|安全|買進|賣出|加碼|減碼|持有|停損|(?<!行動)建議|保證|必漲|必跌|(?<!非)預測")


def _vis(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def _slices(state: str, session=None):
    s = {} if session is None else session
    rec = ob.session_bundle(s, "demo", state)
    proj = _proj(rec.bundle)
    return rec, {slug: ob.slice_for(proj, slug) for slug in _SLUGS}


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
    rec, sl = _slices("2")
    mkt = onebrain_slot.onebrain_slot_html(sl["mkt"])
    assert 'data-evidence="available"' in mkt and W_text("onebrain_slot_gap_rights") in _vis(mkt).replace("  ", " ") or W_text("onebrain_slot_gap_rights") in mkt
    for slug in ("ast", "exp"):
        assert W_text("onebrain_slot_gap_rights") not in onebrain_slot.onebrain_slot_html(sl[slug]), slug
    for slug in _SLUGS:
        html = onebrain_slot.onebrain_slot_html(sl[slug])
        assert not _RAW.search(html), slug                                                                # 卡號、原碼、拒收內容都不外露
    assert [r.card_id for r in rec.bundle.refused] == ["FAKE-C3"]


@pytest.mark.parametrize("slug", _SLUGS)
def test_state_3_and_real_slots_are_honest_insufficient_with_the_undetermined_symbol(slug):
    from shared.ui_semantics import rules
    for rec in (ob.session_bundle({}, "demo", "3"), ob.session_bundle({}, "real")):
        sl = ob.slice_for(_proj(rec.bundle), slug)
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


# ───────── 實際 caller：app_preview 的三頁都只經 `_onebrain_slice`（唯一入口），沒有第二條造 bundle 的路徑 ─────────
def test_the_three_real_callers_obtain_their_slice_only_through_the_single_helper():
    src = (_ROOT / "ui_v3" / "app_preview.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name, slug in (("_render_mkt", "mkt"), ("_render_ast", "ast"), ("_render_exp", "exp")):
        calls = [c for c in ast.walk(fns[name]) if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "_onebrain_slice"]
        assert len(calls) == 1 and calls[0].args[0].value == slug, name
        used = {getattr(c.func, "id", getattr(c.func, "attr", None)) for c in ast.walk(fns[name]) if isinstance(c, ast.Call)}
        assert not ({"session_bundle", "projection_or_none", "demo_bundle", "build_view", "view_from_bundle", "admit"} & used), name
    helper = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fns["_onebrain_slice"]) if isinstance(c, ast.Call)}
    assert {"session_bundle", "projection_or_none", "slice_for"} <= helper and not ({"demo_bundle", "build_view", "admit"} & helper)


def _helper_script(body: str) -> str:
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\n{_LEGACY}import streamlit as st\nfrom ui_v3 import app_preview as A\nfrom ui_v3.adapters import onebrain_bundle as ob\n{body}\n"


def test_apptest_the_helper_serves_the_same_bundle_to_all_three_pages_and_follows_the_robot_state(monkeypatch):
    from streamlit.testing.v1 import AppTest
    builds = []
    real = onebrain_demo.demo_bundle
    monkeypatch.setattr(onebrain_demo, "demo_bundle", lambda state: (builds.append(state), real(state))[1])
    body = ("state = st.session_state.get('ai_demo_state', '0')\n"
            "sl = {s: A._onebrain_slice(s) for s in ('mkt', 'ast', 'exp')}\n"
            "rec = st.session_state[ob.SESSION_KEY]\n"
            "st.session_state['_same'] = all(any(i is a for a in rec.bundle.approved) for v in sl.values() for i in v.approved)\n"
            "st.session_state['_counts'] = [len(v.approved) for v in sl.values()]\n")
    at = AppTest.from_string(_helper_script(body), default_timeout=60).run()
    assert not at.exception and at.session_state["_same"] is True and at.session_state["_counts"] == [1, 2, 1] and builds == ["0"]
    for state, counts in (("2", [1, 2, 1]), ("3", [0, 0, 0]), ("0", [1, 2, 1])):                      # 跟著 🤖 的既有 KEY_STATE（0→2→3→0）
        at.session_state["ai_demo_state"] = state
        at.run()
        assert not at.exception and at.session_state["_counts"] == counts and at.session_state[ob.SESSION_KEY].state_id == state
    assert builds == ["0", "2", "3", "0"]                                                                  # 每次換狀態恰一次建構，三頁共用
    at.session_state["ai_demo_state"] = "9"                                                                # 非法狀態值→沿既有預設，不丟例外、不猜
    at.run()
    assert not at.exception and at.session_state[ob.SESSION_KEY].state_id == "0"


def test_apptest_two_sessions_never_share_the_page_slices():
    from streamlit.testing.v1 import AppTest
    body = "st.session_state['_id'] = id(A._onebrain_slice('mkt'))\nst.session_state['_bid'] = id(st.session_state[ob.SESSION_KEY].bundle)\n"
    a = AppTest.from_string(_helper_script(body), default_timeout=60).run()
    b = AppTest.from_string(_helper_script(body), default_timeout=60).run()
    assert not a.exception and not b.exception and a.session_state["_bid"] != b.session_state["_bid"]


def test_apptest_real_ast_page_renders_the_evidence_slot_and_follows_state_changes():
    from streamlit.testing.v1 import AppTest
    script = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\n{_LEGACY}from ui_v3.app_preview import _render_ast\n_render_ast()\n"
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception
    html = "".join(m.value for m in at.markdown)
    assert html.count('data-block="onebrain-slot"') == 1 and 'data-evidence="available"' in html and "2 項" in _vis(html)
    for state, expect in (("3", 'data-evidence="insufficient"'), ("2", 'data-evidence="available"'), ("0", 'data-evidence="available"')):
        at.session_state["ai_demo_state"] = state
        at.run()
        html = "".join(m.value for m in at.markdown)
        assert not at.exception and html.count('data-block="onebrain-slot"') == 1 and expect in html and not _RAW.search(html), state


def test_apptest_real_market_page_renders_exactly_one_slot_with_its_own_count_and_stays_operable():
    from streamlit.testing.v1 import AppTest
    script = (f"import sys\nsys.path.insert(0, {str(_ROOT)!r}); sys.path.insert(0, {str(pathlib.Path(__file__).parent)!r})\n"
              "import market_stubs as ms\nfrom ui_v3.adapters import market_page as adapter\nadapter.load = lambda sources: (ms.view(), ms.table())\n"
              + _LEGACY + "from ui_v3.app_preview import _render_mkt\n_render_mkt()\n")
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception
    html = "".join(m.value for m in at.markdown)
    assert html.count('data-block="onebrain-slot"') == 1 and 'data-evidence="available"' in html and "1 項" in _vis(html) and not _RAW.search(html)
    at.session_state["ai_demo_state"] = "3"
    at.run()
    html = "".join(m.value for m in at.markdown)
    assert not at.exception and 'data-evidence="insufficient"' in html and html.count('data-block="onebrain-slot"') == 1


def test_apptest_real_exp_page_shows_the_slot_only_in_the_nav_case_as_before():
    from streamlit.testing.v1 import AppTest
    script = f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\n{_LEGACY}from ui_v3.app_preview import _render_exp\n_render_exp()\n"
    at = AppTest.from_string(script, default_timeout=90).run()
    assert not at.exception and 'data-block="onebrain-slot"' not in "".join(m.value for m in at.markdown)   # 尚未查詢＝沒有槽（原條件不變）
    at.text_input[0].set_value("FAKE-ZZC3A")
    at.button[0].click().run()
    html = "".join(m.value for m in at.markdown)
    assert not at.exception, at.exception
    slots = [m.value for m in at.markdown if 'data-block="onebrain-slot"' in m.value]                       # 只檢查槽自己那段（卡片本身的 FAKE 卡號是頁自己的合法內容）
    assert len(slots) == 1 and html.count('data-block="onebrain-slot"') == len(slots)
    for slot in slots:                                                                                      # NAV 案例才有槽；有就必為證據面且不外露原碼
        assert 'data-evidence="available"' in slot and not _RAW.search(slot)
    keys = {k for k in at.session_state.filtered_state if not k.startswith(("fl_", "FormSubmitter:fl_"))}
    assert keys <= {ob.SESSION_KEY}, keys                                                                  # 🔍 只多了共用根鍵 `ob_bundle`（原「只有 fl_ 系」不變量的新版；原測試待具名授權放行此鍵）
