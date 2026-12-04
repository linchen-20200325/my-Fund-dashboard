# -*- coding: utf-8 -*-
"""🔍 單碼入口離線注入接口的正反控制：四欄投影、以及「不觸發真實三源 build_profiles」。

不重做 #1311 的入口對照與 DomainStatus 反例；不改既有測試檔。全部離線：假 loader、現編隨機字串、網路守衛（autouse）。
"""
from __future__ import annotations

import ast
import pathlib
import secrets
import subprocess
import sys
import textwrap

import pytest

import fund_lookup_support as S
from fund_lookup_support import no_real_network  # noqa: F401 — autouse 網路守衛 fixture（定義於 support）
import ui_v3_guard_lib as lib
from ui_v3.adapters.fund_lookup import lookup_fund
from ui_v3.viewmodels.fund_lookup import FieldStatus, LookupState

ADAPTER = lib.ROOT / "ui_v3" / "adapters" / "fund_lookup.py"
#: 真取數層與重依賴：adapter 不得（直接或間接）載入。`shared` 不在內（viewmodels 依賴 shared.ui_semantics）。
FORBIDDEN_ROOTS = ("services", "repositories", "infra", "streamlit", "requests", "gspread", "yfinance", "fund_fetcher", "urllib3")
_ENV_KEYS = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "SYSTEMROOT", "PYTHONIOENCODING", "VIRTUAL_ENV")


# ───────────────────────── 偵測器：同一支用在真 adapter（須綠）與變異版（須紅） ─────────────────────────

def static_violations(source: str) -> list:
    """AST：任何位置（含函式內延遲 import）的禁用根模組、`importlib`／`__import__` 動態載入。"""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if a.name.split(".")[0] in FORBIDDEN_ROOTS]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").split(".")[0] in FORBIDDEN_ROOTS:
            found.append(node.module)
        elif isinstance(node, ast.Name) and node.id in ("__import__", "importlib"):
            found.append(node.id)
        elif isinstance(node, ast.Attribute) and node.attr == "import_module":
            found.append("import_module")
    return found


_RUNTIME = r"""
import importlib.abc, importlib.util, sys
ROOTS = %r
attempts = []
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in ROOTS:
            attempts.append(name)
            raise ImportError('LIVE-IMPORT ' + name)
sys.meta_path.insert(0, Block())
import socket
def _no(*a, **k):
    raise SystemExit('NETWORK-ATTEMPT')
socket.socket.connect = _no; socket.create_connection = _no; socket.getaddrinfo = _no
spec = importlib.util.spec_from_file_location('adapter_under_test', sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
calls = []
def loader(q):
    calls.append(q)
    raise ConnectionError('x')
views = [mod.lookup_fund(loader, 'ACTI71'), mod.lookup_fund(loader, 'https://x')]
try:
    mod.lookup_fund(None, 'ACTI71')      # 沒有 loader：不得退回預設真取數
except Exception:
    pass
print(sorted(set(attempts) | {n for n in sys.modules if n.split('.')[0] in ROOTS}))
print([v.state.value for v in views], calls)
"""


def runtime_run(path: pathlib.Path) -> subprocess.CompletedProcess:
    import os
    env = {k: os.environ[k] for k in _ENV_KEYS if k in os.environ}
    env.setdefault("PATH", "/usr/bin:/bin")
    env["PYTHONPATH"] = str(lib.ROOT)
    return subprocess.run([sys.executable, "-s", "-c", _RUNTIME % (FORBIDDEN_ROOTS,), str(path)], capture_output=True, text=True,
                          cwd=str(lib.ROOT), env=env, timeout=120)


def is_green(path: pathlib.Path) -> bool:
    """靜態＋執行期皆乾淨才算綠。"""
    if static_violations(path.read_text(encoding="utf-8")):
        return False
    proc = runtime_run(path)
    lines = proc.stdout.strip().splitlines()
    return proc.returncode == 0 and len(lines) == 2 and lines[0] == "[]" and lines[1] == "['source_failed', 'blocked'] ['ACTI71']"


# ───────────────────────── (1) 正控：五欄如實投影 ─────────────────────────

