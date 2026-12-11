"""受限／NV 來源的可逆 fail-closed 隔離開關（單一真相＝`config/source_license.json`）。

背景（GPT c7553554243）：條款禁止或未證權利的來源（FRED 序列、Yahoo 三 symbol、MoneyDJ 衍生），
不得再新增擷取／更新／保存／依賴運算。本模組只判定「此單位是否被隔離」，各取數／讀存檔入口自行呼叫。

* 預設隔離（`RESTRICTED_SOURCES_ISOLATION` 未設或為 `on`）；只有明確設為 `off` 才解除（回滾用，可逆）。
* 缺值明示：被隔離的入口回傳既有的「失敗／缺」形狀（空 DataFrame／Series、`last_error`），
  並帶機器可讀原因 `REASON`；顯示字樣一律走既有規則表（`missing`「◇ 資料未備」），本模組不新增字樣。
* 缺≠0：絕不回 0、不填補、不沿用舊值。
"""
from __future__ import annotations

import contextlib
import contextvars
import os

from shared.source_license import load_registry

ENV_SWITCH = "RESTRICTED_SOURCES_ISOLATION"
REASON = "restricted_source_isolated"
_ISOLATED_CLASSES = ("tos_restricted", "third_party_licensed")


def isolation_on() -> bool:
    """預設 True；僅 `RESTRICTED_SOURCES_ISOLATION=off`（不分大小寫）才解除。"""
    return os.environ.get(ENV_SWITCH, "on").strip().lower() != "off"


def _registry_units(prefix: str) -> dict[str, str]:
    reg = load_registry()
    return {e["unit"]: str(e.get("class")) for e in reg["entries"] if e["unit"].startswith(prefix)}


def restricted_fred_series() -> frozenset[str]:
    """登記簿中被隔離類別的 FRED 序列 id。"""
    return frozenset(u.split(":", 1)[1] for u, c in _registry_units("fred_macro:").items()
                     if c in _ISOLATED_CLASSES and not u.endswith(":*"))


def restricted_yahoo_tickers() -> frozenset[str]:
    """登記簿中被隔離類別的 Yahoo ticker（經 `isolation.yahoo_symbol_map` 對映）。"""
    reg = load_registry()
    mp = reg.get("isolation", {}).get("yahoo_symbol_map", {})
    cls = _registry_units("global_index:")
    return frozenset(t for u, t in mp.items() if cls.get(u) in _ISOLATED_CLASSES)


def _norm_ticker(t: str) -> str:
    return str(t).strip().replace("%5E", "^").replace("%5e", "^").upper()


def is_isolated_fred(series_id: str) -> bool:
    """FRED：主機層（api.stlouisfed.org）被隔離即『任何序列』皆隔離（含未登記序列，如 liquidity_engine 用的）。
    登記簿序列另列在 `restricted_fred_series()`（匯出閘用）。"""
    return bool(blocked_host_status("https://api.stlouisfed.org/")) or (
        isolation_on() and str(series_id).strip().upper() in restricted_fred_series())


def is_isolated_yahoo(ticker: str) -> bool:
    """Yahoo：主機層（finance.yahoo.com）被隔離即『任何 ticker』皆隔離（含 HG=F、USDTWD=X、個股）。"""
    return bool(blocked_host_status("https://query1.finance.yahoo.com/")) or (
        isolation_on() and _norm_ticker(ticker) in restricted_yahoo_tickers())


def is_isolated_unit(unit: str) -> bool:
    """`<table>:<key>` 單位（匯出用）是否被隔離：精確登記優先，其次 `<table>:*`；未登記不在此判（由公開閘 fail-closed）。"""
    if not isolation_on():
        return False
    entries = {e["unit"]: e for e in load_registry()["entries"]}
    e = entries.get(unit) or entries.get(f"{unit.split(':', 1)[0]}:*")
    return bool(e) and e.get("class") in _ISOLATED_CLASSES


def is_isolated_moneydj_persist() -> bool:
    """MoneyDJ 衍生的『持久化』路徑（cache/nav 讀寫、雲端 Sheet 回填、本機增量更新）是否隔離。"""
    return isolation_on() and any(
        c in _ISOLATED_CLASSES for u, c in _registry_units("moneydj:").items())


SOURCE_RIGHTS_UNVERIFIED = "source_rights_unverified"   # 保存權利未證（與 REASON＝來源已隔離 互斥分列）

# 回填鏈的來源標籤 → 登記簿單位／代表主機（標籤取括號前；未知標籤一律 fail-closed＝rights_unverified）
_PERSIST_UNIT = {"moneydj": "moneydj:nav", "yahoo": "yahoo_finance:nav", "morningstar": "morningstar:nav",
                 # G1 L-3（c.7610995862 之後）：回填鏈實際產出的來源標籤。下列五個 MoneyDJ 引擎別名（主線／銀行平台／保險子網域／
                 # 30 日頁）與 yahoo_finance 都是既有登記單位的同源別名——**狀態仍由登記簿判**（`is_isolated_unit`），
                 # 不是寫死「受限」：登記簿改了，這裡跟著變。未列入的未知標籤仍 fail-closed＝source_rights_unverified。
                 "tcb_moneydj": "moneydj:nav", "moneydj_www": "moneydj:nav", "moneydj_nav30": "moneydj:nav",
                 "insurance_subdomain": "moneydj:nav", "bank_platform": "moneydj:nav",
                 "yahoo_finance": "yahoo_finance:nav"}
