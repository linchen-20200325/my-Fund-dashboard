"""CI 守衛（O1／G1）：產品目錄不得直接 import 繞過 urllib3／requests 守衛的網路客戶端。

「隔離收集器 passed==0 ＝ 沒有連出去」這個前提只在所有出網路徑都經 `shared.restricted_sources.install_egress_guard`
（requests／urllib.request／urllib3 連線池）時成立；curl_cffi／httpx／aiohttp／http.client／socket 會繞過。
新增合法用途須先在白名單登記並說明為何已有前置閘。"""
from __future__ import annotations

import ast
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIRS = ("services", "infra", "shared", "repositories")
FORBIDDEN_TOP = {"curl_cffi", "httpx", "aiohttp", "socket"}
FORBIDDEN_FULL = {"http.client"}
# 白名單：{相對路徑: 允許的頂層模組}（皆已確認；非 fetch 路徑或已有前置閘）
ALLOW = {
    "repositories/financial_repository.py": {"yfinance"},   # yfinance 內部走 curl_cffi；呼叫前已有 blocked_host_status 前置閘
    "infra/html_to_png.py": {"playwright"},                 # Playwright 截圖，非取數
}
WATCHED_EXTRA = {"yfinance", "playwright"}                  # 這兩個只准白名單檔案 import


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


def scan(root: pathlib.Path = ROOT, dirs=DIRS, allow=ALLOW) -> list[str]:
    bad: list[str] = []
    for d in dirs:
        for p in sorted((root / d).rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            for lineno, mod in _imports(p):
                top = mod.split(".")[0]
                hit = top in FORBIDDEN_TOP or mod in FORBIDDEN_FULL or top in WATCHED_EXTRA
                if hit and top not in allow.get(rel, set()):
                    bad.append(f"{rel}:{lineno} import {mod}")
    return bad


def test_product_dirs_have_no_direct_network_client_imports():
    assert scan() == []


def test_scanner_detects_forbidden_imports(tmp_path):
    """突變證明：掃描器真的會抓（避免守衛空轉）。"""
    d = tmp_path / "services"
    d.mkdir()
    (d / "x.py").write_text("import httpx\nfrom http import client\nimport socket\n", encoding="utf-8")
    got = scan(tmp_path, ("services",), {})
    assert len(got) == 3 and any("httpx" in g for g in got) and any("http.client" in g for g in got)
    (d / "ok.py").write_text("import yfinance\n", encoding="utf-8")
    assert any("ok.py" in g for g in scan(tmp_path, ("services",), {}))
    assert not any("ok.py" in g for g in scan(tmp_path, ("services",), {"services/ok.py": {"yfinance"}}))