def test_positive_control_four_fields_and_source_state_are_projected_from_the_injected_loader():
    loader = S.CountingLoader(S.profile())
    view = lookup_fund(loader, " " + S.SAMPLE_CODE + " ")
    assert loader.calls == [S.SAMPLE_CODE]                                  # 只呼叫注入的 loader 一次
    assert view.state is LookupState.RESULT
    f = view.fields
    assert (f.fund_name.status, f.fund_name.value) == (FieldStatus.VALUE, S.SAMPLE_NAME)
    assert f.dividend_policy.status is FieldStatus.VALUE
    assert f.inception_on.value == S.SAMPLE_INCEPTION
    assert f.mgmt_fee_rate_pct.status is FieldStatus.MISSING                # 費率格沒有來源：缺值，不是數字


def test_missing_values_are_missing_not_zero_or_empty():
    loader = S.CountingLoader(S.profile(dividend_policy=S.cell("not_ready", None), inception_on=S.cell("not_ready", None)))
    f = lookup_fund(loader, S.SAMPLE_CODE).fields
    for fv in (f.dividend_policy, f.inception_on, f.mgmt_fee_rate_pct):
        assert fv.status is FieldStatus.MISSING and fv.value is None
        assert fv.value not in (0, 0.0, "", "0")


def test_other_sources_cannot_leak_into_the_projection_poisoned_extra_keys_are_ignored():
    poison = S.poisons()
    result = S.profile(fund_name=S.cell("ok", S.SAMPLE_NAME, reason=poison[0], raw={"k": poison[1]}), tdcc="failed", fundclear="failed")
    view = lookup_fund(S.CountingLoader(result), S.SAMPLE_CODE)
    assert view.state is LookupState.RESULT                                 # TDCC／FundClear 失敗不影響只讀 MoneyDJ 的投影
    assert not any(p in repr(view) for p in poison)


@pytest.mark.parametrize("exc", [ConnectionError("x"), TimeoutError("x")])
def test_loader_failure_is_source_failed_never_fund_not_found(exc):
    view = lookup_fund(S.CountingLoader(exc), S.SAMPLE_CODE)
    assert view.state is LookupState.SOURCE_FAILED
    assert view.state is not LookupState.PAGE_UNMATCHED and view.fields is None


def test_moneydj_failed_status_is_source_failed_and_not_page_unmatched():
    view = lookup_fund(S.CountingLoader(S.failed_profile()), S.SAMPLE_CODE)
    assert view.state is LookupState.SOURCE_FAILED and view.fields is None


# ───────────────────────── (2) 反控：不觸發預設 build_profiles／真取數 ─────────────────────────

def _install_spies(monkeypatch) -> list:
    """把 build_profiles 與 repositories.fund 的取數入口換成會 raise 的 spy，回傳命中紀錄。"""
    try:
        from services.v2_tables import exp_profile
        import repositories.fund as rf
    except Exception as exc:                                            # 依賴缺 → CI 內 fail、本機 skip（見 support）
        S.unavailable(f"L2／L1 無法載入，無法做 spy：{type(exc).__name__}")
    hits: list = []

    def spy(name):
        def _spy(*a, **k):
            hits.append(name)
            raise AssertionError(f"live path called: {name}")
        return _spy

    monkeypatch.setattr(exp_profile, "build_profiles", spy("exp_profile.build_profiles"))
    for attr in [a for a in dir(rf) if a.startswith(("fetch", "_src_"))]:
        if callable(getattr(rf, attr)):
            monkeypatch.setattr(rf, attr, spy("repositories.fund." + attr))
    return hits


