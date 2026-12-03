"""NO-FAKE 永久硬規則 ratchet（總管裁示 #7368586709，客戶 2026-12-03 核准）。

產品程式碼（非 tests/）不得含假資料。測試夾具只能住在 tests/fixtures。
本檔只「收緊」：不放寬任何既有守衛、不改資料權利；既有 legacy 假路徑以精確清單凍結（只減不增），
隨 A/B/C 移除各檔後由各 PR 同批縮減清單；目標態（零）以 strict xfail 表達。

四條硬線（全部對產品樹 = git 追蹤之非 tests/ 的 .py）：
 1. 任何產品檔不得 import `tests` / `tests.*`（嚴格 0，無白名單）。
 2. 任何產品檔不得以字串常數（非 docstring）指向 `tests/fixtures`（嚴格 0）。
 3. 檔名含 fake/fixture/demo/poc_/_preview 的產品檔，不得超出 LEGACY_FAKE_PATHS（只減不增）。
 4. import 假/夾具模組的產品檔，不得超出 LEGACY_FAKE_IMPORTERS（只減不增）。
目標態：LEGACY 兩清單皆空 → strict xfail 在清空時轉 XPASS 強迫移除標記。
負控：對合成樹注入違規，掃描函式必須判違規（防守衛自身失效）。
"""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_NAME = re.compile(r"(fake|fixture|demo|poc_|preview|mock|stub|sample|golden|synthetic|dummy)", re.I)

# ── 凍結清單（只減不增；移除時同批刪除對應項目）──────────────────────────
# ⚠️ 名稱命中 ≠ 內容為假：*_wording.py／preview_wording 類多為純字樣表／dataclass（D 判預期誤報），
#    須逐一證明後才可自清單移除；**不得按名稱誤刪**（總管 #7369589848）。清單只是「現況凍結」，不是「全為假資料」的認定。
LEGACY_FAKE_PATHS = frozenset(
    """
poc/assets_fixture_preview/README.md
poc/assets_fixture_preview/app_assets_preview.py
poc/assets_fixture_preview/assets_fake_inputs.py
poc/dual_theme_isolated/README.md
poc/dual_theme_isolated/app_poc.py
poc/dual_theme_isolated/poc_chart_svg.py
poc/dual_theme_isolated/poc_fixtures.py
poc/dual_theme_isolated/poc_page.py
poc/dual_theme_isolated/poc_palettes.py
poc/dual_theme_isolated/poc_theme_css.py
poc/fund_lookup_component_preview/README.md
poc/fund_lookup_component_preview/app_fund_lookup_component_preview.py
poc/fund_lookup_component_preview/fund_lookup_fake_inputs.py
poc/fund_lookup_component_preview/fund_lookup_renderer.py
poc/fund_lookup_component_preview/fund_lookup_wording.py
poc/fund_search_fixture_preview/README.md
poc/fund_search_fixture_preview/app_fund_search_preview.py
poc/fund_search_fixture_preview/fund_search_fake_inputs.py
poc/fund_search_fixture_preview/fund_search_logic.py
poc/fund_search_fixture_preview/fund_search_renderer.py
poc/fund_search_fixture_preview/fund_search_wording.py
poc/nas_diag_preview/README.md
poc/nas_diag_preview/app_nas_diag_preview.py
poc/nas_diag_preview/nas_diag_fake_inputs.py
services/onebrain/fake_provider.py
ui_v2/alo/fixtures.py
ui_v2/app_preview.py
ui_v2/exp/fixtures.py
ui_v2/hld/fixtures.py
ui_v2/mkt/fixtures.py
ui_v2/set/fixtures.py
ui_v3/app_preview.py
ui_v3/viewmodels/ai_demo.py
ui_v3/viewmodels/assets_preview_wording.py
ui_v3/viewmodels/preview_wording.py
""".split()
)