_PERSIST_HOST = {"moneydj": "www.moneydj.com", "morningstar": "lt.morningstar.com",
                 "cnyes": "fund.cnyes.com", "fundclear": "www.fundclear.com.tw"}


# 使用者自有資料（手動 CSV 匯入）：不是抓取來源，無第三方權利問題；仍只寫私有儲存（雲端 Sheet 為使用者自己的）。
_PERSIST_OWN_DATA = frozenset({"user_upload"})


def persist_gate(source: str) -> tuple[bool, str]:
    """『保存』閘門（與『抓取』分軸）：回 (可保存?, 原因碼)。**預設 fail-closed**。

    - 隔離關（回滾開關）→ (True, "")，維持舊行為。
    - 來源主機／單位已隔離（tos_restricted／third_party_licensed／登記封鎖主機）→ (False, REASON)。
    - 其餘僅當登記簿判定 `open_attrib`／`own_content`（證據齊全、未過期）才可保存；
      未登記／unknown／NV → (False, SOURCE_RIGHTS_UNVERIFIED)。
    兩原因碼互斥；不另造清單，沿用 host_status／登記簿；不因轉綠改登記簿。"""
    if not isolation_on():
        return True, ""
    name = str(source or "").split("(", 1)[0].strip().lower()
    if name in _PERSIST_OWN_DATA:
        return True, ""   # 使用者自行上傳的自有資料：僅寫其私有儲存（AI2 12/11 裁示）；非任何第三方來源
    host = _PERSIST_HOST.get(name)
    if host and host_status(host) is not None:
        return False, REASON
    unit = _PERSIST_UNIT.get(name)
    if unit:
        if is_isolated_unit(unit):
            return False, REASON
        from shared.source_license import is_public_allowed
        if is_public_allowed(unit):
            return True, ""
    return False, SOURCE_RIGHTS_UNVERIFIED


def isolation_message(what: str) -> str:
    return f"{REASON}: {what}（RESTRICTED_SOURCES_ISOLATION=on；缺≠0，未取得）"


# ── 主機層出口守衛（涵蓋全部 raw requests／urllib 路徑，免逐點改 40+ 取數入口）──────────
class RestrictedSourceIsolated(OSError):
    """連線目標屬受限／NV 來源且隔離開啟。繼承 OSError：既有取數路徑多已 `except Exception` → 回缺值（缺≠0）。"""


_HOSTS_CACHE: dict = {"mtime": None, "hosts": None}   # 登記簿 mtime 變才重讀（避免每請求讀檔）


def blocked_hosts() -> dict[str, str]:
    """登記簿 `isolation.blocked_hosts` → {host_suffix: status}。以 mtime 快取；讀取／解析失敗 raise（呼叫端 fail-closed）。"""
    from shared import source_license as _sl
    mt = _sl._REGISTRY_PATH.stat().st_mtime_ns          # 檔缺 → FileNotFoundError（不快取舊值）
    if _HOSTS_CACHE["hosts"] is None or _HOSTS_CACHE["mtime"] != mt:
        items = load_registry().get("isolation", {}).get("blocked_hosts", [])
        _HOSTS_CACHE["hosts"] = {str(i["host_suffix"]).lower().strip("."): str(i.get("status", "NV")) for i in items}
        _HOSTS_CACHE["mtime"] = mt
    return _HOSTS_CACHE["hosts"]


def _norm_host(host: str) -> str:
    """小寫並去尾點（FQDN `moneydj.com.` 與 `MoneyDJ.COM` 不得旁路）。"""
    return str(host or "").strip().lower().rstrip(".")


def blocked_host_status(url: str) -> str | None:
    """網址主機命中隔離清單 → 回 status（tos_restricted／NV）；否則 None。隔離關閉恆 None。
    登記簿讀取失敗 → 回 `registry_unreadable`（全擋，fail-closed）。"""
    if not isolation_on():
        return None
    return host_status(_url_host(url))


def _url_host(url: str) -> str:
    from urllib.parse import urlparse
    try:
        return urlparse(str(url)).hostname or ""
    except ValueError:
        return ""


def host_status(host: str) -> str | None:
    if not isolation_on():
        return None
    try:
        hosts = blocked_hosts()
    except Exception:  # noqa: BLE001 — 登記簿壞／缺：fail-closed 全擋
        return "registry_unreadable"
    h = _norm_host(host)
    for suf, st in hosts.items():
        if h == suf or h.endswith("." + suf):
            return st
    return None