def _load(path: pathlib.Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("adapter_spy_target_" + secrets.token_hex(4), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_lookup_fund_never_calls_default_build_profiles_or_repositories_fund(monkeypatch, no_real_network):
    """跑完所有路徑（放行、攔截、失敗、無 loader）後 spy 命中必為 0；無 loader 只能是契約錯誤，不得退回預設。"""
    from ui_v3.viewmodels.fund_lookup import LookupContractError
    hits = _install_spies(monkeypatch)
    lookup_fund(S.CountingLoader(S.profile()), S.SAMPLE_CODE)
    lookup_fund(S.CountingLoader(ConnectionError("x")), S.SAMPLE_CODE)
    lookup_fund(S.sentinel_loader(), "https://example.invalid/x")
    with pytest.raises(LookupContractError):
        lookup_fund(None, S.SAMPLE_CODE)
    assert hits == [] and no_real_network == []


def test_spy_control_turns_red_when_adapter_defaults_to_the_live_build_profiles(monkeypatch, tmp_path):
    """變異負控：改接預設 loader 後，lookup_fund(None, …) 會觸發 spy（命中非空），證明上面的 spy 不是死的。"""
    hits = _install_spies(monkeypatch)
    path = tmp_path / "mutant_spy.py"
    path.write_text(_mutants()["lazy_default_loader"], encoding="utf-8")
    mod = _load(path)
    with pytest.raises(AssertionError, match="live path called"):
        mod.lookup_fund(None, S.SAMPLE_CODE)
    assert hits == ["exp_profile.build_profiles"]


def test_adapter_source_imports_nothing_from_the_live_fetch_layers():
    assert static_violations(ADAPTER.read_text(encoding="utf-8")) == []


def test_fresh_interpreter_with_import_blocker_runs_every_path_and_loads_no_live_layer():
    proc = runtime_run(ADAPTER)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().splitlines() == ["[]", "['source_failed', 'blocked'] ['ACTI71']"]
    assert is_green(ADAPTER)


# ───────────────────────── (3) 變異負控：adapter 改接預設 loader → 必須轉紅（類別名現編，不寫進文件） ─────────────────────────

def _mutants() -> dict:
    src = ADAPTER.read_text(encoding="utf-8")
    tag = secrets.token_hex(4)
    head = "from ui_v3.viewmodels.fund_lookup import (\n    INPUT_ECHO_MAX,"
    assert head in src
    default_body = (
        "    if loader is None:\n"
        "        from services.v2_tables.exp_profile import build_profiles as _bp\n"
        f"        loader = lambda q: _bp([q])  # mutant {tag}\n"
    )
    anchor = '    _need(callable(loader), "loader", "callable", loader)\n'
    assert anchor in src
    return {
        "module_level_import": src.replace(head, "from services.v2_tables.exp_profile import build_profiles\n" + head, 1),
        "lazy_default_loader": src.replace(anchor, default_body + anchor, 1),
        "dynamic_import": src.replace(anchor, "    if loader is None:\n        import importlib\n"
                                      "        loader = importlib.import_module('repositories.fund').fetch_fund_multi_source\n" + anchor, 1),
        "requests_default": src.replace(head, "import requests\n" + head, 1),
    }


@pytest.mark.parametrize("name", ["module_level_import", "lazy_default_loader", "dynamic_import", "requests_default"])
def test_mutant_adapter_wired_to_a_default_live_loader_turns_the_guard_red(name, tmp_path):
    mutated = _mutants()[name]
    assert mutated != ADAPTER.read_text(encoding="utf-8")               # 變異確實生效
    path = tmp_path / "mutant_adapter.py"
    path.write_text(mutated, encoding="utf-8")
    assert static_violations(mutated), name                             # 靜態偵測轉紅
    assert is_green(path) is False                                      # 整體偵測轉紅
    assert is_green(ADAPTER) is True                                    # 對照：未變異版仍綠（偵測器不是恆紅）


def test_runtime_blocker_alone_catches_a_lazy_import_the_static_scan_would_miss(tmp_path):
    """執行期那層獨立有效：字串組出的延遲載入，靜態掃描判綠，僅 runtime 判紅，且紅燈來自 blocker 紀錄的被擋根模組。"""
    src = ADAPTER.read_text(encoding="utf-8")
    anchor = '    _need(callable(loader), "loader", "callable", loader)\n'
    sneaky = ("    if loader is None:\n"
              "        __builtins__['__im' + 'port__']('serv' + 'ices.v2_tables.exp_profile')\n")
    mutated = src.replace(anchor, sneaky + anchor, 1)
    assert mutated != src
    path = tmp_path / "sneaky.py"
    path.write_text(mutated, encoding="utf-8")
    assert static_violations(mutated) == []                             # 靜態層判綠（看不到）
    proc = runtime_run(path)
    assert proc.returncode == 0, proc.stderr
    blocked = proc.stdout.strip().splitlines()[0]
    assert "services" in blocked, blocked        # 紅燈確實來自 import blocker 擋下的 services 根
    assert is_green(path) is False
    assert is_green(ADAPTER) is True                                    # 對照：真 adapter 的 blocker 紀錄為空


# ═══════════════════════ 非 FAKE 安全分支：資料來源尚未接線（總管 #7302126041；以下為追加段，上方原有測試一字未動） ═══════════════════════
"""
🔍 找基金「非 FAKE 安全分支」（總管 #7302126041）：資料來源**尚未接線**時，輸入檢查後明示「資料來源尚未接線」——**不顯示任何基金資料、不猜代碼、不聲稱查無基金、不取數、不用 FAKE fixtures**。

既有契約（`SOURCE_FAILED`／`PAGE_UNMATCHED`）不能誠實承接這個情境：沒有發生取數就不能說「取數失敗」，也不能說「找不到頁面」。因此本批的**最小具名介面**是：
`LookupState.NOT_WIRED`＋`REASON_NOT_WIRED`（view model）、`lookup_unwired`（adapter；沒有 loader）、三個暫行字樣、頁面的一個狀態分支與頁頂，以及 `app_preview` 的
模組常數 `EXP_SOURCE_MODE`（預設仍是既有的 `fake_preview`，所以既有隔離 fixture 測試完全不變；改成 `unwired` 是 cutover 候選的一行變更，不是 widget、不讀環境）。
本檔鎖定：adapter／view model 不變式、renderer 輸出、`app_preview` 在 `unwired` 模式的真實流程（AppTest），以及預設模式不變。
"""

import ast
import pathlib
import random
import re
import sys

import pytest

_HERE = pathlib.Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
for _p in (str(_ROOT), str(_HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ui_v3 import app_preview  # noqa: E402
from ui_v3.adapters import fund_lookup as adapter  # noqa: E402
from ui_v3.pages import exp_lookup as page  # noqa: E402
from ui_v3.viewmodels import exp_lookup_wording as W  # noqa: E402
from ui_v3.viewmodels import fund_lookup as vm  # noqa: E402

_FAKE_MARKERS = ("FAKE", "模擬")
_CLAIM_NOT_FOUND = re.compile(r"查無|不存在|找不到|無此基金|沒有這檔")
_VALID = ["ABC123", "abc123", "  ABC123  ", "A1B2C3-XY", "ZZ9999", "FAKE-OK01", "X" * 30]
_BLOCKED = {"": vm.REASON_BLANK, "   ": vm.REASON_BLANK, "https://x.test/a": vm.REASON_URL_SHAPE, "LU0000000000": vm.REASON_ISIN_SHAPE,
            "中文代碼": vm.REASON_CONTROL_OR_NON_ASCII, "a b": vm.REASON_CODE_FORMAT, "AB": vm.REASON_CODE_FORMAT}


def _vis(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


# ───────── adapter／view model ─────────
@pytest.mark.parametrize("raw", _VALID)
def test_valid_input_is_not_wired_never_a_result_and_carries_no_fields(raw):
    v = adapter.lookup_unwired(raw)
    assert v.state is vm.LookupState.NOT_WIRED and v.reason_code == vm.REASON_NOT_WIRED and v.fields is None
    assert v.input_code == raw                                              # 回顯只限通過安全檢查的輸入原值


@pytest.mark.parametrize("raw,reason", list(_BLOCKED.items()))
def test_screening_is_identical_to_the_live_lookup_and_blocks_before_anything(raw, reason):
    calls = []
    live = adapter.lookup_fund(lambda q: calls.append(q) or {}, raw)
    v = adapter.lookup_unwired(raw)
    assert v == live and v.state is vm.LookupState.BLOCKED and v.reason_code == reason and calls == []


def test_property_random_inputs_never_produce_a_result_or_fields_and_match_the_live_screening():
    rng = random.Random(20261201)
    alphabet = "ABCXYZabcxyz0123456789-_ :/.@%中é\t"
    for _ in range(3000):
        raw = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 40)))
        v = adapter.lookup_unwired(raw)
        assert v.state in (vm.LookupState.BLOCKED, vm.LookupState.NOT_WIRED) and v.fields is None
        assert (v.state is vm.LookupState.BLOCKED) == (adapter.screen_input(raw) is not None)


@pytest.mark.parametrize("bad", [None, 3, b"x", ["a"], object()])
def test_non_string_input_is_a_contract_error_not_a_state(bad):
    with pytest.raises(vm.LookupContractError):
        adapter.lookup_unwired(bad)


def test_view_model_invariants_for_the_new_state():
    ok = vm.FundLookupView(vm.LookupState.NOT_WIRED, "ABC123", vm.REASON_NOT_WIRED, None)
    assert ok.fields is None
    for kwargs in (dict(input_code=None), dict(input_code="   "), dict(reason_code=None), dict(reason_code="source_failed"), dict(reason_code="no_page")):
        base = dict(state=vm.LookupState.NOT_WIRED, input_code="ABC123", reason_code=vm.REASON_NOT_WIRED, fields=None)
        base.update(kwargs)
        with pytest.raises(vm.LookupContractError):
            vm.FundLookupView(**base)
    with pytest.raises(vm.LookupContractError):                              # NOT_WIRED 不得帶欄位
        vm.FundLookupView(vm.LookupState.NOT_WIRED, "ABC123", vm.REASON_NOT_WIRED, adapter_fields())
    assert vm.REASON_NOT_WIRED not in vm.SOURCE_FAILED_REASONS | vm.PAGE_UNMATCHED_REASONS | vm.BLOCKED_REASONS   # 與取數失敗／查無頁面是不同的事


def adapter_fields():
    V = vm.FieldView
    return vm.ProfileFields(V(vm.FieldStatus.VALUE, "某基金"), V(vm.FieldStatus.MISSING), V(vm.FieldStatus.MISSING), V(vm.FieldStatus.MISSING))


def test_adapter_still_imports_no_source_and_the_new_function_has_no_loader_parameter():
    tree = ast.parse(pathlib.Path(adapter.__file__).read_text(encoding="utf-8"))
    mods = {(n.module or "") if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in getattr(n, "names", [])}
    assert not any(m.split(".")[0] in {"services", "repositories", "infra", "shared", "streamlit", "requests", "os"} for m in mods), mods
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "lookup_unwired")
    assert [a.arg for a in fn.args.args] == ["raw_input"]


# ───────── renderer ─────────
def test_not_wired_card_says_not_wired_shows_no_fields_no_fake_and_never_claims_not_found():
    v = adapter.lookup_unwired("ABC123")
    html = page.lookup_card_html(v)
    text = _vis(html)
    assert 'data-state="not_wired"' in html and 'data-reason="not_wired"' in html
    assert W.text("not_wired_impact") in text and W.text("not_wired_not_conclusion") in text
    assert "無法判定" in text                                               # 規則表的狀態列字樣（⬜）
    for row in ("name", "dividend-mode", "inception", "mgmt-fee"):
        assert f'data-row="{row}"' not in html                              # 沒有任何基金欄位
    assert not any(m in text for m in _FAKE_MARKERS) and 'data-tag="fake"' not in html
    assert not _CLAIM_NOT_FOUND.search(text) and "取數失敗" not in text.replace(W.text("not_wired_not_conclusion"), "")
    assert 'data-row="input-code"' in html                                  # 只回顯通過檢查的輸入代碼


def test_unwired_header_has_no_fake_banner_or_demo_codes():
    h = page.unwired_header_html()
    assert W.text("page_unwired_banner") in _vis(h) and 'data-block="page-fake"' not in h and not any(m in _vis(h) for m in _FAKE_MARKERS)


# ───────── app_preview 的真實流程（AppTest）：unwired 模式 ─────────
streamlit_testing = pytest.importorskip("streamlit.testing.v1")
from exp_page_support import exp_key_ok, exp_keys, submit
from test_ui_v3_settings_health_page import Env  # noqa: E402
from ui_v3_fixtures import exp_lookup_fake as fake  # noqa: E402
from test_ui_v3_settings_health_page import md  # noqa: E402


def _script(mode: str) -> str:
    """AppTest 的 `from_file` 會把 app_preview.py 當成全新腳本執行（模組常數改不到）；這裡改用「import 模組、設常數、跑 main()」的腳本，才是同一份模組。"""
    return (f"import sys\nsys.path.insert(0, {str(_ROOT)!r})\nfrom ui_v3 import app_preview\napp_preview.EXP_SOURCE_MODE = {mode!r}\napp_preview.main()\n")


def _unwired_env(monkeypatch):
    monkeypatch.setattr(app_preview, "EXP_SOURCE_MODE", app_preview.EXP_SOURCE_MODE)    # 先登記還原：腳本會在同一份模組上改常數，測完必須回到預設
    boom = []
    monkeypatch.setattr(fake, "make_loader", lambda: boom.append("loader") or (lambda q: boom.append(q) or {}))
    monkeypatch.setattr(fake, "make_nav_loader", lambda: boom.append("nav") or (lambda q: boom.append(q) or None))
    return Env(monkeypatch), boom


@pytest.mark.parametrize("code", ["FAKE-OK01", "FAKE-FAIL1", "FAKE-PAGE1", "ABC123", "zz9999", "US0378331005", "   ", "https://example.invalid/x", "LU0000000000"])
def test_apptest_unwired_mode_never_uses_fixtures_never_shows_fake_data_and_blocks_or_marks_not_wired(monkeypatch, code):
    env, touched = _unwired_env(monkeypatch)
    at = submit(env.visit(env.session(_script("unwired")), "exp"), code)
    assert not at.exception, at.exception
    text = md(at)
    assert touched == []                                                    # fixtures 的 loader 一次都沒被建立或呼叫
    assert 'data-block="page-fake"' not in text and 'data-tag="fake"' not in text and fake.FAKE_NAME not in text
    assert 'data-block="page-unwired"' in text and W.text("page_unwired_banner") in text
    assert env.calls == 0                                                   # 沒有取市場資料
    state = re.search(r'data-block="lookup-result" data-state="(\w+)"', text)
    assert state, text[-500:]
    expected = "blocked" if adapter.screen_input(code) is not None else "not_wired"
    assert state.group(1) == expected
    assert not _CLAIM_NOT_FOUND.search(_vis(text))
    assert all(exp_key_ok(k) for k in exp_keys(at)), exp_keys(at)           # 只有 fl_ 系（＋共用根鍵）


def test_apptest_unwired_mode_idle_page_has_the_not_queried_card_and_no_fixture_codes_hint(monkeypatch):
    env, touched = _unwired_env(monkeypatch)
    at = env.visit(env.session(_script("unwired")), "exp")
    assert not at.exception and touched == []
    text = md(at)
    assert 'data-state="idle"' in text and not any(code in text for code in fake.DEMO_CODES) and 'data-tag="fake"' not in text


def test_the_unwired_branch_source_has_no_fixture_import_or_loader_call():
    src = pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "_render_exp_unwired")
    imports = [ast.unparse(n) for n in ast.walk(fn) if isinstance(n, (ast.Import, ast.ImportFrom))]
    calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(fn) if isinstance(c, ast.Call)}
    assert not any("fixtures" in i or "services" in i or "repositories" in i for i in imports), imports
    assert not ({"make_loader", "make_nav_loader", "lookup_fund", "load", "load_exp_nav"} & calls), calls