LEGACY_FAKE_IMPORTERS = frozenset(
    """
poc/assets_fixture_preview/app_assets_preview.py
poc/dual_theme_isolated/app_poc.py
poc/dual_theme_isolated/poc_page.py
poc/fund_lookup_component_preview/app_fund_lookup_component_preview.py
poc/fund_lookup_component_preview/fund_lookup_wording.py
poc/fund_search_fixture_preview/app_fund_search_preview.py
poc/fund_search_fixture_preview/fund_search_wording.py
poc/nas_diag_preview/app_nas_diag_preview.py
ui_v2/alo/page.py
ui_v2/exp/page.py
ui_v2/hld/page.py
ui_v2/mkt/page.py
ui_v2/set/page.py
ui_v3/adapters/market_page.py
ui_v3/adapters/onebrain_bundle.py
ui_v3/pages/ai.py
ui_v3/pages/assets.py
ui_v3/pages/chrome.py
ui_v3/pages/mkt.py
ui_v3/pages/onebrain_slot.py
ui_v3/pages/settings_health.py
ui_v3/viewmodels/assets_page.py
ui_v3/viewmodels/assets_preview_wording.py
ui_v3/viewmodels/exp_lookup_wording.py
ui_v3/viewmodels/nas_diag_wording.py
""".split()
)


def _tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\n") if f]


LEGACY_FAKE_NAMES = frozenset(
    """
poc/assets_fixture_preview/app_assets_preview.py::FAKE_BANNER
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_A60_PROBLEM_CODES
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_FIXTURE
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_MANY_ROWS
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_MARKUP_NAME
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_EXCEPTION
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_ROW_ITEM
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_SHEET_ID
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_STRINGS
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_TAB_ITEM
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SENSITIVE_URL
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SKIPPED_ROW_ITEM
poc/assets_fixture_preview/assets_fake_inputs.py::FAKE_SKIPPED_TAB_ITEM
poc/assets_fixture_preview/assets_fake_inputs.py::fake_evidence
poc/assets_fixture_preview/assets_fake_inputs.py::fake_holding
poc/assets_fixture_preview/assets_fake_inputs.py::fake_result
poc/dual_theme_isolated/poc_fixtures.py::SYNTHETIC_NOTE
poc/fund_lookup_component_preview/app_fund_lookup_component_preview.py::FAKE_BANNER
poc/fund_lookup_component_preview/fund_lookup_fake_inputs.py::FAKE_INCEPTION
poc/fund_lookup_component_preview/fund_lookup_fake_inputs.py::FAKE_NAME
poc/fund_lookup_component_preview/fund_lookup_fake_inputs.py::FakeLoader
poc/fund_search_fixture_preview/app_fund_search_preview.py::FAKE_BANNER
poc/fund_search_fixture_preview/fund_search_fake_inputs.py::FAKE_FOUND_NAME
poc/fund_search_fixture_preview/fund_search_fake_inputs.py::FAKE_VALUE
poc/nas_diag_preview/app_nas_diag_preview.py::FAKE_BANNER
poc/nas_diag_preview/nas_diag_fake_inputs.py::FAKE_CHECKED_AT
poc/nas_diag_preview/nas_diag_fake_inputs.py::FAKE_FIXTURE
poc/nas_diag_preview/nas_diag_fake_inputs.py::FAKE_TARGET
services/calibration/macro_score.py::generate_synthetic_demo
services/onebrain/fake_provider.py::FAKE_OUTPUT_MARKER
services/onebrain/fake_provider.py::FAKE_PROVIDER_NAME
services/onebrain/fake_provider.py::FakeProvider
services/onebrain/fake_provider.py::FakeScenario
services/onebrain/fake_provider.py::_FAKE_FAILURE_MESSAGES
ui/components/mk_clock.py::_MOCK_INDICATORS
ui_v2/mkt/page.py::_on_save_mkt5_demo
ui_v2/set/live.py::TEXT_SET0_INPUTS_DEMO
ui_v2/set/live.py::_DEMO_LINES
ui_v2/set/live.py::_USED_BY_NONE_DEMO
ui_v2/set/live.py::_strip_demo
ui_v3/viewmodels/ai_demo.py::AiDemoView
""".split()
)
# ↑ `path::name`（名稱型；只減不增）。B 的 generate_synthetic_demo 等待搬離項目於各自清理刀移除。

