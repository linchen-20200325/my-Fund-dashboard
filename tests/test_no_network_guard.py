"""測試斷網守衛本身：非 loopback 與 proxy 埠必被擋（connect／connect_ex）；loopback 放行；allow_network 標記可放行。不連網。

涵蓋範圍（已知限制）：只攔 function-scope 內、本行程的 `socket.socket.connect`／`connect_ex`。
子行程、module／session 層 fixture、測試收集期的連線，都不受守衛。
"""
from __future__ import annotations

import errno
import socket

import pytest


def test_non_loopback_is_blocked():
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("93.184.216.34", 443))
    finally:
        s.close()


def test_non_loopback_connect_ex_is_blocked_and_returns_errno():
    s = socket.socket()
    try:
        assert s.connect_ex(("93.184.216.34", 443)) == errno.ECONNREFUSED
    finally:
        s.close()


def test_proxy_port_on_loopback_is_blocked(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:33707")
    s = socket.socket()
    try:
        with pytest.raises(ConnectionError, match="斷網守衛"):
            s.connect(("127.0.0.1", 33707))
        assert s.connect_ex(("127.0.0.1", 33707)) == errno.ECONNREFUSED
    finally:
        s.close()


def test_loopback_is_allowed():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    c = socket.socket()
    try:
        c.connect(srv.getsockname())     # 不丟斷網守衛的 ConnectionError
        c2 = socket.socket()
        try:
            assert c2.connect_ex(srv.getsockname()) == 0
        finally:
            c2.close()
    finally:
        c.close()
        srv.close()


def test_guard_is_installed_in_unmarked_tests(request):
    assert socket.socket.connect is not request.config._real_socket_connect
    assert socket.socket.connect_ex is not request.config._real_socket_connect_ex


@pytest.mark.allow_network
def test_allow_network_marker_leaves_real_connect_untouched(request):
    """守衛的真實參照在 pytest_configure（任何 fixture 之前）固定；刪掉 fixture 的標記分支，這條會轉紅。不實際連線。"""
    assert socket.socket.connect is request.config._real_socket_connect
    assert socket.socket.connect_ex is request.config._real_socket_connect_ex


# ── 嚴格模式：任何對外嘗試＝該測試失敗（不能靠降級路徑吞掉）──────────────
def test_strict_violations_lists_swallowed_attempts_per_test(request):
    s = socket.socket()
    try:
        try:
            s.connect(("93.184.216.34", 443))
        except ConnectionError:
            pass                                     # 測試本體吞掉例外（降級路徑通過的樣子）
    finally:
        s.close()
    # 守衛自測檔本身豁免（刻意去撞）；同一筆紀錄對「非豁免」nodeid 才算違規
    assert request.config._strict_violations(request.node.nodeid) == []


def test_strict_mode_fails_a_test_that_swallows_the_blocked_connection(tmp_path):
    """端到端（子行程）：吞掉 ConnectionError 仍靠降級路徑「通過」的測試，在嚴格模式下必須失敗；allow_network 與無外連者不受影響。"""
    import subprocess
    import sys
    from pathlib import Path
    probe = tmp_path / "test_probe_strict.py"
    probe.write_text(
        "import socket\n"
        "def test_swallows_attempt():\n"
        "    s = socket.socket()\n"
        "    try:\n"
        "        s.connect(('93.184.216.34', 443))\n"
        "    except ConnectionError:\n"
        "        pass\n"
        "    finally:\n"
        "        s.close()\n"
        "def test_no_attempt_is_fine():\n"
        "    assert 1 + 1 == 2\n",
        encoding="utf-8")
    import os
    tests_dir = Path(__file__).resolve().parent
    repo_root = tests_dir.parent
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root)
    # 子行程以 shim plugin 載入 tests/conftest.py（與全套件同一份守衛；不能 `-p conftest`，會撞到 repo 根目錄的 conftest.py）
    (tmp_path / "guard_shim.py").write_text(
        "import importlib.util as _u\n"
        f"_s = _u.spec_from_file_location('guard_conftest_real', {str(tests_dir / 'conftest.py')!r})\n"
        "_m = _u.module_from_spec(_s); _s.loader.exec_module(_m)\n"
        "globals().update({k: v for k, v in vars(_m).items() if not k.startswith('__')})\n",
        encoding="utf-8")
    env["PYTHONPATH"] = os.pathsep.join([str(tmp_path), str(repo_root)])
    r = subprocess.run(
        [sys.executable, "-m", "pytest", str(probe), "-q", "-p", "no:cacheprovider",
         "-p", "guard_shim", "--rootdir", str(tmp_path)],
        cwd=str(repo_root), capture_output=True, text=True, timeout=120, env=env)
    out = r.stdout + r.stderr
    assert "嚴格模式" in out, out[-1500:]
    assert "1 error" in out and r.returncode != 0, out[-1500:]      # teardown 失敗＝該測試 ERROR，整體退出碼非 0
    assert "passed" in out, out[-1500:]                              # 無外連的那支照常通過