def test_default_mode_is_unwired_and_the_fixture_exception_is_still_the_one_sanctioned_import_until_the_fake_path_is_removed():
    assert app_preview.EXP_SOURCE_MODE == app_preview.EXP_SOURCE_MODE_UNWIRED == "unwired"      # No-Fake 硬規則：預設不再是 FAKE 預覽（總管 #7369931414 批准；限 preview）
    import ui_v3_guard_lib as lib
    rel = "ui_v3/app_preview.py"
    tree = ast.parse(pathlib.Path(app_preview.__file__).read_text(encoding="utf-8"))
    for gone in ("sanctioned_fixture_imports", "without_sanctioned_fixture_import", "is_sanctioned_fixture_import",
                 "FIXTURE_EXCEPTION_REL", "FIXTURE_EXCEPTION_FUNC", "FIXTURE_EXCEPTION_MODULE"):
        assert not hasattr(lib, gone), gone                                # fixtures 例外機制已整套撤除（No-Fake）：不得以存根或常數悄悄復活
    assert not any(m.startswith("ui_v3.fixtures") for m in lib.imports_of(tree, "ui_v3"))   # 產品樹沒有任何 fixtures import
    assert lib.import_violations(rel, pathlib.Path(app_preview.__file__).read_text(encoding="utf-8")) == []