PRODUCT_ROOTS = ("ui_v3/", "ui_v2/", "ui/", "services/", "repositories/", "infra/", "shared/", "poc/", "mcp_server/", "models/", "scripts/")


def product_files(root: Path, files: list[str] | None = None) -> list[str]:
    """產品樹 = 上列根目錄（含 scripts/：排程/產品可達，總管 #7369589848）+ 根層 .py；排除 tests/、docs/（歷史證據，另有「不得被產品執行」守衛）。"""
    fs = _tracked(root) if files is None else files
    return [f for f in fs if f.startswith(PRODUCT_ROOTS) or ("/" not in f and f.endswith(".py") and f != "conftest.py")]   # 根層 conftest.py 是 pytest 設定（測試基礎設施），非產品


def _is_fake_module(mod: str) -> bool:
    parts = mod.split(".")
    return any(_NAME.search(p) for p in parts) and not mod.startswith("tests")


def scan(root: Path, files: list[str] | None = None) -> dict[str, set[str]]:
    """回傳 {tests_imports, fixture_strings, fake_paths, fake_importers}。

    `from X import a` 僅在 X/a(.py|/__init__.py) 於樹中實際存在時才視為 import 模組 X.a
    （避免把常數名如 DATA_MODE_OFFLINE_DEMO 誤判為假模組）。
    """
    known = set(_tracked(root)) if files is None else set(files)

    def _exists(mod: str) -> bool:
        pth = mod.replace(".", "/")
        return f"{pth}.py" in known or f"{pth}/__init__.py" in known

    res: dict[str, set[str]] = {k: set() for k in ("tests_imports", "fixture_strings", "fake_paths", "fake_importers")}
    for f in product_files(root, files):
        if _NAME.search(Path(f).name) or f.startswith("poc/"):
            res["fake_paths"].add(f)
        if not f.endswith(".py"):
            continue
        try:
            tree = ast.parse((root / f).read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        doc_ids = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                b = getattr(n, "body", [])
                if b and isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant):
                    doc_ids.add(id(b[0].value))
        for n in ast.walk(tree):
            mods: list[str] = []
            if isinstance(n, ast.Import):
                mods = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                base = n.module or ""
                if n.level == 0:
                    mods = [base] + [m2 for m2 in (f"{base}.{a.name}" for a in n.names) if m2.startswith("tests") or _exists(m2)]
                else:
                    mods = [".".join(x for x in (base, a.name) if x) for a in n.names] + ([base] if base else [])
            for m in mods:
                if m == "tests" or m.startswith("tests."):
                    res["tests_imports"].add(f)
                elif _is_fake_module(m):
                    res["fake_importers"].add(f)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_ids:
                if "tests/fixtures" in n.value or "tests\\fixtures" in n.value:
                    res["fixture_strings"].add(f)
    return res


_NAME_DEF = re.compile(r"(fake|synthetic|dummy|mock|stub|demo)", re.I)


