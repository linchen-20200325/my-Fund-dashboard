"""tests/conftest.py — pytest 全域前置。

## 唯一職責：prime 匯入順序

`services.fund_service` ↔ `fund_fetcher` 之間存在**既有的 latent 循環 import**
（`fund_fetcher.py:316` 回頭 `from services.fund_service import _RF_ANNUAL`）。

任何測試檔若把 `services.fund_service`（或會連帶拉起它的下游模組）當成該檔的
**第一個** import，就會撞進循環 → pytest **收集階段 ERROR**。

失敗模式特別惡劣：
- 是**整檔收集失敗**，不是單條測試紅 —— 總結只顯示
  `ERROR tests/xxx.py` + `Interrupted: 1 error during collection`；
- 訊息完全不提「循環 import」，很容易被誤判成「新測試寫壞了」而回頭亂改。

## 為什麼要用 conftest 而不是每個檔各自記得

在本檔誕生前，靠的是「每個測試檔自己記得先 import fund_fetcher」：

- `tests/test_nav_history_consume.py:18-21`（有完整註解）
- `tests/test_fund_load_enriched.py`
- `tests/test_nav_history_visibility.py`（2026-08-11 忘了 → 當場 collection ERROR，
  本檔因此誕生）

三個檔案、兩次踩坑。conftest 在**所有測試收集之前**跑一次，往後新增測試檔
不必再知道這件事。

⚠️ 既有那三個檔案裡的 prime import **刻意保留**（重複 import 是 no-op），
讓它們單獨執行（`python -m pytest tests/test_xxx.py`）時也不依賴本檔。

## 前提

`import fund_fetcher` 需要 repo root 在 `sys.path`。本專案三個 pytest 入口
全部走 `python -m pytest`（會把 CWD 放進 `sys.path`）：
- `.pre-commit-config.yaml` 的 `pytest-smoke` hook
- `.github/workflows/pr-check.yml` 的 schema-gate 與 slow lane

若日後改成裸 `pytest` 或搬動工作目錄，這裡會**立刻整批紅**（而不是靜默失效）
—— 那是正確的訊號，代表 import 前提變了，要一起處理。
"""
from __future__ import annotations

# 走自然入口，讓循環在正確的方向上先解開。這一行**不是多餘的 import**，
# 拿掉會讓部分測試檔在收集階段 ERROR（見上方 docstring）。
import fund_fetcher  # noqa: F401


# ════════════════════════════════════════════════════════════
# 第二職責：每條測試前後清空「來源退避」狀態（v3 憲法 §02）
# ════════════════════════════════════════════════════════════
# `infra.source_backoff` 的狀態是 **module-level、跨呼叫存活**的（這正是它的用途：
# 讓下一次 rerun 不要再打同一個剛失敗的來源）。在 pytest 裡這會變成**跨測試污染**：
# `tests/test_proxy_infra.py` 有 30+ 條測試共用同一個假 host `example.com`，
# 只要前一條讓它進了退避，後面每一條都會在 `fetch_url` 進場處被跳過 → 整批假紅。
#
# ⚠️ 這是**測試隔離**，不是把功能關掉：真正驗證退避行為的
# `tests/test_source_backoff.py` 會在自己的測試體內主動製造失敗再斷言，
# 本 fixture 只保證每條測試從乾淨狀態開始（等同 production 的「全域刷新」）。
import pytest as _pytest


@_pytest.fixture(autouse=True)
def _clear_moneydj_url_cache():
    """2026-10-13：A 鏈 L1 `fetch_fund_from_moneydj_url` 補回 15 分鐘快取（module-level、跨呼叫存活）。
    測試隔離同上一個 fixture 的理由：前一條測試的替身結果不得被下一條命中。驗證快取本身的測試在測試體內自己呼叫。"""
    from repositories.fund.fund_orchestration import fetch_fund_from_moneydj_url as _f
    _f.cache_clear()
    yield
    _f.cache_clear()


