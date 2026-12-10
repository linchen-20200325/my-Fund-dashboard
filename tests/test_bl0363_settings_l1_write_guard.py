# -*- coding: utf-8 -*-
"""BL-0363 守衛（不改行為）：設定試算表 L1 的寫入面只准「對 `SETTINGS_SHEET_ID` 那一本、既定規格內的動作」。

守的事實（`50` §7.1：分頁不存在時建立**分頁**並寫一次標頭——既定規格，本檔**不改**它；本檔擋的是規格之外的擴張）：
1. 設定 L1 **不得建立或複製整本試算表**（`create`／`copy`／`import_csv`／`duplicate_sheet`…），也不得刪分頁、刪試算表。
2. 唯一允許的「建分頁」是 `_worksheet_for_append` 內的一次 `add_worksheet`。
3. 唯一的開本方式是 `open_by_key(sheet_id)`，且 `sheet_id` 只來自 `settings_sheet_id()`（secret `SETTINGS_SHEET_ID`）；
   公開寫入函式的參數裡**沒有**可指定目標試算表的欄位（`clear_cache(sheet_id)` 只清快取，不是寫入目標）。
4. 行為面：實跑三條寫入路徑，客戶端遇到任何「開本以外」的方法就失敗；`open_by_key` 只被以 secret 值呼叫；不出現 `del_worksheet`／`duplicate_sheet`。
5. ui_v2 內沒有任何 gspread 呼叫（寫入目標不可能由畫面層指定）。
"""
from __future__ import annotations

import ast
import pathlib

import pytest

from _fake_settings_sheet import FakeClient, FakeSpreadsheet
from infra import gspread_retry as GR
from infra import source_backoff as SB
from repositories import settings_sheet_repository as R

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO_FILE = ROOT / "repositories" / "settings_sheet_repository.py"

#: 整本試算表層級的建立／複製／刪除／分享，以及以非 key 方式開本——全部不准出現在設定 L1。
FORBIDDEN_ATTRS = {
    "create", "copy", "copy_worksheet", "duplicate_sheet", "import_csv", "del_spreadsheet", "delete_spreadsheet",
    "del_worksheet", "delete_worksheet", "open_by_url", "open_by_title", "open", "openall", "list_spreadsheet_files",
    "share", "remove_permissions", "list_permissions", "transfer_ownership",
}
SECRET_SHEET = "sheet-from-secret-only"


def _attr_calls(tree) -> list:
    """所有 `<x>.name(...)` 呼叫 → [(name, lineno, enclosing function name or None)]。"""
    out = []

    def visit(node, fn):
        for child in ast.iter_child_nodes(node):
            cur = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                out.append((child.func.attr, child.lineno, fn))
            visit(child, cur)

    visit(tree, None)
    return out


def _tree():
    return ast.parse(REPO_FILE.read_text(encoding="utf-8"))


# ── 1+2+3 靜態守衛 ──────────────────────────────────────────────────────────
def test_no_spreadsheet_create_copy_delete_or_alternate_open_in_settings_l1():
    bad = [(n, ln, fn) for n, ln, fn in _attr_calls(_tree()) if n in FORBIDDEN_ATTRS]
    assert not bad, f"設定 L1 出現規格外的試算表層級動作（名稱, 行, 函式）：{bad}"


def test_add_worksheet_only_once_inside_worksheet_for_append():
    hits = [(ln, fn) for n, ln, fn in _attr_calls(_tree()) if n == "add_worksheet"]
    assert len(hits) == 1 and hits[0][1] == "_worksheet_for_append", hits


def test_open_by_key_single_call_in_run_with_sheet_id_from_settings_secret():
    tree = _tree()
    hits = [(ln, fn) for n, ln, fn in _attr_calls(tree) if n == "open_by_key"]
    # `with_gspread_retry(client.open_by_key, sheet_id)` 是「傳遞」而非呼叫 → 在 AST 以 Attribute 引用出現；單獨檢查。
    refs = [node for node in ast.walk(tree) if isinstance(node, ast.Attribute) and node.attr == "open_by_key"]
    assert len(refs) == 1 and not hits, (len(refs), hits)
    run = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "_run")
    src = ast.get_source_segment(REPO_FILE.read_text(encoding="utf-8"), run)
    assert "sheet_id = settings_sheet_id(mask=mask)" in src and "with_gspread_retry(client.open_by_key, sheet_id)" in src