def scan_names(root: Path, files: list[str] | None = None) -> set[str]:
    """產品樹中「定義名稱」含 fake/synthetic/dummy/mock/stub/demo 的 函式／類別／全大寫常數，記為 `path::name`。

    名稱型守衛：只能防「新增」這類命名的假資料定義（如 P/B 變異 M3 的 `fake_nav_rows()`），**不是零假資料的證明**
    （名稱不含樣式的硬編碼仍抓不到；動態紅線由 O／D 保留）。"""
    out: set[str] = set()
    for f in product_files(root, files):
        if not f.endswith(".py"):
            continue
        try:
            tree = ast.parse((root / f).read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for n in ast.walk(tree):
            nm = None
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nm = n.name
            elif isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id.isupper():
                nm = n.targets[0].id
            if nm and _NAME_DEF.search(nm):
                out.add(f"{f}::{nm}")
    return out


@pytest.fixture(scope="module")
def result() -> dict[str, set[str]]:
    return scan(REPO)


def test_product_never_imports_tests(result):
    assert not result["tests_imports"], f"產品碼 import tests.*（NO-FAKE 嚴格 0）: {sorted(result['tests_imports'])}"


def test_product_never_points_to_tests_fixtures(result):
    assert not result["fixture_strings"], f"產品碼以字串指向 tests/fixtures（NO-FAKE 嚴格 0）: {sorted(result['fixture_strings'])}"


def test_no_new_fake_named_product_files(result):
    new = result["fake_paths"] - LEGACY_FAKE_PATHS
    assert not new, f"新增 fake/fixture/demo/poc/preview 產品檔（NO-FAKE；夾具請放 tests/fixtures）: {sorted(new)}"


def test_no_new_fake_importers(result):
    new = result["fake_importers"] - LEGACY_FAKE_IMPORTERS
    assert not new, f"新增 import 假/夾具模組的產品檔（NO-FAKE）: {sorted(new)}"


def test_no_new_fake_named_definitions():
    new = scan_names(REPO) - LEGACY_FAKE_NAMES
    assert not new, f"新增 fake/synthetic/dummy/mock/stub/demo 命名的產品定義（NO-FAKE；名稱型守衛，非零假資料證明）: {sorted(new)}"


def test_negctl_new_fake_named_definition_detected(tmp_path):
    for rel, s in {"services/a.py": "def fake_nav_rows():\n    return [1]\n", "services/b.py": "MOCK_X = 1\nclass DummyFeed: pass\n", "services/c.py": "def real_nav():\n    return []\n"}.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(s, encoding="utf-8")
    got = scan_names(tmp_path, ["services/a.py", "services/b.py", "services/c.py"])
    assert got == {"services/a.py::fake_nav_rows", "services/b.py::MOCK_X", "services/b.py::DummyFeed"}


def test_frozen_lists_have_no_stale_entries(result, closures):
    """凍結清單必須與現況逐項相等（不只「不增」）：已不存在的項目留在清單裡，等於替日後「悄悄加回同一個檔／同一條 import」預留額度。
    各清理刀必須同批縮減清單（總管 #7374033234／#7375300320）。"""
    names = scan_names(REPO)
    stale = {
        "LEGACY_FAKE_PATHS": LEGACY_FAKE_PATHS - result["fake_paths"],
        "LEGACY_FAKE_IMPORTERS": LEGACY_FAKE_IMPORTERS - result["fake_importers"],
        "LEGACY_FAKE_NAMES": LEGACY_FAKE_NAMES - names,
        "LEGACY_CLOSURE_V3": LEGACY_CLOSURE_V3 - {f for f in closures["ui_v3/app_preview.py"] if _fake_path(f)},
        "LEGACY_CLOSURE_V2": LEGACY_CLOSURE_V2 - {f for f in closures["ui_v2/app_preview.py"] if _fake_path(f)},
    }
    stale = {k: sorted(v) for k, v in stale.items() if v}
    assert not stale, f"凍結清單含已不存在的項目，請同批刪除（只縮不留空額）: {stale}"


# 總管 #7375300320：dual_theme 的色票／CSS／SVG／README 與色票對比測試「明確保全」（🌍 雙線色票 HOLD，非 FAKE 資料）；
# 名稱含 poc_ 只是歷史命名，目標態扣除這四個保全檔，其餘（假啟動器／合成輸入／示範專用）必須清零。
PRESERVED_POC = frozenset(
    """
poc/dual_theme_isolated/README.md
poc/dual_theme_isolated/poc_chart_svg.py
poc/dual_theme_isolated/poc_palettes.py
poc/dual_theme_isolated/poc_theme_css.py
""".split()
)


def target_state_offenders(res: dict[str, set[str]]) -> set[str]:
    return (res["fake_paths"] | res["fake_importers"]) - PRESERVED_POC


@pytest.mark.xfail(strict=True, reason="目標態：產品樹零假路徑／零假引用（扣除總管明確保全之 dual_theme 色票檔）；A/B/C 移除完畢後清空兩清單並移除此標記")
def test_target_state_zero_fake_in_product(result):
    assert not target_state_offenders(result)


def test_preserved_poc_files_exist_and_are_not_fake_launchers():
    """保全項必須真的存在，且不是假啟動器／合成輸入／頁面（防「保全」名單被拿來夾帶假入口）。"""
    tracked = set(_tracked(REPO))
    assert PRESERVED_POC <= tracked, sorted(PRESERVED_POC - tracked)
    assert not any(re.search(r"(app_|_page|_fixtures|_fake)", Path(f).name) for f in PRESERVED_POC)


# ── 負控：守衛自身必須能抓到違規（合成樹，不碰真實樹）──────────────────────
def _synth(tmp_path: Path, files: dict[str, str]) -> dict[str, set[str]]:
    for rel, src in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src, encoding="utf-8")
    return scan(tmp_path, list(files))


