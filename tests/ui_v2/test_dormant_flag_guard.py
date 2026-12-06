# -*- coding: utf-8 -*-
"""`DORMANT_WRITE_PATH` 旗標守衛（DEDUP-CODE-A1 補件，O 的建議）。

`tests/ui_v2/conftest.py::_dormant_write_path` 只對頂層宣告 `DORMANT_WRITE_PATH = True` 的測試檔打開「休眠寫入路徑」
（把唯讀兩道開關同時解除）。**唯讀守衛檔（`test_readonly_*.py`）驗的正是第一階段唯讀，不得被打開**：
它們不得宣告該旗標，也不得用 `from X import *` 或具名匯入把旗標從別的模組帶進來
（`pytest` 看的是 `request.module` 的屬性，star-import 一樣會讓旗標出現在該模組上）。

做法：純 AST，不 import 受檢檔、不跑測試；附正控（合成的違規原始碼必須被抓到）、反控（乾淨原始碼不誤報）
與空掃防呆（受檢檔數、宣告旗標的檔數都不得為 0）。"""
import ast
import pathlib

_HERE = pathlib.Path(__file__).resolve().parent
_FLAG = "DORMANT_WRITE_PATH"


def _violations(source: str) -> list:
    """回傳該原始碼裡「宣告或帶入旗標」的位置描述（空 list ＝ 乾淨）。"""
    problems = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == _FLAG for t in node.targets):
            problems.append(f"line {node.lineno}: 指派 {_FLAG}")
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == _FLAG:
            problems.append(f"line {node.lineno}: 註記指派 {_FLAG}")
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    problems.append(f"line {node.lineno}: star-import from {node.module or '.'}")
                elif alias.name == _FLAG or alias.asname == _FLAG:
                    problems.append(f"line {node.lineno}: 匯入 {_FLAG}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname == _FLAG:
                    problems.append(f"line {node.lineno}: import ... as {_FLAG}")
    return problems


def _declares(source: str) -> bool:
    return any("指派" in p or "註記指派" in p for p in _violations(source))


_READONLY_GUARDS = sorted(_HERE.glob("test_readonly_*.py"))


def test_唯讀守衛檔不得宣告或帶入旗標():
    assert len(_READONLY_GUARDS) >= 2, _READONLY_GUARDS   # 空掃防呆：至少 write_surface_guard 與 live_pages_page
    bad = {}
    for path in _READONLY_GUARDS:
        problems = _violations(path.read_text(encoding="utf-8"))
        if problems:
            bad[path.name] = problems
    assert not bad, bad


def test_旗標確實有人宣告_不是空掃():
    declared = [p.name for p in sorted(_HERE.glob("test_*.py"))
                if p.name != pathlib.Path(__file__).name and _declares(p.read_text(encoding="utf-8"))]
    assert len(declared) >= 13, declared   # 目前 13 檔（12 檔去重＋preview_entry_formal_protection）


def test_正控_合成的違規原始碼必須被抓到():
    assert _violations(f"{_FLAG} = True\n")
    assert _violations(f"{_FLAG}: bool = True\n")
    assert _violations("from some_module import *\n")
    assert _violations(f"from some_module import {_FLAG}\n")
    assert _violations(f"from some_module import other as {_FLAG}\n")
    assert _violations(f"import some_module as {_FLAG}\n")
    assert _violations(f"def f():\n    {_FLAG} = True\n")   # 非頂層也算（保守：任何位置都不准）


def test_反控_乾淨的原始碼不誤報():
    assert _violations("import pytest\nfrom x import y\nz = 1\n") == []
    assert _violations(f"# {_FLAG} = True 只在註解\nVALUE = '{_FLAG}'\n") == []