# ── P1 存活變異體補強：connect_ex 記錄、豁免前綴不可放寬 ──────────────────────────
def _blocked_list(request) -> list:
    """守衛模組內的 _BLOCKED 串列（經 config 掛載的函式的 __globals__ 取得，避免二次 import conftest）。"""
    return request.config._strict_violations.__globals__["_BLOCKED"]


def test_connect_ex_attempt_is_recorded_for_strict_mode(request):
    """connect_ex 路徑也必須記錄被擋位址；否則「用 connect_ex 偵測連線」的程式碼能靠降級路徑繞過嚴格模式。"""
    blocked = _blocked_list(request)
    before = len(blocked)
    s = socket.socket()
    try:
        assert s.connect_ex(("93.184.216.34", 443)) == errno.ECONNREFUSED
    finally:
        s.close()
    new = blocked[before:]
    assert [a for t, a in new if t == request.node.nodeid] == [repr(("93.184.216.34", 443))]
    del blocked[before:]                              # 自測刻意去撞，清掉以免污染結尾彙總


def test_strict_exemption_is_only_the_guard_selftest_file(request):
    """豁免前綴只能是守衛自測檔：其他 tests/ 檔、同前綴的相似檔名都必須被嚴格模式判違規。"""
    blocked = _blocked_list(request)
    before = len(blocked)
    ids = ["tests/test_other.py::t", "tests/test_no_network_guar.py::t"]
    try:
        for i in ids:
            blocked.append((i, "('93.184.216.34', 443)"))
        blocked.append(("tests/test_no_network_guard.py::t", "('93.184.216.34', 443)"))
        sv = request.config._strict_violations
        assert sv("tests/test_other.py::t") != []
        assert sv("tests/test_no_network_guar.py::t") != []
        assert sv("tests/test_no_network_guard.py::t") == []        # 只有守衛自測檔豁免
    finally:
        del blocked[before:]


def _allow_network_users(root) -> "list[tuple[str, int]]":
    """掃 root 下所有 .py（排除守衛本身與 conftest）中 `allow_network` 的**任意文字出現**次數（含 pytestmark／別名匯入／字串形）。"""
    from pathlib import Path
    out = []
    for f in sorted(Path(root).rglob("*.py")):
        if f.name in ("test_no_network_guard.py", "conftest.py"):
            continue
        n = f.read_text(encoding="utf-8").count("allow_network")
        if n:
            out.append((f.relative_to(root).as_posix(), n))
    return out


def test_allow_network_marker_is_not_spreading():
    """allow_network 是對斷網守衛的例外：全專案只允許 1 支（ui_v2 lane guard 的死代理測試，連的是本機 loopback:9）。
    以「全檔文字出現計數」判定（不依賴特定寫法）；新增任何使用者（任意形式）必須先改本斷言並說明理由。"""
    from pathlib import Path
    users = _allow_network_users(Path(__file__).resolve().parent)
    assert users == [("ui_v2/test_ui_v2_lane_guards.py", EXPECTED_LANE_GUARD_MENTIONS)], users


EXPECTED_LANE_GUARD_MENTIONS = 2          # 該檔：理由註解 1 處＋裝飾器 1 處


@pytest.mark.parametrize("body", [
    "import pytest\npytestmark = pytest.mark.allow_network\n",                 # 模組層 pytestmark
    "from pytest import mark\n\n@mark.allow_network\ndef test_x():\n    pass\n",    # 別名匯入
    "import pytest\n\ndef test_x(request):\n    request.applymarker('allow_network')\n",   # 字串形
])
def test_allow_network_scan_catches_bypass_forms(tmp_path, body):
    """探針：各種繞過寫法放進樹中都必須被掃到（正則只認 @pytest.mark.allow_network 的舊實作會漏）。"""
    (tmp_path / "test_probe.py").write_text(body, encoding="utf-8")
    assert _allow_network_users(tmp_path) == [("test_probe.py", 1)]