def test_negctl_tests_import_detected(tmp_path):
    r = _synth(tmp_path, {"ui_v3/x.py": "from tests.fixtures import nav\n"})
    assert r["tests_imports"] == {"ui_v3/x.py"}


def test_negctl_tests_fixtures_string_detected_but_docstring_ignored(tmp_path):
    r = _synth(tmp_path, {"services/a.py": 'P = "tests/fixtures/nav.csv"\n', "services/b.py": '"""see tests/fixtures"""\n'})
    assert r["fixture_strings"] == {"services/a.py"}


def test_negctl_new_fake_file_and_importer_detected(tmp_path):
    r = _synth(tmp_path, {"ui_v3/new_demo.py": "x=1\n", "ui_v3/page.py": "import ui_v3.new_demo\nfrom services.onebrain import fake_provider\n"})
    assert "ui_v3/new_demo.py" in r["fake_paths"] - LEGACY_FAKE_PATHS
    assert "ui_v3/page.py" in r["fake_importers"] - LEGACY_FAKE_IMPORTERS


# ══ v2（總管 #7369589848／D G1·G3·G7）：入口 import 閉包 ＋ 證據檔不得被執行 ═══════════════
ENTRIES_STRICT = ("app.py",)  # 現行正式入口（Old UI）：閉包內假命名模組／ui_v2／ui_v3／poc／tests 嚴格 0
ENTRIES_RATCHET = {"ui_v3/app_preview.py": "LEGACY_CLOSURE_V3", "ui_v2/app_preview.py": "LEGACY_CLOSURE_V2"}
LEGACY_CLOSURE_V3 = frozenset(
    """
ui_v3/app_preview.py
ui_v3/viewmodels/ai_demo.py
ui_v3/viewmodels/assets_preview_wording.py
ui_v3/viewmodels/preview_wording.py
""".split()
)
LEGACY_CLOSURE_V2 = frozenset(
    """
ui_v2/alo/fixtures.py
ui_v2/app_preview.py
ui_v2/exp/fixtures.py
ui_v2/hld/fixtures.py
ui_v2/mkt/fixtures.py
ui_v2/set/fixtures.py
""".split()
)


def _fake_path(f: str) -> bool:
    return any(_NAME.search(part) for part in f.split("/") if part != "tests")


def _mod_to_file(mod: str, known: set[str]) -> str | None:
    pth = mod.replace(".", "/")
    for cand in (f"{pth}.py", f"{pth}/__init__.py"):
        if cand in known:
            return cand
    return None


