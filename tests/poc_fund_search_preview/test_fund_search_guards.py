# -*- coding: utf-8 -*-
"""🔍 找一檔基金／依條件篩選 隔離式 FAKE Preview：AST／靜態／隔離／字樣／fixtures-are-fake 守衛（不開 Streamlit、不開瀏覽器）。

負控一律在記憶體內現編，不寫檔。
"""
from __future__ import annotations

import ast
import pathlib
import re

import pytest

import fund_search_support as S  # noqa: F401

import fund_search_fake_inputs as fake  # noqa: E402
import fund_search_wording as W  # noqa: E402
import ui_v3_guard_lib as lib  # noqa: E402
from shared.ui_semantics import rules  # noqa: E402
from ui_v3.viewmodels import exp_counts  # noqa: E402
from ui_v3.viewmodels.preview_wording import PendingWording  # noqa: E402

ROOT, POC = S.ROOT, S.POC
POC_PY = sorted(p for p in POC.glob("*.py"))
ENTRY = POC / "app_fund_search_preview.py"
RENDERER = POC / "fund_search_renderer.py"
LOCAL_MODULES = {"fund_search_fake_inputs", "fund_search_logic", "fund_search_renderer", "fund_search_wording"}

# ───────────────────────── import 白名單 ─────────────────────────
ALLOWED_ROOT = {"__future__", "dataclasses", "html", "re", "types", "typing", "pathlib", "sys", "streamlit"}
ALLOWED_PREFIX = ("ui_v3.design", "ui_v3.viewmodels.exp_counts", "ui_v3.viewmodels.preview_wording",
                  "shared.ui_semantics")   # `shared` 只開 `shared.ui_semantics`（已核准字樣的唯一來源），與 ui_v3 自己的白名單一致
ALLOWED_EXACT = {"ui_v3", "ui_v3.viewmodels", "shared"}   # `from ui_v3.viewmodels import exp_counts` 會連帶回報上層套件名
FORBIDDEN = ("ui_v3.app_preview", "ui_v3.shell", "ui_v3.pages", "ui_v3.adapters", "ui_v3.fixtures", "services", "gspread", "requests",
             "urllib", "urllib3", "socket", "ssl", "http", "subprocess", "os", "repositories", "infra", "ui", "ui_v2", "app",
             "yfinance", "httpx", "feedparser", "secrets", "tempfile", "shutil", "json", "pickle", "sqlite3", "glob")


def import_violations(src: str):
    out = []
    for module in lib.imports_of(ast.parse(src), "x"):
        root = module.split(".")[0]
        if any(module == f or module.startswith(f + ".") for f in FORBIDDEN):
            out.append(f"禁止的 import：{module}")
        elif root in LOCAL_MODULES or module in ALLOWED_EXACT or root in ALLOWED_ROOT:
            continue
        elif any(module == p or module.startswith(p + ".") for p in ALLOWED_PREFIX):
            continue
        elif module.startswith("shared"):
            out.append(f"shared 只開 shared.ui_semantics：{module}")
        else:
            out.append(f"不在白名單的 import：{module}")
    return out