# ── 隔離事件收集（D1 補三十五）：各來源函式常把 OSError 吞成「空結果」，隔離原因碼就此遺失。
#    呼叫端（A 鏈 L2 轉接）用 `collect_isolation_events()` 包住一次取數，範圍內被擋的主機訊息都記在這裡，
#    取數結束若沒有序列／配息，就能如實說「被隔離」而非「回傳 0 筆」。範圍外為 no-op；僅同執行緒（contextvar）。
_EVENTS: "contextvars.ContextVar[list | None]" = contextvars.ContextVar("restricted_isolation_events", default=None)


class IsolationEvents(list):
    """擋下的訊息（含 REASON 碼）。`passed`＝範圍內**未被擋、實際放行**的連線檢查次數：>0 代表同一次取數還有別的來源真的連出去過，
    其失敗（若有）不是隔離造成的 → 呼叫端不得把整體失敗降成「只是被隔離」（P1 c7606251831 混合原因）。"""
    passed: int = 0

    @property
    def pure(self) -> bool:
        """只有隔離、沒有任何放行的連線 → 失敗原因全部是隔離。"""
        return bool(self) and self.passed == 0


@contextlib.contextmanager
def collect_isolation_events():
    """範圍內 `check_url`／`check_host` 擋下的訊息（含 REASON 碼）依序記進回傳物（list 子類，附 `passed`／`pure`）。可巢狀（內層獨立）。"""
    try:   # G1 S1：守衛原為 infra.proxy import 副作用；僅 import 部分模組時三層未裝 → 進入範圍即冪等補裝（失敗不阻斷：僅少了放行計數）
        install_egress_guard()
    except Exception:  # noqa: BLE001
        pass
    events = IsolationEvents()
    token = _EVENTS.set(events)
    try:
        yield events
    finally:
        _EVENTS.reset(token)


def _raise_isolated(msg: str):
    ev = _EVENTS.get()
    if ev is not None and msg not in ev:
        ev.append(msg)
    raise RestrictedSourceIsolated(msg)


_LOOPBACK = frozenset({"localhost", "127.0.0.1", "::1", "[::1]", "0.0.0.0"})


def _proxy_hosts() -> frozenset:
    """環境變數設定的 forward proxy 主機（連 proxy 不是連來源，不得算放行）。"""
    from urllib.parse import urlparse
    out = set()
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "all_proxy"):
        v = os.environ.get(k, "").strip()
        if v:
            try:
                h = urlparse(v if "://" in v else "//" + v).hostname
            except ValueError:
                h = None
            if h:
                out.add(h.lower())
    return frozenset(out)


def _note_passed(host: str = "") -> None:
    """放行計數：以**實際目標主機**判定；loopback 與設定的 proxy 主機不算（否則 proxy 環境永遠被判成混合）。"""
    ev = _EVENTS.get()
    if ev is None:
        return
    h = _norm_host(host)
    if h and (h in _LOOPBACK or h in _proxy_hosts()):
        return
    ev.passed += 1


def check_url(url: str) -> None:
    st = blocked_host_status(url)
    if st:
        _raise_isolated(isolation_message(f"{_url_host(url)}［{st}］"))
    _note_passed(_url_host(url))


def check_host(host: str) -> None:
    st = host_status(host)
    if st:
        _raise_isolated(isolation_message(f"{_norm_host(host)}［{st}］"))
    _note_passed(host)


_GUARD_FLAG = "_restricted_egress_guard"


def install_egress_guard() -> None:
    """冪等：包 `requests.Session.send` 與 `urllib.request.OpenerDirector.open`。每次呼叫即時讀開關（可逆）。"""
    import urllib.request as _ur
    import requests
    if not getattr(requests.Session.send, _GUARD_FLAG, False):
        _orig_send = requests.Session.send

        def _send(self, request, **kw):  # type: ignore[no-untyped-def]
            check_url(request.url)
            return _orig_send(self, request, **kw)
        setattr(_send, _GUARD_FLAG, True)
        requests.Session.send = _send  # type: ignore[method-assign]
    if not getattr(_ur.OpenerDirector.open, _GUARD_FLAG, False):
        _orig_open = _ur.OpenerDirector.open

        def _open(self, fullurl, *a, **kw):  # type: ignore[no-untyped-def]
            check_url(fullurl.full_url if hasattr(fullurl, "full_url") else fullurl)
            return _orig_open(self, fullurl, *a, **kw)
        setattr(_open, _GUARD_FLAG, True)
        _ur.OpenerDirector.open = _open  # type: ignore[method-assign]
    try:  # urllib3 連線池層（scripts/tdcc_11641_min_fetch.py 直用 HTTPSConnectionPool；requests 亦經此）
        from urllib3.connectionpool import HTTPConnectionPool as _Pool
    except Exception:  # noqa: BLE001
        return
    if not getattr(_Pool.urlopen, _GUARD_FLAG, False):
        _orig_pool = _Pool.urlopen

        def _pool_urlopen(self, method, url, *a, **kw):  # type: ignore[no-untyped-def]
            check_host(getattr(self, "host", ""))
            return _orig_pool(self, method, url, *a, **kw)
        setattr(_pool_urlopen, _GUARD_FLAG, True)
        _Pool.urlopen = _pool_urlopen  # type: ignore[method-assign]