def closure(root: Path, entry: str, files: list[str] | None = None) -> set[str]:
    """靜態傳遞 import 閉包（含函式內 lazy import、父套件 __init__）。非窮舉：不含動態 import。"""
    known = set(_tracked(root)) if files is None else set(files)
    seen: set[str] = set()
    stack = [entry]
    while stack:
        f = stack.pop()
        if f in seen or f not in known:
            continue
        seen.add(f)
        parts = f.split("/")[:-1]
        for i in range(1, len(parts) + 1):  # 父套件 __init__
            init = "/".join(parts[:i]) + "/__init__.py"
            if init in known and init not in seen:
                stack.append(init)
        try:
            tree = ast.parse((root / f).read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        pkg = parts if not f.endswith("/__init__.py") else parts
        for n in ast.walk(tree):
            cands: list[str] = []
            if isinstance(n, ast.Import):
                cands = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                if n.level:
                    base_parts = pkg[: len(pkg) - (n.level - 1)] if n.level > 1 else pkg
                    base = ".".join(base_parts + ([n.module] if n.module else []))
                else:
                    base = n.module or ""
                cands = [base] + [f"{base}.{a.name}" for a in n.names]
            for m in cands:
                t = _mod_to_file(m, known)
                if t and t not in seen:
                    stack.append(t)
        # 同目錄頂層 import（如 poc 的 `import poc_page`）
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    t = _mod_to_file("/".join(parts + [a.name]).replace("/", "."), known)
                    if t and t not in seen:
                        stack.append(t)
    return seen


@pytest.fixture(scope="module")
def closures() -> dict[str, set[str]]:
    return {e: closure(REPO, e) for e in (*ENTRIES_STRICT, *ENTRIES_RATCHET)}


def test_g1_formal_entry_closure_has_no_fake(closures):
    bad = sorted(
        f for e in ENTRIES_STRICT for f in closures[e]
        if _fake_path(f) or f.startswith(("ui_v2/", "ui_v3/", "poc/", "tests/"))
    )
    assert not bad, f"G1：正式入口 app.py 的 import 閉包含假/預覽/夾具模組: {bad}"


@pytest.mark.parametrize("entry,name", list(ENTRIES_RATCHET.items()))
def test_g1_preview_entry_closure_only_shrinks(closures, entry, name):
    frozen = globals()[name]
    new = {f for f in closures[entry] if _fake_path(f)} - frozen
    assert not new, f"G1：{entry} 閉包新增假/預覽/夾具模組（只減不增）: {sorted(new)}"


def test_evidence_python_not_executed_by_product_or_ci():
    """歷史 docs/evidence 的 .py 啟動器留證即可；產品碼／scripts／workflow 不得引用或執行。"""
    hits = []
    pat = re.compile(r"docs/evidence/[^\s\"'`)]*\.py")
    for f in product_files(REPO):
        if f.endswith(".py") and pat.search((REPO / f).read_text(encoding="utf-8", errors="replace")):
            hits.append(f)
    for wf in (REPO / ".github" / "workflows").glob("*.y*ml"):
        if pat.search(wf.read_text(encoding="utf-8", errors="replace")):
            hits.append(str(wf.relative_to(REPO)))
    assert not hits, f"產品／排程引用 docs/evidence 內可執行 .py（NO-FAKE）: {hits}"


def test_negctl_closure_detects_fake_in_entry(tmp_path):
    files = {"app.py": "import ui.page\n", "ui/__init__.py": "", "ui/page.py": "from ui import sample_demo\n", "ui/sample_demo.py": "x=1\n"}
    for rel, src in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(src, encoding="utf-8")
    c = closure(tmp_path, "app.py", list(files))
    assert "ui/sample_demo.py" in c and _fake_path("ui/sample_demo.py")


def test_negctl_closure_reaches_through_lazy_import(tmp_path):
    files = {"app.py": "def f():\n    from ui_v3.adapters import onebrain_demo\n", "ui_v3/__init__.py": "", "ui_v3/adapters/__init__.py": "", "ui_v3/adapters/onebrain_demo.py": "x=1\n"}
    for rel, src in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(src, encoding="utf-8")
    assert "ui_v3/adapters/onebrain_demo.py" in closure(tmp_path, "app.py", list(files))