def test_public_write_functions_take_no_target_spreadsheet_parameter():
    tree = _tree()
    target_like = {"sheet_id", "spreadsheet_id", "spreadsheet", "sheet_url", "url", "key", "client", "gc"}
    bad = {}
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and not fn.name.startswith("_") and fn.name != "clear_cache":
            names = {a.arg for a in fn.args.args + fn.args.kwonlyargs} & target_like
            if names:
                bad[fn.name] = sorted(names)
    assert not bad, f"公開函式不得讓呼叫端指定寫入目標：{bad}"


# ── 4 行為守衛：假客戶端遇到「開本以外」的任何方法就失敗 ───────────────────────
class _StrictClient(FakeClient):
    """只准 `open_by_key`；其餘任何屬性（create／copy／open_by_url…）一碰就 AssertionError。"""

    def __getattr__(self, name):
        raise AssertionError(f"設定 L1 不得呼叫 client.{name}")


@pytest.fixture
def strict_env(monkeypatch):
    book = FakeSpreadsheet()
    client = _StrictClient(book)
    secrets = {"SETTINGS_SHEET_ID": SECRET_SHEET,
               "google_service_account": {"client_email": "sa@example.iam.gserviceaccount.com"}}
    monkeypatch.setattr(R, "get_secret", lambda key, default=None: secrets.get(key, default))
    monkeypatch.setattr(R, "_make_client", lambda creds: client)
    monkeypatch.setattr(GR.time, "sleep", lambda _s: None)
    R.clear_cache()
    SB.reset_all()
    yield book, client
    R.clear_cache()
    SB.reset_all()


def _mask(text: str) -> str:
    return text


def test_write_paths_open_only_the_secret_sheet_and_never_create_copy_or_delete(strict_env):
    book, client = strict_env
    R.save_user_setting("view_start", "2026-01-01", "date", mask=_mask)            # 分頁不存在 → 建分頁（既定規格）
    opened = R.open_fetch_log("淨值", mask=_mask)
    R.close_fetch_log(opened, outcome="ok", row_count=1, message=None, mask=_mask)
    assert client.opened and set(client.opened) == {SECRET_SHEET}, client.opened     # 每一次開本都是 secret 那一本
    names = {c[0] for c in book.calls}
    assert not names & {"del_worksheet", "duplicate_sheet", "create", "copy"}, names
    assert [c for c in book.calls if c[0] == "add_worksheet"], "前提：分頁建立是既定規格內的唯一建立動作"


def _mi_row():
    return {"indicator_key": "vol_index", "obs_date": "2026-09-01", "release_date": "2026-09-01",
            "value_num": 17.42, "value_unit": "index", "source_tier": "市場指標", "is_revised": False,
            "fetched_at": "2026-09-25T06:00:00Z"}


def test_append_market_indicator_opens_only_the_secret_sheet(strict_env):
    """第 4 個 `_run(write=True)` 呼叫點：append_market_indicator 同樣只開 secret 那一本、不建／複製／刪。"""
    book, client = strict_env
    out = R.append_market_indicator([_mi_row()], mask=_mask)
    assert out["appended"] == 1, out
    assert client.opened and set(client.opened) == {SECRET_SHEET}, client.opened
    names = {c[0] for c in book.calls}
    assert not names & {"del_worksheet", "duplicate_sheet", "create", "copy"}, names
    with pytest.raises(TypeError):
        R.append_market_indicator([_mi_row()], mask=_mask, sheet_id="OTHER")           # type: ignore[call-arg]
    assert "OTHER" not in client.opened


def test_sheet_id_argument_cannot_redirect_the_write_target(strict_env):
    book, client = strict_env
    with pytest.raises(TypeError):
        R.save_user_setting("view_start", "2026-01-01", "date", mask=_mask, sheet_id="OTHER")     # type: ignore[call-arg]
    assert "OTHER" not in client.opened


# ── 5 ui_v2 沒有 gspread 呼叫 ──────────────────────────────────────────────
def test_ui_v2_has_no_gspread_import_or_spreadsheet_calls():
    bad = []
    for p in sorted((ROOT / "ui_v2").rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import) and any(a.name.split(".")[0] == "gspread" for a in node.names):
                bad.append((str(p.relative_to(ROOT)), node.lineno, "import gspread"))
            if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "gspread":
                bad.append((str(p.relative_to(ROOT)), node.lineno, "from gspread"))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in (FORBIDDEN_ATTRS | {"open_by_key", "add_worksheet"}):
                bad.append((str(p.relative_to(ROOT)), node.lineno, node.func.attr))
    assert not bad, bad