def test_unknown_exp_source_mode_fails_loud_instead_of_guessing_a_data_path(monkeypatch):
    # 只有恰等於 "unwired" 或 "fake_preview" 才有畫面；其他值＝Fail Loud（不猜、不退回任何取數路徑、不顯示任何基金資料）
    monkeypatch.setattr(app_preview, "EXP_SOURCE_MODE", app_preview.EXP_SOURCE_MODE)
    env = Env(monkeypatch)
    at = env.visit(env.session(_script("live")), "exp")
    assert at.exception and "EXP_SOURCE_MODE" in str(at.exception[0].message)
    assert 'data-state="result"' not in md(at) and 'data-block="lookup-result"' not in md(at)


# ───────── M5（P #7377356258）：被入口攔截的原始輸入不得在頁內回顯（AppTest 層真負控）─────────
_BLOCKED_RAW = ["US0378331005", "LU0000000000", "https://example.invalid/x", "<script>alert(1)</script>", "  US0378331005  "]


def _echo_leaks(text: str, raw: str) -> bool:
    """可見文字（含 HTML 跳脫形）裡是否出現被攔截的原始輸入。"""
    import html as _h
    needle = raw.strip()
    return bool(needle) and (needle in text or _h.escape(needle) in text or _h.escape(needle, quote=False) in text)


