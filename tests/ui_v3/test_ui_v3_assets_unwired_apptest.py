# -*- coding: utf-8 -*-
"""💼 我的資產「非 FAKE 安全分支」（資料來源尚未接線；總管 #7303251368 F2 前置）的守衛。

固定的事實（皆有負控）：
1. `unwired_envelope()` 是純常數封包：零 I/O、零 import、不碰載入端 adapter（既有守衛：ui_v3 內任何檔都不得引用它），形狀固定（blocked＋`holding_source_not_wired`＋四項設定 `not_wired`＋沒有證據）；
2. 畫面**只**說「資料來源尚未接線」：不是「沒有 Active」、不是「讀取失敗」、不是「沒有持倉」、沒有任何 0／件數／金額／持倉列／設定值／示範標示；
3. 與市值基準 blocked（`not_read`）是兩件事：原因碼與畫面字不同；封包自相矛盾（not_wired 與其他欄位混用）一律 `ValueError`；
4. OneBrain 槽恆走靜態「未啟用」預設（即使 session 內已有示範 bundle）：不顯示任何合成證據；
5. 預設模式 `offline_demo` 不變（示範橫幅／頁尾仍在）；未知模式 Fail Loud，不退回任何取數路徑。
⚠️ AppTest 不載入瀏覽器 CSS；390／1280 版面見瀏覽器實測（NOT 本檔）。這不是 Cloud／真機驗證（NOT VERIFIED）。
"""
from __future__ import annotations

import ast
import pathlib
import re
import subprocess
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path.insert(0, str(_HERE))

streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from test_ui_v3_settings_health_page import Env, md  # noqa: E402
from test_ui_v3_no_engineering_leak_guard import _Visible  # noqa: E402

from ui_v3 import app_preview  # noqa: E402
from ui_v3.adapters import assets_page as page_adapter  # noqa: E402
from ui_v3.adapters import onebrain_bundle as ob  # noqa: E402
from ui_v3.pages import assets, onebrain_slot  # noqa: E402
from ui_v3.viewmodels import assets_page as vm  # noqa: E402
from ui_v3.viewmodels import preview_wording as W  # noqa: E402

_NOT_WIRED_TEXT = "資料來源尚未接線：這裡沒有讀取任何持倉或設定，也不是未登入或讀取失敗"   # 逐字（暫行字樣；改字必須同步改本常數）
_EXPECTED_PRIMITIVE = {   # 硬編碼的預期封包（不從被測模組推導）
    "schema_version": 1, "status": "blocked", "blocked_reason": "holding_source_not_wired", "problems": [],
    "settings_status": {"alo_basis": "not_wired", "alo_target_weights": "not_wired", "alo_tolerance_pp": "not_wired", "alo_bucket_names": "not_wired"},
    "holding_failure_code": None, "chart_claim": "withheld_pending_approval", "evidence": None,
}


def _vis(html: str) -> str:
    p = _Visible()
    p.feed(html)
    return " ".join(p.parts)


def _script(mode: str) -> str:
    """AppTest 的 `from_file` 會把 app_preview.py 當全新腳本執行（模組常數改不到）；改用「import 模組、設常數、跑 main()」的腳本。"""
    ai = "app_preview.AI_SOURCE_MODE = 'offline_demo'\n" if mode == "offline_demo" else ""      # 舊示範槽需要 🤖 也是示範（預設已是 unwired，必須明示）
    return f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview.AST_SOURCE_MODE = {mode!r}\n{ai}app_preview.main()\n"


def _env(monkeypatch):
    """先登記還原模組常數；把所有「會讀資料」的入口換成地雷（呼叫一次就記錄），測完必須一次都沒被碰。"""
    monkeypatch.setattr(app_preview, "AST_SOURCE_MODE", app_preview.AST_SOURCE_MODE)
    touched = []
    import ui_v3.adapters.assets_source as source
    monkeypatch.setattr(source, "load", lambda *a, **k: touched.append("load") or (_ for _ in ()).throw(AssertionError("load called")))
    monkeypatch.setattr(source, "l2_reads", lambda *a, **k: touched.append("l2_reads") or (_ for _ in ()).throw(AssertionError("l2_reads called")))
    import ui_v3.adapters.assets_demo_envelope as demo_env
    monkeypatch.setattr(demo_env, "demo_envelope", lambda: touched.append("demo_envelope") or (_ for _ in ()).throw(AssertionError("demo used")))
    return Env(monkeypatch), touched