@_pytest.fixture(autouse=True)
def _legacy_restricted_sources(request, monkeypatch):
    """受限來源隔離（RESTRICTED_SOURCES_ISOLATION，runtime 預設 on）：既有測試驗的是「取數／讀存檔管線本身」，
    以回滾開關固定舊行為（off）；斷言一律不放寬。隔離的預設行為由標記 `isolation_default` 的測試
    （tests/test_restricted_sources_isolation.py）以 on 驗證，含各入口的 mutant。"""
    if request.node.get_closest_marker("isolation_default") is None:
        monkeypatch.setenv("RESTRICTED_SOURCES_ISOLATION", "off")
    else:
        monkeypatch.delenv("RESTRICTED_SOURCES_ISOLATION", raising=False)
    yield


@_pytest.fixture(autouse=True)
def _reset_source_backoff():
    from infra import source_backoff as _sb
    _sb.reset_all()
    yield
    _sb.reset_all()


# ── 測試斷網守衛（2026-12-10）──────────────────────────────────────────
# 目的：測試絕不對外連線。已實測 main 上有 8 支測試漏 mock，實際打出 HTTPS（經本機 proxy），
# 在受限環境被 403、在開放環境則會真的取數，並使結果依賴外部資料／網路。
# 作法：session 層攔 socket.connect —— 非 loopback 位址、以及 HTTP(S)_PROXY 指向的 proxy 埠一律丟
# `ConnectionError`（等同「連線失敗」，與漏 mock 時在受限網路的行為相同；程式既有的降級路徑照常走）。
# loopback（Streamlit AppTest／瀏覽器測試自起的本機 server）不受影響。
# 確需連網的測試須自行標 `@pytest.mark.allow_network` 並說明理由（目前 0 支）。
import errno as _errno
import os as _os
import socket as _socket
from urllib.parse import urlparse as _urlparse


def _proxy_ports() -> "set[int]":
    ports: "set[int]" = set()
    for _k in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        _v = _os.environ.get(_k)
        if _v:
            try:
                _p = _urlparse(_v if "//" in _v else "//" + _v).port
            except ValueError:
                _p = None
            if _p:
                ports.add(_p)
    return ports


_LOOPBACK = ("127.0.0.1", "::1", "localhost", "0.0.0.0")
_REAL_CONNECT = _socket.socket.connect          # 本檔被載入時（任何 fixture 之前）的真實函式
_REAL_CONNECT_EX = _socket.socket.connect_ex
_BLOCKED: "list[tuple[str, str]]" = []          # (測試 nodeid, 被擋位址)：結尾彙總，讓「被擋但仍通過」的測試看得見
_CURRENT = {"id": ""}


def _is_blocked(address) -> bool:
    if isinstance(address, tuple) and address:
        _host, _port = address[0], (address[1] if len(address) > 1 else None)
        return str(_host) not in _LOOPBACK or _port in _proxy_ports()
    return False


def _guarded_connect(self, address, *args, **kwargs):
    if _is_blocked(address):
        _BLOCKED.append((_CURRENT["id"], repr(address)))
        raise ConnectionError(f"[tests 斷網守衛] 測試不得對外連線：{address!r}（需連網請標 allow_network）")
    return _REAL_CONNECT(self, address, *args, **kwargs)


def _guarded_connect_ex(self, address, *args, **kwargs):
    if _is_blocked(address):
        _BLOCKED.append((_CURRENT["id"], repr(address)))
        return _errno.ECONNREFUSED                 # connect_ex 慣例：回錯誤碼而非丟例外
    return _REAL_CONNECT_EX(self, address, *args, **kwargs)


_STRICT_EXEMPT_PREFIX = "tests/test_no_network_guard.py"     # 守衛自測刻意去撞，不套嚴格模式


def _strict_violations(nodeid: str) -> "list[str]":
    """該測試本次被擋下的對外連線位址（守衛自測檔豁免）。"""
    if nodeid.startswith(_STRICT_EXEMPT_PREFIX):
        return []
    return [a for t, a in _BLOCKED if t == nodeid]


def pytest_configure(config):
    config._strict_violations = _strict_violations
    # 供守衛自測取用「守衛安裝前」的真實函式（不經 `import tests.conftest`，那會在守衛安裝後才載入第二份）
    config._real_socket_connect = _REAL_CONNECT
    config._real_socket_connect_ex = _REAL_CONNECT_EX


