"""CI 守衛（O1／G1）：產品程式碼（全 repo，排除 tests／docs／資料目錄）不得直接 import 繞過
urllib3／requests 出網守衛的網路客戶端。

「隔離收集器 passed==0 ＝ 沒有連出去」這個前提只在所有出網路徑都經 `shared.restricted_sources.install_egress_guard`
（requests／urllib.request／urllib3 連線池）時成立；curl_cffi／httpx／aiohttp／http.client／socket 等會繞過。
新增合法用途須先在白名單登記並說明為何已有前置閘；遇既有直連不得靜默放行，須列例外交 AI2／G1。

已知限制：以 ast 靜態掃描 import 陳述式與 subprocess／os.system 的字面第一引數；**動態 import**
（`importlib.import_module`、`__import__`、字串組模組名）與動態組出的指令字串偵測不到，需靠程式審查。"""
from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
# 全 repo 掃描；排除測試、文件與非程式資料目錄（隱藏目錄與 venv／__pycache__ 另行略過）
EXCLUDE_DIRS = frozenset({"tests", "docs", "cache", "data_cache", "config", "templates", "node_modules",
                          "__pycache__", "venv", "env", "build", "dist", "site-packages"})
FORBIDDEN_TOP = frozenset({"curl_cffi", "httpx", "aiohttp", "socket", "pycurl", "websocket", "websockets",
                           "ftplib", "smtplib", "selenium", "cloudscraper", "tls_client", "requests_html",
                           "pytrends", "paramiko", "grpc", "telnetlib", "imaplib", "poplib", "nntplib", "pyppeteer"})
FORBIDDEN_FULL = frozenset({"http.client", "xmlrpc.client"})
# 白名單：{相對路徑: 允許的頂層模組}（皆已確認；非 fetch 路徑或已有前置閘）
ALLOW = {
    "repositories/financial_repository.py": {"yfinance"},   # yfinance 內部走 curl_cffi；呼叫前已有 blocked_host_status 前置閘
    "infra/html_to_png.py": {"playwright"},                 # Playwright 截圖，非取數
}
WATCHED_EXTRA = frozenset({"yfinance", "playwright"})       # 這兩個只准白名單檔案 import


def _imports(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield n.lineno, a.name
        elif isinstance(n, ast.ImportFrom) and n.module:
            yield n.lineno, n.module
            if n.module == "http":
                for a in n.names:
                    yield n.lineno, f"http.{a.name}"


def _py_files(root: pathlib.Path):
    for p in sorted(root.rglob("*.py")):
        parts = p.relative_to(root).parts[:-1]
        if any(x in EXCLUDE_DIRS or x.startswith(".") for x in parts):
            continue
        yield p


def scan(root: pathlib.Path = ROOT, allow=ALLOW) -> list[str]:
    bad: list[str] = []
    for p in _py_files(root):
        rel = p.relative_to(root).as_posix()
        try:
            imports = list(_imports(p))
        except SyntaxError:
            bad.append(f"{rel}: 無法解析（守衛不得靜默略過）")
            continue
        for lineno, mod in imports:
            top = mod.split(".")[0]
            hit = top in FORBIDDEN_TOP or mod in FORBIDDEN_FULL or top in WATCHED_EXTRA
            if hit and top not in allow.get(rel, set()):
                bad.append(f"{rel}:{lineno} import {mod}")
    return bad


def test_product_dirs_have_no_direct_network_client_imports():
    assert scan() == []


# ── subprocess／os.system 呼叫 curl／wget 的 AST 守衛（外部二進位同樣繞過 Python 層出網守衛）──
_SPAWNERS = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput",
             "system", "popen", "spawnl", "spawnv", "execv", "execvp", "execl", "execlp"}
_NET_BINS = ("curl", "wget")


def _first_arg_tokens(node):
    """呼叫的第一個引數：字串→切詞；list／tuple 的字串元素→逐一；其餘（動態）回空（偵測不到，見 docstring 限制）。"""
    import re as _re
    a = node.args[0] if node.args else None
    if a is None:
        return []
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        return _re.split(r"[\s;|&]+", a.value)
    if isinstance(a, (ast.List, ast.Tuple)):
        return [e.value for e in a.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


def scan_shell_network(root: pathlib.Path = ROOT) -> list[str]:
    bad: list[str] = []
    for p in _py_files(root):
        rel = p.relative_to(root).as_posix()
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            bad.append(f"{rel}: 無法解析（守衛不得靜默略過）")
            continue
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name not in _SPAWNERS:
                continue
            for tok in _first_arg_tokens(n):
                if pathlib.PurePosixPath(tok).name.lower() in _NET_BINS:
                    bad.append(f"{rel}:{n.lineno} {name}(… {tok} …)")
    return bad


def test_product_code_does_not_shell_out_to_curl_or_wget():
    assert scan_shell_network() == []


def test_shell_scanner_negative_control(tmp_path):
    (tmp_path / "a.py").write_text(
        "import subprocess, os\n"
        "subprocess.run(['curl', '-s', 'https://x'])\n"
        "subprocess.check_output('wget -q https://x', shell=True)\n"
        "os.system('/usr/bin/curl https://x')\n"
        "subprocess.run(['ls', '-l'])\n", encoding="utf-8")
    got = scan_shell_network(tmp_path)
    assert len(got) == 3 and not any("ls" in g for g in got)


def test_scanner_detects_forbidden_imports(tmp_path):
    """突變證明：掃描器真的會抓（避免守衛空轉），含新增清單與子目錄／根目錄檔。"""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "x.py").write_text("import httpx\nfrom http import client\nimport socket\n", encoding="utf-8")
    (tmp_path / "scripts" / "y.py").write_text("import paramiko\nfrom selenium import webdriver\nimport http.client\n", encoding="utf-8")
    got = scan(tmp_path, {})
    assert len(got) == 6 and any("paramiko" in g for g in got) and any("selenium" in g for g in got)
    (tmp_path / "scripts" / "ok.py").write_text("import yfinance\n", encoding="utf-8")
    assert any("scripts/ok.py" in g for g in scan(tmp_path, {}))
    assert not any("scripts/ok.py" in g for g in scan(tmp_path, {"scripts/ok.py": {"yfinance"}}))


def test_scanner_skips_tests_docs_and_hidden_dirs(tmp_path):
    for d in ("tests", "docs", ".hidden"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "z.py").write_text("import httpx\n", encoding="utf-8")
    assert scan(tmp_path, {}) == []


def test_scanner_fails_loud_on_unparseable_file(tmp_path):
    (tmp_path / "bad.py").write_text("def (:\n", encoding="utf-8")
    assert scan(tmp_path, {}) and "無法解析" in scan(tmp_path, {})[0]


def test_scanner_detects_new_forbidden_entries(tmp_path):
    (tmp_path / "n.py").write_text("import telnetlib, imaplib, poplib, nntplib, pyppeteer\nimport xmlrpc.client\n", encoding="utf-8")
    assert len(scan(tmp_path, {})) == 6