# ───────── 1. 純常數封包 ─────────

_REASON, _MARKET_REASON = "holding_source_not_wired", "market_basis_assembly_not_available_in_preview"


def test_unwired_envelope_is_exactly_the_hardcoded_primitive_and_a_fresh_dict_each_time():
    e = page_adapter.unwired_envelope()
    assert e == _EXPECTED_PRIMITIVE
    e["status"] = "changed"
    e["settings_status"]["alo_basis"] = "set"
    assert page_adapter.unwired_envelope() == _EXPECTED_PRIMITIVE                          # 呼叫端改動不污染下一次
    assert page_adapter._BLOCKED_NOT_WIRED == _REASON != _MARKET_REASON and page_adapter._SETTING_NOT_WIRED == vm.SETTING_NOT_WIRED == "not_wired"


def test_unwired_envelope_is_pure_no_calls_no_imports_and_the_loader_is_not_referenced():
    src = (_ROOT / "ui_v3/adapters/assets_page.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "unwired_envelope")
    assert not [n for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom, ast.Call))]   # 沒有任何呼叫、沒有 import
    assert "assets_source" not in {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}


def test_importing_the_branch_modules_loads_no_data_stack():
    code = ("import sys\nfrom ui_v3.adapters.assets_page import build_assets_page, unwired_envelope\nfrom ui_v3.pages import assets\n"
            "assets.page_html(build_assets_page(unwired_envelope()))\n"
            "bad=[m for m in ('pandas','numpy','requests','gspread','yfinance','streamlit','infra','repositories','services') if m in sys.modules]\nprint(bad)\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=_ROOT, capture_output=True, text=True, env={"PYTHONPATH": str(_ROOT), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]", out.stdout


# ───────── 2. 畫面事實 ─────────

def _model():
    return page_adapter.build_assets_page(page_adapter.unwired_envelope())


def test_model_is_the_not_wired_state_without_inventing_any_value():
    m = _model()
    assert m.a00.source_state == vm.SRC_NOT_WIRED and m.a00.status_key is None and m.a00.cause_key is None and m.a00.failure_code is None
    assert m.a10.entry is None and m.a50.state == vm.A50_STATUS_ONLY and m.a50.rows == ()
    assert all(c.value is None for c in m.a20.cells)
    assert m.a60.skipped_tab_count is None and m.a60.skipped_row_count is None               # 沒讀＝不知道，不是 0
    assert {s.state for s in m.a52.settings} == {vm.SETTING_NOT_WIRED} and m.a10.basis_state == vm.SETTING_NOT_WIRED and m.a10.basis_value is None
    assert [c.cause_key for c in m.a10.missing.causes] == [vm.CAUSE_SAME_AS_SOURCE_STATUS]   # 只有「引用 A00」；不聲稱計算口徑／有持倉可看
    assert not page_adapter.provisional_holding_entry_available(page_adapter.unwired_envelope())


def test_rendered_page_says_only_not_wired_and_makes_no_claim_it_cannot_support():
    html = assets.page_html(_model())
    text = _vis(html)
    assert 'data-source-state="not_wired"' in html and _NOT_WIRED_TEXT in text and text.count(_NOT_WIRED_TEXT) >= 2
    remainder = text.replace(_NOT_WIRED_TEXT, "")                                           # 唯一允許出現「未登入／讀取失敗」的地方是那句否定說明
    for forbidden in ("未登入", "讀取失敗", "尚未選定", "沒有有效持倉", "已讀完", "部分略過", "示範", "FAKE", "PREVIEW", "成本", "TWD", "USD", "%", "計算口徑",
                      "已有持倉"):
        assert forbidden not in remainder, forbidden
    for forbidden_attr in ('data-status-key="fetch_failed"', "data-row=", 'data-field="', 'data-source-state="not_selected"', 'data-source-state="not_read"',
                           'data-source-state="read_failed"', 'data-a60-state="read_failed"', 'data-a60-state="complete_no_rows"'):
        assert forbidden_attr not in html, forbidden_attr
    assert not re.search(r"\d", re.sub(r"(data|aria)-[a-z0-9-]+=\"[^\"]*\"|class=\"[^\"]*\"|<style>.*?</style>", "", html, flags=re.S)), "不得出現任何數字（0／件數／金額）"
    assert html.count('data-status-key="missing"') >= 7                                      # A10 原因＋基準、A20 四格、A60 兩個件數皆為「資料未備」
    assert 'data-a60-state="undetermined"' in html
    spec = re.search(r'<div class="uv3-row" data-a10="spec">(.*?)</div>', html, re.S).group(1)    # 基準一列：沒讀＝資料未備；不是「未設定」「已設定」「讀取失敗」
    assert 'data-status-key="missing"' in spec and "user_param_unset" not in html and "未設定" not in text


def test_it_is_not_the_market_basis_blocked_screen_and_not_the_demo_screen():
    not_wired = assets.page_html(_model())
    market = assets.page_html(page_adapter.build_assets_page(
        {**_EXPECTED_PRIMITIVE, "blocked_reason": _MARKET_REASON,
         "settings_status": {k: "set" for k in _EXPECTED_PRIMITIVE["settings_status"]}}))
    assert 'data-source-state="not_read"' in market and 'data-source-state="not_read"' not in not_wired
    assert "計算口徑" in _vis(market) and _NOT_WIRED_TEXT not in _vis(market) and "計算口徑" not in _vis(not_wired)


# ───────── 3. 封包自相矛盾 → ValueError ─────────

@pytest.mark.parametrize("mutate", [
    lambda e: e.update(status="evaluated"),
    lambda e: e["settings_status"].update(alo_basis="set"),
    lambda e: e["settings_status"].update(alo_bucket_names="unset"),
    lambda e: e.update(problems=["no_active_source"]),
    lambda e: e.update(holding_failure_code="timeout"),
    lambda e: e.update(evidence={"source": {}, "holdings": [], "source_coverage": {}}),
])
def test_contradictory_not_wired_envelopes_are_rejected_not_rendered(mutate):
    env = page_adapter.unwired_envelope()
    mutate(env)
    with pytest.raises(ValueError):
        page_adapter.build_assets_page(env)


def test_not_wired_setting_state_is_rejected_under_any_other_reason():
    for reason in (_MARKET_REASON, "something_else"):
        env = {**_EXPECTED_PRIMITIVE, "blocked_reason": reason}
        with pytest.raises(ValueError):
            page_adapter.build_assets_page(env)
    ok = {**_EXPECTED_PRIMITIVE, "blocked_reason": _MARKET_REASON, "settings_status": {k: "set" for k in _EXPECTED_PRIMITIVE["settings_status"]}}
    assert page_adapter.build_assets_page(ok).a00.source_state == vm.SRC_NOT_READ


def test_vm_rejects_not_wired_misuse():
    with pytest.raises(ValueError):
        vm.A00Status(vm.SRC_NOT_WIRED, "undetermined")                                       # 狀態鍵必須是 None（不借用「無法判定」的已核准符號）
    with pytest.raises(ValueError):
        vm.A00Status(vm.SRC_NOT_WIRED, None, cause_key="basis_not_approved")                 # cause_key 只有 not_read 可有
    assert vm.a00_status_key_of(vm.SRC_NOT_WIRED) is None and vm.SRC_NOT_WIRED in vm.NO_ROWS_SOURCE_STATES
    assert vm.pending_wording("a00_not_wired").text == _NOT_WIRED_TEXT and "a00_not_wired_wording" in vm.PROVISIONAL_KEYS


# ───────── 4. AppTest：真流程 ─────────

def _seeded_session(env, mode):
    at = env.session(_script(mode))
    at.session_state["ob_bundle"] = ob.session_bundle({}, "demo", "0")                     # session 內已有示範 bundle：unwired 仍不得顯示
    return at


def test_apptest_unwired_mode_page_flow_reads_nothing_shows_not_wired_and_static_onebrain_slot(monkeypatch):
    env, touched = _env(monkeypatch)
    at = env.visit(_seeded_session(env, "unwired"), "ast")
    assert not at.exception, at.exception
    text = md(at)
    assert touched == [] and env.calls == 0                                                 # 沒讀、沒取數、沒用示範封包、沒取市場資料
    assert 'data-source-state="not_wired"' in text and _NOT_WIRED_TEXT in _vis(text)
    assert W.text("ast_demo_banner") not in text and W.text("ast_demo_footer") not in text and W.text("ast_demo_limit_note") not in text
    assert onebrain_slot.onebrain_slot_html(None) in text                                   # 靜態「未啟用」槽（逐字）
    assert "FAKE" not in text and "data-row=" not in text and "fetch_failed" not in text
    keys = set(at.session_state.filtered_state)
    assert keys <= {"ob_bundle", "pg"} or all(k in ("ob_bundle",) or not k.startswith(("assets", "ast_", "holding")) for k in keys), keys   # 不寫任何持倉／資產鍵


def test_apptest_unwired_slot_is_static_while_the_demo_slot_reads_the_session_bundle(monkeypatch):
    # 負控：同一個 session（內有示範 bundle）在 offline_demo 模式的槽**不是**靜態槽；unwired 模式的槽恆為靜態槽。兩者不同＝「unwired 忽略 session bundle」可被偵測。
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AST_SOURCE_MODE", app_preview.AST_SOURCE_MODE)
    static = onebrain_slot.onebrain_slot_html(None)
    demo_at = env.visit(_seeded_session(env, "offline_demo"), "ast")
    wired_at = env.visit(_seeded_session(env, "unwired"), "ast")
    assert not demo_at.exception and not wired_at.exception
    assert static in md(wired_at)
    assert static not in md(demo_at)


def test_default_ast_mode_is_unwired_no_fake():
    assert app_preview.AST_SOURCE_MODE == app_preview.AST_SOURCE_MODE_UNWIRED == "unwired"      # No-Fake 硬規則：預設不再是示範（總管 #7369931414 批准，限 preview）


def test_apptest_explicit_offline_demo_legacy_path_still_works_until_it_is_removed(monkeypatch):
    assert app_preview.AST_SOURCE_MODE_OFFLINE_DEMO == "offline_demo"
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AST_SOURCE_MODE", app_preview.AST_SOURCE_MODE)
    at = env.visit(env.session(_script("offline_demo")), "ast")
    assert not at.exception
    text = md(at)
    assert W.text("ast_demo_banner") in text and W.text("ast_demo_footer") in text and 'data-source-state="not_read"' in text
    assert _NOT_WIRED_TEXT not in text


def test_unknown_ast_source_mode_fails_loud_instead_of_guessing_a_data_path(monkeypatch):
    env = Env(monkeypatch)
    monkeypatch.setattr(app_preview, "AST_SOURCE_MODE", app_preview.AST_SOURCE_MODE)
    at = env.visit(env.session(_script("live")), "ast")
    assert at.exception and "AST_SOURCE_MODE" in str(at.exception[0].message)
    assert 'data-source-state=' not in md(at)


def test_the_unwired_branch_source_has_no_data_calls_demo_or_session_bundle_reads():
    src = pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_render_ast_unwired")
    imports = sorted(ast.unparse(n) for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom)))
    calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
    assert imports == ["from ui_v3.adapters.assets_page import build_assets_page, unwired_envelope", "from ui_v3.pages import assets, onebrain_slot"], imports
    assert not ({"load", "l2_reads", "demo_envelope", "_onebrain_slice", "session_state", "secrets", "environ", "fixtures", "render_demo_banner",
                 "render_demo_footer"} & (calls | names)), (calls, names)