@_pytest.fixture(autouse=True)
def _no_network_in_tests(request):
    if request.node.get_closest_marker("allow_network"):
        yield
        return
    _CURRENT["id"] = request.node.nodeid
    _socket.socket.connect = _guarded_connect
    _socket.socket.connect_ex = _guarded_connect_ex
    try:
        yield
    finally:
        _socket.socket.connect = _REAL_CONNECT
        _socket.socket.connect_ex = _REAL_CONNECT_EX
        _CURRENT["id"] = ""
    # 嚴格模式（2026-12-10 AI2 裁示）：任何對外嘗試＝該測試失敗，不再「攔下並列出、靠降級路徑通過」。
    # 於 teardown 判定（測試本體可能吞掉 ConnectionError）；守衛自測檔刻意去撞，豁免。
    _viol = _strict_violations(request.node.nodeid)
    if _viol:
        _pytest.fail(f"[tests 斷網守衛・嚴格模式] 測試對外連線 {len(_viol)} 次：{_viol[:3]}"
                     "（改為 stub 該來源，或確需連網者標 allow_network 並說明理由）", pytrace=False)


class _OfflineSession:
    """顯式「網路失敗」替身：get／post 一律丟 requests.ConnectionError（與離線／被擋時真實行為同形）。"""

    def get(self, *a, **k):
        import requests
        raise requests.exceptions.ConnectionError("tests offline_http：網路被顯式 stub 為失敗")

    post = get


@_pytest.fixture
def offline_http(monkeypatch):
    """測試密閉用（需顯式採用）：把 `infra.proxy` 的共用 Session 換成「必失敗」替身。

    給「本意不驗網路、但整頁／整鏈渲染會順帶觸發取數」的測試：取數照走既有降級路徑，但 0 次對外嘗試
    （不靠斷網守衛攔下）。要驗成功路徑的測試請自行 stub 對應來源，不要用本 fixture。
    """
    import infra.proxy as _proxy
    import requests as _rq
    monkeypatch.setattr(_proxy, "_get_thread_session", lambda: _OfflineSession())

    def _offline_request(self, *a, **k):    # requests.get／post／任何 Session（含模組級 SESSION）都經此 → 顯式失敗
        raise _rq.exceptions.ConnectionError("tests offline_http：網路被顯式 stub 為失敗")

    monkeypatch.setattr(_rq.sessions.Session, "request", _offline_request)

    import urllib.error as _ue
    import urllib.request as _ur

    def _offline_urlopen(*a, **k):          # urllib 直連（如 TDCC openapi）→ 顯式失敗
        raise _ue.URLError("tests offline_http：網路被顯式 stub 為失敗")

    monkeypatch.setattr(_ur, "urlopen", _offline_urlopen)
    yield


def pytest_terminal_summary(terminalreporter):
    _own = "tests/test_no_network_guard.py"          # 守衛自測是刻意去撞，不列入
    _hits = [(t, a) for t, a in _BLOCKED if not t.startswith(_own)]
    if _hits:
        _tests = sorted({t for t, _ in _hits})
        terminalreporter.write_sep("-", f"斷網守衛攔下 {len(_hits)} 次對外連線（{len(_tests)} 支測試；靠既有降級路徑通過，非 skip）")
        for _t in _tests[:50]:
            terminalreporter.write_line(f"  {_t}")


# No-Fake 硬規則（#7368586709）：ui_v2 五頁的假資料夾具只住 `tests/fixtures/ui_v2_fixtures/`，
# 測試以 `from ui_v2_fixtures import <頁> as fixtures` 取用（含 AppTest 腳本與 visual_fidelity 的子行程腳本之外的行程內匯入）。
# 產品樹沒有、也不得 import 本套件。
import pathlib as _pathlib
import sys as _sys

_UI_V2_FX_DIR = str(_pathlib.Path(__file__).resolve().parent / "fixtures")
if _UI_V2_FX_DIR not in _sys.path:
    _sys.path.insert(0, _UI_V2_FX_DIR)