@pytest.mark.parametrize("path", POC_PY, ids=lambda p: p.name)
def test_imports_are_inside_the_allowlist(path):
    assert import_violations(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("src", [
    "import requests\n", "import urllib.request\n", "from urllib import request\n", "import socket\n", "import subprocess\n", "import os\n",
    "import ssl\n", "import http.client\n", "import gspread\n", "import httpx\n", "import yfinance\n", "import json\n", "import shutil\n",
    "from services import fund_search\n", "from repositories.fund import sources\n", "from infra.proxy import fetch_url\n", "from ui import sidebar\n",
    "import ui_v2\n", "from ui_v2.exp import source\n", "from shared.ttls import TTL_1MIN\n", "from shared import fred_series\n",
    "from ui_v3.app_preview import main\n", "from ui_v3.shell.registry import IA_PAGES\n", "from ui_v3.pages import nas_diag\n",
    "from ui_v3 import fixtures\n", "from ui_v3.adapters import market_page\n", "import secrets\n", "import tempfile\n"])
def test_negative_control_import_checker_turns_red(src):
    assert import_violations(src), src


def test_the_entry_does_not_import_the_registry_or_the_preview_shell_directly():
    mods = lib.imports_of(ast.parse(ENTRY.read_text(encoding="utf-8")), "x")
    assert not [m for m in mods if m.startswith(("ui_v3.shell", "ui_v3.app_preview", "ui_v3.pages"))]


@pytest.mark.parametrize("path", POC_PY, ids=lambda p: p.name)
def test_no_dynamic_import_and_no_write_surface(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    assert lib.dynamic_import_uses(tree) == []
    assert lib.write_surface_violations(path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8")) == []


def test_negative_control_write_surface_checker_turns_red():
    assert lib.write_surface_violations("poc/x.py", "open('f', 'w')\n")
    assert lib.write_surface_violations("poc/x.py", "import pathlib\npathlib.Path('f').write_text('x')\n")


@pytest.mark.parametrize("path", POC_PY, ids=lambda p: p.name)
def test_no_network_environment_secret_or_file_call_by_ast(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    bad = names & {"environ", "getenv", "secrets", "connect", "create_connection", "urlopen", "urlretrieve", "Popen", "system", "run",
                   "write_text", "write_bytes", "mkdir", "touch", "unlink", "rename", "rmtree", "set_page_config", "cache_data", "cache_resource"}
    assert not bad, bad
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert not calls & {"open", "exec", "eval", "compile", "__import__", "input"}


def test_negative_control_for_the_ast_name_scan():
    tree = ast.parse("import os\nos.environ.get('X')\n")
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert names & {"environ", "getenv"}


def test_module_level_has_no_side_effects_except_the_entry_path_setup_and_main_call():
    for path in POC_PY:
        bad = lib.module_level_side_effects(path.read_text(encoding="utf-8"))
        if path == ENTRY:   # 入口慣例：sys.path 設定迴圈＋最後一行 `main()`；其餘模組 import 零副作用
            assert [b.split(": ")[1] for b in bad] == ["For", "Expr"], bad
            body = ast.parse(path.read_text(encoding="utf-8")).body
            assert isinstance(body[-1], ast.Expr) and ast.unparse(body[-1]) == "main()"
        else:
            assert bad == [], (path.name, bad)


def _is_session_state(node, aliases=frozenset()) -> bool:
    return ((isinstance(node, ast.Attribute) and node.attr == "session_state") or (isinstance(node, ast.Name) and (node.id == "session_state" or node.id in aliases)))


def _session_state_aliases(tree) -> frozenset:
    """別名：`ss = st.session_state`、`ss: X = st.session_state`、`from streamlit import session_state as ss`（遞迴到不動點，涵蓋 `a = ss`）。"""
    aliases = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "streamlit":
            aliases |= {a.asname for a in node.names if a.name == "session_state" and a.asname}
    changed = True
    while changed:
        changed = False
        for node in ast.walk(tree):
            value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
            targets = node.targets if isinstance(node, ast.Assign) else ([node.target] if isinstance(node, ast.AnnAssign) else [])
            if value is not None and _is_session_state(value, frozenset(aliases)):
                for t in targets:
                    if isinstance(t, ast.Name) and t.id not in aliases:
                        aliases.add(t.id)
                        changed = True
    return frozenset(aliases)


def session_state_writes(src: str):
    """所有寫 `session_state` 的形式：下標賦值、增量賦值（含 `|=`）、整個物件被賦值／增量賦值、刪除、屬性賦值，以及 update／setdefault／pop／popitem／clear 呼叫；
    別名（`ss = st.session_state`、`from streamlit import session_state as ss`）一併追蹤。回傳每處的描述。"""
    tree = ast.parse(src)
    aliases = _session_state_aliases(tree)
    out = []
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
            targets = [node.target]
        elif isinstance(node, ast.Delete):
            targets = node.targets
        for t in targets:
            if isinstance(t, ast.Subscript) and _is_session_state(t.value, aliases):
                out.append(f"{type(node).__name__}[{ast.unparse(t.slice)}]")
            elif isinstance(t, ast.Attribute) and _is_session_state(t.value, aliases):
                out.append(f"{type(node).__name__}.{t.attr}")
            elif isinstance(node, ast.AugAssign) and _is_session_state(t, aliases):
                out.append(f"AugAssign.{type(node.op).__name__}")   # `st.session_state |= {...}`：整個物件被增量賦值
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and _is_session_state(node.func.value, aliases) \
                and node.func.attr in {"update", "setdefault", "pop", "popitem", "clear"}:
            out.append(f"call.{node.func.attr}")
    return out


def test_no_session_state_write_outside_the_one_session_key():
    """持久層守衛：整個 poc 目錄只可寫 `fs_last_query`（本次 session 的查詢）一處，其餘一律是 widget 自己的 key。"""
    writes = {p.name: session_state_writes(p.read_text(encoding="utf-8")) for p in POC_PY}
    assert writes["fund_search_renderer.py"] == ["Assign[KEY_QUERY]"], writes
    assert all(v == [] for k, v in writes.items() if k != "fund_search_renderer.py"), writes


@pytest.mark.parametrize("src,expected", [
    ("import streamlit as st\nst.session_state['k'] = 1\n", ["Assign['k']"]),
    ("import streamlit as st\nst.session_state['k'] += 1\n", ["AugAssign['k']"]),
    ("import streamlit as st\ndel st.session_state['k']\n", ["Delete['k']"]),
    ("import streamlit as st\nst.session_state.k = 1\n", ["Assign.k"]),
    ("import streamlit as st\nst.session_state.update({'k': 1})\n", ["call.update"]),
    ("import streamlit as st\nst.session_state.setdefault('k', 1)\n", ["call.setdefault"]),
    ("import streamlit as st\nst.session_state.pop('k')\n", ["call.pop"]),
    ("import streamlit as st\nst.session_state.clear()\n", ["call.clear"]),
    ("from streamlit import session_state\nsession_state['k'] = 1\n", ["Assign['k']"]),
    ("import streamlit as st\nss = st.session_state\nss['k'] = 1\n", ["Assign['k']"]),
    ("import streamlit as st\nss = st.session_state\ntt = ss\ntt['k'] += 1\n", ["AugAssign['k']"]),
    ("import streamlit as st\nss: object = st.session_state\ndel ss['k']\n", ["Delete['k']"]),
    ("import streamlit as st\nss = st.session_state\nss.update({'k': 1})\n", ["call.update"]),
    ("from streamlit import session_state as ss\nss['k'] = 1\n", ["Assign['k']"]),
    ("import streamlit as st\nst.session_state |= {'k': 1}\n", ["AugAssign.BitOr"]),
    ("import streamlit as st\nss = st.session_state\nss |= {'k': 1}\n", ["AugAssign.BitOr"]),
    ("import streamlit as st\nss = st.session_state\nx = ss.get('k')\ny = {}\ny['k'] = 1\n", []),
    ("import streamlit as st\nx = st.session_state.get('k')\n", [])])
def test_negative_control_session_state_write_scan(src, expected):
    assert session_state_writes(src) == expected


# ───────────────────────── 字樣守衛 ─────────────────────────

# DEC-2026-11-18-01（客戶本批指示轉述，待核）：pool_empty_marker 定稿＋C 線新增／改字的字樣。仍是 PendingWording、不進 rules.py。
DEC1118_SOURCE = "客戶本批指示轉述(DEC-2026-11-18-01)，待核；仍是 PendingWording、不進 rules.py"
DEC1118_KEYS = {"pool_empty_marker", "row_inception", "not_queried", "div_mode_distributing", "div_mode_accumulating"}


def _approved_strings():
    out = {a.text for a in rules.APPROVED_WORDING.values()} | {a.ruling_text for a in rules.APPROVED_WORDING.values()}
    out |= {e.wording for e in rules.ENTRIES.values() if e.wording and e.wording != rules.PENDING_WORDING}
    out |= {getattr(exp_counts, n) for n in dir(exp_counts) if n.startswith("TEXT_")}
    return {s for s in out if s and s.strip()}


def test_every_new_wording_is_a_pending_wording_with_the_required_source_and_never_a_rules_key_or_text():
    approved = _approved_strings()
    assert W.FUND_SEARCH_PENDING
    for key, item in W.FUND_SEARCH_PENDING.items():
        assert isinstance(item, PendingWording) and item.status == "pending" and item.key == key
        if key in DEC1118_KEYS:      # DEC-2026-11-18-01 的字樣：出處固定為 SOURCE_DEC1118（精確相等，不是前綴）
            assert item.source == W.SOURCE_DEC1118 == DEC1118_SOURCE
        else:
            assert item.source.startswith("ChatGPT UI 設計方向 2026-11-17＋DEC-2026-11-17-02；暫行")
        assert key not in rules.APPROVED_WORDING and key not in rules.ENTRIES
        assert item.text not in approved and item.text.strip() not in approved   # 不得重複定義已核准字樣


def test_source_dec03_label_is_exactly_the_clients_dec_2026_11_18_01_line_and_the_marker_is_finalized_but_still_pending():
    assert W.SOURCE_DEC03 == DEC1118_SOURCE == W.SOURCE_DEC1118
    marker = W.FUND_SEARCH_PENDING["pool_empty_marker"]
    assert marker.text == "○ 選股池目前是空的" and marker.status == "pending" and marker.source == DEC1118_SOURCE
    assert "pool_empty_marker" not in rules.APPROVED_WORDING and "pool_empty_marker" not in rules.ENTRIES
    # 舊出處（執行組暫擬、待 ChatGPT／客戶確認）不得殘留在任何字樣上
    assert not [k for k, w in W.FUND_SEARCH_PENDING.items() if "執行組暫擬" in w.source]


def test_dividend_mode_fixtures_are_fake_codes_found_in_the_lookup_table_and_use_only_the_two_candidates():
    assert set(fake.LOOKUP_DIVIDEND_MODE.values()) == {fake.DIV_DISTRIBUTING, fake.DIV_ACCUMULATING}
    for code in fake.LOOKUP_DIVIDEND_MODE:
        assert code.startswith("FAKE-") and fake.LOOKUP_FIXTURES[code] == "found"


def test_no_string_literal_in_the_poc_files_duplicates_an_approved_wording():
    approved = _approved_strings()
    for path in POC_PY:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value.strip() not in approved, (path.name, node.value)


def test_negative_control_literal_scan_would_catch_a_duplicate():
    approved = _approved_strings()
    assert "◇ 資料未備" in approved and "目前條件下沒有符合的基金" in approved and "尚未設定條件" in approved
    tree = ast.parse("x = '◇ 資料未備'\n")
    assert any(isinstance(n, ast.Constant) and n.value in approved for n in ast.walk(tree))


def test_approved_wording_is_taken_from_the_rules_table_not_retyped():
    assert rules.entry("missing").wording == "◇ 資料未備" and rules.entry("undetermined").wording == "⬜ 無法判定"
    assert rules.entry("fetch_failed").wording == "⛔ 取數失敗" and rules.APPROVED_WORDING["insufficient"].text == "資料不足"
    assert W.undetermined().count(rules.entry("undetermined").wording) == 1
    assert rules.APPROVED_WORDING["insufficient"].text in W.plain("insufficient")
    for bad in ("missing", "ok", "attention", "stale", "not_configured"):   # `missing` 是正式模式專用，本預覽不取（見下一個測試）
        with pytest.raises(KeyError):
            W.status(bad)


def test_demo_missing_wording_is_pending_not_the_formal_mode_rules_entry_and_never_shares_a_formatter_with_undetermined():
    """規則表 `missing`（◇ 資料未備）只限正式模式；FAKE 預覽的缺值字樣是 PendingWording，且與『無法判定』分開函式、分開 DOM 標記。"""
    formal = rules.entry("missing").wording
    miss, und = W.missing_cell(), W.undetermined()
    assert W.FUND_SEARCH_PENDING["missing_demo"].status == "pending" and W.text("missing_demo") != formal
    assert formal not in miss and 'data-pending-wording="missing_demo"' in miss and 'data-kind="missing"' in miss
    assert 'data-status-key="undetermined"' in und and "資料未備" not in und and 'data-kind="missing"' not in und
    assert W.missing_cell is not W.undetermined
    # 預覽原始碼不得取用正式模式的缺值常數／entry
    for path in POC_PY:
        names = {n.id for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Name)} \
            | {n.attr for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.Attribute)}
        assert "MISSING_TEXT" not in names, path.name
        assert not [c for c in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                    if isinstance(c, ast.Call) and ast.unparse(c).replace(" ", "") in ('rules.entry("missing")', "rules.entry('missing')")], path.name


def test_unknown_wording_keys_are_errors_not_guesses():
    with pytest.raises(KeyError):
        W.text("no_such_key")
    with pytest.raises(KeyError):
        W.pending("no_such_key")


def test_wording_never_contains_a_forbidden_word_or_a_save_word():
    for key, item in W.FUND_SEARCH_PENDING.items():
        visible = item.text
        assert not [w for w in S.FORBIDDEN_WORDS if w in visible], (key, visible)
        assert not S.save_words_in(visible), (key, visible)


def test_isin_note_is_symbol_free_and_marked_pending():
    assert not any(c in W.text("isin_note") for c in "◆◇⬜⛔◷✓✕▲◌")


# ───────────────────────── fixtures-are-fake ─────────────────────────

def test_every_fixture_value_is_marked_fake_or_missing():
    for sid in fake.SCENARIOS:
        for f in fake.build(sid)["pool"]:
            cells = f["cells"]
            assert cells["code"].startswith("FAKE-") and cells["name"].startswith("FAKE")
            for col, value in cells.items():
                assert value is None or value.startswith("FAKE"), (sid, col, value)
            assert set(cells) == set(fake.COLUMNS)
            assert len(f["states"]) == fake.CONDITION_COUNT and set(f["states"]) <= {fake.MATCH, fake.NOMATCH, fake.UNDET}
            if fake.UNDET in f["states"]:
                assert None in cells.values(), (sid, cells["code"])   # 資料不足無法判定的基金至少一格缺值
    assert fake.FAKE_FOUND_NAME.startswith("FAKE") and all(c.startswith("FAKE-") for c in fake.LOOKUP_FIXTURES)
    assert fake.FAKE_VALUE.startswith("FAKE")


def test_fixture_module_imports_nothing_but_the_future_module():
    mods = lib.imports_of(ast.parse((POC / "fund_search_fake_inputs.py").read_text(encoding="utf-8")), "x")
    assert {m for m in mods if not m.startswith("__future__")} == set(), mods


def test_fixture_codes_are_unique_per_pool_and_contain_no_url_host_or_credential_shape():
    for sid in fake.SCENARIOS:
        pool = fake.build(sid)["pool"]
        codes = [f["cells"]["code"] for f in pool]
        assert len(codes) == len(set(codes))
        for f in pool:
            for v in f["cells"].values():
                if isinstance(v, str):
                    assert "://" not in v and "@" not in v and not re.search(r":\d{3,5}\b", v)


# ───────────────────────── 隔離守衛 ─────────────────────────

_NAMES = re.compile(r"fund_search_fixture_preview|app_fund_search_preview|fund_search_fake_inputs|fund_search_renderer|fund_search_logic|fund_search_wording")
_PY_DIRS = ("ui", "ui_v2", "ui_v3", "services", "repositories", "shared", "infra", "scripts", "mcp_server", "models")
_TEXT_DIRS = (".streamlit", ".github", ".devcontainer")


def production_references(root: pathlib.Path):
    hits = []
    files = [p for d in _PY_DIRS if (root / d).exists() for p in (root / d).rglob("*.py") if "__pycache__" not in p.parts] + list(root.glob("*.py"))
    files += [p for d in _TEXT_DIRS if (root / d).exists() for p in (root / d).rglob("*") if p.is_file()]
    for p in files:
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        hits += [f"{p.relative_to(root)}: {m.group(0)}" for m in _NAMES.finditer(text)]
    return hits


def test_no_production_path_references_the_preview():
    assert production_references(ROOT) == []


def test_negative_control_reference_scan_turns_red(tmp_path):
    (tmp_path / "ui").mkdir()
    (tmp_path / "ui" / "x.py").write_text("import fund_search_renderer\n", encoding="utf-8")
    assert production_references(tmp_path)


def test_registry_app_preview_pages_and_shell_do_not_mention_the_preview_and_ui_v3_never_mentions_poc():
    files = [ROOT / "ui_v3" / "shell" / "registry.py", ROOT / "ui_v3" / "app_preview.py"]
    files += sorted((ROOT / "ui_v3" / "pages").glob("*.py")) + sorted((ROOT / "ui_v3" / "shell").glob("*.py"))
    assert len(files) >= 8 and all(f.exists() for f in files)
    for f in files:
        assert not re.search(r"fund_search|FundSearch", f.read_text(encoding="utf-8")), f.name
    for f in sorted((ROOT / "ui_v3").rglob("*.py")):
        assert "poc/" not in f.read_text(encoding="utf-8"), f.relative_to(ROOT).as_posix()
    assert re.search(r"fund_search|FundSearch", "from ui_v3.pages import fund" + "_search")   # 負控：偵測得到


def test_registry_does_not_register_the_exp_page_and_navigation_is_untouched():
    text = (ROOT / "ui_v3" / "shell" / "registry.py").read_text(encoding="utf-8")
    assert "fund_search" not in text and "poc" not in text
    assert not (ROOT / "ui_v3" / "pages" / "exp.py").exists() and not (ROOT / "ui_v3" / "pages" / "fund_search.py").exists()


def test_directory_layout_has_no_pages_dir_or_package_init():
    assert not [d for d in (ROOT / "poc").rglob("*") if d.is_dir() and d.name == "pages"]
    assert not (ROOT / "poc" / "__init__.py").exists() and not (POC / "__init__.py").exists() and not (ROOT / "pages").exists()
    assert {p.suffix for p in POC.rglob("*") if p.is_file() and "__pycache__" not in p.parts} <= {".py", ".md"}
    assert {p.name for p in POC.iterdir() if p.is_file()} >= {"app_fund_search_preview.py", "fund_search_fake_inputs.py", "fund_search_renderer.py",
                                                              "fund_search_wording.py", "README.md"}


def test_no_streamlit_pages_or_config_files_were_added_for_the_preview():
    assert not list(POC.rglob(".streamlit")) and not list(POC.rglob("secrets*")) and not list(POC.rglob("*.toml"))


def test_readme_states_fake_non_formal_not_verified_pending_words_and_the_authorization():
    text = (POC / "README.md").read_text(encoding="utf-8")
    for needle in ("streamlit run poc/fund_search_fixture_preview/app_fund_search_preview.py", "FAKE", "NOT VERIFIED", "DEC-2026-11-17-02",
                   "PendingWording", "僅供畫面與計數演示，不得搬入 production", "S2-T0",
                   "DEC-2026-11-18-01", "EXP-6 前置切片", "非替代 EXP-6 正式契約", "已定稿(待核)", "◇ 資料未備", "FAKE Preview 是否改用 ◇"):
        assert needle in text, needle
    assert "待定字" in text


def test_readme_pending_word_table_lists_every_pending_key():
    text = (POC / "README.md").read_text(encoding="utf-8")
    missing = [k for k in W.FUND_SEARCH_PENDING if f"`{k}`" not in text]
    assert missing == [], missing


def test_save_words_exception_is_exact_whole_sentence_only_with_negative_controls():
    """O F-2：D-F3 核准句只在「整句完全相同」時放行；其餘（缺字、多字、拆句、別處另有存檔語彙）一律照舊違規。"""
    ok = S.D_F3_SENTENCE
    assert S.save_words_in(ok) == []                                         # 整句放行
    assert S.save_words_in("前 " + ok + " 後") == []                          # 整句出現在較長文字中仍只放行該句
    assert S.save_words_in(ok.replace("不存檔、", "")) == []                   # 去掉「不存檔」整段＝已無存檔語彙（不是例外在放行）
    assert S.save_words_in("不存檔、不跨裝置。") == ["存檔"]                      # 只留尾半句＝子字串，不放行
    assert S.save_words_in(ok[:-1]) == ["存檔"]                                # 少一字（缺句號）＝不是整句
    assert S.save_words_in(ok.replace("會保留", "將保留")) == ["存檔"]            # 改一詞＝不是核准句
    assert S.save_words_in(ok + " 已儲存") == ["儲存"]                           # 句外另有存檔語彙仍抓（整句放行不連帶放行別處）
    assert S.save_words_in("未存檔") == ["存檔", "未存檔"]                         # 他處的「未存檔」照舊違規
    assert S.save_words_in("按下存檔 " + ok.replace("保留", "留存")) == ["存檔"]   # 近似句＋句外存檔語彙不放行