@pytest.mark.parametrize("raw", _BLOCKED_RAW)
def test_apptest_blocked_input_is_never_echoed_anywhere_on_the_page(monkeypatch, raw):
    assert adapter.screen_input(raw) is not None, "測試輸入必須是會被攔截的"
    env, _ = _unwired_env(monkeypatch)
    at = submit(env.visit(env.session(_script("unwired")), "exp"), raw)
    assert not at.exception, at.exception
    text = md(at)
    assert 'data-state="blocked"' in text
    assert not _echo_leaks(text, raw), text[-600:]
    stored = at.session_state[page.KEY_VIEW]
    assert stored.input_code in (None, "") or not _echo_leaks(str(stored.input_code), raw)   # session 內的 ViewModel 也不留原值


@pytest.mark.parametrize("raw", _BLOCKED_RAW[:3])
def test_negative_control_a_page_that_echoes_the_blocked_input_turns_the_checker_red(monkeypatch, raw):
    """真突變：繞過 ViewModel 的建構檢查（`object.__setattr__`）讓被攔截的結果帶回原始輸入 → renderer 會回顯 → 檢查必須紅（證明上一個測試守得到）。"""
    env, _ = _unwired_env(monkeypatch)
    script = _script("unwired").replace(
        "app_preview.main()\n",
        "from ui_v3.adapters import fund_lookup as _fl\nimport dataclasses as _dc\n"
        "_orig = _fl.lookup_unwired\n"
        "def _echo(raw):\n    v = _orig(raw)\n    object.__setattr__(v, 'input_code', raw)\n    return v\n"
        "_fl.lookup_unwired = _echo\napp_preview.main()\n")
    at = submit(env.visit(env.session(script), "exp"), raw)
    assert not at.exception, at.exception
    assert _echo_leaks(md(at), raw), "突變未生效：頁沒有回顯，負控無效"
